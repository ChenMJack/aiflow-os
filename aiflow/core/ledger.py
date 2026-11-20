"""会话台账（W5-2）：工具输出字节 / 内部 LLM token / 重试次数。

位置：aiflow/core/ledger.py
依赖：标准库、aiflow.core.paths（懒加载）、aiflow.core.profile（懒加载）。
被依赖：mcp_server.py（工具事件）、state.py（llm_tokens）、runner.py（retry）、cli.py（汇总）。

存储：data/workspaces/<name>_<hash>/ledger.jsonl（工具侧）；绝不写项目目录。
"""
from __future__ import annotations

import json
import os
import time
import uuid
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SESSION_ID = os.environ.get("AIFLOW_SESSION_ID") or uuid.uuid4().hex[:12]


def session_id() -> str:
    return _SESSION_ID


def ledger_path_for_workspace(workspace: str | Path) -> Path:
    return Path(workspace) / "ledger.jsonl"


def ledger_path_for_db(db_path: str | Path) -> Path:
    return Path(db_path).parent / "ledger.jsonl"


def ledger_path_for_profile(profile_path: str | Path) -> Path:
    from aiflow.core.paths import default_workspace_dir
    from aiflow.core.profile import load_profile

    try:
        prof = load_profile(profile_path)
        return prof.workspace_dir / "ledger.jsonl"
    except Exception:
        return default_workspace_dir(Path.cwd()) / "ledger.jsonl"


def workspace_for_project(project_dir: str | Path) -> Path:
    """项目目录对应的工具侧 workspace（用于 ledger，不写项目）。"""
    from aiflow.core.paths import default_workspace_dir

    return default_workspace_dir(project_dir)


def _resolve_path(
    *,
    workspace: str | Path | None = None,
    db_path: str | Path | None = None,
    profile_path: str | Path | None = None,
) -> Path:
    if workspace:
        return ledger_path_for_workspace(workspace)
    if db_path:
        return ledger_path_for_db(db_path)
    if profile_path:
        return ledger_path_for_profile(profile_path)
    from aiflow.core.paths import default_workspace_dir

    return default_workspace_dir() / "ledger.jsonl"


def record(
    event: dict[str, Any],
    *,
    workspace: str | Path | None = None,
    db_path: str | Path | None = None,
    profile_path: str | Path | None = None,
) -> Path:
    """追加一条 JSONL 事件；返回 ledger 路径。"""
    path = _resolve_path(
        workspace=workspace, db_path=db_path, profile_path=profile_path
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session_id": session_id(),
        **event,
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    return path


def record_tool(
    tool: str,
    result: dict[str, Any],
    *,
    started_at: float | None = None,
    profile_path: str | Path | None = None,
    project_dir: str | Path | None = None,
    workspace: str | Path | None = None,
    db_path: str | Path | None = None,
    action: str | None = None,
) -> Path | None:
    """记录一次工具调用（输出字节 + 耗时）；失败只告警，不影响工具结果。"""
    if workspace is None and project_dir:
        workspace = workspace_for_project(project_dir)
    duration_ms = (
        int((time.monotonic() - started_at) * 1000)
        if started_at is not None else None
    )
    text = json.dumps(result, ensure_ascii=False, default=str)
    event = {
        "kind": "tool",
        "tool": str(tool),
        "action": action,
        "ok": bool(result.get("ok")),
        "duration_ms": duration_ms,
        "output_bytes": len(text.encode("utf-8")),
    }
    try:
        return record(
            event, workspace=workspace, db_path=db_path,
            profile_path=profile_path,
        )
    except Exception as e:
        warnings.warn(f"ledger record_tool failed: {e}", RuntimeWarning)
        return None


def record_retry(
    task_id: str,
    retry_key: str,
    retries: int,
    *,
    db_path: str | Path,
) -> Path | None:
    try:
        return record(
            {
                "kind": "retry",
                "task_id": task_id,
                "retry_key": retry_key,
                "retries": int(retries),
            },
            db_path=db_path,
        )
    except Exception as e:
        warnings.warn(f"ledger record_retry failed: {e}", RuntimeWarning)
        return None


def summarize(path: str | Path) -> dict[str, Any]:
    """汇总一份 ledger.jsonl。"""
    p = Path(path)
    events: list[dict[str, Any]] = []
    malformed = 0
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if isinstance(obj, dict):
                events.append(obj)
            else:
                malformed += 1

    tool_calls = 0
    output_bytes = 0
    llm_tokens = 0
    retries = 0
    by_tool: dict[str, int] = {}

    for event in events:
        kind = event.get("kind")
        if kind == "tool":
            tool_calls += 1
            output_bytes += int(event.get("output_bytes") or 0)
            name = str(event.get("tool") or "?")
            by_tool[name] = by_tool.get(name, 0) + 1
        elif kind == "llm_tokens":
            llm_tokens += int(event.get("llm_tokens") or 0)
        elif kind == "retry":
            retries += int(event.get("retries") or 0)

    return {
        "path": str(p),
        "session_id": session_id(),
        "events": len(events),
        "tool_calls": tool_calls,
        "output_bytes": output_bytes,
        "llm_tokens": llm_tokens,
        "retries": retries,
        "by_tool": dict(sorted(by_tool.items())),
        "malformed": malformed,
    }