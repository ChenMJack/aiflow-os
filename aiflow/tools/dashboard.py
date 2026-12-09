"""Read-only dashboard（Phase 2 P2-9；Phase 4 P4-1 本地 Web）。

位置：aiflow/tools/dashboard.py
依赖：aiflow.core.paths、aiflow.core.handoff_gate、aiflow.core.result。
被依赖：cli.py。

只读：读取 state.yaml / events.jsonl / handoffs；不控制 CC、不改项目。
- 默认打印文本；`--json` 输出 JSON；`--html` 写静态文件。
- `--serve` 启动 stdlib HTTP 只读看板：只绑 loopback、固定路由、无写接口。
"""
from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from aiflow.core.budgets import effective_budget
from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE
from aiflow.tools.rules import resolve_rules

TOOL_NAME = "dashboard"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _read_state(project_dir: Path) -> tuple[dict | None, str | None]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return None, f"state.yaml not found: {path}"
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}, None
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read state.yaml: {e}"


def _read_events(project_dir: Path, limit: int = 20) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows[-limit:]


def _parse_ts(value: object) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _stage_timing(
    events: list[dict], task: object, stage: str,
) -> tuple[str | None, int | None, int, int]:
    """Return (started_at, elapsed_seconds, tool_calls, tokens) for the active stage."""
    if not stage:
        return None, None, 0, 0
    started_at: str | None = None
    started_ts: float | None = None
    ended_ts: float | None = None
    tool_calls = 0
    tokens = 0
    for row in events:
        if row.get("task_id") != task or row.get("stage") != stage:
            continue
        event = row.get("event")
        if event == "stage_start":
            started_at = str(row.get("ts") or "") or None
            started_ts = _parse_ts(row.get("ts"))
            ended_ts = None
        elif event == "role_end":
            tool_calls += int(row.get("tool_calls") or 0)
        elif event == "stage_end":
            ended_ts = _parse_ts(row.get("ts"))
            tokens += int(row.get("tokens") or 0)
    if started_ts is None:
        return started_at, None, tool_calls, tokens
    end = ended_ts if ended_ts is not None else datetime.now().timestamp()
    return started_at, max(0, int(end - started_ts)), tool_calls, tokens


def _read_handoffs(project_dir: Path) -> list[dict]:
    base = project_dir / "handoffs"
    if not base.is_dir():
        return []
    out = []
    for task_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        files = sorted(p.name for p in task_dir.iterdir() if p.is_file())
        statuses = {}
        for name in files:
            if name.endswith(".md"):
                fm = read_frontmatter(task_dir / name)
                if fm and isinstance(fm.get("status"), str):
                    statuses[name] = fm["status"]
        out.append({"task": task_dir.name, "files": files, "statuses": statuses})
    return out


