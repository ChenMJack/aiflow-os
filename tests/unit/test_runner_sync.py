"""runner.run_workflow_sync / recover_running_tasks 单测（不依赖真实图/网络）。"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timedelta, timezone

import pytest

from aiflow.core import runner, state, summary


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


@pytest.fixture(autouse=True)
def _no_summary_io(monkeypatch):
    """成功路径会调 summary.write_summary_artifact；测试里 no-op 掉。"""
    monkeypatch.setattr(summary, "write_summary_artifact", lambda *a, **k: None)


def _make_task(db, workflow_name="fake"):
    r = state.create_task(db, workflow_name, "proj")
    assert r.ok
    return r.data["task_id"]


def _install_workflow(monkeypatch, name, nodes):
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: nodes)


def test_runs_all_nodes_to_success(db, monkeypatch):
    calls = []
    def n1(s): calls.append("n1"); return {"a": 1}
    def n2(s): calls.append("n2"); return {"b": 2}
    _install_workflow(monkeypatch, "fake", [("n1", n1), ("n2", n2)])
    tid = _make_task(db)

    out = runner.run_workflow_sync(db, tid, "fake")
    assert out["status"] == "succeeded"
    assert calls == ["n1", "n2"]
    t = state.get_task(db, tid)
    assert t.data["status"] == "succeeded"
    assert t.data["state"]["completed_nodes"] == ["n1", "n2"]


def test_stops_at_gate(db, monkeypatch):
    def n1(s): return {"x": 1}
    def gate(s): return {"_gate": {"gate_id": "g1", "gate_type": "review_diff"}}
    def never(s): raise AssertionError("should not run")
    _install_workflow(monkeypatch, "fake", [("n1", n1), ("g", gate), ("never", never)])
    tid = _make_task(db)

    out = runner.run_workflow_sync(db, tid, "fake")
    assert out["status"] == "awaiting_input"
    assert out["current_node"] == "g"
    assert out["pending_gate"]["gate_id"] == "g1"
    t = state.get_task(db, tid)
    assert t.data["status"] == "awaiting_input"


def test_resume_skips_completed_nodes(db, monkeypatch):
    calls = []
    def n1(s): calls.append("n1"); return {}
    def n2(s): calls.append("n2"); return {}
    _install_workflow(monkeypatch, "fake", [("n1", n1), ("n2", n2)])
    tid = _make_task(db)

    runner.run_workflow_sync(db, tid, "fake")
    calls.clear()
    out = runner.run_workflow_sync(db, tid, "fake")
    assert out["status"] == "succeeded"
    assert calls == []


def test_node_exception_marks_failed(db, monkeypatch):
    def boom(s): raise RuntimeError("boom")
    _install_workflow(monkeypatch, "fake", [("boom", boom)])
    tid = _make_task(db)

    out = runner.run_workflow_sync(db, tid, "fake")
    assert out["status"] == "failed"
    assert "boom" in (out["error"] or "")
    t = state.get_task(db, tid)
    assert t.data["status"] == "failed"


def test_cancel_event_short_circuits(db, monkeypatch):
    ev = threading.Event()
    ev.set()
    def n1(s): raise AssertionError("should not run")
    _install_workflow(monkeypatch, "fake", [("n1", n1)])
    tid = _make_task(db)

    out = runner.run_workflow_sync(db, tid, "fake", cancel_event=ev)
    assert out["status"] == "cancelled"


def test_recover_running_tasks_finds_stale(db, monkeypatch):
    _install_workflow(monkeypatch, "fake", [])
    tid = _make_task(db)
    state.update_task(db, tid, status="running", current_node="n1")
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(timespec="seconds")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE tasks SET updated_at=? WHERE task_id=?", (old, tid))
    conn.commit()
    conn.close()

    r = runner.recover_running_tasks(db, stale_seconds=60)
    assert r.ok
    assert r.data["count"] == 1
    assert r.data["orphans"][0]["task_id"] == tid


def test_recover_running_tasks_ignores_fresh(db, monkeypatch):
    _install_workflow(monkeypatch, "fake", [])
    tid = _make_task(db)
    state.update_task(db, tid, status="running")
    r = runner.recover_running_tasks(db, stale_seconds=60)
    assert r.ok
    assert r.data["count"] == 0
