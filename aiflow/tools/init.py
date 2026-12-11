"""init 工具（契约 §8 阶段 2 + 阶段 8 扩展）。

位置：aiflow/tools/init.py —— 扫描项目目录，生成 profile.yaml 草稿。
依赖：标准库、pyyaml（只读用户已有 profile）。
被依赖：cli.py、mcp_server.py。

阶段 8 变更：
  - 新增项目类型识别 `_detect_project_type`：不只是"构建系统"，而是
    mcu-keil / mcu-iar / mcu-platformio / mcu-gcc / linux-arm /
    qt-cmake / qt-qmake / c-qmake / linux-generic-cmake / linux-arm-make /
    generic-make / python / node / rust / unknown
  - `ScanResult.build_system` 字段保留（向后兼容，现有测试依赖）
  - 新增 `ScanResult.project_type` / `toolchain_hints` / `detected_files`
  - `_render_yaml` 按 project_type 预填 build.adapter / deploy.adapter / toolchain
  - 向后兼容：cmake 项目仍输出 `adapter: cmake`，qmake 项目仍输出 `adapter: qmake`
  - 2026-11-25：qt-qmake 输出 v2 `build.host` 骨架（qmake/pro_file/工具侧
    build_dir），host 可直接 `build --host`；target/deploy 仍留空待填。
"""
from __future__ import annotations

import os
import re
import shutil
import time
import pathlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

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
_SOURCE_EXTS = {
    ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp",
    ".py", ".rs", ".go", ".java", ".kt", ".js", ".ts", ".qml", ".ui",
}


def _has_source_files(root: Path, *, max_depth: int = 3) -> bool:
    if not root.is_dir():
        return False
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if len(rel.parts) >= max_depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        if any(Path(f).suffix.lower() in _SOURCE_EXTS for f in filenames):
            return True
    return False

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
    "qt-cmake", "qt-qmake", "c-qmake", "generic-make",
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
    "c-qmake": "qmake",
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
    # 根被自动提升时记录实际使用的根（如 .pro 引用 ../ 源码）
    root_override: Path | None = None


# ---------------------------------------------------------------------------
# 项目类型识别（阶段 8）
# ---------------------------------------------------------------------------

def _read_text_quiet(p: Path, limit: int = 20000) -> str:
    """读文件前 limit 字节，异常返回空串。"""
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:limit].lower()
    except Exception:
        return ""


def _qmake_config_disables_qt(pro_text: str) -> bool:
    """`.pro` 显式 `CONFIG -= qt` 时判为非 Qt 的 C/SDL qmake 项目。

    只认 qmake 的显式减法；`QT -= gui`（去掉 GUI 仍链 QtCore）不算。
    分号/空白/大小写/行尾注释都容忍。
    """
    for raw in (pro_text or "").splitlines():
        line = raw.split("#", 1)[0]
        for stmt in line.split(";"):
            compact = "".join(stmt.split()).lower()
            if compact == "config-=qt":
                return True
    return False


_QMAKE_PATH_RE = re.compile(
    r"((?:[A-Za-z]:)?/[A-Za-z0-9_./+\-]*/qmake(?:\.exe)?)\b"
)


def _doc_qmake_candidates(root: Path) -> list[str]:
    """从 README/docs 中提取绝对 qmake 路径（保留大小写）。

    README 常写 `export QMAKE=/opt/Qt5.14.2/.../qmake`；init 用它避免
    误用 `/usr/bin/qmake`。只读前 20KB，最多 10 个 docs/*.md。
    """
    docs: list[Path] = []
    for name in ("README.md", "README", "README.txt"):
        p = root / name
        if p.is_file():
            docs.append(p)
            break
    d = root / "docs"
    if d.is_dir():
        docs.extend(sorted(p for p in d.glob("*.md") if p.is_file())[:10])

    found: list[str] = []
    for p in docs:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")[:20000]
        except OSError:
            continue
        for m in _QMAKE_PATH_RE.findall(text):
            cand = m.strip().rstrip('.,;:)"\'')
            if cand not in found:
                found.append(cand)
    return found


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


def _hint_names(
    hints: dict[str, Any], key: str, default: set[str]
) -> set[str]:
    """P2-3：scan_hints 中的目录集合覆盖默认启发式；未提供则用默认。"""
    raw = hints.get(key)
    if isinstance(raw, (list, tuple, set)):
        return {str(x) for x in raw if str(x).strip()}
    return set(default)


