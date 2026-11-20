"""init 工具（契约 §8 阶段 2 + 阶段 8 扩展）。

位置：aiflow/tools/init.py —— 扫描项目目录，生成 profile.yaml 草稿。
依赖：标准库、pyyaml（只读用户已有 profile）。
被依赖：cli.py、mcp_server.py。

阶段 8 变更：
  - 新增项目类型识别 `_detect_project_type`：不只是"构建系统"，而是
    mcu-keil / mcu-iar / mcu-platformio / mcu-gcc / linux-arm /
    qt-cmake / qt-qmake / linux-generic-cmake / linux-arm-make /
    generic-make / python / node / rust / unknown
  - `ScanResult.build_system` 字段保留（向后兼容，现有测试依赖）
  - 新增 `ScanResult.project_type` / `toolchain_hints` / `detected_files`
  - `_render_yaml` 按 project_type 预填 build.adapter / deploy.adapter / toolchain
  - 向后兼容：cmake 项目仍输出 `adapter: cmake`，qmake 项目仍输出 `adapter: qmake`
"""
from __future__ import annotations

import os
import time
import pathlib
from dataclasses import dataclass, field
from pathlib import Path

from aiflow.core.result import ToolResult, make_failure, make_success

# 扫描时跳过的目录
_SKIP_DIRS = {
    ".git", ".aiflow", ".venv", "venv", "env", "__pycache__",
    "node_modules", "build", "dist", ".pytest_cache", ".mypy_cache",
    ".idea", ".vscode", "wheels", "target", ".cache",
}

# 目录名 → write_paths 分类
_WRITE_HINTS = {"app", "src", "source", "tests", "test", "include", "lib", "libs", "modules"}
_READONLY_HINTS = {"kernel", "third_party", "vendor", "external", "deps", "external_libs"}

# 通用构建标记：根目录识别不出时，有限深度递归找（不写死任何项目布局）
_BUILD_MARKERS = (
    "*.pro", "*.uvprojx", "*.uvproj", "*.ewp",
    "CMakeLists.txt", "Makefile", "platformio.ini",
)

# init 可能返回的项目类型（检测器词汇表；契约测试用它保证每个类型
# 都有 workflow/adapter 映射，或显式声明"无闭环"）。
KNOWN_PROJECT_TYPES: tuple[str, ...] = (
    "mcu-keil", "mcu-iar", "mcu-platformio", "mcu-gcc",
    "linux-arm", "linux-generic-cmake", "linux-arm-make",
    "qt-cmake", "qt-qmake", "generic-make",
    "python", "node", "rust", "unknown",
)

# 项目类型 → 默认 build adapter。空串 = 暂无 adapter（brief + 原语 fallback）。
_BUILD_ADAPTER_BY_TYPE: dict[str, str] = {
    "mcu-keil": "keil",
    "mcu-iar": "iar",
    "mcu-platformio": "platformio",
    "mcu-gcc": "cmake",
    "linux-arm": "cmake",
    "linux-generic-cmake": "cmake",
    "linux-arm-make": "",
    "qt-cmake": "cmake",
    "qt-qmake": "qmake",
    "generic-make": "",
    "python": "",
    "node": "",
    "rust": "",
    "unknown": "",
}


def build_adapter_for_type(project_type: str) -> str:
    """返回该项目类型默认的 build adapter；无闭环返回空串。"""
    return _BUILD_ADAPTER_BY_TYPE.get(str(project_type or "").strip(), "")

# 构建系统特征
_CMAKE_FILE = "CMakeLists.txt"
_MAKE_FILE = "Makefile"


@dataclass
class ScanResult:
    top_dirs: list[str] = field(default_factory=list)
    write_paths: list[str] = field(default_factory=list)
    readonly_paths: list[str] = field(default_factory=list)
    build_system: str = "unknown"
    has_git: bool = False
    readme_first_line: str = ""
    gaps: list[str] = field(default_factory=list)
    # 阶段 8 新增
    project_type: str = "unknown"
    toolchain_hints: dict[str, str] = field(default_factory=dict)
    detected_files: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 项目类型识别（阶段 8）
# ---------------------------------------------------------------------------

def _read_text_quiet(p: Path, limit: int = 20000) -> str:
    """读文件前 limit 字节，异常返回空串。"""
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:limit].lower()
    except Exception:
        return ""


