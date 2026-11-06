"""debug_crash 图节点单测：新 gate 协议。"""
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core import state
from aiflow.nodes import debug_crash_nodes as debug_crash


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


@pytest.fixture
def profile_file(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: gtest
  root: .
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    return str(p)


def _write_log(tmp_path, content):
    log = tmp_path / "test.log"
    log.write_text(content, encoding="utf-8")
    return str(log)


@patch("aiflow.nodes.debug_crash_nodes.service_logs")
def test_collect_evidence_writes_artifact(mock_logs, db, profile_file):
    from aiflow.core.result import make_success
    mock_logs.return_value = make_success(
        "service_logs", data={"logs": "line1\nline2\nline3"},
    )
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    st = {"db_path": db, "task_id": tid,
          "params": {"profile": profile_file, "service": "sshd"}}
    delta = debug_crash.node_collect_evidence(st)
    assert delta["collect"]["line_count"] == 3
    assert Path(delta["collect"]["log_path"]).exists()


@patch("aiflow.core.llm.analyze_crash_logs")
def test_analyze_with_llm_mock(mock_llm, db, tmp_path):
    mock_llm.return_value = {
        "ok": True, "model": "deepseek-chat",
        "hypothesis": "Segfault caused by null pointer",
        "suspected_causes": ["null deref"],
        "next_steps": ["check line 42"],
        "tokens_used": 150, "raw": "{}", "error": None,
    }
    log = _write_log(tmp_path, "line a\nsegfault at 0x0\nline c\n")
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    delta = debug_crash.node_analyze_crash({
        "db_path": db, "task_id": tid, "params": {},
        "collect": {"log_path": log},
    })
    a = delta["analyze"]
    assert a["rule_hits"] == 1
    assert a["llm_ok"] is True
    assert a["hypothesis"] == "Segfault caused by null pointer"
    assert a["tokens_used"] == 150
    assert state.get_task(db, tid).data["token_used"] == 150


@patch("aiflow.core.llm.analyze_crash_logs")
def test_analyze_llm_not_configured(mock_llm, db, tmp_path):
    mock_llm.return_value = {
        "ok": False, "model": None, "hypothesis": "",
        "suspected_causes": [], "next_steps": [],
        "tokens_used": 0, "raw": "", "error": "not set",
    }
    log = _write_log(tmp_path, "all good\n")
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    delta = debug_crash.node_analyze_crash({
        "db_path": db, "task_id": tid, "params": {},
        "collect": {"log_path": log},
    })
    assert delta["analyze"]["llm_ok"] is False


def test_review_gate_returns_pending_gate():
    delta = debug_crash.node_review_gate({
        "collect": {"log_path": "/tmp/x.log", "line_count": 5, "service": "ssh", "tool_ok": True},
        "analyze": {"rule_hits": 1, "llm_ok": True, "hypothesis": "null pointer",
                    "tokens_used": 100, "pattern_types": ["segfault"]},
        "gates": {},
    })
    assert "_gate" in delta
    g = delta["_gate"]
    assert g["gate_id"] == "g-review"
    assert g["gate_type"] == "review_diff"
    assert "null pointer" in g["question"]["text"]


def test_review_gate_skips_when_already_answered():
    delta = debug_crash.node_review_gate({
        "collect": {"log_path": "/tmp/x.log", "line_count": 5, "service": "ssh", "tool_ok": True},
        "analyze": {"rule_hits": 1, "llm_ok": True, "hypothesis": "x", "tokens_used": 100},
        "gates": {"g-review": {"value": "accept"}},
    })
    assert delta == {}


def test_verify_returns_ok():
    delta = debug_crash.node_verify({
        "task_id": "T1", "analyze": {"hypothesis": "null pointer"},
    })
    assert delta["verify"]["ok"] is True
    assert "null pointer" in delta["verify"]["summary"]
