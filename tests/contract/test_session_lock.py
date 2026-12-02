"""UI P1：stage lock 契约。"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiflow.core import session_lock

VAULT = "vault"


def test_acquire_refresh_release(tmp_path):
    vault = tmp_path / VAULT
    lock, conflict, err = session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    assert err is None and lock and conflict is None
    path = session_lock.lock_path(vault, "proj")
    assert path.is_file()

    again, conflict, err = session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    assert err is None and again is not None
    assert session_lock.active_locks(vault)[0]["stage"] == "scope"

    released = session_lock.release(vault, "proj")
    assert released is True
    assert not path.exists()


def test_conflict_on_other_stage(tmp_path):
    vault = tmp_path / VAULT
    session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    lock, conflict, err = session_lock.acquire(vault, "proj", stage="architecture", task="T-1")
    assert lock is None
    assert err and "stage lock is held" in err
    assert conflict and conflict["stage"] == "scope"


def test_stale_lock_can_be_taken_over(tmp_path):
    vault = tmp_path / VAULT
    session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    path = session_lock.lock_path(vault, "proj")
    data = json.loads(path.read_text(encoding="utf-8"))
    old = datetime.now(timezone.utc) - timedelta(minutes=120)
    data["heartbeat_at"] = old.isoformat(timespec="seconds")
    path.write_text(json.dumps(data), encoding="utf-8")
    lock, conflict, err = session_lock.acquire(vault, "proj", stage="architecture", task="T-1")
    assert err is None and lock and conflict is None
    assert lock["stage"] == "architecture"
