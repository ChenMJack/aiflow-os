"""runner 接 engine 与 token_budget 刹车的测试（阶段 9 切片 7）。"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from aiflow.core import runner, state
from aiflow.core.workflow_engine import discover_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True)
    state.init_db(str(p))
    return str(p)


@pytest.fixture
def local_log(tmp_path):
    p = tmp_path / "crash.log"
    p.write_text("segfault at 0x0\nline2\nline3\n", encoding="utf-8")
    return str(p)


# ---------- _resolve_workflow 回退顺序 ----------

def test_resolve_prefers_workflows_dict():
    assert runner._resolve_workflow("debug_crash") is runner._WORKFLOWS["debug_crash"]
    assert runner._resolve_workflow("git_merge") is runner._WORKFLOWS["git_merge"]


def test_resolve_unknown_returns_none():
    assert runner._resolve_workflow("no_such_workflow_zzz") is None


def test_resolve_qt_goes_to_engine():
    discover_nodes()
    wf = runner._resolve_workflow("qt_debug_crash")
    assert wf is not None
    assert len(wf) == 12
    assert wf[0][0] == "collect_evidence"


# ---------- qt 工作流经 runner 跑到 gate ----------

def test_qt_workflow_via_runner_stops_at_review_diff(db, local_log):
    discover_nodes()
    with patch("aiflow.core.llm.analyze_crash_logs") as mock_llm:
        mock_llm.return_value = {
            "ok": True, "model": "m", "hypothesis": "null deref",
            "suspected_causes": [], "next_steps": [], "tokens_used": 10,
            "raw": "{}", "error": None,
        }
        tid = state.create_task(
            db, "qt_debug_crash", "p",
            params={"local_log_path": local_log, "symptom": "segfault"},
        ).data["task_id"]
        out = runner.run_workflow_sync(db, tid, "qt_debug_crash")

    assert out["status"] == "awaiting_input"
    assert out["current_node"] == "review_diff"
    assert out["pending_gate"]["gate_id"] == "g-review-diff"
    # 骨架节点已透传
    t = state.get_task(db, tid)
    assert "locate" in t.data["state"].get("not_implemented_steps", [])


# ---------- token_budget 刹车 ----------

def test_token_budget_gate_triggered(db, monkeypatch):
    def n1(st):
        state.update_task(db, st["task_id"], token_used_delta=100)
        return {}

    def n2(st):
        return {}

    monkeypatch.setitem(runner._WORKFLOWS, "budget_fake", [("n1", n1), ("n2", n2)])
    tid = state.create_task(
        db, "budget_fake", "p", params={"token_budget": 50},
    ).data["task_id"]

    out = runner.run_workflow_sync(db, tid, "budget_fake")
    assert out["status"] == "awaiting_input"
    assert out["current_node"] == "token_budget"
    assert out["pending_gate"]["gate_id"] == "g-token-budget"
    assert "100" in out["pending_gate"]["question"]["text"]
    assert "50" in out["pending_gate"]["question"]["text"]


def test_token_budget_gate_accept_resumes(db, monkeypatch):
    def n1(st):
        state.update_task(db, st["task_id"], token_used_delta=100)
        return {}

    def n2(st):
        return {"final": True}

    monkeypatch.setitem(runner._WORKFLOWS, "budget_fake2", [("n1", n1), ("n2", n2)])
    tid = state.create_task(
        db, "budget_fake2", "p", params={"token_budget": 50},
    ).data["task_id"]

    out1 = runner.run_workflow_sync(db, tid, "budget_fake2")
    assert out1["status"] == "awaiting_input"

    # 模拟 accept：写 gate 答案并清 pending
    merged = runner._load_merged_state(db, tid)
    merged["gates"]["g-token-budget"] = {"value": "accept"}
    merged["_pending_gate"] = None
    runner._save_merged_state(db, tid, merged)
    state.update_task(db, tid, status="running")

    out2 = runner.run_workflow_sync(db, tid, "budget_fake2")
    assert out2["status"] == "succeeded"


def test_token_budget_not_triggered_under_budget(db, monkeypatch):
    def n1(st):
        state.update_task(db, st["task_id"], token_used_delta=10)
        return {}

    monkeypatch.setitem(runner._WORKFLOWS, "budget_ok", [("n1", n1)])
    tid = state.create_task(
        db, "budget_ok", "p", params={"token_budget": 50},
    ).data["task_id"]

    out = runner.run_workflow_sync(db, tid, "budget_ok")
    assert out["status"] == "succeeded"


def test_token_budget_invalid_value_falls_back_to_default(db, monkeypatch):
    def n1(st):
        state.update_task(db, st["task_id"], token_used_delta=10)
        return {}

    monkeypatch.setitem(runner._WORKFLOWS, "budget_bad", [("n1", n1)])
    tid = state.create_task(
        db, "budget_bad", "p", params={"token_budget": "not-a-number"},
    ).data["task_id"]

    out = runner.run_workflow_sync(db, tid, "budget_bad")
    assert out["status"] == "succeeded"
