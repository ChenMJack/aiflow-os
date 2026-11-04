"""runner.py 单测：启动、gate 挂起、提交恢复、取消。"""
import time
from pathlib import Path

import pytest

from aiflow.core import runner, state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


def _wait_for_status(db_path: str, task_id: str, target_status: str, timeout: float = 3.0):
    start = time.time()
    while time.time() - start < timeout:
        t = state.get_task(db_path, task_id)
        if t.ok and t.data["status"] == target_status:
            return t
        time.sleep(0.05)
    raise TimeoutError(f"task {task_id} did not reach {target_status}")


def test_start_workflow(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    assert r.ok
    assert r.data["status"] == "running"
    tid = r.data["task_id"]

    t = _wait_for_status(db, tid, "awaiting_input")
    assert t.data["current_node"] == "review"


def test_submit_gate_resumes(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    tid = r.data["task_id"]
    _wait_for_status(db, tid, "awaiting_input")

    s = runner.submit_gate(db, tid, "g1", {"value": "accept"})
    assert s.ok
    assert s.data["status"] == "running"

    t = _wait_for_status(db, tid, "succeeded")
    assert t.data["current_node"] == "done"
    assert t.data["finished_at"] is not None


def test_cancel_running(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    tid = r.data["task_id"]
    c = runner.cancel_task(db, tid)
    assert c.ok
    t = _wait_for_status(db, tid, "cancelled")


def test_cancel_awaiting_input(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    tid = r.data["task_id"]
    _wait_for_status(db, tid, "awaiting_input")

    c = runner.cancel_task(db, tid)
    assert c.ok
    t = state.get_task(db, tid)
    assert t.data["status"] == "cancelled"


def test_submit_wrong_status(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    tid = r.data["task_id"]
    s = runner.submit_gate(db, tid, "g1", {"value": "accept"})
    assert not s.ok
    assert "not awaiting input" in s.errors[0].message


def test_cancel_completed(db):
    r = runner.start_workflow(db, "test_wf", "proj")
    tid = r.data["task_id"]
    _wait_for_status(db, tid, "awaiting_input")
    runner.submit_gate(db, tid, "g1", {"value": "accept"})
    _wait_for_status(db, tid, "succeeded")

    c = runner.cancel_task(db, tid)
    assert not c.ok
