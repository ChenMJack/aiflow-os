"""state.py 单测：init_db 建表可运行，读写 API not_implemented。"""
import sqlite3

import pytest

from aiflow.core import state


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "aiflow.db"


def test_init_db_creates_tables(db_path):
    info = state.init_db(db_path)
    assert info["ok"] is True
    assert info["schema_version"] == state.SCHEMA_VERSION
    expected = {"tasks", "artifacts", "decisions", "resource_locks", "schema_version"}
    assert set(info["tables"]) >= expected


def test_init_db_idempotent(db_path):
    state.init_db(db_path)
    state.init_db(db_path)
    conn = sqlite3.connect(str(db_path))
    try:
        n = conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0]
    finally:
        conn.close()
    assert n == 1


def test_init_db_creates_indexes(db_path):
    state.init_db(db_path)
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
        ).fetchall()
    finally:
        conn.close()
    names = {r[0] for r in rows}
    assert {"idx_tasks_status", "idx_artifacts_task",
            "idx_decisions_task", "idx_locks_expires"} <= names


@pytest.mark.parametrize("fn_name", [
    "create_task", "get_task", "update_task", "list_tasks",
    "write_artifact", "list_artifacts", "record_decision",
    "acquire_lock", "release_lock", "heartbeat",
])
def test_write_apis_not_implemented(fn_name):
    fn = getattr(state, fn_name)
    r = fn()
    assert r.status.value == "not_implemented", f"{fn_name} should be placeholder"
