"""Project attach：在 vault/ 里建立项目指示（Phase 1 P1-1）。

位置：aiflow/tools/project.py
依赖：aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py。

设计（ADR-059/060）：
- 代码永不复制：state.workspace.code_root / project.root 只是绝对路径指针；
- 本模块只写 vault/ 与（profile 指针）data/，绝不写 code_root；
- 原子写：临时文件 + os.replace；
- 幂等：重复 attach 更新 index/PROJECT，但保留已有 state（不重置进行中的项目）。
"""
from __future__ import annotations

import os
import re
from datetime import date
from pathlib import Path
from typing import Any

from aiflow.core.paths import TOOL_ROOT, workspace_dir_for, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import INDUSTRIES, MODES, PROJECT_NAME_RE

TOOL_NAME = "project_attach"
_SKELETON_DIRS = (
    "knowledge", "requirements", "standards", "handoffs",
    "cases", "references", "docs",
)


def _failure(message: str, *, actions: list[str] | None = None, error_type: str = "env"):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": error_type, "message": message}],
        next_actions=actions or [],
    )


def _display_path(path: Path, base: Path = TOOL_ROOT) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve()))
    except ValueError:
        return str(path.resolve())


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _load_index(index_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    import yaml

    if not index_path.exists():
        return {"version": 1, "projects": []}, None
    try:
        data = yaml.safe_load(index_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {index_path}: {e}"
    if not isinstance(data, dict) or not isinstance(data.get("projects", []), list):
        return None, f"invalid index shape: {index_path} (expected 'projects' list)"
    data.setdefault("version", 1)
    data.setdefault("projects", [])
    return data, None


def _state_dict(
    *,
    name: str,
    company: str,
    code_root: Path,
    profile_display: str,
    docs_paths: list[str],
    mode: str,
    industry: str,
) -> dict[str, Any]:
    return {
        "version": 1,
        "project": {
            "name": name,
            "company": company,
            "root": str(code_root),
            "phase": "code_init",
            "goals": [],
            "stack": [],
            "constraints": ["no-trace"],
            "open_questions": [],
            "active_task": "",
            "active_stage": "",
            "roles_used": [],
            "playbook": "",
            "route_overrides": [],
            "git_profile": "default",
            "model_policy": "default",
            "execution": {"profile": profile_display},
            "updated_at": date.today().isoformat(),
        },
        "workspace": {
            "code_root": str(code_root),
            "docs_mode": "readonly",
            "docs_paths": docs_paths,
            "copy_policy": "never_auto",
        },
        "mode": mode,
        "industry": industry,
        "role": "project-analyst",
    }


def _project_md(
    *,
    name: str,
    company: str,
    code_root: Path,
    project_dir_display: str,
    profile_display: str,
    docs_paths: list[str],
    mode: str,
    industry: str,
    role: str = "project-analyst",
    playbook: str = "",
    phase: str = "",
    active_task: str = "",
    active_stage: str = "",
    vault_docs_display: str | None = None,
) -> str:
    docs_lines: list[str] = []
    seen_vault_docs = False
    for p in docs_paths:
        is_vault_docs = False
        if vault_docs_display:
            try:
                is_vault_docs = Path(p).resolve() == Path(vault_docs_display).resolve()
            except (OSError, ValueError):
                is_vault_docs = False
        if is_vault_docs:
            seen_vault_docs = True
            docs_lines.append(f"  - {p}（你手动放置的文档）")
        else:
            docs_lines.append(f"  - {p}（读原路径）")
    if vault_docs_display and not seen_vault_docs:
        docs_lines.append(f"  - {vault_docs_display}（你手动放置的文档）")
    return "\n".join([
        f"# PROJECT: {name}",
        "",
        f"- company: {company}",
        f"- code_root: {code_root}   （只读指针，不复制）",
        "- docs:",
        *docs_lines,
        f"- profile: {profile_display}",
        f"- mode: {mode}",
        f"- industry: {industry}",
        f"- role: {role}",
        f"- playbook: {playbook}",
        f"- phase: {phase}",
        f"- active_task: {active_task}",
        f"- active_stage: {active_stage}",
        f"- last_updated: {date.today().isoformat()}",
        "",
        "> 本文件由 `aiflow project attach` / `aiflow conductor` 维护；公司代码不在本目录。",
        "",
    ])


def update_project_md(
    project_name: str,
    state: dict[str, Any],
    *,
    vault_root: str | Path | None = None,
    role: str | None = None,
    playbook: str | None = None,
    dry_run: bool = False,
) -> Path | None:
    """Refresh PROJECT.md from the current state (attach snapshot gets stale)."""
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    project_dir = vault / "projects" / project_name
    project = state.get("project") or {}
    workspace = state.get("workspace") or {}
    if not project.get("root"):
        return None
    execution = project.get("execution") or {}
    text = _project_md(
        name=project_name,
        company=str(project.get("company") or "personal"),
        code_root=Path(str(project["root"])),
        project_dir_display=_display_path(project_dir),
        profile_display=str(execution.get("profile") or ""),
        docs_paths=[str(p) for p in (workspace.get("docs_paths") or [])],
        mode=str(state.get("mode") or "standard"),
        industry=str(state.get("industry") or "linux"),
        role=str(role or state.get("role") or "project-analyst"),
        playbook=str(playbook if playbook is not None else (project.get("playbook") or "")),
        phase=str(project.get("phase") or ""),
        active_task=str(project.get("active_task") or ""),
        active_stage=str(project.get("active_stage") or ""),
        vault_docs_display=f"{_display_path(project_dir)}/docs",
    )
    path = project_dir / "PROJECT.md"
    if not dry_run:
        _atomic_write_text(path, text)
    return path


def attach_project(
    code_root: str | Path,
    *,
    name: str | None = None,
    company: str = "personal",
    industry: str = "linux",
    mode: str = "standard",
    docs_paths: list[str] | None = None,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    profile_path: str | Path | None = None,
    dry_run: bool = False,
):
    """建立/更新 vault 项目指示；返回 ToolResult。

    只写 vault/ 与 data/；code_root 只读。
    """
    import yaml

    root = Path(code_root).expanduser()
    if not root.is_absolute():
        root = (Path.cwd() / root)
    root = root.resolve()
    if not root.is_dir():
        return _failure(f"code_root not found or not a directory: {root}",
                        actions=["pass an existing project directory"])

    project_name = (name or root.name).strip()
    if not PROJECT_NAME_RE.fullmatch(project_name) or project_name in {".", ".."}:
        return _failure(
            f"invalid project name: {project_name!r}",
            actions=["use letters/digits/._- and no path separators"],
        )
    if industry not in INDUSTRIES:
        return _failure(f"invalid industry: {industry!r}", actions=[f"choose from {INDUSTRIES}"])
    if mode not in MODES:
        return _failure(f"invalid mode: {mode!r}", actions=[f"choose from {MODES}"])

    docs = [str(Path(p).expanduser()) for p in (docs_paths or [])]
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    projects_dir = vault / "projects"
    project_dir = projects_dir / project_name
    index_path = projects_dir / "index.yaml"
    state_path = project_dir / "state.yaml"
    project_md_path = project_dir / "PROJECT.md"

    ws_dir = workspace_dir_for(root, data_root=data_root)
    # 显式 profile 覆盖默认哈希工作区（用户可能在别处 init --output）。
    profile_path = (
        Path(profile_path).expanduser().resolve()
        if profile_path is not None else ws_dir / "profile.yaml"
    )
    profile_display = _display_path(profile_path)
    project_dir_display = _display_path(project_dir)
    vault_docs = str(project_dir / "docs")
    if vault_docs not in docs:
        docs.append(vault_docs)

    index, err = _load_index(index_path)
    if err:
        return _failure(err, actions=["fix or remove the malformed index.yaml; nothing was written"])

    entry = next((p for p in index["projects"] if p.get("name") == project_name), None)
    if entry is not None and entry.get("code_root") not in (None, str(root)):
        return _failure(
            f"project name {project_name!r} is already attached to {entry.get('code_root')!r}",
            actions=["choose another --name or detach the old entry"],
        )

    if state_path.exists():
        try:
            existing = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as e:
            return _failure(f"cannot read existing state.yaml: {e}",
                            actions=["fix state.yaml; nothing was written"])
        existing_root = (existing.get("project") or {}).get("root")
        if existing_root not in (None, str(root)):
            return _failure(
                f"existing state.yaml points to {existing_root!r}, not {str(root)!r}",
                actions=["choose another --name"],
            )

    new_entry = {
        "name": project_name,
        "company": company,
        "code_root": str(root),
        "vault_dir": project_dir_display,
        "profile": profile_display,
        "docs_mode": "readonly",
    }
    if entry is None:
        index["projects"].append(new_entry)
    else:
        entry.update(new_entry)

    state = _state_dict(
        name=project_name,
        company=company,
        code_root=root,
        profile_display=profile_display,
        docs_paths=docs,
        mode=mode,
        industry=industry,
    )
    project_md = _project_md(
        name=project_name,
        company=company,
        code_root=root,
        project_dir_display=project_dir_display,
        profile_display=profile_display,
        docs_paths=docs,
        mode=mode,
        industry=industry,
        phase="code_init",
        active_task="",
        active_stage="",
        vault_docs_display=f"{project_dir_display}/docs",
    )

    state_action = "kept" if state_path.exists() else "created"
    planned = [str(index_path), str(project_md_path)]
    if state_action == "created":
        planned.append(str(state_path))

    warnings: list[str] = []
    if not profile_path.exists():
        warnings.append(
            f"profile not found at {profile_display}; run `aiflow init {root}` and fill it"
        )
    else:
        try:
            existing_profile = yaml.safe_load(profile_path.read_text(encoding="utf-8")) or {}
            profile_name = str((existing_profile.get("project") or {}).get("name") or "")
        except (OSError, yaml.YAMLError):
            profile_name = ""
        if profile_name and profile_name != project_name:
            warnings.append(
                f"profile.name {profile_name!r} differs from project name {project_name!r}; "
                f"run `aiflow project sync-profile --project {project_name} --yes` to align"
            )

    if dry_run:
        return make_success(
            TOOL_NAME,
            data={
                "dry_run": True,
                "project": project_name,
                "code_root": str(root),
                "vault_dir": project_dir_display,
                "profile": profile_display,
                "state": state_action,
                "would_write": planned,
            },
            warnings=warnings,
        )

    for sub in _SKELETON_DIRS:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)
    _atomic_write_text(
        index_path,
        yaml.safe_dump(index, allow_unicode=True, sort_keys=False),
    )
    _atomic_write_text(project_md_path, project_md)
    if state_action == "created":
        _atomic_write_text(
            state_path,
            yaml.safe_dump(state, allow_unicode=True, sort_keys=False),
        )

    return make_success(
        TOOL_NAME,
        data={
            "dry_run": False,
            "project": project_name,
            "code_root": str(root),
            "vault_dir": project_dir_display,
            "profile": profile_display,
            "state": state_action,
            "files": planned,
            "index": str(index_path),
        },
        warnings=warnings,
    )


def _replace_project_name(text: str, new_name: str) -> tuple[str, bool]:
    """只在顶层 `project:` 块内替换 `name:`，保留注释/格式。"""
    lines = text.splitlines(keepends=True)
    in_project = False
    for i, line in enumerate(lines):
        if not in_project:
            if re.match(r"^project:\s*$", line.rstrip("\n")):
                in_project = True
            continue
        # 顶层键（非缩进、非空、非注释）表示 project 块结束。
        if line.strip() and not line[:1].isspace() and not line.lstrip().startswith("#"):
            break
        body = line.rstrip("\n")
        m = re.match(r"^(\s+name:\s*)([^\s#]+)(.*)$", body)
        if not m:
            continue
        if m.group(2) == new_name:
            return text, False
        suffix = "\n" if line.endswith("\n") else ""
        lines[i] = f"{m.group(1)}{new_name}{m.group(3)}{suffix}"
        return "".join(lines), True
    return text, False


def sync_profile_name(
    project: str,
    *,
    vault_root: str | Path | None = None,
    yes: bool = False,
):
    """把 profile.project.name 对齐到 vault 项目名（默认 dry-run）。"""
    import yaml

    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    state_path = vault / "projects" / project / "state.yaml"
    if not PROJECT_NAME_RE.fullmatch(project or "") or not state_path.is_file():
        return _failure(
            f"state.yaml not found for project {project!r}: {state_path}",
            actions=["run `aiflow project attach <code_root> --name <project>` first"],
        )
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return _failure(f"cannot read {state_path}: {e}", actions=["fix state.yaml; nothing was written"])
    profile_display = str(
        ((state.get("project") or {}).get("execution") or {}).get("profile") or ""
    )
    if not profile_display:
        return _failure(
            "state has no project.execution.profile",
            actions=["set it with `aiflow state set` or edit state.yaml"],
        )
    profile_path = Path(profile_display).expanduser().resolve()
    if not profile_path.is_file():
        return _failure(
            f"profile not found: {profile_path}",
            actions=["fix state.project.execution.profile; nothing was written"],
        )
    try:
        text = profile_path.read_text(encoding="utf-8")
    except OSError as e:
        return _failure(f"cannot read {profile_path}: {e}")
    updated, changed = _replace_project_name(text, project)
    result = {
        "project": project,
        "profile": str(profile_path),
        "changed": changed,
        "dry_run": not yes,
        "written": False,
    }
    if not changed or not yes:
        return make_success(TOOL_NAME, data=result)
    _atomic_write_text(profile_path, updated)
    result["written"] = True
    return make_success(TOOL_NAME, data=result)