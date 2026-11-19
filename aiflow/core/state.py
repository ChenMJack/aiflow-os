"""SQLite state（契约 §5.3）。

位置：aiflow/core/state.py —— 任务/工件/决策/锁的持久化。
依赖：标准库 sqlite3 / json / datetime。
被依赖：阶段 3 异步任务、图节点。
"""
from __future__ import annotations

import json
import sqlite3
import uuid
import warnings
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from aiflow.core.result import ToolResult, make_failure, make_success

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

_SQLITE_BUSY_TIMEOUT_MS = 5000


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _connect(
    path: str | Path,
    *,
    immediate: bool = False,
) -> Iterator[sqlite3.Connection]:
    """打开 SQLite 连接。

    - 统一开启 WAL（多线程/多进程并发读写友好，避免 daemon 阶段 database is locked）
    - busy_timeout 5s（瞬时锁竞争退避，而不是立刻报错）
    - immediate=True 时用 BEGIN IMMEDIATE 立即拿写锁（用于 SELECT-then-write 的原子化）
    """
    p = str(path)
    timeout_s = _SQLITE_BUSY_TIMEOUT_MS / 1000

    if immediate:
        conn = sqlite3.connect(p, timeout=timeout_s, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS}")
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.OperationalError:
                pass
            raise
        finally:
            conn.close()
        return

    conn = sqlite3.connect(p, timeout=timeout_s)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS}")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(path: str | Path) -> dict[str, Any]:
    """建表 + 写入 schema_version 行。可重复调用（幂等）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with _connect(p) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.execute(
            "INSERT OR IGNORE INTO schema_version(version, applied_at) VALUES (?, ?)",
            (SCHEMA_VERSION, _now_iso()),
        )
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    return {
        "ok": True,
        "path": str(p),
        "schema_version": SCHEMA_VERSION,
        "tables": [r[0] for r in rows],
    }


# ---------------------------------------------------------------------------
# tasks
# ---------------------------------------------------------------------------

def create_task(
    db_path: str | Path,
    workflow_name: str,
    project: str,
    params: dict[str, Any] | None = None,
) -> ToolResult:
    task_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    now = _now_iso()
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO tasks(task_id, workflow_name, project, status, "
            "params_json, state_json, created_at, updated_at) "
            "VALUES (?, ?, ?, 'created', ?, ?, ?, ?)",
            (
                task_id, workflow_name, project,
                json.dumps(params or {}), json.dumps({}),
                now, now,
            ),
        )
    return make_success(
        "create_task", data={"task_id": task_id, "status": "created"},
    )


def _row_to_task(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "task_id": row["task_id"],
        "workflow_name": row["workflow_name"],
        "project": row["project"],
        "status": row["status"],
        "current_node": row["current_node"],
        "params": json.loads(row["params_json"] or "{}"),
        "state": json.loads(row["state_json"] or "{}"),
        "checkpoint_ver": row["checkpoint_ver"],
        "retry_count": row["retry_count"],
        "token_used": row["token_used"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "finished_at": row["finished_at"],
    }


def get_task(db_path: str | Path, task_id: str) -> ToolResult:
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
    if not row:
        return make_failure(
            "get_task",
            errors=[{"type": "unknown", "message": f"task not found: {task_id}"}],
            task_id=task_id,
        )
    return make_success("get_task", data=_row_to_task(row), task_id=task_id)


def update_task(
    db_path: str | Path,
    task_id: str,
    *,
    status: str | None = None,
    current_node: str | None = None,
    state: dict[str, Any] | None = None,
    token_used_delta: int = 0,
    finished: bool = False,
) -> ToolResult:
    fields: list[str] = []
    params: list[Any] = []
    if status is not None:
        fields.append("status = ?"); params.append(status)
    if current_node is not None:
        fields.append("current_node = ?"); params.append(current_node)
    if state is not None:
        fields.append("state_json = ?"); params.append(json.dumps(state))
    if token_used_delta:
        fields.append("token_used = token_used + ?"); params.append(token_used_delta)
    fields.append("updated_at = ?"); params.append(_now_iso())
    if finished:
        fields.append("finished_at = ?"); params.append(_now_iso())

    params.append(task_id)
    with _connect(db_path) as conn:
        cur = conn.execute(
            f"UPDATE tasks SET {', '.join(fields)} WHERE task_id = ?", params
        )
        if cur.rowcount == 0:
            return make_failure(
                "update_task",
                errors=[{"type": "unknown", "message": f"task not found: {task_id}"}],
                task_id=task_id,
            )
    # W5-2：内部 LLM token 统一在 state 写入点记账（JSONL 在 db 同目录）
    if token_used_delta:
        try:
            from aiflow.core import ledger

            ledger.record(
                {
                    "kind": "llm_tokens",
                    "task_id": task_id,
                    "llm_tokens": int(token_used_delta),
                },
                db_path=db_path,
            )
        except Exception as e:
            warnings.warn(f"ledger llm_tokens failed: {e}", RuntimeWarning)

    return make_success("update_task", data={"task_id": task_id}, task_id=task_id)


def list_tasks(
    db_path: str | Path,
    *,
    status: str | None = None,
    project: str | None = None,
    limit: int = 50,
) -> ToolResult:
    sql = "SELECT * FROM tasks"
    where: list[str] = []
    params: list[Any] = []
    if status:
        where.append("status = ?"); params.append(status)
    if project:
        where.append("project = ?"); params.append(project)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    with _connect(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return make_success(
        "list_tasks",
        data={"count": len(rows), "tasks": [_row_to_task(r) for r in rows]},
    )


# ---------------------------------------------------------------------------
# artifacts
# ---------------------------------------------------------------------------

def write_artifact(
    db_path: str | Path,
    task_id: str,
    node: str | None,
    type: str,
    path: str,
    size_bytes: int | None = None,
    sha256: str | None = None,
) -> ToolResult:
    artifact_id = uuid.uuid4().hex[:12]
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO artifacts(artifact_id, task_id, node, type, path, "
            "size_bytes, sha256, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (artifact_id, task_id, node, type, path, size_bytes, sha256, _now_iso()),
        )
    return make_success("write_artifact", data={"artifact_id": artifact_id}, task_id=task_id)


def list_artifacts(db_path: str | Path, task_id: str) -> ToolResult:
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM artifacts WHERE task_id = ? ORDER BY created_at",
            (task_id,),
        ).fetchall()
    items = [
        {
            "artifact_id": r["artifact_id"], "task_id": r["task_id"],
            "node": r["node"], "type": r["type"], "path": r["path"],
            "size_bytes": r["size_bytes"], "sha256": r["sha256"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]
    return make_success(
        "list_artifacts", data={"count": len(items), "artifacts": items}, task_id=task_id,
    )


# ---------------------------------------------------------------------------
# decisions
# ---------------------------------------------------------------------------

def record_decision(
    db_path: str | Path,
    task_id: str,
    gate_id: str,
    gate_type: str,
    question: dict[str, Any],
    answer: dict[str, Any],
    scope: str = "once",
    operator: str = "user",
) -> ToolResult:
    decision_id = uuid.uuid4().hex[:12]
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO decisions(decision_id, task_id, gate_id, gate_type, "
            "question_json, answer_json, scope, operator, decided_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                decision_id, task_id, gate_id, gate_type,
                json.dumps(question), json.dumps(answer),
                scope, operator, _now_iso(),
            ),
        )
    return make_success("record_decision", data={"decision_id": decision_id}, task_id=task_id)


# ---------------------------------------------------------------------------
# resource locks
# ---------------------------------------------------------------------------

def acquire_lock(
    db_path: str | Path,
    resource_id: str,
    task_id: str,
    lease_minutes: int = 10,
) -> ToolResult:
    """原子化获取资源锁。

    并发安全：用 BEGIN IMMEDIATE + 单条 UPSERT，消除 SELECT-then-INSERT 竞态。
    语义：
    - 锁空闲 → INSERT
    - 锁被自己持有 → 续租（刷新 lease）
    - 锁被他人持有且未过期 → make_failure(permission)
    - 锁被他人持有但已过期 → 抢占
    """
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=lease_minutes)
    now_s = now.isoformat(timespec="seconds")
    expires_s = expires.isoformat(timespec="seconds")

    with _connect(db_path, immediate=True) as conn:
        cur = conn.execute(
            """
            INSERT INTO resource_locks
                (resource_id, task_id, acquired_at, lease_expires_at, heartbeat_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(resource_id) DO UPDATE SET
                task_id          = excluded.task_id,
                acquired_at      = excluded.acquired_at,
                lease_expires_at = excluded.lease_expires_at,
                heartbeat_at     = excluded.heartbeat_at
            WHERE resource_locks.lease_expires_at <= ?
               OR resource_locks.task_id = excluded.task_id
            """,
            (resource_id, task_id, now_s, expires_s, now_s, now_s),
        )
        if cur.rowcount == 0:
            holder = conn.execute(
                "SELECT task_id, lease_expires_at FROM resource_locks WHERE resource_id = ?",
                (resource_id,),
            ).fetchone()
            holder_task = holder["task_id"] if holder else "?"
            holder_exp = holder["lease_expires_at"] if holder else "?"
            return make_failure(
                "acquire_lock",
                errors=[{
                    "type": "permission",
                    "message": f"resource {resource_id} locked by {holder_task} "
                               f"until {holder_exp}",
                }],
                task_id=task_id,
            )

    return make_success(
        "acquire_lock",
        data={"resource_id": resource_id, "lease_expires_at": expires_s},
        task_id=task_id,
    )


def release_lock(db_path: str | Path, resource_id: str, task_id: str) -> ToolResult:
    with _connect(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM resource_locks WHERE resource_id = ? AND task_id = ?",
            (resource_id, task_id),
        )
        if cur.rowcount == 0:
            return make_failure(
                "release_lock",
                errors=[{"type": "permission",
                         "message": f"no lock on {resource_id} owned by {task_id}"}],
                task_id=task_id,
            )
    return make_success("release_lock", data={"resource_id": resource_id}, task_id=task_id)


def heartbeat(db_path: str | Path, resource_id: str, task_id: str, lease_minutes: int = 10) -> ToolResult:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=lease_minutes)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE resource_locks SET heartbeat_at = ?, lease_expires_at = ? "
            "WHERE resource_id = ? AND task_id = ?",
            (now.isoformat(timespec="seconds"),
             expires.isoformat(timespec="seconds"), resource_id, task_id),
        )
        if cur.rowcount == 0:
            return make_failure(
                "heartbeat",
                errors=[{"type": "permission",
                         "message": f"no lock on {resource_id} owned by {task_id}"}],
                task_id=task_id,
            )
    return make_success("heartbeat", data={"resource_id": resource_id}, task_id=task_id)


def claim_task(db_path: str | Path, task_id: str) -> ToolResult:
    """原子 CAS：created -> running。daemon 抢占任务用，多实例不会重复执行。"""
    with _connect(db_path, immediate=True) as conn:
        cur = conn.execute(
            "UPDATE tasks SET status = 'running', updated_at = ? "
            "WHERE task_id = ? AND status = 'created'",
            (_now_iso(), task_id),
        )
        claimed = cur.rowcount == 1
    return make_success("claim_task", data={"claimed": claimed}, task_id=task_id)


def get_lock(db_path: str | Path, resource_id: str) -> ToolResult:
    """查询某资源当前的锁状态（并发测试 / 排障用）。"""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM resource_locks WHERE resource_id = ?", (resource_id,)
        ).fetchone()
    if not row:
        return make_success(
            "get_lock",
            data={"resource_id": resource_id, "held": False},
        )
    return make_success(
        "get_lock",
        data={
            "resource_id": resource_id,
            "held": True,
            "task_id": row["task_id"],
            "acquired_at": row["acquired_at"],
            "lease_expires_at": row["lease_expires_at"],
            "heartbeat_at": row["heartbeat_at"],
        },
        task_id=row["task_id"],
    )
