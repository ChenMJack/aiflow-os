"""P1-8 契约执行测试：submit_gate 必须调用 gate.validate_answer。

红阶段预期：前 4 条因 submit_gate 未调用 validate_answer 而失败
（当前实现直接接受任意 answer）；第 5 条应通过（保护性）。
绿阶段修法：submit_gate 在 merged["gates"][gate_id] = answer 之前调用
validate_answer(pending["gate_type"], answer)，失败则 make_failure 且不改状态。
"""
from __future__ import annotations

from aiflow.core import runner, state


def _db(tmp_path):
    p = tmp_path / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True)
    state.init_db(str(p))
    return str(p)


def _make_awaiting_task(db, gate_type: str, gate_id: str = "g-1") -> str:
    """造一个 awaiting_input + _pending_gate 的 task，不跑工作流。"""
    tid = state.create_task(db, "wf", "p").data["task_id"]
    merged = {
        "completed_nodes": [],
        "gates": {},
        "_pending_gate": {
            "gate_id": gate_id,
            "gate_type": gate_type,
            "question": {"text": "?"},
        },
    }
    state.update_task(db, tid, status="awaiting_input", state=merged, current_node="gate")
    return tid


def test_submit_gate_rejects_invalid_review_diff_value(tmp_path):
    db = _db(tmp_path)
    tid = _make_awaiting_task(db, "review_diff")
    r = runner.submit_gate(db, tid, "g-1", {"value": "foobar"})
    assert r.ok is False
    assert any("value" in (e.message or "") for e in r.errors)
    t = state.get_task(db, tid)
    assert t.data["status"] == "awaiting_input"
    assert "g-1" not in (t.data["state"].get("gates") or {})
    assert t.data["state"]["_pending_gate"]["gate_id"] == "g-1"


def test_submit_gate_rejects_push_approval_missing_target_branch(tmp_path):
    db = _db(tmp_path)
    tid = _make_awaiting_task(db, "push_approval")
    r = runner.submit_gate(db, tid, "g-1", {"value": "approve"})
    assert r.ok is False
    assert any("target_branch" in (e.message or "") for e in r.errors)
    t = state.get_task(db, tid)
    assert t.data["status"] == "awaiting_input"


def test_submit_gate_rejects_hardware_anomaly_missing_note(tmp_path):
    db = _db(tmp_path)
    tid = _make_awaiting_task(db, "hardware_anomaly")
    r = runner.submit_gate(db, tid, "g-1", {"value": "continue"})
    assert r.ok is False
    assert any("note" in (e.message or "") for e in r.errors)
    t = state.get_task(db, tid)
    assert t.data["status"] == "awaiting_input"


def test_submit_gate_rejects_unknown_gate_type(tmp_path):
    db = _db(tmp_path)
    tid = _make_awaiting_task(db, "not_a_real_type")
    r = runner.submit_gate(db, tid, "g-1", {"value": "accept"})
    assert r.ok is False
    assert any("unknown gate_type" in (e.message or "") for e in r.errors)
    t = state.get_task(db, tid)
    assert t.data["status"] == "awaiting_input"


def test_submit_gate_accepts_valid_review_diff(tmp_path):
    db = _db(tmp_path)
    tid = _make_awaiting_task(db, "review_diff")
    r = runner.submit_gate(db, tid, "g-1", {"value": "accept"})
    assert r.ok is True
    t = state.get_task(db, tid)
    assert t.data["state"]["gates"]["g-1"]["value"] == "accept"
