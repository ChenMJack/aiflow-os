"""verify 节点测试：无 profile 兼容、crash 判定、中文 bigram、日志拉取失败、人工放行。"""
from __future__ import annotations

from unittest.mock import patch

import pytest
import yaml

from aiflow.core import state
from aiflow.core.result import make_failure, make_success
from aiflow.nodes import debug_crash_nodes as dn


def _profile(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "linux-generic-cmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "deploy": {"host": "127.0.0.1", "user": "root", "target_dir": "/tmp"},
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return str(pp)


def _db(tmp_path):
    p = tmp_path / "proj" / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    state.init_db(str(p))
    tid = state.create_task(str(p), "qt_debug_crash", "p").data["task_id"]
    return str(p), tid


# ---------- _symptom_tokens ----------

def test_symptom_tokens_mixed():
    words, bigrams = dn._symptom_tokens("切换页面闪退 PageStack pop")
    assert words == ["PageStack", "pop"]
    assert "闪退" in bigrams
    assert "切换" in bigrams


def test_symptom_tokens_empty():
    words, bigrams = dn._symptom_tokens("")
    assert words == [] and bigrams == []


# ---------- verify since（只看部署后新日志）----------

def test_verify_uses_deploy_completed_at_as_since(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    captured = {}

    def fake_logs(profile, service, lines=100, since=None):
        captured["since"] = since
        return make_success("logs", data={"logs": "all normal\n"})

    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "service": "app", "symptom": "闪退"},
        "deploy": {"ok": True, "completed_at": "2026-11-06 13:33:00"},
    }
    with patch.object(dn, "service_logs", side_effect=fake_logs):
        dn.node_verify(st)
    assert captured["since"] == "2026-11-06 13:33:00"


def test_verify_no_since_when_deploy_failed(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    captured = {}

    def fake_logs(profile, service, lines=100, since=None):
        captured["since"] = since
        return make_success("logs", data={"logs": "all normal\n"})

    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "service": "app", "symptom": "x"},
        "deploy": {"ok": False},
    }
    with patch.object(dn, "service_logs", side_effect=fake_logs):
        dn.node_verify(st)
    assert captured["since"] is None


# ---------- _resolve_service ----------

def test_resolve_service_explicit_wins(tmp_path):
    pp = _profile(tmp_path)
    assert dn._resolve_service({"params": {"service": "explicit", "profile": pp}}) == "explicit"


def test_resolve_service_from_profile_telemetry(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "qt-qmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "telemetry": [
            {"type": "dmesg"},
            {"type": "service_logs", "service": "mysvc"},
        ],
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    assert dn._resolve_service({"params": {"profile": str(pp)}}) == "mysvc"


def test_resolve_service_fallback_ssh():
    assert dn._resolve_service({"params": {}}) == "ssh"


def test_resolve_service_bad_profile_falls_back(tmp_path):
    # profile 不存在 -> 加载异常 -> fallback ssh
    assert dn._resolve_service({"params": {"profile": str(tmp_path / "nope.yaml")}}) == "ssh"


# ---------- crash pattern 真实日志格式（端到端发现）----------

def test_crash_patterns_match_real_linux_output():
    """真机日志格式：Segmentation fault（不是 segfault 单词）、中文段错误、Illegal instruction、Aborted。"""
    from aiflow.nodes.debug_crash_nodes import _CRASH_PATTERNS

    def classify(text):
        for name, rx in _CRASH_PATTERNS:
            if rx.search(text):
                return name
        return None

    assert classify("sh[34778]: Segmentation fault (core dumped)") == "segfault"
    assert classify("Segmentation fault") == "segfault"
    assert classify("bash: 段错误 (核心已转储)") == "segfault"
    assert classify("Illegal instruction (core dumped)") == "illegal_instr"
    assert classify("Aborted (core dumped)") == "aborted"
    # systemd 原生格式：code=dumped, status=11/SEGV（无 "Segmentation fault" 文本）
    assert classify("bugdemo.service: Main process exited, code=dumped, status=11/SEGV") == "segfault"
    assert classify("all good, no crash") is None


# ---------- 无 profile 兼容 ----------

