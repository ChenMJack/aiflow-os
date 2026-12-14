"""ADR-102 Phase 4: offline transcript usage import/report.

Only counts are stored (tokens/tool calls), never prompts, responses, file
contents, or full paths. `stage finish --tokens` remains a manual fallback and
is marked manual/unknown; A/B conclusions must use `usage import`.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "usage"

_TOKEN_KEYS = (
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_creation_tokens",
)
_ALIASES = {
    "input_tokens": ("input_tokens", "prompt_tokens"),
    "output_tokens": ("output_tokens", "completion_tokens"),
    "cache_read_tokens": ("cache_read_input_tokens", "cache_read_tokens"),
    "cache_creation_tokens": (
        "cache_creation_input_tokens",
        "cache_creation_tokens",
    ),
}


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _project_dir(project: str, vault_root: str | Path | None) -> Path:
    return _vault_root(vault_root) / "projects" / project


def _read_events(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _append_event(project_dir: Path, row: dict) -> None:
    project_dir.mkdir(parents=True, exist_ok=True)
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _rewrite_events(project_dir: Path, rows: list[dict]) -> None:
    project_dir.mkdir(parents=True, exist_ok=True)
    path = project_dir / "events.jsonl"
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _num(value: object) -> int:
    try:
        return max(0, int(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _usage_row(row: dict) -> dict | None:
    message = row.get("message")
    usage = None
    if isinstance(message, dict):
        usage = message.get("usage")
    if not isinstance(usage, dict):
        usage = row.get("usage")
    return usage if isinstance(usage, dict) else None


def _tool_calls(row: dict) -> int:
    message = row.get("message")
    content = None
    if isinstance(message, dict):
        content = message.get("content")
    if content is None:
        content = row.get("content")
    count = 0
    if isinstance(content, list):
        count += sum(
            1 for item in content
            if isinstance(item, dict) and item.get("type") == "tool_use"
        )
    if row.get("type") == "tool_use":
        count += 1
    return count


def _parse_ts(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _cc_project_key(root: str | Path) -> str:
    """Map a workspace root to Claude Code's ``~/.claude/projects/<key>`` name."""
    text = str(Path(root).expanduser().resolve())
    return text.replace(":", "-").replace("/", "-").replace("\\", "-")


