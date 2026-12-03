"""UI → 主 CC 的会话请求桥（UI 工作台 P3 最小实现）。

不做“Web UI 直接控制 CC”：UI/CLI 只写请求文件并生成启动提示词；
用户/主 CC 用 `aiflow ui accept <id> --yes` 才真正 `conductor start`。

请求文件：vault/.ui/requests/<id>.json
"""
from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

import yaml

from aiflow.core import session_lock
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE
from aiflow.tools.conductor import INTENTS, _PLAYBOOK_BY_INTENT

TOOL_NAME = "ui_bridge"
STATUSES = {"pending", "accepted", "cancelled"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _requests_dir(vault: Path) -> Path:
    return vault / ".ui" / "requests"


def _request_path(vault: Path, request_id: str) -> Path:
    if not request_id or "/" in request_id or "\\" in request_id or request_id in {".", ".."}:
        raise ValueError(f"invalid request id: {request_id!r}")
    return _requests_dir(vault) / f"{request_id}.json"


def _read(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _command(project: str, intent: str, playbook: str | None, vault: Path, profile: str | None) -> str:
    parts = ["aiflow", "conductor", "start"]
    if profile:
        parts += ["--profile", f'"{profile}"']
    parts += ["--project", project, "--intent", intent]
    if playbook:
        parts += ["--playbook", playbook]
    parts += ["--vault-root", f'"{vault}"']
    return " ".join(parts)


def _prompt(project: str, playbook: str, command: str) -> str:
    return (
        f"继续 {project}：按 {playbook} 开始一次正式会话。\n"
        "先读 docs/READING_MAP.md 和 docs/STATUS.md §0/§3/§7，确认路线后再执行；"
        "不要跳过确认，不要编需求。\n\n"
        f"命令：{command}"
    )


def request_session(
    project: str,
    *,
    intent: str = "onboard",
    playbook: str | None = None,
    note: str = "",
    profile: str | None = None,
    vault_root=None,
):
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"invalid project name: {project!r}"}])
    if intent not in INTENTS:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"unknown intent: {intent!r}"}])
    pb = playbook or _PLAYBOOK_BY_INTENT[intent]
    vault = _vault_root(vault_root)
    request_id = f"UI-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(2)}"
    command = _command(project, intent, pb, vault, profile)
    payload = {
        "id": request_id,
        "project": project,
        "intent": intent,
        "playbook": pb,
        "note": note,
        "profile": profile,
        "status": "pending",
        "created_at": _now(),
        "command": command,
        "prompt": _prompt(project, pb, command),
    }
    path = _request_path(vault, request_id)
    _write(path, payload)
    return make_success(TOOL_NAME, data={**payload, "path": str(path)})


def list_requests(*, vault_root=None, status: str | None = None):
    if status is not None and status not in STATUSES:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"invalid status: {status!r}"}])
    vault = _vault_root(vault_root)
    base = _requests_dir(vault)
    items = []
    if base.is_dir():
        for path in sorted(base.glob("*.json")):
            data = _read(path)
            if not data:
                continue
            if status and data.get("status") != status:
                continue
            items.append({**data, "path": str(path)})
    return make_success(TOOL_NAME, data={"vault": str(vault), "requests": items})


def accept_request(
    request_id: str,
    *,
    vault_root=None,
    profile: str | None = None,
    data_root=None,
    yes: bool = False,
):
    vault = _vault_root(vault_root)
    try:
        path = _request_path(vault, request_id)
    except ValueError as exc:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(exc)}])
    request = _read(path)
    if not request:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"request not found: {path}"}])
    if request.get("status") != "pending":
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"request is {request.get('status')!r}, not pending"}])
    locks = session_lock.active_locks(vault)
    if locks:
        lock = locks[0]
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "policy", "message": (
                f"stage {lock.get('stage')!r} (project {lock.get('project')!r}) is running; "
                "finish it before starting a new session"
            )}],
        )
    resolved_profile = profile or request.get("profile")
    if not resolved_profile:
        state_path = vault / "projects" / request["project"] / "state.yaml"
        try:
            state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
            resolved_profile = ((state.get("project") or {}).get("execution") or {}).get("profile")
        except (OSError, yaml.YAMLError):
            resolved_profile = None
    if not yes:
        return make_success(
            TOOL_NAME,
            data={**request, "dry_run": True, "profile": resolved_profile, "path": str(path)},
        )
    if not resolved_profile:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "no profile; pass --profile"}],
            next_actions=["aiflow ui accept <id> --profile <profile.yaml> --yes"],
        )
    from aiflow.tools.conductor import conductor_start

    result = conductor_start(
        profile=str(resolved_profile),
        project=request["project"],
        intent=request["intent"],
        playbook=request.get("playbook"),
        vault_root=vault,
        data_root=data_root,
    )
    if not result.ok:
        return result
    request["status"] = "accepted"
    request["accepted_at"] = _now()
    request["task"] = (result.data or {}).get("task")
    request["packet"] = (result.data or {}).get("packet_path")
    _write(path, request)
    return make_success(
        TOOL_NAME,
        data={**request, "dry_run": False, "path": str(path), "conductor": result.data},
    )


def render_text(data: dict) -> str:
    lines = [
        f"Request: {data.get('id')}  status={data.get('status')}",
        f"Project: {data.get('project')}  intent={data.get('intent')}  playbook={data.get('playbook')}",
        "",
        data.get("prompt") or "",
    ]
    if data.get("path"):
        lines += ["", f"request file: {data['path']}"]
    return "\n".join(lines)