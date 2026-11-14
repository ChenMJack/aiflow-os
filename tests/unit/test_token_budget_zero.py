"""P1-1: 跳过路径不污染 token 累加（T-3.3 简化版，保护性）。

TESTING.md T-3.3 原文：纯规则节点（不调 LLM）返回 token_used_delta=0，不污染累加。
本测试用 generate_breakpoint_script 的"跳过"路径（无 symptom 无 hypothesis）验证：
不调 LLM 的路径不会改变 tasks.token_used。红阶段预期 PASS。
"""
from __future__ import annotations

import pytest

from aiflow.core import state
from aiflow.nodes import mcu_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "test.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


def test_skipped_llm_node_does_not_pollute_token_used(db):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    before = state.get_task(db, tid).data["token_used"]
    assert before == 0

    mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid,
        "params": {},
        "analyze": {},
        "retrieved": {},
    })

    after = state.get_task(db, tid).data["token_used"]
    assert after == before, f"跳过路径不应改变 token_used，{before} -> {after}"
