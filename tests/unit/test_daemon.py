"""daemon 单测：pidfile 生命周期、孤儿恢复、poll_once、start_workflow 分支。"""
from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import pytest

from aiflow import daemon
from aiflow.core import runner, state, summary


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


@pytest.fixture(autouse=True)
def _no_summary_io(monkeypatch):
    monkeypatch.setattr(summary, "write_summary_artifact", lambda *a, **k: None)


# ---------- pidfile ----------

def test_pidfile_write_read_remove(db):
    assert daemon.read_pidfile(db) is None
    daemon.write_pidfile(db, pid=12345)
    info = daemon.read_pidfile(db)
    assert info["pid"] == 12345
    assert "started_at" in info
    daemon.remove_pidfile(db)
    assert daemon.read_pidfile(db) is None


def test_is_daemon_running_false_without_pidfile(db):
    assert daemon.is_daemon_running(db) is False


def test_is_daemon_running_false_for_dead_pid(db):
    daemon.write_pidfile(db, pid=999999)
    assert daemon.is_daemon_running(db) is False


def test_is_daemon_running_true_for_self(db):
    daemon.write_pidfile(db, pid=os.getpid())
    assert daemon.is_daemon_running(db) is True


# ---------- start_workflow daemon 分支 ----------

def test_start_workflow_daemon_mode_creates_task_only(db, monkeypatch):
    daemon.write_pidfile(db, pid=os.getpid())
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [("n1", lambda s: {})])
    r = runner.start_workflow(db, "fake", "proj")
    assert r.ok
    assert r.data["mode"] == "daemon"
    assert r.data["status"] == "created"
    t = state.get_task(db, r.data["task_id"])
    assert t.data["status"] == "created"


# ---------- poll_once ----------

def test_poll_once_runs_created_task(db, monkeypatch):
    calls = []
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [("n1", lambda s: calls.append(1) or {})])
    tid = state.create_task(db, "fake", "proj").data["task_id"]
    n = daemon.poll_once(db)
    assert n == 1
    assert calls == [1]
    t = state.get_task(db, tid)
    assert t.data["status"] == "succeeded"


def test_poll_once_ignores_running(db, monkeypatch):
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [])
    tid = state.create_task(db, "fake", "proj").data["task_id"]
    state.update_task(db, tid, status="running")
    assert daemon.poll_once(db) == 0


# ---------- recover ----------

def test_recover_on_startup_resumes_orphan(db, monkeypatch):
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [("n1", lambda s: {})])
    tid = state.create_task(db, "fake", "proj").data["task_id"]
    state.update_task(db, tid, status="running", current_node="n1")
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(timespec="seconds")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET updated_at=? WHERE task_id=?", (old, tid))
    conn.commit()
    conn.close()
    r = daemon.recover_on_startup(db, stale_seconds=60)
    assert r.ok
    assert r.data["count"] == 1
    assert r.data["resumed"] == 1


# ---------- loop ----------

def test_daemon_loop_exits_on_stop_event(db, monkeypatch):
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [])
    monkeypatch.setattr(daemon, "recover_on_startup", lambda *a, **k: None)
    stop = threading.Event()
    th = threading.Thread(
        target=daemon.daemon_loop,
        args=(db,),
        kwargs={"interval": 0.05, "stop_event": stop},
    )
    th.start()
    stop.set()
    th.join(timeout=3)
    assert not th.is_alive()


def test_start_daemon_refuses_when_running(db):
    daemon.write_pidfile(db, pid=os.getpid())
    r = daemon.start_daemon(db, interval=0.01)
    assert not r.ok
    assert r.errors[0].type == "permission"


def test_pid_alive_oserror_is_false(monkeypatch):
    """Windows 对不存在 PID 抛 OSError(WinError 87)，不能当成存活。"""
    from aiflow.core import process as process_mod

    def bad_kill(pid, sig):
        raise OSError(87, "invalid parameter")

    monkeypatch.setattr(process_mod.os, "kill", bad_kill)
    assert daemon._pid_alive(123456) is False


class _FakeKernel32:
    def __init__(self, alive: bool | None):
        self.alive = alive
        self.closed = False

    def OpenProcess(self, access, inherit, pid):
        return 0 if self.alive is None else 1

    def GetExitCodeProcess(self, handle, ref):
        ref._obj.value = 259 if self.alive else 0
        return 1

    def CloseHandle(self, handle):
        self.closed = True


def test_pid_alive_windows_branch_does_not_kill():
    k = _FakeKernel32(alive=True)
    assert daemon._pid_alive_windows(123, k) is True
    assert k.closed is True

    k2 = _FakeKernel32(alive=False)
    assert daemon._pid_alive_windows(123, k2) is False

    k3 = _FakeKernel32(alive=None)
    assert daemon._pid_alive_windows(123, k3) is False
