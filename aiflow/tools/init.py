"""init 工具（契约 §8 阶段 2）。

位置：aiflow/tools/init.py —— 扫描项目目录，生成 profile.yaml 草稿。
依赖：标准库、pyyaml（只读用户已有 profile）。
被依赖：cli.py、mcp_server.py。
"""
from __future__ import annotations

import os
import time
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

    # 构建系统
    if (project_dir / _CMAKE_FILE).exists():
        r.build_system = "cmake"
    else:
        pro_files = list(project_dir.glob("*.pro"))
        if pro_files:
            r.build_system = "qmake"
        elif (project_dir / _MAKE_FILE).exists():
            r.build_system = "make"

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
    if r.build_system == "unknown":
        r.gaps.append("no build system detected (CMakeLists.txt / *.pro / Makefile)")
    if not r.has_git:
        r.gaps.append("not a git repository")
    if not r.readme_first_line:
        r.gaps.append("no README found")
    if not r.write_paths:
        r.gaps.append("could not infer any write_paths (add them manually)")
    # 板子 IP 永远需要人填
    r.gaps.append("deploy.host (board IP) must be filled in manually")
    r.gaps.append("deploy.target_dir (path on board) must be filled in manually")

    return r


def _render_yaml(project_name: str, scan: ScanResult) -> str:
    wp = "\n".join(f"        - {p}" for p in scan.write_paths) or "        # TODO: add write_paths"
    ro = "\n".join(f"        - {p}" for p in scan.readonly_paths) or "        # (none detected)"
    adapter = {"cmake": "cmake", "qmake": "qmake", "make": "make", "unknown": "cmake"}[scan.build_system]

    return f"""version: 1

project:
  name: {project_name}
  type: linux-qt
  root: ..

workspace:
  vcs: {'git' if scan.has_git else 'none'}
  write_paths:
{wp}
  readonly_paths:
{ro}
  allow_modify_outside_write_paths: false

build:
  adapter: {adapter}
  steps: []
  command: null
  toolchain:
    path: ""
    prefix: ""
  status: needs_config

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

gaps: []
"""


def _render_md(project_name: str, scan: ScanResult) -> str:
    lines = [f"# Project: {project_name}", ""]
    if scan.readme_first_line:
        lines.append(f"> {scan.readme_first_line}")
        lines.append("")
    lines.append("## Detected")
    lines.append("")
    lines.append(f"- Build system: **{scan.build_system}**")
    lines.append(f"- Git repo: **{'yes' if scan.has_git else 'no'}**")
    lines.append(f"- Top-level dirs: {', '.join(scan.top_dirs) or '(none)'}")
    lines.append(f"- write_paths: {', '.join(scan.write_paths) or '(none)'}")
    lines.append(f"- readonly_paths: {', '.join(scan.readonly_paths) or '(none)'}")
    lines.append("")
    lines.append("## Gaps (fill in manually)")
    lines.append("")
    for g in scan.gaps:
        lines.append(f"- [ ] {g}")
    lines.append("")
    lines.append("Edit `.aiflow/profile.yaml`, then run `aiflow doctor --profile .aiflow/profile.yaml --target`.")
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

    out = Path(output_dir).resolve() if output_dir else (proj / ".aiflow")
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
    yaml_text = _render_yaml(project_name, scan)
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
            "build_system": scan.build_system,
            "has_git": scan.has_git,
            "write_paths": scan.write_paths,
            "readonly_paths": scan.readonly_paths,
            "gaps": scan.gaps,
        },
        raw_tail=md_text,
        duration_ms=duration_ms,
    )
