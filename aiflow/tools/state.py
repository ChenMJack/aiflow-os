"""Project state CLI（Phase 1 P1-2）。

位置：aiflow/tools/state.py
依赖：aiflow.core.state_machine、aiflow.core.vault_schema、pyyaml。
被依赖：cli.py。

契约：
- 只读写 vault/projects/<p>/state.yaml；
- 阶段转移必须通过 core.state_machine（与契约测试同源）；
- role/mode 必须是 vault_schema 枚举；
- 写前备份 state.yaml.bak；原子写。
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import yaml

from aiflow.core import state_machine
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import INDUSTRIES, MODES, PROJECT_NAME_RE, ROLES

TOOL_NAME = "state"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _state_path(project: str, vault_root: str | Path | None) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "projects" / project / "state.yaml", None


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


def _read_state(path: Path) -> tuple[dict | None, str | None, str]:
    try:
        text = path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {path}: {e}", ""
    if not isinstance(data, dict) or not isinstance(data.get("project"), dict):
        return None, f"invalid state shape: {path} (expected mapping with 'project')", text
    return data, None, text


def load_state(project: str, *, vault_root: str | Path | None = None):
    """只读加载 state.yaml。"""
    path, err = _state_path(project, vault_root)
    if err:
        return _failure(err)
    assert path is not None
    if not path.is_file():
        return _failure(
            f"state.yaml not found for project {project!r}: {path}",
            actions=[f"run `aiflow project attach <code_root> --name {project}` first"],
        )
    data, err, _ = _read_state(path)
    if err:
        return _failure(err, actions=["fix state.yaml manually; nothing was written"])
    return make_success(TOOL_NAME, data={"path": str(path), "state": data})


def set_state(
    project: str,
    *,
    phase: str | None = None,
    role: str | None = None,
    mode: str | None = None,
    company: str | None = None,
    industry: str | None = None,
    playbook: str | None = None,
    active_task: str | None = None,
    active_stage: str | None = None,
    roles_used: list[str] | None = None,
    docs_paths: list[str] | None = None,
    bootstrap: dict | None = None,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """更新 state 字段；阶段转移非法时拒绝且不写盘。"""
    if phase is not None and phase not in state_machine.PHASES:
        return _failure(f"unknown phase: {phase!r}",
                        actions=[f"choose from {state_machine.PHASES}"])
    if role is not None and role not in ROLES:
        return _failure(f"unknown role: {role!r}", actions=[f"choose from {ROLES}"])
    if mode is not None and mode not in MODES:
        return _failure(f"unknown mode: {mode!r}", actions=[f"choose from {MODES}"])
    if industry is not None and industry not in INDUSTRIES:
        return _failure(f"unknown industry: {industry!r}",
                        actions=[f"choose from {INDUSTRIES}"])
    if active_task is not None and not str(active_task).strip():
        return _failure("active_task must be non-empty")
    if active_stage is not None and not isinstance(active_stage, str):
        return _failure("active_stage must be a string")
    if docs_paths is not None and (
        not isinstance(docs_paths, list)
        or any(not isinstance(p, str) or not p.strip() for p in docs_paths)
    ):
        return _failure("docs_paths must be a list of non-empty strings")
    if roles_used is not None:
        bad = [r for r in roles_used if r not in ROLES]
        if bad:
            return _failure(
                f"unknown role(s) in roles_used: {bad}",
                actions=[f"choose from {ROLES}"],
            )
    if bootstrap is not None:
        if not isinstance(bootstrap, dict):
            return _failure("bootstrap must be an object")
        status = bootstrap.get("status")
        if status not in {"pending", "running", "done", "skipped"}:
            return _failure(f"unknown bootstrap status: {status!r}")
        mode = bootstrap.get("mode")
        if mode not in {"docs", "code", "mixed", "unknown"}:
            return _failure(f"unknown bootstrap mode: {mode!r}")
        artifacts = bootstrap.get("artifacts")
        if artifacts is not None and (
            not isinstance(artifacts, list)
            or any(not isinstance(a, str) or not a.strip() for a in artifacts)
        ):
            return _failure("bootstrap.artifacts must be a list of non-empty strings")
        open_questions = bootstrap.get("open_questions")
        if open_questions is not None and (
            not isinstance(open_questions, int) or open_questions < 0
        ):
            return _failure("bootstrap.open_questions must be >= 0")

    path, err = _state_path(project, vault_root)
    if err:
        return _failure(err)
    assert path is not None
    if not path.is_file():
        return _failure(
            f"state.yaml not found for project {project!r}: {path}",
            actions=[f"run `aiflow project attach <code_root> --name {project}` first"],
        )
    data, err, old_text = _read_state(path)
    if err:
        return _failure(err, actions=["fix state.yaml manually; nothing was written"])
    assert data is not None

    current_phase = data["project"].get("phase")
    changed: dict[str, object] = {}

    if phase is not None and phase != current_phase:
        if current_phase not in state_machine.PHASES:
            return _failure(
                f"current phase is unknown: {current_phase!r}",
                actions=["fix state.yaml phase manually"],
            )
        if not state_machine.can_transition(current_phase, phase):
            return _failure(
                f"illegal transition: {current_phase} -> {phase}",
                actions=[f"allowed from {current_phase}: {list(state_machine.allowed_targets(current_phase))}"],
            )
        data["project"]["phase"] = phase
        changed["phase"] = {"from": current_phase, "to": phase}

    if role is not None and data.get("role") != role:
        changed["role"] = {"from": data.get("role"), "to": role}
        data["role"] = role
    if mode is not None and data.get("mode") != mode:
        changed["mode"] = {"from": data.get("mode"), "to": mode}
        data["mode"] = mode
    if company is not None and data["project"].get("company") != company:
        changed["company"] = {
            "from": data["project"].get("company"), "to": company,
        }
        data["project"]["company"] = company
    if industry is not None and data.get("industry") != industry:
        changed["industry"] = {"from": data.get("industry"), "to": industry}
        data["industry"] = industry
    if playbook is not None and data["project"].get("playbook") != playbook:
        changed["playbook"] = {"from": data["project"].get("playbook"), "to": playbook}
        data["project"]["playbook"] = playbook
    if active_task is not None and data["project"].get("active_task") != active_task:
        changed["active_task"] = {
            "from": data["project"].get("active_task"),
            "to": active_task,
        }
        data["project"]["active_task"] = active_task
    if active_stage is not None and data["project"].get("active_stage") != active_stage:
        changed["active_stage"] = {
            "from": data["project"].get("active_stage"),
            "to": active_stage,
        }
        data["project"]["active_stage"] = active_stage
    if docs_paths is not None:
        workspace = data.setdefault("workspace", {})
        if workspace.get("docs_paths") != list(docs_paths):
            changed["docs_paths"] = {
                "from": workspace.get("docs_paths"),
                "to": list(docs_paths),
            }
            workspace["docs_paths"] = list(docs_paths)
    if roles_used is not None and data["project"].get("roles_used") != list(roles_used):
        changed["roles_used"] = {
            "from": data["project"].get("roles_used"),
            "to": list(roles_used),
        }
        data["project"]["roles_used"] = list(roles_used)
    if bootstrap is not None:
        normalized = dict(bootstrap)
        if data["project"].get("bootstrap") != normalized:
            changed["bootstrap"] = {
                "from": data["project"].get("bootstrap"),
                "to": normalized,
            }
            data["project"]["bootstrap"] = normalized

    if not changed:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "changed": {}, "state": "unchanged"},
        )

    data["project"]["updated_at"] = date.today().isoformat()
    new_text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    backup = path.with_name(path.name + ".bak")

    if dry_run:
        return make_success(
            TOOL_NAME,
            data={
                "path": str(path),
                "changed": changed,
                "dry_run": True,
                "would_write": [str(backup), str(path)],
            },
        )

    _atomic_write_text(backup, old_text)
    _atomic_write_text(path, new_text)
    return make_success(
        TOOL_NAME,
        data={
            "path": str(path),
            "changed": changed,
            "backup": str(backup),
            "state": "updated",
        },
    )