"""P1-9 gate_type 语义化测试：collect_physical / user_execute_script 用 gap_answer。

红阶段预期：T-P1-9-1/2 因 gate_type 仍是 review_diff 失败；T-P1-9-3~6 保护性通过
（gap_answer schema 已实现，证明 skip 在 gap_answer 下合法，改完后 P1-8 的 skip bug 自动修）。

绿阶段修法：
- physical_nodes.py collect_physical 的 gate_type: review_diff -> gap_answer
- mcu_nodes.py user_execute_script 的 gate_type: review_diff -> gap_answer
- 两个节点的 gate question 文本补 gap_id 字段说明
- 节点 answer 处理逻辑容忍 gap_id（多余字段忽略）

依据：ARCHITECTURE.md §3 原则 7（保留类型定义，修节点层使用）+ README §5.5（6 种 gate_type 含 gap_answer）
"""
from __future__ import annotations

from aiflow.core.gate import validate_answer
from aiflow.nodes import mcu_nodes, physical_nodes


# ---------- T-P1-9-1: collect_physical 首次调用返回 gap_answer gate ----------

def test_collect_physical_gate_type_is_gap_answer():
    delta = physical_nodes.node_collect_physical({
        "gates": {},
        "analyze": {},
    })
    assert "_gate" in delta, f"collect_physical 应返回 _gate，实际 delta={delta}"
    assert delta["_gate"]["gate_type"] == "gap_answer", (
        f"collect_physical 的 gate_type 应为 gap_answer（P1-9），"
        f"实际 {delta['_gate']['gate_type']!r}"
    )


# ---------- T-P1-9-2: user_execute_script 首次调用返回 gap_answer gate ----------

def test_user_execute_script_gate_type_is_gap_answer():
    delta = mcu_nodes.node_user_execute_script({
        "gates": {},
        "breakpoint_script": {
            "ok": True,
            "path": "x.jlink",
            "script": "halt\nregs\n",
            "expected_observations": [],
        },
        "params": {},  # 无 profile，跳过自动执行
    })
    assert "_gate" in delta, f"user_execute_script 应返回 _gate，实际 delta={delta}"
    assert delta["_gate"]["gate_type"] == "gap_answer", (
        f"user_execute_script 的 gate_type 应为 gap_answer（P1-9），"
        f"实际 {delta['_gate']['gate_type']!r}"
    )


# ---------- T-P1-9-3: gap_answer 下 skip 合法（保护性，修 P1-8 引入的 bug） ----------

def test_gap_answer_accepts_skip_value():
    """collect_physical 的 skip 语义在 gap_answer 下合法。

    P1-8 后 review_diff 的 _ALLOWED_VALUES 不含 skip，
    导致 collect_physical 提交 {"value": "skip"} 被拒（回归 bug）。
    改 gap_answer 后 skip 恢复合法。
    """
    ok, errs = validate_answer("gap_answer", {"value": "skip", "gap_id": "g-physical"})
    assert ok is True, f"gap_answer 下 skip 应合法，实际 errs={errs}"


# ---------- T-P1-9-4: gap_answer 下 accept + image_path 合法 ----------

def test_gap_answer_accepts_accept_with_image_path():
    ok, errs = validate_answer(
        "gap_answer",
        {"value": "accept", "image_path": "/tmp/x.png",
         "question": "？", "gap_id": "g-physical"},
    )
    assert ok is True, f"gap_answer 下 accept+image_path 应合法，实际 errs={errs}"


# ---------- T-P1-9-5: gap_answer 下 accept + output 合法 ----------

def test_gap_answer_accepts_accept_with_output():
    ok, errs = validate_answer(
        "gap_answer",
        {"value": "accept", "output": "halt\nregs", "gap_id": "g-jlink-exec"},
    )
    assert ok is True, f"gap_answer 下 accept+output 应合法，实际 errs={errs}"


# ---------- T-P1-9-6: gap_answer 缺 gap_id 被拒（契约执行，不是放飞） ----------

def test_gap_answer_rejects_missing_gap_id():
    ok, errs = validate_answer("gap_answer", {"value": "skip"})
    assert ok is False, "gap_answer 缺 gap_id 应被拒"
    assert any("gap_id" in e for e in errs)
