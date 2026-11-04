"""debug_crash 图节点单测：mock 日志拉取，验证 artifact 写入与 state 更新。"""
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core import state
from aiflow.graphs import debug_crash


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


@patch("aiflow.graphs.debug_crash.service_logs")
def test_collect_evidence_writes_artifact(mock_logs, db, profile_file):
    from aiflow.core.result import make_success
    mock_logs.return_value = make_success("service_logs", data={"logs": "line1\nline2\nline3"})

    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    st = {"db_path": db, "task_id": tid, "params": {"profile": profile_file, "service": "sshd"}}

    delta = debug_crash.node_collect_evidence(st)

    assert "collect" in delta
    assert delta["collect"]["line_count"] == 3
    assert Path(delta["collect"]["log_path"]).exists()
    assert "line1" in Path(delta["collect"]["log_path"]).read_text()

    # artifact 已入库
    r = state.list_artifacts(db, tid)
    assert r.data["count"] == 1
    assert r.data["artifacts"][0]["node"] == "collect_evidence"


def test_review_gate_carries_artifact_ref():
    delta = debug_crash.node_review_gate({
        "collect": {"log_path": "/tmp/log.txt", "line_count": 5, "service": "ssh", "tool_ok": True}
    })
    assert delta["review"]["gate_type"] == "review_diff"
    assert delta["review"]["question"]["artifact_ref"] == "/tmp/log.txt"
    assert delta["review"]["options"][0]["value"] == "accept"


def test_verify_returns_ok():
    delta = debug_crash.node_verify({"task_id": "T1"})
    assert delta["verify"]["ok"] is True
    assert "T1" in delta["verify"]["summary"]
