"""summarize 节点 + qt 摘要函数测试：写 artifact、无 db 报错、结构化摘要各字段。"""
from __future__ import annotations

import yaml

from aiflow.core import state
from aiflow.core.summary import _state_summary_qt_debug_crash
from aiflow.nodes import qt_debug_nodes as qn


def _db(tmp_path):
    p = tmp_path / "proj" / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    state.init_db(str(p))
    tid = state.create_task(str(p), "qt_debug_crash", "p").data["task_id"]
    return str(p), tid


# ---------- 节点 ----------

def test_summarize_no_db_returns_not_ok():
    out = qn.node_summarize({})
    assert out["summarize"]["ok"] is False


def test_summarize_writes_artifact(tmp_path):
    db, tid = _db(tmp_path)
    out = qn.node_summarize({"db_path": db, "task_id": tid})
    s = out["summarize"]
    assert s["ok"] is True
    assert s["bytes"] > 0
    from pathlib import Path
    assert Path(s["artifact"]).exists()
    assert Path(s["artifact"]).name == "summary.md"


def test_summarize_missing_task_returns_not_ok(tmp_path):
    db, _ = _db(tmp_path)
    out = qn.node_summarize({"db_path": db, "task_id": "nonexistent"})
    assert out["summarize"]["ok"] is False


# ---------- qt 摘要函数 ----------

def test_qt_summary_retrieved_and_analyze():
    lines = _state_summary_qt_debug_crash({
        "retrieved": {"ok": True, "count": 7},
        "analyze": {"hypothesis": "null deref", "tokens_used": 120},
    })
    text = "\n".join(lines)
    assert "检索代码片段: 7" in text
    assert "null deref" in text
    assert "120" in text


def test_qt_summary_patch_and_apply():
    lines = _state_summary_qt_debug_crash({
        "patch": "x" * 100,
        "propose_fix": {"artifact": "/tmp/a.patch"},
        "applied_patch": {"ok": True, "files": ["a.c", "b.h"]},
    })
    text = "\n".join(lines)
    assert "生成 patch: 100 字符" in text
    assert "a.c, b.h" in text


def test_qt_summary_build_and_deploy_states():
    lines = _state_summary_qt_debug_crash({
        "build_x86": {"ok": False, "skipped": True, "reason": "no build.native"},
        "build_cross": {"ok": True},
        "deploy": {"ok": True},
    })
    text = "\n".join(lines)
    assert "x86 构建: skipped" in text
    assert "交叉构建: 成功" in text
    assert "部署: 成功" in text


def test_qt_summary_verify_states():
    ok_lines = _state_summary_qt_debug_crash({"verify": {"ok": True, "crash_hits": 0}})
    assert "验证: 通过" in "\n".join(ok_lines)

    human_lines = _state_summary_qt_debug_crash({"verify": {"ok": False, "accepted_by_human": True}})
    assert "人工放行" in "\n".join(human_lines)

    fail_lines = _state_summary_qt_debug_crash({"verify": {"ok": False, "crash_hits": 3, "soft_hits": 2}})
    assert "未通过" in "\n".join(fail_lines)


def test_qt_summary_not_implemented_and_empty():
    lines = _state_summary_qt_debug_crash({"not_implemented_steps": ["locate"]})
    assert "未实现步骤: locate" in "\n".join(lines)

    assert _state_summary_qt_debug_crash({}) == ["- (无结构化状态)"]


def test_qt_summarizer_registered():
    from aiflow.core.summary import _STATE_SUMMARIZERS
    assert _STATE_SUMMARIZERS["qt_debug_crash"] is _state_summary_qt_debug_crash