def find_latest_transcript(
    cc_project_root: str | Path,
    *,
    claude_projects: str | Path | None = None,
) -> tuple[Path | None, str | None]:
    """Return the newest ``*.jsonl`` transcript for a Claude Code workspace."""
    base = (
        Path(claude_projects).expanduser()
        if claude_projects
        else Path.home() / ".claude" / "projects"
    )
    key = _cc_project_key(cc_project_root)
    candidates = sorted(
        (p for p in (base / key).glob("*.jsonl") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if candidates:
        return candidates[0], None
    return None, (
        f"no transcript under {base / key}; pass --transcript explicitly, "
        "or --cc-project-root with the directory where Claude Code was started"
    )


def _subagent_transcripts(main: Path) -> list[Path]:
    """Claude Code stores subagent transcripts under <session>/subagents/."""
    folder = main.parent / main.stem / "subagents"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.jsonl") if p.is_file())


def _merge_parsed(items: list[dict]) -> dict:
    merged = {
        "totals": {key: 0 for key in (*_TOKEN_KEYS, "tool_calls", "total_tokens")},
        "rows": 0,
        "rows_in_window": 0,
        "rows_with_usage": 0,
        "malformed": 0,
        "models": set(),
        "sessions": set(),
        "files": 0,
        "found": False,
    }
    for item in items:
        for key, value in (item.get("totals") or {}).items():
            merged["totals"][key] = merged["totals"].get(key, 0) + _num(value)
        for key in ("rows", "rows_in_window", "rows_with_usage", "malformed"):
            merged[key] += _num(item.get(key))
        merged["models"].update(item.get("models") or [])
        merged["sessions"].update(item.get("sessions") or [])
        merged["files"] += 1
        merged["found"] = merged["found"] or bool(item.get("found"))
    merged["models"] = sorted(merged["models"])
    merged["sessions"] = sorted(merged["sessions"])
    return merged


def _parse_transcript(
    path: Path,
    *,
    since: str | datetime | None = None,
    until: str | datetime | None = None,
) -> dict:
    since_dt = since if isinstance(since, datetime) else _parse_ts(since)
    until_dt = until if isinstance(until, datetime) else _parse_ts(until)
    if isinstance(since_dt, datetime) and since_dt.tzinfo is None:
        since_dt = since_dt.replace(tzinfo=timezone.utc)
    if isinstance(until_dt, datetime) and until_dt.tzinfo is None:
        until_dt = until_dt.replace(tzinfo=timezone.utc)
    totals = {key: 0 for key in _TOKEN_KEYS}
    totals["tool_calls"] = 0
    models: set[str] = set()
    sessions: set[str] = set()
    rows_with_usage = 0
    rows = 0
    rows_in_window = 0
    malformed = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        rows += 1
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            malformed += 1
            continue
        if not isinstance(row, dict):
            malformed += 1
            continue
        if since_dt is not None or until_dt is not None:
            row_ts = _parse_ts(row.get("timestamp"))
            if row_ts is None:
                continue
            if since_dt is not None and row_ts < since_dt:
                continue
            if until_dt is not None and row_ts > until_dt:
                continue
        rows_in_window += 1
        usage = _usage_row(row)
        if usage is not None:
            rows_with_usage += 1
            for key, aliases in _ALIASES.items():
                for alias in aliases:
                    if alias in usage:
                        totals[key] += _num(usage.get(alias))
                        break
        totals["tool_calls"] += _tool_calls(row)
        message = row.get("message")
        model = (message or {}).get("model") if isinstance(message, dict) else None
        model = model or row.get("model")
        if isinstance(model, str) and model:
            models.add(model)
        session = row.get("session_id")
        if isinstance(session, str) and session:
            sessions.add(session)
    totals["total_tokens"] = (
        totals["input_tokens"]
        + totals["output_tokens"]
        + totals["cache_read_tokens"]
        + totals["cache_creation_tokens"]
    )
    return {
        "totals": totals,
        "rows": rows,
        "rows_in_window": rows_in_window,
        "rows_with_usage": rows_with_usage,
        "malformed": malformed,
        "models": sorted(models),
        "sessions": sorted(sessions),
        "found": rows_with_usage > 0,
    }


def usage_import(
    *,
    transcript: str | Path | None = None,
    project: str,
    task: str | None = None,
    stage: str | None = None,
    role: str | None = None,
    session: str | None = None,
    source: str = "transcript",
    vault_root: str | Path | None = None,
    dry_run: bool = False,
    latest: bool = False,
    cc_project_root: str | Path | None = None,
    claude_projects: str | Path | None = None,
    since: str | datetime | None = None,
    until: str | datetime | None = None,
    force: bool = False,
    dedupe: bool = True,
    include_subagents: bool = True,
):
    if source != "transcript":
        return _failure(
            f"unsupported usage source: {source!r}",
            actions=["use --source transcript for the offline importer"],
        )
    if transcript and latest:
        return _failure("pass either --transcript or --latest, not both")
    if latest:
        if not cc_project_root:
            return _failure(
                "--latest requires --cc-project-root",
                actions=["pass the directory where Claude Code was started"],
            )
        found, find_err = find_latest_transcript(
            cc_project_root, claude_projects=claude_projects,
        )
        if find_err or found is None:
            return _failure(find_err or "cannot resolve latest transcript")
        path = found
    elif transcript:
        path = Path(transcript).expanduser()
    else:
        return _failure(
            "usage import needs --transcript <path> or --latest --cc-project-root <dir>",
        )
    if not path.is_file():
        return _failure(f"transcript not found: {path}")
    project_dir = _project_dir(project, vault_root)
    if not project_dir.is_dir():
        return _failure(
            f"vault project not found: {project_dir}",
            actions=["run `aiflow onboard <project_dir>` first"],
        )
    paths = [path]
    if include_subagents:
        paths.extend(_subagent_transcripts(path))
    parsed = _merge_parsed([
        _parse_transcript(item, since=since, until=until) for item in paths
    ])
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    totals = parsed["totals"]

    def _same_attribution(existing: dict) -> bool:
        return (
            existing.get("event") == "usage"
            and existing.get("transcript_name") == path.name
            and (existing.get("task_id") or "") == (task or "")
            and (existing.get("stage") or "") == (stage or "")
            and (existing.get("role") or "") == (role or "")
        )

    existing_rows = _read_events(project_dir / "events.jsonl")
    duplicates = [row for row in existing_rows if _same_attribution(row)]
    if duplicates and dedupe and not force:
        return make_success(
            TOOL_NAME,
            data={
                "project": project,
                "event": duplicates[-1],
                "dry_run": dry_run,
                "found": bool(duplicates[-1].get("found")),
                "skipped": "duplicate",
                "path": str(project_dir / "events.jsonl"),
            },
            warnings=[
                "usage already imported for this transcript/task/stage/role; "
                "pass --force to replace it"
            ],
        )
    if duplicates and force and not dry_run:
        _rewrite_events(
            project_dir,
            [row for row in existing_rows if not _same_attribution(row)],
        )
    event = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "event": "usage",
        "source": source,
        "session_id": session or (parsed["sessions"][0] if parsed["sessions"] else path.stem),
        "task_id": task or "",
        "stage": stage or "",
        "role": role or "",
        "model": ",".join(parsed["models"]),
        "input_tokens": totals["input_tokens"],
        "output_tokens": totals["output_tokens"],
        "cache_read_tokens": totals["cache_read_tokens"],
        "cache_creation_tokens": totals["cache_creation_tokens"],
        "total_tokens": totals["total_tokens"],
        "tool_calls": totals["tool_calls"],
        "rows": parsed["rows"],
        "rows_in_window": parsed["rows_in_window"],
        "rows_with_usage": parsed["rows_with_usage"],
        "malformed_rows": parsed["malformed"],
        "since": str(since) if since else "",
        "until": str(until) if until else "",
        "found": parsed["found"],
        "attribution": "explicit" if (task or stage or role) else "unknown",
        "transcript_name": path.name,
        "transcript_sha256": sha,
        "transcript_files": parsed["files"],
        "subagent_files": max(0, parsed["files"] - 1),
    }
    if not dry_run:
        _append_event(project_dir, event)
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "event": event,
            "dry_run": dry_run,
            "found": parsed["found"],
            "path": str(project_dir / "events.jsonl"),
        },
        warnings=(
            [] if parsed["found"]
            else ["no usage rows found; imported as unknown (not 0 tokens)"]
        ),
    )


