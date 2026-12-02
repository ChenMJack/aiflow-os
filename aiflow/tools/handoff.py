"""Task handoff CLI（Phase 1 P1-3）。

位置：aiflow/tools/handoff.py
依赖：aiflow.core.handoff_gate、aiflow.core.vault_schema、pyyaml。
被依赖：cli.py。

契约：
- 只写 vault/projects/<p>/handoffs/<task>/；
- frontmatter/质量门走 core.handoff_gate（与契约测试同源）；
- 原子写；init 幂等（已有 task.md 不覆盖，除非 --force）。
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

import yaml

from aiflow.core.handoff_gate import (
    NEXT_STAGES,
    check_gate,
    read_frontmatter,
    validate_frontmatter,
)
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "handoff"
_TASK_RE = re.compile(r"^T-[0-9A-Za-z-]+$")


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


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


def _handoffs_dir(project: str, vault_root: str | Path | None) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "projects" / project / "handoffs", None


def _task_dir(project: str, task: str, vault_root) -> tuple[Path | None, str | None]:
    if not _TASK_RE.fullmatch(task or ""):
        return None, (
            f"invalid task id: {task!r}; expected T-<alnum/->, e.g. T-takeover-recon"
        )
    base, err = _handoffs_dir(project, vault_root)
    if err:
        return None, err
    assert base is not None
    return base / task, None


def init_handoff(
    project: str,
    task: str,
    *,
    vault_root: str | Path | None = None,
    force: bool = False,
):
    """创建 handoffs/<task>/task.md（draft frontmatter）；幂等。"""
    path, err = _task_dir(project, task, vault_root)
    if err:
        return _failure(err)
    assert path is not None
    task_md = path / "task.md"
    if task_md.is_file() and not force:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "task_file": str(task_md), "created": False},
        )

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    fm = {
        "task_id": task,
        "author_role": "conductor",
        "created_at": now,
        "status": "draft",
        "evidence_refs": ["handoff-init"],
        "confidence": "unknown",
    }
    body = (
        f"# Task {task}\n\n"
        "Status: draft (created by `aiflow handoff init`).\n\n"
        "Follow the active playbook stages; see `packet.md` for expected outputs "
        "and the next stage.\n"
    )
    _atomic_write_text(
        task_md,
        "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + "---\n" + body,
    )
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "task_file": str(task_md), "created": True},
    )


def _playbook_gate(
    project: str,
    task: str,
    next_stage: str,
    handoff_dir: Path,
    vault_root: str | Path | None,
) -> list[str] | None:
    """Generic gate for any playbook stage: all predecessor outputs must be complete.

    Returns None when the project has no playbook / the stage is not in it, so the
    caller can surface an explicit "unknown next_stage" error.
    """
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    state_path = vault / "projects" / project / "state.yaml"
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    playbook_name = str(((state.get("project") or {}) if isinstance(state, dict) else {}).get("playbook") or "")
    if not playbook_name:
        return None
    playbook_path = vault / "playbooks" / f"{playbook_name}.yaml"
    try:
        playbook = yaml.safe_load(playbook_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    stages = [s for s in playbook.get("stages") or [] if isinstance(s, dict)]
    ids = [str(s.get("id") or "") for s in stages]
    if next_stage not in ids:
        return None
    idx = ids.index(next_stage)
    errors: list[str] = []
    incomplete = {"draft", "needs_user_answers", "changes_requested", "blocked"}
    for stage in stages[:idx]:
        for raw in stage.get("outputs") or []:
            name = Path(str(raw).replace("<task>", task)).name
            path = handoff_dir / name
            if not path.is_file():
                errors.append(f"missing {name}")
                continue
            if path.suffix.lower() != ".md":
                continue
            fm = read_frontmatter(path)
            if fm is None:
                errors.append(f"{name}: missing or invalid frontmatter")
                continue
            errors.extend(f"{name}: {e}" for e in validate_frontmatter(fm))
            status = fm.get("status")
            if status in incomplete:
                errors.append(f"{name}: status {status!r} is not complete")
    return errors


def check_handoff(
    project: str,
    task: str,
    next_stage: str,
    *,
    vault_root: str | Path | None = None,
):
    """检查 handoff 是否满足进入 next_stage 的质量门。"""
    path, err = _task_dir(project, task, vault_root)
    if err:
        return _failure(err)
    assert path is not None
    if not path.is_dir():
        return _failure(
            f"handoff not found: {path}",
            actions=[f"run `aiflow handoff init --project {project} --task {task}`"],
        )
    if next_stage in NEXT_STAGES:
        errors = check_gate(path, next_stage)
    else:
        playbook_errors = _playbook_gate(project, task, next_stage, path, vault_root)
        if playbook_errors is None:
            errors = [f"unknown next_stage {next_stage!r} for project {project!r}"]
        else:
            errors = playbook_errors
    if errors:
        return _failure(
            f"handoff is not ready for {next_stage}",
            actions=["produce the missing files/frontmatter, then re-run handoff check"],
            data={"path": str(path), "next_stage": next_stage, "errors": errors},
        )
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "next_stage": next_stage, "ready": True},
    )


def list_handoffs(project: str, *, vault_root: str | Path | None = None):
    base, err = _handoffs_dir(project, vault_root)
    if err:
        return _failure(err)
    assert base is not None
    if not base.is_dir():
        return make_success(TOOL_NAME, data={"path": str(base), "tasks": []})

    tasks = []
    for task_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        files = sorted(p.name for p in task_dir.iterdir() if p.is_file())
        statuses: dict[str, str] = {}
        for name in files:
            if name.endswith(".md"):
                fm = read_frontmatter(task_dir / name)
                if fm and isinstance(fm.get("status"), str):
                    statuses[name] = fm["status"]
        tasks.append({"task": task_dir.name, "files": files, "statuses": statuses})
    return make_success(TOOL_NAME, data={"path": str(base), "tasks": tasks})