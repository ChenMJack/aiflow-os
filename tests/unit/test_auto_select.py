"""测试 workflow_name=auto 自动选链。"""
import os
import time
from unittest.mock import patch

import pytest
from aiflow.core import state, runner


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


@pytest.fixture
def profile_linux(tmp_path):
    p = tmp_path / "profile_linux.yaml"
    p.write_text("""
version: 1
project:
  name: t
  type: linux-arm
  root: .
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
telemetry:
  - {type: dmesg}
""", encoding="utf-8")
    return str(p)


@pytest.fixture
def profile_mcu(tmp_path):
    p = tmp_path / "profile_mcu.yaml"
    p.write_text("""
version: 1
project:
  name: t
  type: mcu-keil
  root: .
build:
  adapter: keil
  keil:
    uv4_path: C:/Keil/UV4.exe
    project: demo.uvprojx
deploy:
  adapter: keil
  host: local
""", encoding="utf-8")
    return str(p)


def _wait_status(db, tid, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        t = state.get_task(db, tid)
        if t.ok and t.data["status"] != "created":
            return t.data
        time.sleep(0.05)
    return state.get_task(db, tid).data


def test_auto_selects_qt_for_linux(db, profile_linux, monkeypatch):
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: False)
    with patch("aiflow.core.llm.classify_symptom", return_value={"ok": True, "tags": [], "warnings": []}), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={
             "ok": True, "model": "mock", "hypothesis": "", "suspected_causes": [],
             "next_steps": [], "tokens_used": 0, "raw": "{}", "error": None,
         }), \
         patch("aiflow.core.llm.propose_fix", return_value={
             "ok": True, "patch": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n", "tokens_used": 0,
         }):
        r = runner.start_workflow(db, "auto", "p", params={"profile": profile_linux})
        assert r.ok, r.to_dict()
        tid = r.data["task_id"]
        t = _wait_status(db, tid)
    assert t["workflow_name"] == "qt_debug_crash", f"got {t['workflow_name']}"


def test_auto_selects_mcu_for_keil(db, profile_mcu, monkeypatch):
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: False)
    with patch("aiflow.core.llm.classify_symptom", return_value={"ok": True, "tags": [], "warnings": []}), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={
             "ok": True, "model": "mock", "hypothesis": "", "suspected_causes": [],
             "next_steps": [], "tokens_used": 0, "raw": "{}", "error": None,
         }), \
         patch("aiflow.core.llm.propose_fix", return_value={
             "ok": True, "patch": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n", "tokens_used": 0,
         }):
        r = runner.start_workflow(db, "auto", "p", params={"profile": profile_mcu})
        assert r.ok, r.to_dict()
        tid = r.data["task_id"]
        t = _wait_status(db, tid)
    assert t["workflow_name"] == "mcu_debug_crash", f"got {t['workflow_name']}"


def test_auto_without_profile_fails(db, monkeypatch):
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: False)
    r = runner.start_workflow(db, "auto", "p", params={})
    assert not r.ok
    assert "profile" in r.to_dict()["errors"][0]["message"]
