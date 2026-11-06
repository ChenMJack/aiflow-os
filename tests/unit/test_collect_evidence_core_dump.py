"""测试 collect_evidence 的 core dump 分支行为。"""
from pathlib import Path
from unittest.mock import patch
import pytest

from aiflow.core import state
from aiflow.core.result import make_success, make_failure
from aiflow.nodes import debug_crash_nodes as dn


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "test.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


@pytest.fixture
def profile(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: t
  type: linux-arm
  root: .
  executable: /opt/app/bin/dashboard
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
telemetry:
  - type: service_logs
    service: app
""", encoding="utf-8")
    return str(p)


def test_core_dump_not_requested_skips(db, profile):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": "line1\n"})):
        delta = dn.node_collect_evidence({
            "db_path": db, "task_id": tid,
            "params": {"profile": profile},
        })
    cd_info = delta["collect"]["core_dump"]
    assert cd_info["requested"] is False
    assert cd_info["ok"] is False


def test_core_dump_requested_but_no_core_file(db, profile):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    fake_info = make_success("core_dump_info", data={
        "ulimit_c": "unlimited",
        "core_pattern": "/var/crash/core.%e.%p",
        "core_dump_disabled": False,
        "candidates": [],
        "candidate_count": 0,
    })
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": "crash\n"})), \
         patch.object(dn, "core_dump_info", return_value=fake_info):
        delta = dn.node_collect_evidence({
            "db_path": db, "task_id": tid,
            "params": {"profile": profile, "collect_core_dump": True},
        })
    cd_info = delta["collect"]["core_dump"]
    assert cd_info["requested"] is True
    assert cd_info["ok"] is False
    assert cd_info["error"] == "no core file found"
    # 日志内容不应该含 CORE DUMP BACKTRACE 段
    log_path = Path(delta["collect"]["log_path"])
    assert "CORE DUMP BACKTRACE" not in log_path.read_text(encoding="utf-8")


def test_core_dump_requested_and_backtrace_succeeds(db, profile):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    fake_info = make_success("core_dump_info", data={
        "ulimit_c": "unlimited",
        "core_pattern": "/var/crash/core.%e.%p",
        "core_dump_disabled": False,
        "candidates": [{"mtime": 1700000000, "path": "/var/crash/core.app.123"}],
        "candidate_count": 1,
    })
    fake_bt = make_success("core_dump_backtrace", data={
        "core_path": "/var/crash/core.app.123",
        "method": "gdb",
        "backtrace": "#0 PageStack::pop () at PageStack.cpp:42\n",
    })
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": "crash\n"})), \
         patch.object(dn, "core_dump_info", return_value=fake_info), \
         patch.object(dn, "core_dump_backtrace", return_value=fake_bt):
        delta = dn.node_collect_evidence({
            "db_path": db, "task_id": tid,
            "params": {"profile": profile, "collect_core_dump": True},
        })
    cd_info = delta["collect"]["core_dump"]
    assert cd_info["ok"] is True
    assert cd_info["backtrace_method"] == "gdb"
    assert "PageStack::pop" in cd_info["backtrace"]
    # 日志文件里应含 backtrace 段
    log_path = Path(delta["collect"]["log_path"])
    log_content = log_path.read_text(encoding="utf-8")
    assert "CORE DUMP BACKTRACE" in log_content
    assert "PageStack::pop" in log_content
