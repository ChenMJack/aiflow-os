"""T-5.35（S4）：local_log_path 回放时不得触发 live evidence 源。

离线回放只应分析给定日志；analyze_crash 的证据矩阵不能再去 attach gdb /
拉 journalctl。修复：params.local_log_path 存在时 requests=[]。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import state
from aiflow.nodes import debug_crash_nodes


def test_local_log_path_skips_select_evidence(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    state.init_db(db_path)
    tid = state.create_task(db_path, "qt_debug_crash", "D8013").data["task_id"]

    log = tmp_path / "journal.log"
    log.write_text(
        "main_application.service: State 'stop-sigterm' timed out. Killing.\n",
        encoding="utf-8",
    )

    def _boom(*args, **kwargs):
        raise AssertionError("select_evidence must not run for local_log_path replay")

    monkeypatch.setattr("aiflow.core.evidence.select_evidence", _boom)
    monkeypatch.setattr(
        "aiflow.core.llm.classify_symptom",
        lambda ptype, symptom: {"ok": False, "error": "skipped in test"},
    )
    monkeypatch.setattr(
        debug_crash_nodes.llm,
        "analyze_crash_logs",
        lambda *a, **k: {
            "ok": True,
            "tokens_used": 1,
            "hypothesis": "test hypothesis",
            "suspected_causes": [],
            "next_steps": [],
        },
    )

    delta = debug_crash_nodes.node_analyze_crash({
        "db_path": db_path,
        "task_id": tid,
        "params": {
            "profile": str(tmp_path / "profile.yaml"),
            "symptom": "stop-sigterm timeout",
            "local_log_path": str(log),
        },
        "collect": {"log_path": str(log)},
    })

    analysis = delta["analyze"]
    assert analysis["ok"] is True
    assert analysis["evidence_package"]["sources"] == []
    assert any("local_log_path" in w for w in analysis["warnings"])
    assert Path(db_path).exists()