def _read_candidates(project_dir: Path) -> list[dict]:
    base = project_dir / "knowledge" / "candidates"
    items: list[dict] = []
    if not base.is_dir():
        return items
    for path in sorted(base.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            continue
        candidates = data.get("candidates") or []
        items.append({
            "file": path.name,
            "task": data.get("task"),
            "stage": data.get("stage"),
            "total": len(candidates),
            "pending": sum(1 for c in candidates if c.get("status") == "pending"),
        })
    return items


def _memory_counts(project_dir: Path) -> dict:
    knowledge = len(list((project_dir / "knowledge").rglob("*.md"))) if (project_dir / "knowledge").is_dir() else 0
    requirements = len(list((project_dir / "requirements").rglob("*.md"))) if (project_dir / "requirements").is_dir() else 0
    return {"knowledge": knowledge, "requirements": requirements, "total": knowledge + requirements}


_ROLE_EVENT_KINDS = {"role_start", "role_end", "role_question"}


def _load_playbook(vault: Path, name: str) -> dict | None:
    if not name:
        return None
    path = vault / "playbooks" / f"{name}.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def _role_timeline(project_dir: Path, active_stage: str) -> tuple[list[dict], dict | None]:
    """Return (role events, currently open role for active_stage)."""
    events = _read_events(project_dir, limit=500)
    role_events = [e for e in events if e.get("event") in _ROLE_EVENT_KINDS]
    open_roles: list[tuple[tuple, dict]] = []
    for e in role_events:
        key = (e.get("task_id"), e.get("stage"), e.get("role"))
        if e.get("event") == "role_start":
            open_roles.append((key, e))
        elif e.get("event") == "role_end":
            open_roles = [(k, x) for k, x in open_roles if k != key]
    current = next(
        (e for _k, e in reversed(open_roles) if str(e.get("stage") or "") == active_stage),
        None,
    )
    return role_events[-20:], current


def _stage_done(events: list[dict], task: str, stage: str) -> bool:
    latest = None
    for e in events:
        if e.get("event") != "stage_end" or e.get("stage") != stage:
            continue
        if task and e.get("task_id") and e.get("task_id") != task:
            continue
        latest = e
    return bool(latest and latest.get("status") in {"ready_for_review", "verified", "approved", "done"})


def _next_stage_role(
    playbook: dict | None, active_stage: str, *, active_stage_done: bool = False,
) -> tuple[str | None, str | None]:
    stages = [s for s in (playbook or {}).get("stages") or [] if isinstance(s, dict)]
    if not stages:
        return None, None
    if not active_stage:
        nxt = stages[0]
    else:
        idx = next((i for i, s in enumerate(stages) if s.get("id") == active_stage), None)
        if idx is None:
            nxt = None
        elif active_stage_done:
            nxt = stages[idx + 1] if idx + 1 < len(stages) else None
        else:
            nxt = stages[idx]
    if not nxt:
        return None, None
    return str(nxt.get("id") or "") or None, str(nxt.get("role") or "") or None




def _session_review(
    project_dir: Path,
    state: dict | None,
    handoffs: list[dict],
    vault: Path,
) -> dict:
    """Summarize the active/last task: stages, roles, tool calls, artifacts, blockers, suggestions."""
    proj = (state or {}).get("project") or {}
    task = str(proj.get("active_task") or "")
    if not task and handoffs:
        task = str(handoffs[-1].get("task") or "")
    events = _read_events(project_dir, limit=1000)
    if task:
        events = [e for e in events if not e.get("task_id") or e.get("task_id") == task]
    stages: dict[str, dict] = {}
    role_events = 0
    for e in events:
        event = e.get("event")
        if event not in {"stage_start", "stage_end", "role_start", "role_end", "question", "role_question"}:
            continue
        stage = str(e.get("stage") or "")
        if not stage:
            continue
        item = stages.setdefault(stage, {
            "stage": stage, "roles": [], "tool_calls": 0, "tokens": 0, "questions": 0,
            "status": "", "started_at": None, "ended_at": None,
        })
        if event == "stage_start":
            item["started_at"] = e.get("ts")
        elif event == "stage_end":
            item["ended_at"] = e.get("ts")
            item["status"] = str(e.get("status") or "")
            item["tokens"] += int(e.get("tokens") or 0)
        elif event == "role_start":
            role_events += 1
            role = str(e.get("role") or "")
            if role and role not in item["roles"]:
                item["roles"].append(role)
            item["started_at"] = item["started_at"] or e.get("ts")
        elif event == "role_end":
            role_events += 1
            role = str(e.get("role") or "")
            if role and role not in item["roles"]:
                item["roles"].append(role)
            item["tool_calls"] += int(e.get("tool_calls") or 0)
            item["ended_at"] = e.get("ts")
        elif event in {"question", "role_question"}:
            item["questions"] += int(e.get("count") or 1)

    handoff = next((h for h in handoffs if h.get("task") == task), None)
    artifacts = list((handoff or {}).get("files") or [])
    statuses = dict((handoff or {}).get("statuses") or {})
    task_status = statuses.get("task.md") or ""
    blockers: list[str] = []
    for stage, item in stages.items():
        if item["status"] in {"blocked", "changes_requested"}:
            blockers.append(f"stage {stage} is {item['status']}")
        if not item["status"]:
            blockers.append(f"stage {stage} has no stage_end (in progress or abandoned)")
    for name, status in statuses.items():
        if status in {"blocked", "changes_requested", "open"}:
            blockers.append(f"{name} status={status}")

    suggestions: list[str] = []
    if not role_events:
        suggestions.append(
            "尚未记录 role_start/role_end；派角色前后用 `aiflow conductor role start|end`，"
            "dashboard 才能显示当前角色与工具调用。"
        )
    for stage, item in stages.items():
        for role in item["roles"]:
            eff = effective_budget(
                vault, role=role,
                mode=str((state or {}).get("mode") or ""),
                industry=str((state or {}).get("industry") or ""),
            )
            budget = eff.get("max_tool_calls")
            if budget is not None and item["tool_calls"] > budget:
                suggestions.append(
                    f"{stage}/{role} 用了 {item['tool_calls']} 次工具调用（预算 {budget}）；"
                    "考虑拆 stage、减少 bounded 文件或提高预算。"
                )
        if item["questions"] > 8:
            suggestions.append(
                f"{stage} 记录了 {item['questions']} 个问题；先批量问 blocking，或补需求/文档。"
            )
        if item["status"] == "changes_requested":
            suggestions.append(f"{stage} 需要复审返工；把 reviewer 的 findings 转成下一轮输入。")
        if item["status"] == "blocked":
            suggestions.append(f"{stage} 被阻塞；先收集新证据或找用户确认，不要重试同一动作。")
    if task and task_status and task_status != "done" and not proj.get("active_stage"):
        suggestions.append("任务未完成但 active_stage 为空；检查 task.md/state 是否需要收口。")
    if not suggestions:
        suggestions.append("本轮没有明显摩擦；如需优化，可在会话回顾后编辑角色/剧本预算或输入。")

    return {
        "task": task,
        "task_status": task_status,
        "status": "done" if task_status == "done" else (str(proj.get("active_stage") or "") or "idle"),
        "stages": list(stages.values()),
        "artifacts": artifacts,
        "statuses": statuses,
        "blockers": blockers,
        "suggestions": suggestions,
        "role_events": role_events,
    }


def build_dashboard(project: str, *, vault_root=None, event_limit: int = 20) -> tuple[dict | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = _vault_root(vault_root)
    project_dir = vault / "projects" / project
    if not project_dir.is_dir():
        return None, f"vault project not found: {project_dir}"
    state, err = _read_state(project_dir)
    if err:
        return None, err
    proj = (state or {}).get("project") or {}
    workspace = (state or {}).get("workspace") or {}
    execution = proj.get("execution") or {}
    candidates = _read_candidates(project_dir)
    rules_data, rules_err = resolve_rules(project, vault_root=vault)
    active_stage = str(proj.get("active_stage") or "")
    playbook = _load_playbook(vault, str(proj.get("playbook") or ""))
    role_events, current_role_event = _role_timeline(project_dir, active_stage)
    all_events = _read_events(project_dir, limit=1000)
    active_stage_done = _stage_done(
        all_events, str(proj.get("active_task") or ""), active_stage,
    ) if active_stage else False
    next_stage, next_role = _next_stage_role(
        playbook, active_stage, active_stage_done=active_stage_done,
    )
    handoffs = _read_handoffs(project_dir)
    active_task = proj.get("active_task")
    stage_ends = [
        e for e in all_events
        if e.get("event") == "stage_end"
        and (not active_task or e.get("task_id") == active_task)
    ]
    last_stage_event = stage_ends[-1] if stage_ends else {}
    active_handoff = next(
        (h for h in handoffs if h.get("task") == active_task), None,
    )
    task_done = bool(
        active_handoff and (active_handoff.get("statuses") or {}).get("task.md") == "done"
    )
    if not active_stage and task_done:
        next_stage, next_role = None, None
    current_role = (
        str(current_role_event.get("role") or "")
        if current_role_event else ((state or {}).get("role") if not task_done else None)
    )
    stage_started_at, stage_elapsed_seconds, stage_tool_calls, stage_tokens = _stage_timing(
        all_events, active_task, active_stage,
    )
    task_tokens = sum(
        int(e.get("tokens") or 0)
        for e in all_events
        if e.get("event") == "stage_end" and (not active_task or e.get("task_id") == active_task)
    )
    from aiflow.tools.usage import usage_report

    usage_result = usage_report(project=project, vault_root=vault)
    usage_data = usage_result.data if usage_result.ok else {"unknown": True}
    return {
        "project": project,
        "usage": usage_data,
        "phase": proj.get("phase"),
        "role": (state or {}).get("role"),
        "mode": (state or {}).get("mode"),
        "industry": (state or {}).get("industry"),
        "playbook": proj.get("playbook"),
        "playbook_loaded": bool(playbook),
        "active_task": active_task,
        "active_stage": active_stage,
        "active_stage_done": active_stage_done,
        "current_role": current_role or None,
        "current_role_since": (current_role_event or {}).get("ts"),
        "next_stage": next_stage,
        "next_role": next_role,
        "stage_started_at": stage_started_at,
        "stage_elapsed_seconds": stage_elapsed_seconds,
        "stage_tool_calls": stage_tool_calls,
        "stage_tokens": stage_tokens,
        "last_stage": last_stage_event.get("stage"),
        "last_stage_tool_calls": int(last_stage_event.get("tool_calls") or 0),
        "last_stage_tokens": int(last_stage_event.get("tokens") or 0),
        "last_stage_status": last_stage_event.get("status"),
        "last_stage_at": last_stage_event.get("ts"),
        "task_tokens": task_tokens,
        "role_events": role_events,
        "active_handoff": active_handoff,
        "task_done": task_done,
        "rules": rules_data,
        "rules_error": rules_err,
        "review": _session_review(project_dir, state, handoffs, vault),
        "updated_at": proj.get("updated_at"),
        "code_root": workspace.get("code_root") or proj.get("root"),
        "docs_paths": workspace.get("docs_paths") or [],
        "profile": execution.get("profile"),
        "memory": _memory_counts(project_dir),
        "candidates": candidates,
        "pending_candidates": sum(c["pending"] for c in candidates),
        "events": _read_events(project_dir, limit=event_limit),
        "handoffs": handoffs,
        "path": str(project_dir),
    }, None


def render_text(data: dict) -> str:
    lines = [
        f"Project: {data['project']}",
        f"Phase:   {data.get('phase') or '-'}    Role: {data.get('role') or '-'}"
        f"    Mode: {data.get('mode') or '-'}/{data.get('industry') or '-'}",
        f"Playbook:{data.get('playbook') or '-'}    Task: {data.get('active_task') or '-'}",
        f"Stage:   {data.get('active_stage') or '-'}",
        f"Elapsed: {data.get('stage_elapsed_seconds') if data.get('stage_elapsed_seconds') is not None else '-'}s"
        f"    tool calls: {data.get('stage_tool_calls', 0)}"
        f"    tokens: {data.get('stage_tokens', 0)}"
        f" (task {data.get('task_tokens', 0)})",
        f"Current role: {data.get('current_role') or '-'}"
        f"    Next: {data.get('next_stage') or '-'} / {data.get('next_role') or '-'}",
        f"Updated: {data.get('updated_at') or '-'}",
        f"Code root: {data.get('code_root') or '-'}",
        f"Profile:   {data.get('profile') or '-'}",
        f"Docs:      {', '.join(data.get('docs_paths') or []) or '-'}",
        f"Memory:    knowledge={data.get('memory', {}).get('knowledge', 0)} "
        f"requirements={data.get('memory', {}).get('requirements', 0)} "
        f"candidates_pending={data.get('pending_candidates', 0)}",
        "",
    ]
    lines.append("Role timeline:")
    if data.get("role_events"):
        for e in data["role_events"]:
            calls = f" calls={e.get('tool_calls')}" if e.get("tool_calls") is not None else ""
            lines.append(
                f"  {e.get('ts', '-')}  {e.get('stage', '-'):<10} "
                f"{e.get('role', '-'):<12} {e.get('event', '-')} "
                f"{e.get('status', '')}{calls}"
            )
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Rules:")
    rules = data.get("rules")
    if rules:
        lines.append(f"  precedence: {' > '.join(rules.get('precedence') or [])}")
        pr = rules.get("project_rules") or {}
        cr = rules.get("company_rules") or {}
        personal = rules.get("personal") or {}
        lines.append(
            f"  project: standards={pr.get('count', 0)}; "
            f"constraints={pr.get('constraints') or '[]'}"
        )
        lines.append(
            f"  company: {cr.get('count', 0)} file(s)"
            + (f" ({cr.get('rules_dir')})" if cr.get("rules_dir") else "")
        )
        lines.append(
            f"  personal: {'vault/personal/defaults.yaml' if personal.get('defaults_exists') else 'built-in'}"
        )
        packs = rules.get("packs") or {}
        lines.append(
            f"  packs: {packs.get('industry') or '-'} "
            f"({'exists' if packs.get('exists') else 'missing'})"
        )
    else:
        lines.append(f"  (unavailable: {data.get('rules_error') or 'unknown'})")
    review = data.get("review") or {}
    lines.append("")
    lines.append("Session review:")
    lines.append(
        f"  task: {review.get('task') or '-'}  status: {review.get('status') or '-'}"
    )
    for stage in review.get("stages") or []:
        roles = ", ".join(stage.get("roles") or []) or "-"
        lines.append(
            f"  {stage['stage']}: roles={roles} tool_calls={stage.get('tool_calls', 0)} "
            f"tokens={stage.get('tokens', 0)} questions={stage.get('questions', 0)} "
            f"status={stage.get('status') or '-'}"
        )
    for blocker in review.get("blockers") or []:
        lines.append(f"  blocker: {blocker}")
    for suggestion in review.get("suggestions") or []:
        lines.append(f"  suggestion: {suggestion}")
    lines.append("")
    lines.append("Recent events:")
    if data["events"]:
        for e in data["events"]:
            lines.append(
                f"  {e.get('ts', '-')}  {e.get('stage', '-'):<10} "
                f"{e.get('role', '-'):<12} {e.get('event', '-')} {e.get('status', '')}"
            )
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Handoffs:")
    if data["handoffs"]:
        for h in data["handoffs"]:
            lines.append(f"  {h['task']}: files={len(h['files'])} statuses={h['statuses']}")
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Candidates:")
    if data.get("candidates"):
        for c in data["candidates"]:
            lines.append(
                f"  {c['file']}: pending={c['pending']}/{c['total']} stage={c.get('stage')}"
            )
    else:
        lines.append("  (none)")
    return "\n".join(lines)


def render_html(data: dict, *, refresh_seconds: int | None = None) -> str:
    def esc(value) -> str:
        return html.escape(str(value if value is not None else ""))

    refresh = ""
    if refresh_seconds is not None and refresh_seconds > 0:
        refresh = f'<meta http-equiv="refresh" content="{int(refresh_seconds)}">'

    rows = "\n".join(
        f"<tr><td>{esc(e.get('ts'))}</td><td>{esc(e.get('stage'))}</td>"
        f"<td>{esc(e.get('role'))}</td><td>{esc(e.get('event'))}</td>"
        f"<td>{esc(e.get('status'))}</td></tr>"
        for e in data["events"]
    ) or "<tr><td colspan='5'>(none)</td></tr>"
    role_rows = "\n".join(
        f"<tr><td>{esc(e.get('ts'))}</td><td>{esc(e.get('stage'))}</td>"
        f"<td>{esc(e.get('role'))}</td><td>{esc(e.get('event'))}</td>"
        f"<td>{esc(e.get('status'))}</td><td>{esc(e.get('tool_calls'))}</td></tr>"
        for e in (data.get("role_events") or [])
    ) or "<tr><td colspan='6'>(none)</td></tr>"
    handoffs = "\n".join(
        f"<tr><td>{esc(h['task'])}</td><td>{len(h['files'])}</td>"
        f"<td>{esc(h['statuses'])}</td></tr>"
        for h in data["handoffs"]
    ) or "<tr><td colspan='3'>(none)</td></tr>"
    candidate_rows = "\n".join(
        f"<tr><td>{esc(c['file'])}</td><td>{esc(c.get('stage'))}</td>"
        f"<td>{esc(c['pending'])}/{esc(c['total'])}</td></tr>"
        for c in (data.get("candidates") or [])
    ) or "<tr><td colspan='3'>(none)</td></tr>"
    rules = data.get("rules") or {}
    if rules:
        pr = rules.get("project_rules") or {}
        cr = rules.get("company_rules") or {}
        personal = rules.get("personal") or {}
        packs = rules.get("packs") or {}
        rules_block = (
            f"<p>Precedence: <b>{esc(' > '.join(rules.get('precedence') or []))}</b></p>"
            "<table><tr><th>layer</th><th>source</th></tr>"
            f"<tr><td>project</td><td>standards={esc(pr.get('count', 0))}; "
            f"constraints={esc(pr.get('constraints') or '[]')}</td></tr>"
            f"<tr><td>company</td><td>{esc(cr.get('count', 0))} file(s) "
            f"{esc(cr.get('rules_dir') or '')}</td></tr>"
            f"<tr><td>personal</td><td>"
            f"{'vault/personal/defaults.yaml' if personal.get('defaults_exists') else 'built-in'}"
            f"</td></tr>"
            f"<tr><td>packs</td><td>{esc(packs.get('industry') or '-')} "
            f"({'exists' if packs.get('exists') else 'missing'})</td></tr>"
            "</table>"
        )
    else:
        rules_block = f"<p class='bad'>Rules unavailable: {esc(data.get('rules_error') or 'unknown')}</p>"
    review = data.get("review") or {}
    review_rows = "\n".join(
        f"<tr><td>{esc(s.get('stage'))}</td><td>{esc(', '.join(s.get('roles') or []) or '-')}</td>"
        f"<td>{esc(s.get('tool_calls', 0))}</td><td>{esc(s.get('tokens', 0))}</td>"
        f"<td>{esc(s.get('questions', 0))}</td>"
        f"<td>{esc(s.get('status') or '-')}</td></tr>"
        for s in (review.get("stages") or [])
    ) or "<tr><td colspan='6'>(none)</td></tr>"
    blockers_html = "".join(f"<li>{esc(b)}</li>" for b in (review.get("blockers") or [])) or "<li>(none)</li>"
    suggestions_html = "".join(f"<li>{esc(x)}</li>" for x in (review.get("suggestions") or [])) or "<li>(none)</li>"
    return f"""<!doctype html>
<html><head><meta charset="utf-8">{refresh}<title>aiflow dashboard - {esc(data['project'])}</title>
<style>body{{font-family:sans-serif;margin:2em}}table{{border-collapse:collapse}}
td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}</style></head>
<body>
<h1>{esc(data['project'])}</h1>
<p>Phase: <b>{esc(data.get('phase'))}</b> | Role: {esc(data.get('role'))} |
Mode: {esc(data.get('mode'))}/{esc(data.get('industry'))} |
Playbook: {esc(data.get('playbook'))} | Task: {esc(data.get('active_task'))} |
Stage: {esc(data.get('active_stage'))} | Updated: {esc(data.get('updated_at'))}</p>
<p>Stage elapsed: <b>{esc(data.get('stage_elapsed_seconds') if data.get('stage_elapsed_seconds') is not None else '-')}s</b>
| tool calls: <b>{esc(data.get('stage_tool_calls', 0))}</b>
| tokens: <b>{esc(data.get('stage_tokens', 0))}</b> (task {esc(data.get('task_tokens', 0))})</p>
<p>Current role: <b>{esc(data.get('current_role') or '-')}</b>
| Next stage: <b>{esc(data.get('next_stage') or '-')}</b> / role {esc(data.get('next_role') or '-')}</p>
<p>Code root: {esc(data.get('code_root'))} | Profile: {esc(data.get('profile'))}</p>
<p>Docs: {esc(', '.join(data.get('docs_paths') or []) or '-')} |
Memory: knowledge={esc((data.get('memory') or {}).get('knowledge', 0))}
requirements={esc((data.get('memory') or {}).get('requirements', 0))} |
Candidates pending: {esc(data.get('pending_candidates', 0))}</p>
<h2>Role timeline</h2>
<table><tr><th>ts</th><th>stage</th><th>role</th><th>event</th><th>status</th><th>tool_calls</th></tr>
{role_rows}</table>
<h2>Rules</h2>
{rules_block}
<h2>Session review</h2>
<p>Task: <b>{esc(review.get('task') or '-')}</b> | Status: {esc(review.get('status') or '-')}</p>
<table><tr><th>stage</th><th>roles</th><th>tool_calls</th><th>tokens</th><th>questions</th><th>status</th></tr>
{review_rows}</table>
<h3>Blockers</h3><ul>{blockers_html}</ul>
<h3>Suggestions</h3><ul>{suggestions_html}</ul>
<h2>Recent events</h2>
<table><tr><th>ts</th><th>stage</th><th>role</th><th>event</th><th>status</th></tr>
{rows}</table>
<h2>Handoffs</h2>
<table><tr><th>task</th><th>files</th><th>statuses</th></tr>
{handoffs}</table>
<h2>Memory candidates</h2>
<table><tr><th>file</th><th>stage</th><th>pending</th></tr>
{candidate_rows}</table>
<p><small>Read-only dashboard. It does not control Claude Code.</small></p>
</body></html>
"""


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


def dashboard(
    project: str,
    *,
    vault_root=None,
    html_out: str | Path | None = None,
    as_json: bool = False,
    event_limit: int = 20,
):
    data, err = build_dashboard(project, vault_root=vault_root, event_limit=event_limit)
    if err:
        return _failure(err)
    assert data is not None
    if html_out:
        path = Path(html_out).expanduser()
        _atomic_write_text(path, render_html(data))
        return make_success(TOOL_NAME, data={"project": project, "html": str(path), "path": data["path"]})
    if as_json:
        return make_success(TOOL_NAME, data=data)
    return make_success(TOOL_NAME, data={"text": render_text(data), "path": data["path"]})


# ---------------------------------------------------------------------------
# P4-1：本地只读 Web 看板（stdlib HTTP，仅 loopback，固定路由）
# ---------------------------------------------------------------------------

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}


def _project_index_entries(vault_root=None) -> list[dict]:
    """读取 vault/projects/index.yaml；缺失时扫描含 state.yaml 的项目目录。"""
    vault = _vault_root(vault_root)
    index_path = vault / "projects" / "index.yaml"
    entries: list[dict] = []
    if index_path.is_file():
        try:
            data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            data = {}
        for entry in (data.get("projects") if isinstance(data, dict) else None) or []:
            if isinstance(entry, dict) and str(entry.get("name") or "").strip():
                entries.append(entry)
    if not entries:
        base = vault / "projects"
        if base.is_dir():
            for directory in sorted(p for p in base.iterdir() if p.is_dir()):
                if (directory / "state.yaml").is_file():
                    entries.append({"name": directory.name})

    seen: set[str] = set()
    result: list[dict] = []
    for entry in entries:
        name = str(entry.get("name"))
        if not PROJECT_NAME_RE.fullmatch(name) or name in {".", ".."}:
            continue
        if name in seen:
            continue
        seen.add(name)
        result.append(entry)
    return result


def list_projects(vault_root=None, *, event_limit: int = 1) -> list[dict]:
    """多项目摘要；不暴露 code_root/文件路径，按 updated_at 倒序。"""
    projects: list[dict] = []
    for entry in _project_index_entries(vault_root):
        name = str(entry["name"])
        data, err = build_dashboard(name, vault_root=vault_root, event_limit=event_limit)
        if err:
            projects.append({
                "name": name,
                "company": entry.get("company"),
                "error": err,
            })
            continue
        events = data.get("events") or []
        projects.append({
            "name": name,
            "company": entry.get("company"),
            "phase": data.get("phase"),
            "role": data.get("role"),
            "mode": data.get("mode"),
            "industry": data.get("industry"),
            "playbook": data.get("playbook"),
            "active_task": data.get("active_task"),
            "active_stage": data.get("active_stage"),
            "pending_candidates": data.get("pending_candidates", 0),
            "updated_at": data.get("updated_at"),
            "handoffs": len(data.get("handoffs") or []),
            "last_event": events[-1].get("ts") if events else None,
        })
    projects.sort(
        key=lambda p: (str(p.get("updated_at") or ""), str(p.get("name"))),
        reverse=True,
    )
    return projects


def career_summary(vault_root=None) -> dict | None:
    """Career 最小计数；不返回问题正文/反思正文。没有 career.yaml 时返回 None。"""
    career_file = _vault_root(vault_root) / "personal" / "career" / "career.yaml"
    if not career_file.is_file():
        return None
    try:
        from aiflow.tools.career import status as career_status
        result = career_status(vault_root=vault_root)
    except Exception:
        return None
    if not result.ok:
        return None
    data = result.data
    return {
        "target_role": data.get("target_role"),
        "competency": data.get("competency", 0),
        "learning": data.get("learning", 0),
        "reflections": data.get("reflections", 0),
        "questions": data.get("questions", 0),
        "open_questions": len(data.get("open_questions") or []),
        "next_review_at": data.get("next_review_at"),
    }


def projects_payload(vault_root=None, *, event_limit: int = 1) -> dict:
    return {
        "projects": list_projects(vault_root, event_limit=event_limit),
        "career": career_summary(vault_root),
    }


def render_projects_html(payload: dict, *, refresh_seconds: int | None = None) -> str:
    def esc(value) -> str:
        return html.escape(str(value if value is not None else ""))

    refresh = ""
    if refresh_seconds is not None and refresh_seconds > 0:
        refresh = f'<meta http-equiv="refresh" content="{int(refresh_seconds)}">'

    rows = []
    for project in payload.get("projects") or []:
        name = esc(project.get("name"))
        if project.get("error"):
            rows.append(
                f"<tr><td>{name}</td><td colspan='6'>{esc(project['error'])}</td></tr>"
            )
            continue
        rows.append(
            "<tr>"
            f"<td><a href=\"/p/{name}\">{name}</a></td>"
            f"<td>{esc(project.get('company'))}</td>"
            f"<td>{esc(project.get('phase'))}</td>"
            f"<td>{esc(project.get('role'))}</td>"
            f"<td>{esc(project.get('active_task'))}</td>"
            f"<td>{esc(project.get('handoffs'))}</td>"
            f"<td>{esc(project.get('updated_at'))}</td>"
            "</tr>"
        )
    rows_html = "\n".join(rows) or "<tr><td colspan='7'>(none)</td></tr>"

    career = payload.get("career")
    if career:
        career_html = (
            "<h2>Career</h2><p>"
            f"Target role: <b>{esc(career.get('target_role'))}</b> | "
            f"competency: {esc(career.get('competency'))} | "
            f"learning: {esc(career.get('learning'))} | "
            f"reflections: {esc(career.get('reflections'))} | "
            f"open questions: {esc(career.get('open_questions'))} | "
            f"next review: {esc(career.get('next_review_at'))}"
            "</p>"
        )
    else:
        career_html = "<h2>Career</h2><p>(no career.yaml)</p>"

    return f"""<!doctype html>
<html><head><meta charset="utf-8">{refresh}<title>aiflow projects</title>
<style>body{{font-family:sans-serif;margin:2em}}table{{border-collapse:collapse}}
td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}</style></head>
<body>
<h1>aiflow projects</h1>
<table><tr><th>Project</th><th>Company</th><th>Phase</th><th>Role</th>
<th>Active task</th><th>Handoffs</th><th>Updated</th></tr>
{rows_html}</table>
{career_html}
<p><small>Read-only dashboard. It does not control Claude Code.</small></p>
</body></html>
"""


def _handler_factory(project: str | None, vault_root, event_limit: int, refresh_seconds: int | None):
    class Handler(BaseHTTPRequestHandler):
        server_version = "aiflow-dashboard/1.0"
        sys_version = ""

        def log_message(self, fmt, *args):  # noqa: A003 - silence per-request logs
            pass

        def _send(self, status: int, body: str, content_type: str) -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(payload)

        def _project_page(self, name: str, *, as_json: bool) -> None:
            data, err = build_dashboard(name, vault_root=vault_root, event_limit=event_limit)
            if err:
                self._send(404, "project not found or unreadable", "text/plain; charset=utf-8")
                return
            if as_json:
                self._send(
                    200,
                    json.dumps(data, ensure_ascii=False),
                    "application/json; charset=utf-8",
                )
                return
            self._send(
                200,
                render_html(data, refresh_seconds=refresh_seconds),
                "text/html; charset=utf-8",
            )

        def do_GET(self):  # noqa: N802 - stdlib naming
            path = urlsplit(self.path).path
            if path == "/healthz":
                body = {"ok": True, "mode": "single" if project else "multi"}
                if project:
                    body["project"] = project
                else:
                    body["projects"] = len(list_projects(vault_root))
                self._send(
                    200,
                    json.dumps(body, ensure_ascii=False),
                    "application/json; charset=utf-8",
                )
                return
            if path == "/projects.json":
                self._send(
                    200,
                    json.dumps(
                        projects_payload(vault_root, event_limit=event_limit),
                        ensure_ascii=False,
                    ),
                    "application/json; charset=utf-8",
                )
                return
            if path.startswith("/p/"):
                raw = path[len("/p/"):]
                as_json = raw.endswith(".json")
                name = raw[:-5] if as_json else raw
                if not PROJECT_NAME_RE.fullmatch(name) or name in {".", ".."}:
                    self._send(404, "not found", "text/plain; charset=utf-8")
                    return
                self._project_page(name, as_json=as_json)
                return
            if path in ("/", "/index.html"):
                if project:
                    data, err = build_dashboard(
                        project, vault_root=vault_root, event_limit=event_limit
                    )
                    if err:
                        self._send(500, f"dashboard error: {err}", "text/plain; charset=utf-8")
                        return
                    self._send(
                        200,
                        render_html(data, refresh_seconds=refresh_seconds),
                        "text/html; charset=utf-8",
                    )
                else:
                    payload = projects_payload(vault_root, event_limit=event_limit)
                    self._send(
                        200,
                        render_projects_html(payload, refresh_seconds=refresh_seconds),
                        "text/html; charset=utf-8",
                    )
                return
            if path == "/data.json" and project:
                data, err = build_dashboard(
                    project, vault_root=vault_root, event_limit=event_limit
                )
                if err:
                    self._send(500, f"dashboard error: {err}", "text/plain; charset=utf-8")
                    return
                self._send(
                    200,
                    json.dumps(data, ensure_ascii=False),
                    "application/json; charset=utf-8",
                )
                return
            self._send(404, "not found", "text/plain; charset=utf-8")

        def _read_only(self):
            self._send(405, "read-only", "text/plain; charset=utf-8")

        do_POST = _read_only  # noqa: N815
        do_PUT = _read_only  # noqa: N815
        do_PATCH = _read_only  # noqa: N815
        do_DELETE = _read_only  # noqa: N815

    return Handler


def create_dashboard_server(
    project: str | None = None,
    *,
    vault_root=None,
    event_limit: int = 20,
    host: str = "127.0.0.1",
    port: int = 8765,
    refresh_seconds: int = 10,
) -> tuple[ThreadingHTTPServer | None, str | None]:
    """创建只读 HTTP server（不启动）；project=None 为多项目模式。"""
    if host not in _LOOPBACK_HOSTS:
        return None, (
            f"refusing non-loopback host {host!r}; the dashboard is local-only "
            "(use 127.0.0.1 or localhost, or an SSH tunnel)"
        )
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return None, f"invalid port: {port!r}"
    if not 0 <= port_int <= 65535:
        return None, f"invalid port: {port_int} (expected 0-65535)"
    if refresh_seconds < 0:
        return None, f"invalid refresh interval: {refresh_seconds}"

    if project is not None:
        _data, err = build_dashboard(project, vault_root=vault_root, event_limit=event_limit)
        if err:
            return None, err
    else:
        vault = _vault_root(vault_root)
        if not vault.is_dir():
            return None, f"vault not found: {vault}"

    handler = _handler_factory(project, vault_root, event_limit, refresh_seconds)
    try:
        server = ThreadingHTTPServer((host, port_int), handler)
    except OSError as exc:
        return None, f"cannot bind {host}:{port_int}: {exc}"
    server.daemon_threads = True
    return server, None


def serve_dashboard(
    project: str | None = None,
    *,
    vault_root=None,
    event_limit: int = 20,
    host: str = "127.0.0.1",
    port: int = 8765,
    refresh_seconds: int = 10,
):
    """阻塞运行本地只读看板；Ctrl-C 退出。project=None 为多项目模式。"""
    server, err = create_dashboard_server(
        project,
        vault_root=vault_root,
        event_limit=event_limit,
        host=host,
        port=port,
        refresh_seconds=refresh_seconds,
    )
    if err:
        return _failure(
            err,
            actions=[
                "run with --host 127.0.0.1 --port <free-port>",
                "use an SSH tunnel if you need remote access",
            ],
        )
    assert server is not None
    actual_host, actual_port = server.server_address[:2]
    mode = f"project {project}" if project else "multi-project"
    print(
        f"aiflow dashboard ({mode}): http://{actual_host}:{actual_port}/ "
        "(read-only; Ctrl-C to stop)",
        file=sys.stderr,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return make_success(
        TOOL_NAME,
        data={
            "served": True,
            "mode": "single" if project else "multi",
            "project": project,
            "projects": len(list_projects(vault_root)) if project is None else None,
            "host": actual_host,
            "port": actual_port,
            "readonly": True,
        },
    )