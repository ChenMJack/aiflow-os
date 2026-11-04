"""state.py 单测：建表、任务 CRUD、工件、决策、锁、过期抢占。"""
import sqlite3
import time
from pathlib import Path

import pytest

from aiflow.core import state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


# ---------------------------------------------------------------------------
# init_db
# ---------------------------------------------------------------------------

def test_init_db_creates_tables(db):
    info = state.init_db(db)
    assert info["ok"] is True
    assert info["schema_version"] == state.SCHEMA_VERSION
    expected = {"tasks", "artifacts", "decisions", "resource_locks", "schema_version"}
    assert set(info["tables"]) >= expected


def test_init_db_idempotent(db):
    state.init_db(db)
    state.init_db(db)
    conn = sqlite3.connect(db)
    try:
        n = conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0]
    finally:
        conn.close()
    assert n == 1


def test_init_db_creates_indexes(db):
    conn = sqlite3.connect(db)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
        ).fetchall()
    finally:
        conn.close()
    names = {r[0] for r in rows}
    assert {"idx_tasks_status", "idx_artifacts_task",
            "idx_decisions_task", "idx_locks_expires"} <= names


# ---------------------------------------------------------------------------
# tasks
# ---------------------------------------------------------------------------

def test_create_and_get_task(db):
    r = state.create_task(db, workflow_name="debug_crash", project="myproj",
                          params={"symptom": "crash"})
    assert r.ok
    tid = r.data["task_id"]
    assert tid

    g = state.get_task(db, tid)
    assert g.ok
    assert g.data["workflow_name"] == "debug_crash"
    assert g.data["project"] == "myproj"
    assert g.data["status"] == "created"
    assert g.data["params"] == {"symptom": "crash"}


def test_get_missing_task(db):
    g = state.get_task(db, "NOPE")
    assert not g.ok
    assert "not found" in g.errors[0].message


def test_update_task_status_and_state(db):
    tid = state.create_task(db, "w", "p").data["task_id"]

    u = state.update_task(db, tid, status="running", current_node="collect")
    assert u.ok

    # 更新 state 并记录 token
    u2 = state.update_task(db, tid, state={"step": 2}, token_used_delta=100)
    assert u2.ok

    g = state.get_task(db, tid)
    assert g.data["status"] == "running"
    assert g.data["current_node"] == "collect"
    assert g.data["state"] == {"step": 2}
    assert g.data["token_used"] == 100


def test_update_task_finished(db):
    tid = state.create_task(db, "w", "p").data["task_id"]
    state.update_task(db, tid, status="succeeded", finished=True)
    g = state.get_task(db, tid)
    assert g.data["finished_at"] is not None


def test_update_missing_task(db):
    u = state.update_task(db, "NOPE", status="running")
    assert not u.ok


def test_list_tasks_filter(db):
    state.create_task(db, "a", "proj1")
    state.create_task(db, "b", "proj2")
    tid3 = state.create_task(db, "c", "proj1").data["task_id"]
    state.update_task(db, tid3, status="running")

    r = state.list_tasks(db)
    assert r.data["count"] == 3

    r = state.list_tasks(db, status="running")
    assert r.data["count"] == 1
    assert r.data["tasks"][0]["task_id"] == tid3

    r = state.list_tasks(db, project="proj1")
    assert r.data["count"] == 2


# ---------------------------------------------------------------------------
# artifacts
# ---------------------------------------------------------------------------

def test_write_and_list_artifacts(db):
    tid = state.create_task(db, "w", "p").data["task_id"]
    a = state.write_artifact(db, tid, node="build", type="build_log",
                              path="/tmp/log.txt", size_bytes=42, sha256="abc")
    assert a.ok
    r = state.list_artifacts(db, tid)
    assert r.data["count"] == 1
    item = r.data["artifacts"][0]
    assert item["type"] == "build_log"
    assert item["path"] == "/tmp/log.txt"
    assert item["node"] == "build"


# ---------------------------------------------------------------------------
# decisions
# ---------------------------------------------------------------------------

def test_record_decision(db):
    tid = state.create_task(db, "w", "p").data["task_id"]
    r = state.record_decision(
        db, tid, gate_id="g1", gate_type="review_diff",
        question={"text": "ok?"}, answer={"value": "accept"},
        scope="project",
    )
    assert r.ok
    assert r.data["decision_id"]


# ---------------------------------------------------------------------------
# locks
# ---------------------------------------------------------------------------

def test_acquire_and_release_lock(db):
    tid = state.create_task(db, "w", "p").data["task_id"]
    a = state.acquire_lock(db, "board1", tid, lease_minutes=5)
    assert a.ok
    r = state.release_lock(db, "board1", tid)
    assert r.ok


def test_acquire_lock_conflict(db):
    tid1 = state.create_task(db, "w", "p").data["task_id"]
    tid2 = state.create_task(db, "w", "p").data["task_id"]
    a1 = state.acquire_lock(db, "board1", tid1, lease_minutes=10)
    assert a1.ok
    a2 = state.acquire_lock(db, "board1", tid2, lease_minutes=10)
    assert not a2.ok
    assert "locked by" in a2.errors[0].message


def test_lock_lease_expiry_allows_takeover(db):
    tid1 = state.create_task(db, "w", "p").data["task_id"]
    tid2 = state.create_task(db, "w", "p").data["task_id"]
    # 1 秒租约，等它过期
    state.acquire_lock(db, "board1", tid1, lease_minutes=0)  # 立刻过期
    time.sleep(0.5)
    a2 = state.acquire_lock(db, "board1", tid2, lease_minutes=10)
    assert a2.ok


def test_release_lock_wrong_owner(db):
    tid1 = state.create_task(db, "w", "p").data["task_id"]
    tid2 = state.create_task(db, "w", "p").data["task_id"]
    state.acquire_lock(db, "board1", tid1)
    r = state.release_lock(db, "board1", tid2)
    assert not r.ok


def test_heartbeat_extends_lease(db):
    tid = state.create_task(db, "w", "p").data["task_id"]
    state.acquire_lock(db, "board1", tid, lease_minutes=1)
    h = state.heartbeat(db, "board1", tid, lease_minutes=10)
    assert h.ok


def test_heartbeat_wrong_owner(db):
    tid1 = state.create_task(db, "w", "p").data["task_id"]
    tid2 = state.create_task(db, "w", "p").data["task_id"]
    state.acquire_lock(db, "board1", tid1)
    h = state.heartbeat(db, "board1", tid2)
    assert not h.ok