def _sum_totals(events: list[dict]) -> dict:
    totals = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_creation_tokens": 0,
        "total_tokens": 0,
        "tool_calls": 0,
    }
    for event in events:
        for key in totals:
            totals[key] += _num(event.get(key))
    return totals


def _group(events: list[dict], by: str) -> list[dict]:
    key_name = {
        "stage": "stage",
        "role": "role",
        "model": "model",
        "session": "session_id",
    }.get(by, "stage")
    groups: dict[str, dict] = {}
    for event in events:
        key = str(event.get(key_name) or "(unknown)")
        bucket = groups.setdefault(
            key,
            {
                key_name: key,
                "events": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_creation_tokens": 0,
                "total_tokens": 0,
                "tool_calls": 0,
            },
        )
        bucket["events"] += 1
        for field in (
            "input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_creation_tokens",
            "total_tokens",
            "tool_calls",
        ):
            bucket[field] += _num(event.get(field))
    return [groups[key] for key in sorted(groups)]


def usage_report(
    *,
    project: str,
    task: str | None = None,
    stage: str | None = None,
    by: str = "stage",
    vault_root: str | Path | None = None,
):
    project_dir = _project_dir(project, vault_root)
    if not project_dir.is_dir():
        return _failure(f"vault project not found: {project_dir}")
    events = _read_events(project_dir / "events.jsonl")
    usage_events = [
        e for e in events
        if e.get("event") == "usage"
        and (not task or e.get("task_id") == task)
        and (not stage or e.get("stage") == stage)
    ]
    manual_events = [
        e for e in events
        if e.get("event") == "stage_end"
        and e.get("tokens") is not None
        and (not task or e.get("task_id") == task)
        and (not stage or e.get("stage") == stage)
    ]
    if usage_events:
        source = "mixed" if manual_events else "transcript"
        selected = usage_events
        unknown = not any(bool(e.get("found")) for e in usage_events)
    elif manual_events:
        source = "manual"
        selected = [
            {
                **e,
                "total_tokens": _num(e.get("tokens")),
                "tool_calls": _num(e.get("tool_calls")),
            }
            for e in manual_events
        ]
        unknown = True
    else:
        source = "unknown"
        selected = []
        unknown = True
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "source": source,
            "unknown": unknown,
            "usage_events": len(usage_events),
            "manual_events": len(manual_events),
            "totals": _sum_totals(selected),
            "by": by,
            "groups": _group(selected, by),
        },
    )


def usage_status(
    *,
    project: str,
    vault_root: str | Path | None = None,
):
    report = usage_report(project=project, vault_root=vault_root)
    if not report.ok:
        return report
    data = report.data
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "source": data["source"],
            "unknown": data["unknown"],
            "usage_events": data["usage_events"],
            "manual_events": data["manual_events"],
            "totals": data["totals"],
        },
    )


def render_report(data: dict) -> str:
    totals = data.get("totals") or {}
    lines = [
        f"# Usage: {data.get('project')}",
        "",
        f"- source: `{data.get('source')}`",
        f"- unknown: `{data.get('unknown')}`",
        f"- usage events: {data.get('usage_events', 0)}; "
        f"manual stage_end: {data.get('manual_events', 0)}",
        f"- input: {totals.get('input_tokens', 0)}; "
        f"output: {totals.get('output_tokens', 0)}; "
        f"cache_read: {totals.get('cache_read_tokens', 0)}; "
        f"cache_creation: {totals.get('cache_creation_tokens', 0)}",
        f"- total: {totals.get('total_tokens', 0)}; "
        f"tool_calls: {totals.get('tool_calls', 0)}",
        "",
        f"## by {data.get('by')}",
    ]
    for item in data.get("groups") or []:
        key = item.get("stage") or item.get("role") or item.get("model") or item.get("session_id")
        lines.append(
            f"- `{key}`: total={item.get('total_tokens', 0)} "
            f"tool_calls={item.get('tool_calls', 0)} events={item.get('events', 0)}"
        )
    if not data.get("groups"):
        lines.append("- (none)")
    lines.append("")
    return "\n".join(lines)