def _find_build_markers(
    root: Path, max_depth: int = 2, skip_dirs: set[str] | None = None
) -> list[tuple[int, Path]]:
    """在 root 下 1..max_depth 层找通用构建文件，返回 [(depth, path)]。跳过 skip_dirs。"""
    out: list[tuple[int, Path]] = []
    skip = _SKIP_DIRS if skip_dirs is None else skip_dirs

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
            elif (
                e.is_dir()
                and e.name not in skip
                and not e.name.startswith("build")
            ):
                # build-*/ 是产物目录（含生成的 Makefile），不是源码入口；
                # 递归找构建标记时必须跳过，否则会把影子构建误判成另一种项目类型。
                walk(e, depth + 1)

    walk(root, 1)
    return out


def _read_text_raw_quiet(p: Path, limit: int = 200000) -> str:
    """读文件前 limit 字节，保留大小写（用于路径解析）。"""
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:limit]
    except Exception:
        return ""


_PARENT_REF_RE = re.compile(r"(?:\.\./)+[^\s\"'\\;]+")


def _promote_root_for_parent_sources(project_dir: Path, pro_path: Path) -> Path | None:
    """根级 .pro 用 ../ 引用外部源码时，把项目根提升到共同父目录。

    这样 analyze/retrieve/RAG 只扫 profile.root 也能覆盖 ../SRC、../../COMMON。
    只在存在真实目录且共同父目录不是文件系统根时提升。
    """
    text = _read_text_raw_quiet(pro_path)
    if "../" not in text:
        return None
    externals: set[Path] = set()
    for m in _PARENT_REF_RE.finditer(text):
        token = m.group(0).rstrip("./")
        if not token:
            continue
        target = (pro_path.parent / token).resolve()
        try:
            target.relative_to(project_dir)
            continue  # 仍在当前根内
        except ValueError:
            pass
        parts = Path(os.path.relpath(target, project_dir)).parts
        prefix: list[str] = []
        for part in parts:
            prefix.append(part)
            if part != "..":
                break
        candidate = (project_dir / Path(*prefix)).resolve()
        if candidate.is_dir():
            externals.add(candidate)
    if not externals:
        return None
    try:
        common = Path(os.path.commonpath(
            [str(project_dir), *[str(e) for e in sorted(externals)]]
        ))
    except ValueError:
        return None
    if common == project_dir or common == Path(common.anchor):
        return None
    return common


def _find_nested_pro(root: Path, max_depth: int = 3) -> Path | None:
    """根目录没有 .pro 时，找唯一嵌套 .pro（跳过 build/cache）；多个则不猜。"""
    candidates: list[Path] = []
    for pro in root.rglob("*.pro"):
        rel = pro.relative_to(root)
        if len(rel.parts) - 1 > max_depth:
            continue
        if any(part in _SKIP_DIRS or part.startswith("build") for part in rel.parts):
            continue
        candidates.append(rel)
    return candidates[0] if len(candidates) == 1 else None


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
        if _qmake_config_disables_qt(_read_text_quiet(pro[0])):
            return "c-qmake", hints, detected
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

