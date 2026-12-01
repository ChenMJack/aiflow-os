"""Read-only fan-out planner（Phase 4 P4-5）。

位置：aiflow/tools/fanout.py
依赖：aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py、tests。

边界：
- 只**规划**只读子 agent 的分组/预算，不启动 agent、不写项目；
- 输入必须落在 project 的 code_root 下；`..`/绝对路径逃逸拒绝；
- 结果交给 conductor：主 CC 按 agents[] 派只读子 agent，汇总后合并。
"""
from __future__ import annotations

import glob
import math
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE, ROLES

TOOL_NAME = "fanout"
DEFAULT_EXCLUDES = {".git", ".venv", "node_modules", "build", "dist", "__pycache__", ".pytest_cache"}
SKIP_SUFFIXES = {
    ".o", ".a", ".so", ".dll", ".dylib", ".exe", ".bin", ".pyc", ".pyo",
    ".class", ".jar", ".zip", ".gz", ".tgz", ".tar", ".png", ".jpg", ".jpeg",
    ".gif", ".pdf", ".7z", ".rar", ".whl",
}
MAX_FILE_BYTES = 2_000_000
SKIP_NAMES = {".qmake.stash"}


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _code_root(project_dir: Path) -> tuple[Path | None, str | None]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return None, f"state.yaml not found: {path}"
    try:
        state = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return None, f"cannot read state.yaml: {exc}"
    project = state.get("project") if isinstance(state.get("project"), dict) else {}
    workspace = state.get("workspace") if isinstance(state.get("workspace"), dict) else {}
    code_root = workspace.get("code_root") or project.get("root")
    if not code_root:
        return None, "state.yaml has no workspace.code_root/project.root"
    root = Path(str(code_root)).expanduser().resolve()
    if not root.is_dir():
        return None, f"code_root not found: {root}"
    return root, None


def _expand_inputs(root: Path, inputs: list[str]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    warnings: list[str] = []

    def add(path: Path) -> None:
        resolved = path.resolve()
        if root not in resolved.parents and resolved != root:
            warnings.append(f"outside code_root, skipped: {path}")
            return
        if not resolved.is_file():
            return
        if any(part in DEFAULT_EXCLUDES for part in resolved.relative_to(root).parts):
            return
        if resolved.name in SKIP_NAMES:
            return
        if resolved.suffix.lower() in SKIP_SUFFIXES:
            return
        try:
            size = resolved.stat().st_size
        except OSError:
            return
        if size > MAX_FILE_BYTES:
            warnings.append(f"large file skipped (> {MAX_FILE_BYTES} bytes): {path}")
            return
        try:
            with resolved.open("rb") as handle:
                sample = handle.read(1024)
        except OSError:
            return
        if b"\x00" in sample:  # ELF/objects/binaries without a known suffix
            return
        files.append(resolved)

    for raw in inputs:
        value = str(raw).strip()
        if not value:
            continue
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            candidate = root / candidate
        pattern = str(candidate)
        matches = glob.glob(pattern, recursive=True)
        if not matches and not any(ch in value for ch in "*?["):
            matches = [pattern]
        for item in matches:
            path = Path(item)
            if path.is_dir():
                for child in sorted(path.rglob("*")):
                    add(child)
            else:
                add(path)
    return sorted(set(files)), warnings


def plan_fanout(
    project: str,
    inputs: list[str],
    *,
    vault_root=None,
    max_agents: int = 4,
    max_files_per_agent: int = 10,
    role: str = "project-analyst",
):
    """按输入文件生成只读 agent 分组；不启动 agent、不写项目。"""
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return _failure(f"invalid project name: {project!r}")
    if role not in ROLES:
        return _failure(f"unknown role: {role!r}", actions=[f"choose from {ROLES}"])
    try:
        max_agents = int(max_agents)
        max_files_per_agent = int(max_files_per_agent)
    except (TypeError, ValueError):
        return _failure("max_agents and max_files_per_agent must be integers")
    if max_agents < 1 or max_files_per_agent < 1:
        return _failure("max_agents and max_files_per_agent must be >= 1")
    if not inputs:
        return _failure("at least one --input is required")

    project_dir = _vault_root(vault_root) / "projects" / project
    if not project_dir.is_dir():
        return _failure(f"vault project not found: {project_dir}",
                        actions=["run `aiflow project attach <code_root>` first"])
    root, err = _code_root(project_dir)
    if err:
        return _failure(err)
    assert root is not None

    files, warnings = _expand_inputs(root, inputs)
    if not files:
        return _failure("no readable files under code_root for the given inputs",
                        actions=["check --input paths/globs"])

    cap = max_agents * max_files_per_agent
    if len(files) > cap:
        warnings.append(
            f"input truncated: {len(files)} files > cap {cap}; "
            "narrow --input or raise --max-agents/--max-files"
        )
        files = files[:cap]

    agent_count = max(1, min(max_agents, math.ceil(len(files) / max_files_per_agent)))
    agents = [[] for _ in range(agent_count)]
    for index, path in enumerate(files):
        agents[index % agent_count].append(path)

    payload = []
    for index, group in enumerate(agents, start=1):
        payload.append({
            "id": f"A{index}",
            "role": role,
            "read_only": True,
            "inputs": [path.relative_to(root).as_posix() for path in group],
            "file_count": len(group),
            "bytes": sum(path.stat().st_size for path in group),
        })

    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "code_root": str(root),
            "role": role,
            "read_only": True,
            "agents": payload,
            "budget": {
                "max_agents": max_agents,
                "max_files_per_agent": max_files_per_agent,
                "total_files": len(files),
                "total_bytes": sum(path.stat().st_size for path in files),
            },
            "merge": "single conductor merges agent reports; no agent writes; cancel all on budget breach",
            "warnings": warnings,
        },
        warnings=warnings,
    )