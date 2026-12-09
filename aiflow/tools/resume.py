"""`aiflow resume`：新会话的一屏恢复包（state + summary + 最近记忆）。

只读；不写 state/events。目的：换对话/隔天继续时，先看这一屏，
需要细节再打开 handoff。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core.textio import normalize_newlines, read_text_fallback
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE
from aiflow.tools.memory_store import (
    compact_summary,
    known_code,
    memory_health,
    memory_path,
    recent_memory,
)

TOOL_NAME = "resume"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _project_dir(project: str, vault_root: str | Path | None) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "projects" / project, None


def _read_summary(project_dir: Path, task: str) -> tuple[Path | None, str]:
    if task:
        path = project_dir / "handoffs" / task / "summary.md"
        if path.is_file():
            return path, compact_summary(read_text_fallback(path), 900)
        # quick_change 只有 change-notes；新会话需要优先看到它，而不是回退到 onboarding summary。
        path = project_dir / "handoffs" / task / "change-notes.md"
        if path.is_file():
            return path, compact_summary(read_text_fallback(path), 900)
    handoffs = project_dir / "handoffs"
    if handoffs.is_dir():
        for task_dir in sorted(
            (p for p in handoffs.iterdir() if p.is_dir()),
            key=lambda p: p.name,
            reverse=True,
        ):
            path = task_dir / "summary.md"
            if path.is_file():
                return path, compact_summary(
                    read_text_fallback(path), 900
                )
    project_md = project_dir / "PROJECT.md"
    if project_md.is_file():
        return project_md, compact_summary(
            read_text_fallback(project_md), 900
        )
    return None, ""


def _last_stage(project_dir: Path, task: str) -> dict:
    """最近一次 stage_end（同 task）；resume 用来显示上一 stage 状态。"""
    if not task:
        return {}
    path = project_dir / "events.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    last: dict = {}
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get("event") != "stage_end":
            continue
        if row.get("task_id") == task:
            last = row
    return last


def _task_status(project_dir: Path, task: str) -> str:
    if not task:
        return ""
    path = project_dir / "handoffs" / task / "task.md"
    if not path.is_file():
        return ""
    text = normalize_newlines(read_text_fallback(path))
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---\n", 4)
    if end == -1:
        return ""
    try:
        fm = yaml.safe_load(text[4:end]) or {}
    except yaml.YAMLError:
        return ""
    return str(fm.get("status") or "") if isinstance(fm, dict) else ""


def _handoff_notes(
    project_dir: Path, task: str, *, skip: set[str] | None = None,
) -> list[tuple[str, str]]:
    """change/verify/git/deploy 笔记的短摘要；没有就跳过。"""
    if not task:
        return []
    base = project_dir / "handoffs" / task
    out: list[tuple[str, str]] = []
    for name in ("change-notes.md", "verify.md", "git-notes.md", "deploy-notes.md"):
        if skip and name in skip:
            continue
        path = base / name
        if not path.is_file():
            continue
        out.append((name, compact_summary(
            read_text_fallback(path), 220
        )))
    return out


def _health_line(health: dict) -> str:
    if not health or not health.get("ok"):
        return "memory health: unavailable"
    issues = health.get("issues") or []
    status = "ok" if not issues else "; ".join(issues)
    rag = "RAG ready" if health.get("rag_model_present") else "RAG off"
    rerank = "rerank ready" if health.get("rerank_available") else "rerank off"
    return f"memory health: {status} | {rag}, {rerank}"


def _render(data: dict) -> str:
    lines = [
        f"aiflow resume: {data['project']}",
        f"phase: {data.get('phase') or '(unknown)'} | playbook: {data.get('playbook') or '(none)'} | role: {data.get('role') or '(none)'}",
    ]
    if data.get("task_done"):
        lines.append(f"last task: {data.get('active_task')} (done) | active stage: (none)")
    else:
        lines.append(
            f"active task: {data.get('active_task') or '(none)'} "
            f"| active stage: {data.get('active_stage') or '(none)'}"
        )
    if data.get("last_stage"):
        lines.append(
            f"last stage: {data.get('last_stage')} "
            f"({data.get('last_stage_status') or 'unknown'}) "
            f"tool_calls={data.get('last_stage_tool_calls')} "
            f"at {data.get('last_stage_at') or '-'}"
        )
    lines.append("")
    notes = data.get("handoff_notes") or {}
    if notes:
        lines.append("handoff notes:")
        for name, text in notes.items():
            lines.append(f"  - {name}: {text}")
        lines.append("")
    known = data.get("known_code") or []
    if known:
        lines.append("known code (from memory):")
        for item in known:
            anchors = [str(a) for a in (item.get("anchors") or [item.get("anchor")]) if a]
            label = ", ".join(anchors)
            try:
                total = int(item.get("anchor_count") or len(anchors))
            except (TypeError, ValueError):
                total = len(anchors)
            if total > len(anchors):
                label += f" (+{total - len(anchors)} more)"
            lines.append(f"  - {label}: {item.get('summary')}")
        lines.append("")
    lines.append(_health_line(data.get("memory_health") or {}))
    usage = data.get("usage") or {}
    if usage:
        totals = usage.get("totals") or {}
        if usage.get("unknown"):
            lines.append("usage: unknown (no transcript import)")
        else:
            lines.append(
                f"usage: source={usage.get('source')} "
                f"total={totals.get('total_tokens', 0)} "
                f"tool_calls={totals.get('tool_calls', 0)}"
            )
    lines.append("")
    lines.append("summary:")
    summary = data.get("summary") or ""
    if summary:
        lines.extend(f"  {line}" for line in summary.splitlines())
    else:
        lines.append("  (none yet; run a stage/handoff)")
    lines.append("")
    records = data.get("memory") or []
    lines.append("recent memory:")
    if records:
        for rec in records:
            where = "/".join(x for x in (rec.get("task"), rec.get("stage")) if x)
            suffix = f" ({where})" if where else ""
            lines.append(f"  - [{rec.get('type')}] {rec.get('summary')}{suffix}")
    else:
        lines.append("  (none; stage finish/handoff add will populate knowledge/memory.jsonl)")
    questions = data.get("open_questions") or []
    if questions:
        lines.append("")
        lines.append("open questions:")
        lines.extend(f"  - {q}" for q in questions)
    lines.append("")
    lines.append(f"next: {data.get('next_action')}")
    pointers = data.get("pointers") or {}
    lines.append("pointers:")
    for key in ("state", "summary", "memory", "thinking_profile"):
        if pointers.get(key):
            lines.append(f"  {key}: {pointers[key]}")
    return "\n".join(lines) + "\n"


def resume_project(
    project: str,
    *,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    limit: int = 8,
):
    # data_root is accepted for CLI consistency with `conductor start`; resume
    # reads vault/state/memory only and does not need the execution workspace.
    _ = data_root
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    state_path = project_dir / "state.yaml"
    if not state_path.is_file():
        return _failure(
            f"project state not found: {state_path}",
            actions=[
                f"run `aiflow project attach <code_root> --name {project}` first",
                f"or `aiflow conductor start --project {project}`",
            ],
        )
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        return _failure(f"cannot read {state_path}: {exc}")
    project_state = (state.get("project") or {}) if isinstance(state, dict) else {}
    task = str(project_state.get("active_task") or "").strip()
    stage = str(project_state.get("active_stage") or "").strip()
    playbook = str(project_state.get("playbook") or "").strip()
    phase = str(project_state.get("phase") or "").strip()
    role = str(state.get("role") or project_state.get("role") or "").strip()

    summary_path, summary = _read_summary(project_dir, task)
    task_status = _task_status(project_dir, task)
    task_done = task_status == "done"
    last = _last_stage(project_dir, task)
    skip_notes = {summary_path.name} if summary_path else set()
    notes = _handoff_notes(project_dir, task, skip=skip_notes)
    known_items = known_code(project, vault_root=vault_root)
    thinking_profile = (
        (Path(vault_root).expanduser().resolve() if vault_root else default_vault_root())
        / "personal" / "thinking-profile.md"
    )

    mem = recent_memory(
        project, limit=limit, vault_root=vault_root, exclude_stages={"docs-import"},
    )
    records = (mem.data.get("records") or []) if mem.ok else []
    memory_file = memory_path(project, vault_root=vault_root)

    if task and task_done:
        next_action = f"aiflow conductor start --project {project} (new task)"
    elif stage:
        next_action = f"continue active stage {stage!r} (conductor stage start/finish)"
    elif task:
        next_action = f"aiflow conductor start --project {project} (resume task {task})"
    else:
        next_action = f"aiflow conductor start --project {project}"

    from aiflow.tools.usage import usage_report

    usage_result = usage_report(
        project=project, task=task, vault_root=vault_root,
    )
    usage_data = usage_result.data if usage_result.ok else {"unknown": True}
    data = {
        "project": project,
        "usage": usage_data,
        "phase": phase,
        "playbook": playbook,
        "role": role,
        "active_task": task,
        "task_status": task_status,
        "task_done": task_done,
        "active_stage": stage,
        "last_stage": last.get("stage"),
        "last_stage_status": last.get("status"),
        "last_stage_at": last.get("ts"),
        "last_stage_tool_calls": int(last.get("tool_calls") or 0),
        "handoff_notes": dict(notes),
        "known_code": known_items,
        "summary": summary,
        "open_questions": list(project_state.get("open_questions") or []),
        "memory": records,
        "memory_count": (mem.data or {}).get("count", 0),
        "memory_health": memory_health(project, vault_root=vault_root),
        "next_action": next_action,
        "pointers": {
            "state": str(state_path),
            "summary": str(summary_path) if summary_path else None,
            "memory": str(memory_file) if memory_file.exists() else None,
            "thinking_profile": str(thinking_profile) if thinking_profile.is_file() else None,
        },
    }
    data["text"] = _render(data)
    return make_success(TOOL_NAME, data=data, raw_tail=data["text"])