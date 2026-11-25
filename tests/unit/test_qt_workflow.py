"""qt_debug_crash 证据工作流（CC 负责分析/修复）。

验证：workflow 只含确定性证据节点；不调 LLM；无 gate；规则分析 + summary 产出。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import state
from aiflow.core.workflow_engine import discover_nodes, get_workflow

EXPECTED = ["collect_evidence", "retrieve_context", "analyze_crash", "locate", "summarize"]


def _drive(workflow, initial_state):
    st = dict(initial_state)
    st.setdefault("gates", {})
    st.setdefault("not_implemented_steps", [])
    for name, fn in workflow:
        delta = fn(st)
        if "_gate" in delta:
            return st, delta["_gate"]
        st.update(delta)
    return st, None


def test_qt_workflow_is_evidence_only():
    discover_nodes()
    wf = get_workflow("qt_debug_crash")
    assert wf is not None
    assert [name for name, _ in wf] == EXPECTED
    assert "propose_fix" not in EXPECTED
    assert "collect_physical" not in EXPECTED


def test_qt_workflow_runs_rule_analysis_to_summary(tmp_path):
    discover_nodes()
    wf = get_workflow("qt_debug_crash")

    db = str(tmp_path / ".aiflow" / "x.db")
    (tmp_path / ".aiflow").mkdir(exist_ok=True)
    state.init_db(db)
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    log = tmp_path / "crash.log"
    log.write_text("segfault at 0x0\nline2\nline3\n", encoding="utf-8")

    st, gate = _drive(wf, {
        "db_path": db,
        "task_id": tid,
        "params": {"local_log_path": str(log), "symptom": "segfault"},
    })

    assert gate is None
    assert st["analyze"]["ok"] is True
    assert st["analyze"]["rule_hits"] >= 1
    assert "llm_ok" not in st["analyze"]
    assert st["summarize"]["ok"] is True
    assert Path(st["summarize"]["artifact"]).exists()
