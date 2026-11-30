"""P2-2：任务摘要渲染器由 workflow YAML 声明，核心不按 workflow 名硬编码。

位置：tests/unit/test_summary_externalized.py —— 验证 summary.py 通过
workflow YAML 的 `summary` 字段选择渲染器，未知名称回退 generic。
依赖：pytest、tmp_path、aiflow.core.state/summary/workflow_engine。
"""
from __future__ import annotations

import pytest

from aiflow.core import state, summary, workflow_engine


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


def test_workflows_declare_summary_renderer():
    expected = {
        "mcu_debug_crash": "debug_crash",
        "qt_debug_crash": "qt_debug_crash",
        "c_qmake_debug_crash": "qt_debug_crash",  # 复用同一渲染器
        "git_merge": "git_merge",
    }
    for name, key in expected.items():
        data = workflow_engine.load_workflow_yaml(name)
        assert data.get("summary") == key, f"{name}.summary 应为 {key}"


def test_summary_renderer_selected_from_workflow_yaml(db, monkeypatch):
    """任意 workflow 名只要 YAML 声明 summary，就用声明的渲染器；Python 无需认识该名字。"""
    monkeypatch.setattr(
        workflow_engine,
        "load_workflow_yaml",
        lambda name, search_dir=None: {"summary": "debug_crash"},
    )
    tid = state.create_task(db, "weird_workflow", "p").data["task_id"]
    state.update_task(
        db, tid,
        state={
            "collect": {"service": "main_application", "line_count": 7},
            "analyze": {"rule_hits": 2},
        },
    )
    text = summary.generate_summary(db, tid)
    assert text is not None
    assert "日志来源: main_application" in text
    assert "日志行数: 7" in text
    assert "规则命中: 2 处" in text


def test_unknown_summary_key_falls_back_to_generic(db, monkeypatch):
    monkeypatch.setattr(
        workflow_engine,
        "load_workflow_yaml",
        lambda name, search_dir=None: {"summary": "no-such-renderer"},
    )
    tid = state.create_task(db, "weird_workflow", "p").data["task_id"]
    text = summary.generate_summary(db, tid)
    assert text is not None
    assert "(无结构化状态)" in text or "状态键:" in text