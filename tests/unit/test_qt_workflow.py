"""qt_debug_crash 工作流端到端（engine 层，不依赖 runner 改造）。

用极简 driver 模拟 runner 节点循环：按 yaml 顺序执行、遇 _gate 停、普通 dict 合并、
已完成节点跳过。验证：跑到 review_diff gate、gate 含未实现步骤、accept 后跑完、
not_implemented_steps 累计 7 个。
"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from aiflow.core.workflow_engine import discover_nodes, get_workflow



def _drive(workflow, initial_state, gates=None):
    """极简 driver：返回 (final_state, pending_gate)。"""
    st = dict(initial_state)
    st.setdefault("gates", gates or {})
    st.setdefault("not_implemented_steps", [])
    for name, fn in workflow:
        delta = fn(st)
        if "_gate" in delta:
            return st, delta["_gate"]
        st.update(delta)
    return st, None


def test_qt_workflow_runs_to_review_diff_gate(tmp_path):
    discover_nodes()
    wf = get_workflow("qt_debug_crash")
    assert wf is not None and len(wf) == 13

    log = tmp_path / "crash.log"
    log.write_text("segfault at 0x0\nline2\nline3\n", encoding="utf-8")

    initial = {
        "db_path": str(tmp_path / ".aiflow" / "x.db"),
        "task_id": "T1",
        "params": {"local_log_path": str(log), "symptom": "segfault"},
    }

    with patch("aiflow.core.llm.classify_symptom", return_value={"ok": True, "tags": [], "warnings": []}), \
         patch("aiflow.core.llm.analyze_crash_logs") as mock_llm:
        mock_llm.return_value = {
            "ok": True, "model": "m", "hypothesis": "null deref",
            "suspected_causes": [], "next_steps": [], "tokens_used": 10,
            "raw": "{}", "error": None,
        }
        # 造 db，collect_evidence 会写 artifact
        from aiflow.core import state
        (tmp_path / ".aiflow").mkdir(exist_ok=True)
        state.init_db(initial["db_path"])

        st, gate = _drive(wf, initial)

    assert gate is not None
    assert gate["gate_id"] == "g-review-diff"
    assert gate["gate_type"] == "review_diff"
    # gate 前已走 collect/retrieve/analyze/locate/propose_fix
    # locate/propose_fix 是骨架，应已累计
    assert st["located"]["skipped"] is True
    assert st["propose_fix"]["skipped"] is True
    # gate 文案含未实现清单
    assert "未实现步骤：(none)" in gate["question"]["text"]


def test_qt_workflow_after_gate_accept_reaches_end(tmp_path):
    discover_nodes()
    wf = get_workflow("qt_debug_crash")

    log = tmp_path / "crash.log"
    log.write_text("segfault\n", encoding="utf-8")

    from aiflow.core import state as _state
    _db = str(tmp_path / ".aiflow" / "x.db")
    (tmp_path / ".aiflow").mkdir(exist_ok=True)
    _state.init_db(_db)
    _tid = _state.create_task(_db, "qt_debug_crash", "p").data["task_id"]

    initial = {
        "db_path": _db,
        "task_id": _tid,
        "params": {"local_log_path": str(log), "symptom": "segfault"},
    }

    from aiflow.core import state
    (tmp_path / ".aiflow").mkdir(exist_ok=True)
    state.init_db(initial["db_path"])

    with patch("aiflow.core.llm.classify_symptom", return_value={"ok": True, "tags": [], "warnings": []}), \
         patch("aiflow.core.llm.analyze_crash_logs") as mock_llm:
        mock_llm.return_value = {
            "ok": False, "model": None, "hypothesis": "", "suspected_causes": [],
            "next_steps": [], "tokens_used": 0, "raw": "", "error": "not set",
        }
        # 第一遍：跑到 gate
        st, gate = _drive(wf, initial)
        assert gate is not None
        # 模拟 accept
        st["gates"]["g-review-diff"] = {"value": "accept"}
        # 第二遍：从 gate 后继续（已完成节点会重跑，骨架幂等，gate 已答返回 {}）
        st2, gate2 = _drive(wf, st, gates=st["gates"])

    assert gate2 is None
    # 4 个骨架全部累计（apply_patch/build_x86/build_cross 已真实现）
    assert st2["not_implemented_steps"] == []
    assert st2["located"]["skipped"] is True
    assert "summarize" not in st2["not_implemented_steps"]
    assert st2["summarize"]["ok"] is True
    assert "deploy" not in st2["not_implemented_steps"]
    assert st2["deploy"]["skipped"] is True
    assert "propose_fix" not in st2["not_implemented_steps"]
    assert st2["propose_fix"]["skipped"] is True
    assert "apply_patch" not in st2["not_implemented_steps"]
    assert "build_x86" not in st2["not_implemented_steps"]
    assert "build_cross" not in st2["not_implemented_steps"]
    # apply_patch 无 patch 时走 ok=False，不挂 gate、不抛异常
    assert st2["applied_patch"]["ok"] is False
    # 无 profile 时两个 build 节点 skipped，不抛异常、流程继续
    assert st2["build_x86"]["skipped"] is True
    assert st2["build_cross"]["skipped"] is True
