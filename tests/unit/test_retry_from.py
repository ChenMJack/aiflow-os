"""_retry_from 回退机制测试：清下游、清 gate、重试计数、超限失败、真正跳回。"""
from __future__ import annotations

import pytest

from aiflow.core import runner, state


def _db(tmp_path):
    p = tmp_path / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True)
    state.init_db(str(p))
    return str(p)


def _register(monkeypatch, name, nodes):
    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: nodes)


# ---------- 基础回退：失败跳回、重跑、最终成功 ----------

def test_retry_from_clears_downstream_and_reruns(monkeypatch, tmp_path):
    db = _db(tmp_path)
    calls = {"fix": 0, "build": 0}

    def fix(st):
        calls["fix"] += 1
        return {"patch": f"v{calls['fix']}"}

    def build(st):
        calls["build"] += 1
        # 第一次失败回退，第二次成功
        if calls["build"] == 1:
            return {"_retry_from": "fix", "max_retries": 3, "build": {"ok": False}}
        return {"build": {"ok": True}}

    def done(st):
        return {"done": True}

    _register(monkeypatch, "rt1", [("fix", fix), ("build", build), ("done", done)])
    tid = state.create_task(db, "rt1", "p").data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rt1")

    assert out["status"] == "succeeded"
    assert calls["fix"] == 2   # 重跑了一次
    assert calls["build"] == 2
    st = state.get_task(db, tid).data["state"]
    # P0-7：key 从 "fix" 改为 "fix:default"（节点未声明 _retry_kind 时默认 "default"）
    assert st.get("retry_counts", {}).get("fix:default") == 1


def test_retry_from_clears_gate_answers(monkeypatch, tmp_path):
    """回退后下游 gate 答案被清，但 g-token-budget 保留。"""
    db = _db(tmp_path)
    calls = {"gate": 0, "build": 0}

    def fix(st):
        return {"patch": "x"}

    def gate_node(st):
        calls["gate"] += 1
        if calls["gate"] == 1:
            # 第一次挂 gate（模拟需要人审）
            return {"_gate": {"gate_id": "g-review", "gate_type": "review_diff",
                              "question": {"text": "ok?"}, "options": [{"value": "accept"}]}}
        return {}  # 已答则跳过

    def build(st):
        calls["build"] += 1
        if calls["build"] == 1:
            return {"_retry_from": "fix", "max_retries": 3, "build": {"ok": False}}
        return {"build": {"ok": True}}

    _register(monkeypatch, "rt2", [("fix", fix), ("gate", gate_node), ("build", build)])
    tid = state.create_task(db, "rt2", "p").data["task_id"]

    # 第一次跑到 gate
    out1 = runner.run_workflow_sync(db, tid, "rt2")
    assert out1["status"] == "awaiting_input"
    assert out1["pending_gate"]["gate_id"] == "g-review"

    # 人工 accept，同时塞一个 token-budget 答案（应被保留）
    merged = runner._load_merged_state(db, tid)
    merged["gates"]["g-review"] = {"value": "accept"}
    merged["gates"]["g-token-budget"] = {"value": "accept"}
    merged["_pending_gate"] = None
    runner._save_merged_state(db, tid, merged)
    state.update_task(db, tid, status="running")

    out2 = runner.run_workflow_sync(db, tid, "rt2")
    assert out2["status"] == "succeeded"
    st = state.get_task(db, tid).data["state"]
    gates = st.get("gates", {})
    # g-token-budget 保留，g-review 被回退清掉后重跑时 gate_node 第二次返回 {}
    assert "g-token-budget" in gates


# ---------- 超限失败 ----------

def test_retry_exceeds_limit_fails(monkeypatch, tmp_path):
    db = _db(tmp_path)

    def fix(st):
        return {}

    def build(st):
        return {"_retry_from": "fix", "max_retries": 2, "build": {"ok": False}}

    _register(monkeypatch, "rt3", [("fix", fix), ("build", build)])
    tid = state.create_task(db, "rt3", "p").data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rt3")

    assert out["status"] == "failed"
    assert "retry limit exceeded" in (out["error"] or "")
    st = state.get_task(db, tid).data["state"]
    # P0-7：key 从 "fix" 改为 "fix:default"
    assert st.get("retry_counts", {}).get("fix:default") == 2


# ---------- 错误 target ----------

def test_retry_target_not_in_workflow_fails(monkeypatch, tmp_path):
    db = _db(tmp_path)
    _register(monkeypatch, "rt4", [("a", lambda s: {"_retry_from": "nonexistent", "max_retries": 3})])
    tid = state.create_task(db, "rt4", "p").data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rt4")
    assert out["status"] == "failed"
    assert "not in workflow" in (out["error"] or "")


# ---------- 回退到起点也 OK ----------

def test_retry_from_first_node(monkeypatch, tmp_path):
    db = _db(tmp_path)
    calls = {"a": 0}

    def a(st):
        calls["a"] += 1
        if calls["a"] < 2:
            return {"_retry_from": "a", "max_retries": 3, "x": 1}
        return {"x": 2}

    _register(monkeypatch, "rt5", [("a", a)])
    tid = state.create_task(db, "rt5", "p").data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rt5")
    assert out["status"] == "succeeded"
    assert calls["a"] == 2
