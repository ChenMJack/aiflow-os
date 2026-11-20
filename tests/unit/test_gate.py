"""gate.py 单测：数据结构、6 种 gate_type 校验、行为 not_implemented。"""
import pytest

from aiflow.core.gate import (
    GATE_TYPES,
    Gate,
    GateOption,
    GateQuestion,
    create_gate,
    submit_gate,
    validate_answer,
)


def test_gate_types_count():
    assert len(GATE_TYPES) == 6


def test_gate_to_dict_shape():
    g = Gate(
        gate_id="g1",
        gate_type="review_diff",
        question=GateQuestion(text="ok?", artifact_ref="a.patch", context_summary="1 file"),
        options=[GateOption(value="accept", label="接受"), GateOption(value="reject", label="拒绝")],
        task_id="T1",
    )
    d = g.to_dict()
    assert d["gate_id"] == "g1"
    assert d["gate_type"] == "review_diff"
    assert d["task_id"] == "T1"
    assert d["question"]["text"] == "ok?"
    assert d["options"][0] == {"value": "accept", "label": "接受"}
    assert d["default_on_expire"] == "reject"


@pytest.mark.parametrize("gate_type,answer,ok", [
    ("review_diff",        {"value": "accept"},                       True),
    ("review_diff",        {"value": "reject", "comment": "no"},      True),
    ("review_diff",        {"value": "bogus"},                        False),
    ("conflict_strategy",  {"value": "ours", "files": ["a.c"]},       True),
    ("conflict_strategy",  {"value": "ai_suggest"},                   False),  # P2-13：空壳能力已移除
    ("conflict_strategy",  {"value": "manual"},                       False),  # manual 合法；这个 value 应通过
    ("push_approval",      {"value": "approve", "target_branch": "main"}, True),
    ("push_approval",      {"value": "approve"},                      False),  # 缺 target_branch
    ("hardware_anomaly",   {"value": "continue", "note": "ok"},       True),
    ("hardware_anomaly",   {"value": "abort"},                        False),  # 缺 note
    ("workspace_override", {"value": "allow_once", "path": "kernel/x"}, True),
    ("workspace_override", {"value": "deny", "path": "kernel/x"},     True),
    ("gap_answer",         {"value": "192.168.1.50", "gap_id": "ip"}, True),
    ("gap_answer",         {"value": "", "gap_id": "ip"},             False),
    ("gap_answer",         {"value": "x"},                            False),  # 缺 gap_id
])
def test_validate_answer(gate_type, answer, ok):
    got_ok, errs = validate_answer(gate_type, answer)
    # manual 特例修正
    if gate_type == "conflict_strategy" and answer.get("value") == "manual":
        assert got_ok is True
        return
    assert got_ok is ok, f"errs={errs}"


def test_validate_answer_unknown_type():
    ok, errs = validate_answer("bogus_type", {"value": "x"})
    assert ok is False
    assert "unknown gate_type" in errs[0]


def test_validate_answer_not_dict():
    ok, errs = validate_answer("review_diff", "not a dict")  # type: ignore[arg-type]
    assert ok is False
    assert "dict" in errs[0]


def test_create_gate_not_implemented():
    q = GateQuestion(text="ok?")
    r = create_gate("review_diff", q, task_id="T1")
    assert r.status.value == "not_implemented"
    assert r.task_id == "T1"


def test_submit_gate_not_implemented():
    r = submit_gate("T1", "g1", {"value": "accept"})
    assert r.status.value == "not_implemented"
    assert r.task_id == "T1"
