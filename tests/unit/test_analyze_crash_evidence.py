"""node_analyze_crash 证据矩阵调度单测（阶段 15 第二批）。"""
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from aiflow.core.result import make_success, make_failure
from aiflow.nodes import debug_crash_nodes


def _make_state(tmp_path, symptom, log_text, profile="p.yaml"):
    log = Path(tmp_path) / "log.txt"
    log.write_text(log_text, encoding="utf-8")
    return {
        "db_path": str(Path(tmp_path) / "task.db"),
        "task_id": "t-001",
        "params": {"profile": profile, "symptom": symptom},
        "collect": {"log_path": str(log)},
        "warnings": [],
    }


def _fake_profile(ptype="mcu-keil"):
    m = MagicMock()
    m.raw = {"project": {"type": ptype, "chip": "HC32L110"}}
    return m


def test_empty_log_mcu_triggers_jlink_and_evidence_package(tmp_path):
    state = _make_state(tmp_path, "设备死机", "")
    fake_jlink_result = make_success("debug_jlink", data={"output": "PC=0x08001234 LR=0x08005678"})
    with patch("aiflow.core.profile.load_profile", return_value=_fake_profile("mcu-keil")), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.tools.debug_jlink.run_jlink_script", return_value=fake_jlink_result), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0}), \
         patch.object(debug_crash_nodes.state, "write_artifact"), \
         patch.object(debug_crash_nodes.state, "update_task"):
        out = debug_crash_nodes.node_analyze_crash(state)
    analyze = out["analyze"]
    assert analyze["ok"] is True
    assert analyze["evidence_package"]["ptype"] == "mcu-keil"
    sources = [s["source"] for s in analyze["evidence_package"]["sources"]]
    assert "jlink" in sources
    jlink_entry = next(s for s in analyze["evidence_package"]["sources"] if s["source"] == "jlink")
    assert jlink_entry["ok"] is True
    assert "PC=0x08001234" in jlink_entry["raw"]


def test_compile_error_fast_track_skips_debugger(tmp_path):
    state = _make_state(tmp_path, "编译报错 error C1234", "error C1234: undefined symbol")
    with patch("aiflow.core.profile.load_profile", return_value=_fake_profile("mcu-keil")), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.tools.debug_jlink.run_jlink_script") as mock_jlink, \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0, "error": "mock"}), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0}), \
         patch.object(debug_crash_nodes.state, "write_artifact"), \
         patch.object(debug_crash_nodes.state, "update_task"):
        out = debug_crash_nodes.node_analyze_crash(state)
    mock_jlink.assert_not_called()
    assert out["analyze"]["evidence_package"]["sources"] == []


def test_all_evidence_failed_returns_intercept(tmp_path):
    state = _make_state(tmp_path, "死机", "")
    fake_fail = make_failure("debug_jlink", errors=[{"type": "env", "message": "JLink not found"}])
    with patch("aiflow.core.profile.load_profile", return_value=_fake_profile("mcu-keil")), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.tools.debug_jlink.run_jlink_script", return_value=fake_fail), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0}), \
         patch.object(debug_crash_nodes.state, "write_artifact"), \
         patch.object(debug_crash_nodes.state, "update_task"):
        out = debug_crash_nodes.node_analyze_crash(state)
    analyze = out["analyze"]
    assert analyze["ok"] is False
    assert "拦截" in analyze["hypothesis"]
    assert analyze["llm_ok"] is False


def test_jlink_failure_recorded_in_warnings_not_raised(tmp_path):
    state = _make_state(tmp_path, "死机", "")
    fake_fail = make_failure("debug_jlink", errors=[{"type": "env", "message": "script timed out"}])
    with patch("aiflow.core.profile.load_profile", return_value=_fake_profile("mcu-keil")), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.tools.debug_jlink.run_jlink_script", return_value=fake_fail), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0}), \
         patch.object(debug_crash_nodes.state, "write_artifact"), \
         patch.object(debug_crash_nodes.state, "update_task"):
        out = debug_crash_nodes.node_analyze_crash(state)
    warnings = out["analyze"].get("warnings", [])
    assert any("jlink" in w for w in warnings), f"warnings={warnings}"


def test_llm_semantic_tags_override_rules(tmp_path):
    # 故意用一个完全不包含兜底关键词的症状（假设用户说了句黑话）
    state = _make_state(tmp_path, "单片机的流水灯好像歇菜了", "")
    fake_jlink = make_success("debug_jlink", data={"output": "PC=0x1000"})
    
    # 模拟 LLM 成功返回语义标签 mcu_dead
    mock_llm_result = {"ok": True, "tags": ["mcu_dead"], "reason": "流水灯不亮等于死机"}
    
    with patch("aiflow.core.profile.load_profile", return_value=_fake_profile("mcu-keil")), \
         patch("aiflow.core.llm.classify_symptom", return_value={"ok": False, "tags": []}), \
         patch("aiflow.tools.debug_jlink.run_jlink_script", return_value=fake_jlink), \
         patch("aiflow.core.llm.classify_symptom", return_value=mock_llm_result), \
         patch("aiflow.core.llm.analyze_crash_logs", return_value={"ok": False, "tokens_used": 0}), \
         patch.object(debug_crash_nodes.state, "write_artifact"), \
         patch.object(debug_crash_nodes.state, "update_task"):
        out = debug_crash_nodes.node_analyze_crash(state)
        
    # 验证是否成功触发了 JLink
    sources = [s["source"] for s in out["analyze"]["evidence_package"]["sources"]]
    assert "jlink" in sources
    assert any("LLM语义解析命中: ['mcu_dead']" in w for w in out["analyze"]["warnings"])