def _find_toolchain_cmake(root: Path) -> list[Path]:
    """在项目根及浅层目录找 toolchain*.cmake。"""
    hits: list[Path] = []
    for pat in ("toolchain*.cmake", "cmake/toolchain*.cmake"):
        hits.extend(root.glob(pat))
    if not hits:
        for sub in root.iterdir():
            if sub.is_dir() and sub.name not in _SKIP_DIRS:
                for pat in ("toolchain*.cmake",):
                    hits.extend(sub.glob(pat))
                if hits:
                    break
    return hits[:3]


def _find_build_markers(root: Path, max_depth: int = 2) -> list[tuple[int, Path]]:
    """在 root 下 1..max_depth 层找通用构建文件，返回 [(depth, path)]。跳过 _SKIP_DIRS。"""
    out: list[tuple[int, Path]] = []

    def walk(d: Path, depth: int) -> None:
        if depth > max_depth:
            return
        try:
            entries = sorted(d.iterdir())
        except OSError:
            return
        for e in entries:
            if e.is_file():
                if any(e.match(pat) for pat in _BUILD_MARKERS):
                    out.append((depth, e))
            elif e.is_dir() and e.name not in _SKIP_DIRS:
                walk(e, depth + 1)

    walk(root, 1)
    return out


def _detect_project_type(root: Path) -> tuple[str, dict[str, str], list[str]]:
    """返回 (project_type, toolchain_hints, detected_files)。"""
    hints: dict[str, str] = {}
    detected: list[str] = []

    # 1. Keil
    keil_files = sorted(list(root.glob("*.uvprojx")) + list(root.glob("*.uvproj")))
    if keil_files:
        detected.append(keil_files[0].name)
        hints["uv4_path"] = ""                       # TODO: E:/.../UV4/UV4.exe
        hints["project"] = keil_files[0].name
        return "mcu-keil", hints, detected

    # 2. IAR
    ewp = sorted(root.glob("*.ewp")) + sorted(root.glob("*.eww"))
    if ewp:
        detected.append(ewp[0].name)
        hints["project"] = ewp[0].name
        return "mcu-iar", hints, detected

    # 3. PlatformIO
    if (root / "platformio.ini").exists():
        detected.append("platformio.ini")
        return "mcu-platformio", hints, detected

    # 4. CMake（细分 4 种）
    if (root / _CMAKE_FILE).exists():
        detected.append(_CMAKE_FILE)
        tc_files = _find_toolchain_cmake(root)
        tc_content = ""
        for tf in tc_files:
            tc_content += _read_text_quiet(tf)
        if tc_files:
            detected.extend(tf.name for tf in tc_files)

        if "arm-none-eabi" in tc_content:
            if tc_files:
                hints["toolchain_file"] = str(tc_files[0].relative_to(root))
            hints["prefix"] = "arm-none-eabi-"
            return "mcu-gcc", hints, detected
        if "aarch64" in tc_content:
            hints["prefix"] = "aarch64-linux-gnu-"
            if tc_files:
                hints["toolchain_file"] = str(tc_files[0].relative_to(root))
            return "linux-arm", hints, detected
        if sorted(root.glob("*.pro")):
            detected.append(sorted(root.glob("*.pro"))[0].name)
            return "qt-cmake", hints, detected
        return "linux-generic-cmake", hints, detected

    # 5. qmake
    pro = sorted(root.glob("*.pro"))
    if pro:
        detected.append(pro[0].name)
        return "qt-qmake", hints, detected

    # 6. Make
    if (root / _MAKE_FILE).exists():
        detected.append(_MAKE_FILE)
        content = _read_text_quiet(root / _MAKE_FILE)
        if "aarch64" in content or "cross_compile" in content:
            hints["prefix"] = "aarch64-linux-gnu-"
            return "linux-arm-make", hints, detected
        return "generic-make", hints, detected

    # 7-9. 语言生态
    if (root / "pyproject.toml").exists():
        detected.append("pyproject.toml")
        return "python", hints, detected
    if (root / "setup.py").exists():
        detected.append("setup.py")
        return "python", hints, detected
    if (root / "package.json").exists():
        detected.append("package.json")
        return "node", hints, detected
    if (root / "Cargo.toml").exists():
        detected.append("Cargo.toml")
        return "rust", hints, detected

    return "unknown", hints, detected


# ---------------------------------------------------------------------------
# 扫描
# ---------------------------------------------------------------------------

