"""SQLite state（契约 §5.3）。

位置：aiflow/core/state.py —— 任务/工件/决策/锁的持久化。
依赖：标准库 sqlite3 / pathlib。
被依赖：阶段 3 图节点、mcp_server 异步接口。

阶段 0 范围：
  - SCHEMA_SQL 完整定义（四表 + schema_version + 索引）
  - init_db(path) 建表并写 schema_version 行（能真跑）
  - 所有读写 API 返回 make_not_implemented

阶段 3 补：
  - create_task / get_task / update_task / list_tasks
  - write_artifact / list_artifacts
  - record_decision
  - acquire_lock / release_lock / heartbeat
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from aiflow.core.result import ToolResult, make_not_implemented

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tasks (
    task_id         TEXT PRIMARY KEY,
    workflow_name   TEXT NOT NULL,
    project         TEXT NOT NULL,
    status          TEXT NOT NULL,
    current_node    TEXT,
    params_json     TEXT,
    state_json      TEXT,
    checkpoint_ver  INTEGER NOT NULL DEFAULT 1,
    retry_count     INTEGER NOT NULL DEFAULT 0,
    token_used      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    finished_at     TEXT
);

CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    node            TEXT,
    type            TEXT NOT NULL,
    path            TEXT NOT NULL,
    size_bytes      INTEGER,
    sha256          TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    gate_id         TEXT NOT NULL,
    gate_type       TEXT NOT NULL,
    question_json   TEXT NOT NULL,
    answer_json     TEXT NOT NULL,
    scope           TEXT,
    operator        TEXT,
    decided_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resource_locks (
    resource_id     TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL,
    acquired_at     TEXT NOT NULL,
    lease_expires_at TEXT NOT NULL,
    heartbeat_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schema_version (
    version         INTEGER PRIMARY KEY,
    applied_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tasks_status  ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project);
CREATE INDEX IF NOT EXISTS idx_artifacts_task ON artifacts(task_id);
CREATE INDEX IF NOT EXISTS idx_decisions_task ON decisions(task_id);
CREATE INDEX IF NOT EXISTS idx_locks_expires ON resource_locks(lease_expires_at);
"""


def init_db(path: str | Path) -> dict[str, Any]:
    """建表 + 写入 schema_version 行。可重复调用（幂等）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    try:
        conn.executescript(SCHEMA_SQL)
        conn.execute(
            "INSERT OR IGNORE INTO schema_version(version, applied_at) "
            "VALUES (?, datetime('now'))",
            (SCHEMA_VERSION,),
        )
        conn.commit()
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    finally:
        conn.close()
    return {
        "ok": True,
        "path": str(p),
        "schema_version": SCHEMA_VERSION,
        "tables": [r[0] for r in rows],
    }


def _ni(name: str, **ctx: Any) -> ToolResult:
    return make_not_implemented(name, message=f"{name} — stage 3", **ctx)


# ---------------------------------------------------------------------------
# 读写 API 占位（阶段 3 补）
# ---------------------------------------------------------------------------

def create_task(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("create_task")


def get_task(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("get_task")


def update_task(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("update_task")


def list_tasks(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("list_tasks")


def write_artifact(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("write_artifact")


def list_artifacts(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("list_artifacts")


def record_decision(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("record_decision")


def acquire_lock(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("acquire_lock")


def release_lock(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("release_lock")


def heartbeat(*args: Any, **kwargs: Any) -> ToolResult:
    return _ni("heartbeat")
