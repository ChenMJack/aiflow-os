"""Stage advance：handoff gate + state 原子转移（Phase 2 P2-1）。

位置：aiflow/tools/stage.py
依赖：aiflow.core.state_machine、aiflow.core.vault_schema、aiflow.tools.handoff、aiflow.tools.state。
被依赖：cli.py。

为什么：Phase 1 两次出现 gate 失败但 state 仍前进（外部脚本掩盖 rc）。
本命令把“校验 gate”和“改 state”合成一个原子动作：gate 失败不写 state。
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

import yaml

from aiflow.core import state_machine
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE, ROLES
from aiflow.tools.handoff import check_handoff
from aiflow.tools.state import load_state

TOOL_NAME = "stage_advance"

DEFAULT_PHASE = {
    "development": "development",
    "review": "review",
    "test": "test",
    "git": "done",
}
DEFAULT_ROLE = {
    "development": "developer",
    "review": "reviewer",
    "test": "tester",
    "git": "git",
}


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


def _append_event(events_path: Path, row: dict) -> None:
    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def advance_stage(
    project: str,
    task: str,
    next_stage: str,
    *,
    phase: str | None = None,
    role: str | None = None,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """先过 handoff gate，再原子更新 phase/role；gate 失败不写 state。"""
    if next_stage not in DEFAULT_PHASE:
        return _failure(
            f"unknown next_stage: {next_stage!r}",
            actions=[f"choose from {sorted(DEFAULT_PHASE)}"],
        )
    target_phase = phase or DEFAULT_PHASE[next_stage]
    target_role = role or DEFAULT_ROLE[next_stage]
    if target_phase not in state_machine.PHASES:
        return _failure(f"unknown phase: {target_phase!r}",
                        actions=[f"choose from {state_machine.PHASES}"])
    if target_role not in ROLES:
        return _failure(f"unknown role: {target_role!r}", actions=[f"choose from {ROLES}"])

    # 1) gate first; failure must leave state byte-identical.
    gate = check_handoff(project, task, next_stage, vault_root=vault_root)
    if not gate.ok:
        return make_failure(
            TOOL_NAME,
            errors=list(gate.errors),
            next_actions=list(gate.next_actions),
            data={"project": project, "task": task, "next_stage": next_stage,
                  "gate": gate.data, "state": "unchanged"},
        )

    # 2) load state and validate transition.
    loaded = load_state(project, vault_root=vault_root)
    if not loaded.ok:
        return _failure(
            "state could not be loaded; gate passed but nothing was written",
            actions=list(loaded.next_actions),
            data={"gate": gate.data},
        )
    state = loaded.data["state"]
    state_path = Path(loaded.data["path"])
    current_phase = state.get("project", {}).get("phase")
    current_role = state.get("role")

    if target_phase != current_phase:
        if current_phase not in state_machine.PHASES:
            return _failure(
                f"current phase is unknown: {current_phase!r}",
                actions=["fix state.yaml phase manually"],
            )
        if not state_machine.can_transition(current_phase, target_phase):
            return _failure(
                f"illegal transition: {current_phase} -> {target_phase}",
                actions=[f"allowed from {current_phase}: {list(state_machine.allowed_targets(current_phase))}"],
                data={"state": "unchanged", "gate": gate.data},
            )

    changed = {}
    if target_phase != current_phase:
        state["project"]["phase"] = target_phase
        changed["phase"] = {"from": current_phase, "to": target_phase}
    if target_role != current_role:
        state["role"] = target_role
        changed["role"] = {"from": current_role, "to": target_role}

    if not changed:
        return make_success(
            TOOL_NAME,
            data={"project": project, "task": task, "next_stage": next_stage,
                  "state": "unchanged", "changed": {}, "gate": gate.data},
        )

    state["project"]["updated_at"] = date.today().isoformat()
    new_text = yaml.safe_dump(state, allow_unicode=True, sort_keys=False)
    backup = state_path.with_name(state_path.name + ".bak")
    events_path = state_path.parent / "events.jsonl"
    event = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "task_id": task,
        "stage": target_phase,
        "role": state.get("role"),
        "event": "stage_advance",
        "from": current_phase,
        "next_stage": next_stage,
    }
    data = {
        "project": project,
        "task": task,
        "next_stage": next_stage,
        "changed": changed,
        "path": str(state_path),
        "backup": str(backup),
        "event": str(events_path),
        "gate": gate.data,
    }
    if dry_run:
        return make_success(TOOL_NAME, data={**data, "dry_run": True})

    old_text = state_path.read_text(encoding="utf-8")
    _atomic_write_text(backup, old_text)
    _atomic_write_text(state_path, new_text)
    _append_event(events_path, event)
    return make_success(TOOL_NAME, data={**data, "state": "updated"})