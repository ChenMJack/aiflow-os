"""P2-10（AN）：analyze_crash 必须把物理证据作为独立参数传给 LLM。

位置：tests/unit/test_debug_crash_evidence.py —— 验证 evidence 不拼进 symptom，
而是通过 analyze_crash_logs(..., evidence=...) 单独传递。
依赖：pytest、tmp_path、aiflow.core.state、debug_crash_nodes。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from aiflow.core import evidence as evidence_mod
from aiflow.core import llm, state
from aiflow.nodes import debug_crash_nodes as dcn


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


def test_analyze_crash_passes_evidence_separately(db, tmp_path, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    log = tmp_path / "run.log"
    log.write_text("boot ok\n", encoding="utf-8")

    monkeypatch.setattr(
        evidence_mod,
        "select_evidence",
        lambda *args, **kwargs: [SimpleNamespace(source="jlink")],
    )
    monkeypatch.setattr(
        dcn,
        "_collect_one_evidence",
        lambda req, profile_path, state_dict: (
            {"source": "jlink", "ok": True, "raw": "PC=0x08001234"}, ""
        ),
    )

    captured: dict = {}

    def fake_analyze(logs_text, symptom="", redact_config=None, evidence=""):
        captured.update({"logs": logs_text, "symptom": symptom, "evidence": evidence})
        return {
            "ok": False,
            "hypothesis": "",
            "suspected_causes": [],
            "next_steps": [],
            "tokens_used": 0,
            "error": "stop",
        }

    monkeypatch.setattr(llm, "analyze_crash_logs", fake_analyze)

    dcn.node_analyze_crash({
        "db_path": db,
        "task_id": tid,
        "params": {"symptom": ""},
        "collect": {"log_path": str(log)},
    })

    assert "PC=0x08001234" in captured["evidence"]
    assert "PC=0x08001234" not in captured["symptom"]
    assert captured["logs"] == "boot ok\n"