def test_verify_no_profile_compat():
    out = dn.node_verify({"task_id": "T1", "analyze": {"hypothesis": "null pointer"}})
    v = out["verify"]
    assert v["ok"] is True
    assert v["skipped"] is True
    assert "null pointer" in v["summary"]


# ---------- 有 profile：日志干净 ----------

def test_verify_clean_log_passes(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "service": "app", "symptom": "切换闪退"}}
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": "all normal\nstarted ok\n"})):
        out = dn.node_verify(st)
    assert "verify" in out
    assert out["verify"]["ok"] is True
    assert out["verify"]["crash_hits"] == 0


# ---------- 有 profile：crash 命中 -> gate ----------

def test_verify_crash_hit_gates(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    # 预填 retry_counts 已达上限，强制走 gate 兜底分支
    st = {"db_path": db, "task_id": tid,
          "params": {"profile": pp, "service": "app", "symptom": "闪退"},
          "retry_counts": {"propose_fix:verify": 2}}
    logs = "line a\nsegfault at 0x0\nline c\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert "_gate" in out
    assert out["_gate"]["gate_id"] == "g-verify-failed"
    assert "crash" in out["_gate"]["question"]["text"]


# ---------- 有 profile：中文 bigram 软信号 -> gate ----------

def test_verify_chinese_symptom_still_present_gates(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    # 预填 retry_counts 已达上限，强制走 gate 兜底分支
    st = {"db_path": db, "task_id": tid,
          "params": {"profile": pp, "service": "app", "symptom": "切换页面闪退"},
          "retry_counts": {"propose_fix:verify": 2}}
    logs = "切换页面时闪退 again\nnormal line\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert "_gate" in out
    assert "症状片段仍在" in out["_gate"]["question"]["text"]


def test_verify_single_soft_hit_does_not_gate(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    # 只命中一个 bigram "页面"，低于阈值 2
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "service": "app", "symptom": "切换页面闪退"}}
    logs = "页面加载完成\nno crash\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert "verify" in out
    assert out["verify"]["ok"] is True
    assert out["verify"]["soft_hits"] == 1


# ---------- 日志拉取失败 -> gate ----------

def test_verify_log_fetch_fail_gates(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "service": "app", "symptom": "x"}}
    with patch.object(dn, "service_logs", return_value=make_failure("logs", errors=[{"type": "network", "message": "ssh down"}])):
        out = dn.node_verify(st)
    assert "_gate" in out
    assert "拉取日志失败" in out["_gate"]["question"]["text"]


# ---------- 人工放行 ----------

def test_verify_accepted_by_human_passes(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "service": "app", "symptom": "闪退"},
        "gates": {"g-verify-failed": {"value": "accept"}},
    }
    logs = "segfault here\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert "verify" in out
    assert out["verify"]["accepted_by_human"] is True


def test_verify_log_fail_accepted_by_human(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "service": "app", "symptom": "x"},
        "gates": {"g-verify-failed": {"value": "accept"}},
    }
    with patch.object(dn, "service_logs", return_value=make_failure("logs", errors=[{"type": "network", "message": "down"}])):
        out = dn.node_verify(st)
    assert out["verify"]["accepted_by_human"] is True

# ---------- verify 失败 -> 自动回 propose_fix（首次） ----------

def test_verify_crash_hit_retries_first_time(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid,
          "params": {"profile": pp, "service": "app", "symptom": "闪退"}}
    logs = "segfault at 0x0\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert "_gate" not in out
    assert out["_retry_from"] == "propose_fix"
    assert out["verify"]["auto_retry"] == "attempt 1/2"
    assert "crash" in out["verify"]["retry_reason"]


def test_verify_crash_hit_retries_second_time(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid,
          "params": {"profile": pp, "service": "app", "symptom": "闪退"},
          "retry_counts": {"propose_fix:verify": 1}}
    logs = "segfault at 0x0\n"
    with patch.object(dn, "service_logs", return_value=make_success("logs", data={"logs": logs})):
        out = dn.node_verify(st)
    assert out["_retry_from"] == "propose_fix"
    assert out["verify"]["auto_retry"] == "attempt 2/2"
