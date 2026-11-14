"""P1-1: token 预算完全接线（红阶段）。

覆盖 TESTING.md:
- T-3.1: 完整链路跑完后，tasks.token_used 等于各节点 LLM 调用 tokens_used 之和

当前实现（修复前，AUDIT R3-6 / R8 认知更新证实）：
- node_generate_breakpoint_script 返回 tokens_used 但未调 state.update_task
- node_collect_physical 返回 tokens_used 但未调 state.update_task
- node_analyze_crash / node_propose_fix 已累加（对照组）

红阶段预期：
- test_generate_breakpoint_script_accumulates_tokens: FAIL
- test_collect_physical_accumulates_tokens: FAIL
- test_two_gap_nodes_token_sum: FAIL
"""
from __future__ import annotations

import pytest

from aiflow.core import state
from aiflow.nodes import mcu_nodes, physical_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "test.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


# ---------- T-3.1a: generate_breakpoint_script 累加 tokens ----------

def test_generate_breakpoint_script_accumulates_tokens(db, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    fake = {
        "ok": True,
        "script": "connect\nhalt\nexit",
        "explanation": "check PC",
        "expected_observations": ["PC in HardFault"],
        "tokens_used": 88,
        "error": None,
    }
    monkeypatch.setattr(mcu_nodes.llm, "generate_jlink_script", lambda **kw: fake)

    mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid,
        "params": {"symptom": "死机"},
        "analyze": {"hypothesis": "空指针"},
        "retrieved": {},
    })

    used = state.get_task(db, tid).data["token_used"]
    assert used == 88, f"generate_breakpoint_script 应累加 88 tokens，实际 {used}"


# ---------- T-3.1b: collect_physical 累加 tokens ----------

def test_collect_physical_accumulates_tokens(db, tmp_path, monkeypatch):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    img = tmp_path / "fake.png"
    img.write_bytes(b"fake")

    fake = {
        "ok": True,
        "observation": "波形平直",
        "interpretation": "电源未上电",
        "evidence_quality": "conclusive",
        "next_steps": [],
        "tokens_used": 120,
        "raw": "{}",
        "error": None,
    }
    monkeypatch.setattr(physical_nodes, "analyze_image", lambda *a, **kw: fake)

    physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "verify": {"ok": False, "accepted_by_human": True},
        "gates": {"g-physical": {
            "value": "accept",
            "image_path": str(img),
            "question": "波形正常吗？",
        }},
        "analyze": {"hypothesis": "电源问题"},
    })

    used = state.get_task(db, tid).data["token_used"]
    assert used == 120, f"collect_physical 应累加 120 tokens，实际 {used}"


# ---------- T-3.1c: 两个缺口节点的 token 总和 ----------

def test_two_gap_nodes_token_sum(db, tmp_path, monkeypatch):
    """generate_breakpoint_script (88) + collect_physical (120) = 208。

    当前实现两节点都不累加，token_used 应为 0，断言 fail。
    """
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]

    fake_jlink = {
        "ok": True, "script": "x", "explanation": "y",
        "expected_observations": [], "tokens_used": 88, "error": None,
    }
    monkeypatch.setattr(mcu_nodes.llm, "generate_jlink_script", lambda **kw: fake_jlink)
    mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid,
        "params": {"symptom": "s"}, "analyze": {"hypothesis": "H"}, "retrieved": {},
    })

    img = tmp_path / "fake.png"
    img.write_bytes(b"x")
    fake_vision = {
        "ok": True, "observation": "o", "interpretation": "i",
        "evidence_quality": "conclusive", "next_steps": [],
        "tokens_used": 120, "raw": "{}", "error": None,
    }
    monkeypatch.setattr(physical_nodes, "analyze_image", lambda *a, **kw: fake_vision)
    physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "verify": {"ok": False, "accepted_by_human": True},
        "gates": {"g-physical": {"value": "accept", "image_path": str(img)}},
        "analyze": {"hypothesis": "H"},
    })

    used = state.get_task(db, tid).data["token_used"]
    assert used == 208, f"两个缺口节点合计应累加 208 tokens，实际 {used}"