def _scan(project_dir: Path) -> ScanResult:
    r = ScanResult()

    # 顶层目录
    for entry in sorted(project_dir.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name in _SKIP_DIRS:
            continue
        r.top_dirs.append(entry.name)
        if entry.name in _WRITE_HINTS:
            r.write_paths.append(f"{entry.name}/")
        elif entry.name in _READONLY_HINTS:
            r.readonly_paths.append(f"{entry.name}/")

    # git
    r.has_git = (project_dir / ".git").is_dir()

    # 构建系统（保留原逻辑，向后兼容）
    if (project_dir / _CMAKE_FILE).exists():
        r.build_system = "cmake"
    else:
        pro_files = list(project_dir.glob("*.pro"))
        if pro_files:
            r.build_system = "qmake"
        elif (project_dir / _MAKE_FILE).exists():
            r.build_system = "make"

    # 阶段 8：项目类型识别
    r.project_type, r.toolchain_hints, r.detected_files = _detect_project_type(project_dir)

    # 根目录识别不出时：有限深度递归找构建标记，处理分层项目布局（通用，不写死路径）
    if r.project_type == "unknown":
        markers = _find_build_markers(project_dir, max_depth=3)
        if markers:
            by_type: dict[str, list[Path]] = {}
            for _depth, mpath in markers:
                sub_type, _h, _f = _detect_project_type(mpath.parent)
                by_type.setdefault(sub_type, []).append(mpath.parent)
            if len(by_type) == 1:
                sub_type, dirs = next(iter(by_type.items()))
                r.project_type = sub_type
                for d in sorted(set(dirs)):
                    r.gaps.append(
                        f"构建文件不在根目录：在 {d.relative_to(project_dir).as_posix()} 发现 {sub_type} 入口"
                        "（build 执行时需确认 cwd）"
                    )
            else:
                r.gaps.append(
                    f"根目录无构建文件，子目录发现多种类型入口 {sorted(by_type)}，请手动确认 project.type"
                )

    # README 首行
    for candidate in ("README.md", "README", "README.txt"):
        p = project_dir / candidate
        if p.exists() and p.is_file():
            try:
                with open(p, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#"):
                            r.readme_first_line = line[:120]
                            break
            except Exception:
                pass
            break

    # gaps
    if r.build_system == "unknown" and r.project_type == "unknown":
        r.gaps.append("no build system detected (CMakeLists.txt / *.pro / Makefile / *.uvprojx / *.ewp)")
    if not r.has_git:
        r.gaps.append("not a git repository")
    if not r.readme_first_line:
        r.gaps.append("no README found")
    if not r.write_paths:
        r.gaps.append("could not infer any write_paths (add them manually)")

    # 按项目类型给出定制 gaps
    if r.project_type == "mcu-keil":
        r.gaps.append("build.keil.uv4_path (path to UV4.exe) must be filled in manually")
        r.gaps.append("build.keil.project (path to .uvprojx) — already prefilled, verify it")
    elif r.project_type == "linux-arm":
        r.gaps.append("build.toolchain.path (cross compiler bin dir) must be filled in manually")
        r.gaps.append("deploy.host (board IP) must be filled in manually")
        r.gaps.append("deploy.target_dir (path on board) must be filled in manually")
    elif r.project_type in ("qt-cmake", "qt-qmake"):
        r.gaps.append("deploy.host (board IP) must be filled in manually")
        r.gaps.append("deploy.target_dir (path on board) must be filled in manually")
        if r.project_type == "qt-cmake":
            r.gaps.append("build.steps cmake needs -DCMAKE_PREFIX_PATH for Qt cross-compile")
    elif r.project_type in ("linux-generic-cmake", "generic-make"):
        r.gaps.append("deploy.host (board IP) must be filled in manually")
        r.gaps.append("deploy.target_dir (path on board) must be filled in manually")
    elif r.project_type == "mcu-gcc":
        r.gaps.append("deploy.adapter must be filled in manually (jlink / openocd / stlink)")
    elif r.project_type == "mcu-platformio":
        r.gaps.append("build.exe (pio) and build.platformio.env must be filled in manually")
    else:
        r.gaps.append("deploy.host / deploy.target_dir may need manual config")

    return r


def scan_project(project_dir: str | Path) -> ScanResult:
    """只读扫描项目目录（brief 使用）；不写任何文件。"""
    return _scan(Path(project_dir).resolve())


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------

def _build_block(scan: ScanResult) -> str:
    t = scan.project_type
    if t == "mcu-keil":
        proj = scan.toolchain_hints.get("project", "")
        return (
            "build:\n"
            "  adapter: keil\n"
            "  command: null\n"
            "  keil:\n"
            "    uv4_path: \"\"       # TODO: e.g. E:/Keil_v5/UV4/UV4.exe\n"
            f"    project: \"{proj}\"\n"
            "    target: null          # null = auto-read first <TargetName>\n"
        )
    if t == "mcu-iar":
        proj = scan.toolchain_hints.get("project", "")
        return (
            "build:\n"
            "  adapter: iar          # TODO: not implemented yet\n"
            f"  project: \"{proj}\"\n"
        )
    if t == "mcu-gcc":
        tc = scan.toolchain_hints.get("toolchain_file", "")
        prefix = scan.toolchain_hints.get("prefix", "arm-none-eabi-")
        return (
            "build:\n"
            "  adapter: cmake\n"
            "  steps: []\n"
            "  toolchain:\n"
            "    path: \"\"             # TODO: cross compiler bin dir\n"
            f"    prefix: {prefix}\n"
            f"    cmake_toolchain_file: \"{tc}\"\n"
        )
    if t == "linux-arm":
        prefix = scan.toolchain_hints.get("prefix", "aarch64-linux-gnu-")
        tc = scan.toolchain_hints.get("toolchain_file", "")
        return (
            "build:\n"
            "  adapter: cmake\n"
            "  steps: []\n"
            "  toolchain:\n"
            "    path: \"\"             # TODO: cross compiler bin dir\n"
            f"    prefix: {prefix}\n"
            f"    cmake_toolchain_file: \"{tc}\"\n"
        )
    if t == "mcu-platformio":
        return (
            "build:\n"
            "  adapter: platformio\n"
            "  exe: \"\"              # pio executable absolute path\n"
            "  platformio:\n"
            "    env: \"\"            # platformio.ini [env:<name>]\n"
        )
    if t == "linux-arm-make":
        return (
            "build:\n"
            "  adapter: \"\"          # TODO: no make adapter yet; set command/steps manually\n"
            "  toolchain:\n"
            "    path: \"\"             # TODO: cross compiler bin dir\n"
            "    prefix: aarch64-linux-gnu-\n"
        )
    if t == "qt-qmake":
        return "build:\n  adapter: qmake\n"
    if t == "generic-make":
        return (
            "build:\n"
            "  adapter: \"\"          # TODO: no make adapter yet; set command/steps manually\n"
        )
    if t in ("python", "node", "rust", "unknown"):
        return (
            "build:\n"
            "  adapter: \"\"          # no build adapter; brief + primitives fallback\n"
        )
    # linux-generic-cmake / qt-cmake 走 cmake
    return (
        "build:\n"
        "  adapter: cmake\n"
        "  steps: []\n"
        "  command: null\n"
        "  toolchain:\n"
        "    path: \"\"\n"
        "    prefix: \"\"\n"
    )


def _deploy_block(scan: ScanResult) -> str:
    t = scan.project_type
    if t == "mcu-keil":
        return "deploy:\n  adapter: keil\n"
    if t == "mcu-platformio":
        return "deploy:\n  adapter: platformio    # pio run -t upload\n"
    if t in ("mcu-gcc", "mcu-iar"):
        return "deploy:\n  adapter: \"\"        # TODO: jlink / openocd / stlink\n"
    # linux 系 / python / node / rust / unknown 默认 ssh
    return (
        "deploy:\n"
        "  adapter: ssh\n"
        "  host: \"\"              # TODO: board IP\n"
        "  user: root\n"
        "  target_dir: \"\"        # TODO: target path on board\n"
        "  restart_cmd: null\n"
        "  rollback_cmd: null\n"
        "  status: needs_config\n"
    )


def _render_yaml(project_name: str, scan: ScanResult, abs_root: str = "..") -> str:
    wp = "\n".join(f"        - {p}" for p in scan.write_paths) or "        []"
    ro = "\n".join(f"        - {p}" for p in scan.readonly_paths) or "        []"
    build_block = _build_block(scan)
    deploy_block = _deploy_block(scan)
    telemetry = (
        "telemetry:\n"
        "  - type: service_logs\n"
        "    service: \"\"\n"
        "  - type: dmesg\n"
    ) if scan.project_type not in ("mcu-keil", "mcu-iar", "mcu-platformio", "mcu-gcc") else (
        "telemetry: []        # MCU project: add serial / RTT if needed\n"
    )

    return f"""version: 1

project:
  name: {project_name}
  type: {scan.project_type}
  root: {abs_root}

workspace:
  vcs: {'git' if scan.has_git else 'none'}
  write_paths:
{wp}
  readonly_paths:
{ro}
  allow_modify_outside_write_paths: false

{build_block}
{deploy_block}
{telemetry}
gaps: []
"""


def _render_md(project_name: str, scan: ScanResult) -> str:
    lines = [f"# Project: {project_name}", ""]
    if scan.readme_first_line:
        lines.append(f"> {scan.readme_first_line}")
        lines.append("")
    lines.append("## Detected")
    lines.append("")
    lines.append(f"- Project type: **{scan.project_type}**")
    lines.append(f"- Build system: **{scan.build_system}**")
    lines.append(f"- Git repo: **{'yes' if scan.has_git else 'no'}**")
    lines.append(f"- Detected files: {', '.join(scan.detected_files) or '(none)'}")
    lines.append(f"- Top-level dirs: {', '.join(scan.top_dirs) or '(none)'}")
    lines.append(f"- write_paths: {', '.join(scan.write_paths) or '(none)'}")
    lines.append(f"- readonly_paths: {', '.join(scan.readonly_paths) or '(none)'}")
    if scan.toolchain_hints:
        lines.append("")
        lines.append("## Toolchain Hints")
        lines.append("")
        for k, v in scan.toolchain_hints.items():
            lines.append(f"- {k}: `{v or '(empty)'}`")
    lines.append("")
    lines.append("## Gaps (fill in manually)")
    lines.append("")
    for g in scan.gaps:
        lines.append(f"- [ ] {g}")
    lines.append("")
    lines.append(
        "Edit the generated `profile.yaml` under the tool-side `data/workspaces/` "
        "directory, then run `aiflow doctor --profile <profile.yaml>`."
    )
    return "\n".join(lines)


def init_project(
    project_dir: str,
    output_dir: str | None = None,
    force: bool = False,
) -> ToolResult:
    """扫描项目目录，生成 profile.yaml 草稿。"""
    t0 = time.monotonic()
    tool_name = "init"

    proj = Path(project_dir).resolve()
    if not proj.exists() or not proj.is_dir():
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": f"project dir not found: {proj}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    # 无痕架构：默认生成到全局 workspaces 目录，使用绝对路径哈希防冲突
    if output_dir:
        out = Path(output_dir).resolve()
    else:
        import hashlib
        proj_abs = proj.resolve().as_posix()
        hash_suffix = hashlib.md5(proj_abs.encode("utf-8")).hexdigest()[:8]
        from aiflow.core.paths import WORKSPACES_DIR
        global_ws = WORKSPACES_DIR
        out = global_ws / f"{proj.name or 'unnamed'}_{hash_suffix}"
    
    yaml_path = out / "profile.yaml"
    md_path = out / "profile.md"

    if yaml_path.exists() and not force:
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": f"profile already exists at {yaml_path} (use force=True to overwrite)",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    scan = _scan(proj)
    out.mkdir(parents=True, exist_ok=True)

    project_name = proj.name or "unnamed"
    yaml_text = _render_yaml(project_name, scan, abs_root=proj.resolve().as_posix())
    md_text = _render_md(project_name, scan)

    yaml_path.write_text(yaml_text, encoding="utf-8")
    md_path.write_text(md_text, encoding="utf-8")


    duration_ms = int((time.monotonic() - t0) * 1000)
    return make_success(
        tool_name,
        data={
            "profile_yaml": str(yaml_path),
            "profile_md": str(md_path),
            "project_name": project_name,
            "project_type": scan.project_type,
            "build_system": scan.build_system,
            "has_git": scan.has_git,
            "write_paths": scan.write_paths,
            "readonly_paths": scan.readonly_paths,
            "toolchain_hints": scan.toolchain_hints,
            "detected_files": scan.detected_files,
            "gaps": scan.gaps,
        },
        raw_tail=md_text,
        duration_ms=duration_ms,
    )