def _scan(
    project_dir: Path,
    scan_hints: dict[str, Any] | None = None,
    *,
    _allow_promote: bool = True,
) -> ScanResult:
    r = ScanResult()
    hints = scan_hints if isinstance(scan_hints, dict) else {}
    write_hints = _hint_names(hints, "write_dirs", _WRITE_HINTS)
    readonly_hints = _hint_names(hints, "readonly_dirs", _READONLY_HINTS)
    skip_dirs = _hint_names(hints, "skip_dirs", _SKIP_DIRS)

    # 顶层目录
    for entry in sorted(project_dir.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name in skip_dirs:
            continue
        r.top_dirs.append(entry.name)
        if entry.name in write_hints:
            r.write_paths.append(f"{entry.name}/")
        elif entry.name in readonly_hints:
            r.readonly_paths.append(f"{entry.name}/")

    # 非标准目录名（常见于嵌入式：COMMON/FIRMWARE）：按“是否含源码”推断可写目录。
    if not r.write_paths:
        for top in r.top_dirs:
            if _has_source_files(project_dir / top):
                r.write_paths.append(f"{top}/")
            if len(r.write_paths) >= 5:
                break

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

    # P2-3：profile.scan_hints 可强制项目类型，覆盖默认启发式。
    forced_type = str(hints.get("project_type") or "").strip()
    if forced_type:
        r.project_type = forced_type
        r.gaps.append(f"project_type forced by scan_hints: {forced_type}")

    # 根目录识别不出时：有限深度递归找构建标记，处理分层项目布局（通用，不写死路径）
    if r.project_type == "unknown":
        markers = _find_build_markers(project_dir, max_depth=3, skip_dirs=skip_dirs)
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

    # 根级 .pro 引用 ../ 外部源码：提升项目根，保证 analyze/retrieve 覆盖完整。
    if _allow_promote and r.project_type in ("qt-qmake", "c-qmake"):
        root_pros = sorted(project_dir.glob("*.pro"))
        if root_pros:
            promoted = _promote_root_for_parent_sources(project_dir, root_pros[0])
            if promoted is not None:
                sub = _scan(promoted, scan_hints, _allow_promote=False)
                sub.root_override = promoted
                sub.gaps.insert(
                    0,
                    f"profile root promoted: {project_dir} -> {promoted} "
                    "(../ sources outside the given root)",
                )
                return sub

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

    # qmake（Qt / C）：host 骨架可自动填；pro_file/qmake 无法唯一确定时明确提示
    if r.project_type in ("qt-qmake", "c-qmake"):
        pros = sorted(project_dir.glob("*.pro"))
        nested = None if pros else _find_nested_pro(project_dir)
        if not pros and nested is None:
            r.gaps.append(
                "build.host.pro_file (no unique .pro; set nested .pro path manually)"
            )
        elif len(pros) > 1:
            names = ", ".join(p.name for p in pros)
            r.gaps.append(
                f"build.host.pro_file (multiple .pro: {names}); choose one"
            )
        elif nested is not None:
            r.build_system = "qmake"
            r.gaps.append(
                f"build.host.pro_file auto-detected: {nested.as_posix()} (verify)"
            )
        # .pro 直接在 profile 根时，`../` 引用会落到根外；
        # analyze/retrieve 只扫 profile.root，覆盖会不全。
        if pros and "../" in _read_text_quiet(pros[0]):
            r.gaps.append(
                "build.host.pro_file references ../ outside the profile root; "
                "analyze/retrieve may miss those sources; consider init at a common parent root"
            )
        doc_qmake = _doc_qmake_candidates(project_dir)
        existing = [p for p in doc_qmake if Path(p).expanduser().is_file()]
        if len(existing) == 1:
            r.toolchain_hints["qmake"] = existing[0]
            r.gaps.append(
                f"build.host.qmake auto-detected from docs: {existing[0]} (verify)"
            )
        elif len(existing) > 1:
            names = ", ".join(existing)
            r.gaps.append(
                f"build.host.qmake (multiple qmake candidates in docs: {names}); choose one"
            )
        elif doc_qmake:
            names = ", ".join(doc_qmake)
            r.gaps.append(
                f"build.host.qmake (docs mention qmake not found on this host: {names})"
            )
        if not existing and not shutil.which("qmake"):
            r.gaps.append(
                "build.host.qmake (qmake not on PATH; set absolute path)"
            )

    # 按项目类型给出定制 gaps
    if r.project_type == "mcu-keil":
        r.gaps.append("build.keil.uv4_path (path to UV4.exe) must be filled in manually")
        r.gaps.append("build.keil.project (path to .uvprojx) — already prefilled, verify it")
    elif r.project_type == "linux-arm":
        r.gaps.append("build.toolchain.path (cross compiler bin dir) must be filled in manually")
        r.gaps.append("deploy.host (board IP) must be filled in manually")
        r.gaps.append("deploy.target_dir (path on board) must be filled in manually")
    elif r.project_type in ("qt-cmake", "qt-qmake", "c-qmake"):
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


def scan_project(
    project_dir: str | Path,
    scan_hints: dict[str, Any] | None = None,
) -> ScanResult:
    """只读扫描项目目录（brief 使用）；不写任何文件。

    P2-3：scan_hints 覆盖方向（write_dirs/readonly_dirs/skip_dirs/project_type），
    未提供时沿用默认启发式。
    """
    return _scan(Path(project_dir).resolve(), scan_hints)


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


def _yaml_quote(value: str) -> str:
    """把路径等字符串安全放进 YAML 双引号标量（Windows 反斜杠/引号）。"""
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _render_qmake_v2_yaml(
    project_name: str,
    scan: ScanResult,
    abs_root: str,
    workspace_dir: str | None,
    scan_hints: dict[str, Any] | None = None,
) -> str:
    """qmake（qt-qmake / c-qmake）生成 v2 build.host 骨架：host 可直接 build，
    target/deploy 留 unknown。"""
    root = Path(abs_root)
    pros = sorted(root.glob("*.pro"))
    pro_file = pros[0].name if len(pros) == 1 else ""
    if not pro_file:
        nested = _find_nested_pro(root)
        pro_file = nested.as_posix() if nested is not None else ""
    qmake = scan.toolchain_hints.get("qmake") or shutil.which("qmake") or ""
    build_dir = str(Path(workspace_dir) / "build-host") if workspace_dir else ""
    wp = "\n".join(f"        - {p}" for p in scan.write_paths) or "        []"
    ro = "\n".join(f"        - {p}" for p in scan.readonly_paths) or "        []"
    defines_line = ""
    pro_path = root / pro_file if pro_file else None
    if pro_path is not None and pro_path.is_file():
        text = pro_path.read_text(encoding="utf-8", errors="replace")
        if "contains(DEFINES, X86)" in text:
            defines_line = '    defines: ["X86"]                    # host branch detected; verify\n'

    gaps_text = yaml.safe_dump(
        {"gaps": scan.gaps}, allow_unicode=True, sort_keys=False
    ).strip()
    text = f"""version: 2

project:
  name: {project_name}
  type: {scan.project_type}
  root: {abs_root}
  board: ""
  chip: ""

workspace:
  vcs: {'git' if scan.has_git else 'none'}
  write_paths:
{wp}
  readonly_paths:
{ro}
  allow_modify_outside_write_paths: false

build:
  host:
    adapter: qmake
    qmake: {_yaml_quote(qmake)}          # TODO: verify host qmake absolute path
    pro_file: {_yaml_quote(pro_file)}    # TODO: set when empty / multiple .pro
    spec: ""                             # empty = qmake default host spec
{defines_line}    build_dir: {_yaml_quote(build_dir)}
    target: ""                           # empty = derive from .pro TARGET
  # target:                              # uncomment + fill when cross-building
  #   adapter: qmake                     # ask user for target kit/board first
  #   qmake: ""                          # target Qt qmake absolute path
  #   pro_file: ""
  #   spec: ""
  #   toolchain:
  #     path: ""                         # cross compiler bin dir
  #   sysroot: ""
  #   build_dir: ""
  #   target: ""

run:
  host:
    command: ""          # TODO: set when the host binary is runnable
    args: []

deploy:
  adapter: ssh
  host: ""              # TODO: board IP
  user: root
  target_dir: ""        # TODO: target path on board
  restart_cmd: null
  rollback_cmd: null
  status: needs_config

telemetry:
  - type: service_logs
    service: ""
  - type: dmesg

capabilities:
  unknown:
    - build.target (no target kit / board)
    - deploy.host (board IP)
    - deploy.target_dir (path on board)
    - serial port / baudrate
    - debug target
    - run.host.command (no host run path)

{gaps_text}
"""
    if isinstance(scan_hints, dict) and scan_hints:
        text += "\n" + yaml.safe_dump(
            {"scan_hints": scan_hints}, allow_unicode=True, sort_keys=False
        )
    return text


def _render_yaml(
    project_name: str,
    scan: ScanResult,
    abs_root: str = "..",
    scan_hints: dict[str, Any] | None = None,
    workspace_dir: str | None = None,
) -> str:
    if scan.project_type in ("qt-qmake", "c-qmake"):
        return _render_qmake_v2_yaml(
            project_name, scan, abs_root, workspace_dir, scan_hints
        )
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

    gaps_text = yaml.safe_dump(
        {"gaps": scan.gaps}, allow_unicode=True, sort_keys=False
    ).strip()
    text = f"""version: 1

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
{gaps_text}
"""
    if isinstance(scan_hints, dict) and scan_hints:
        text += "\n" + yaml.safe_dump(
            {"scan_hints": scan_hints}, allow_unicode=True, sort_keys=False
        )
    return text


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
    scan_hints: dict[str, Any] | None = None,
    name: str | None = None,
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
        if out.suffix.lower() in {".yaml", ".yml"} or (out.exists() and out.is_file()):
            return make_failure(
                tool_name,
                errors=[{
                    "type": "env",
                    "message": (
                        f"output must be a directory, not a profile file: {out}; "
                        "use e.g. `--output data/workspaces/<name>_<hash>` "
                        "or omit --output for the default workspace"
                    ),
                }],
                next_actions=["omit --output to use data/workspaces/<name>_<hash>"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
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

    # P2-3：已有 profile 的 scan_hints 在 --force 重扫时继续生效并保留。
    effective_hints = scan_hints
    hint_error = ""
    if effective_hints is None and yaml_path.exists():
        try:
            from aiflow.core.profile import load_profile
            effective_hints = (load_profile(str(yaml_path)).raw or {}).get("scan_hints")
        except (ValueError, OSError, yaml.YAMLError) as e:
            hint_error = f"existing profile scan_hints ignored: {e}"

    scan = _scan(proj, effective_hints)
    if hint_error:
        scan.gaps.append(hint_error)
    root_used = scan.root_override or proj
    out.mkdir(parents=True, exist_ok=True)

    project_name = (name or "").strip() or root_used.name or "unnamed"
    yaml_text = _render_yaml(
        project_name, scan, abs_root=root_used.resolve().as_posix(),
        scan_hints=effective_hints, workspace_dir=str(out),
    )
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
