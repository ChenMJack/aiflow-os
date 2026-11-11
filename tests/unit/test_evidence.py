"""select_evidence 纯规则单测（阶段 15 第一批）。"""
from aiflow.core.evidence import EvidenceRequest, select_evidence


def test_fast_track_compile_error_returns_empty():
    assert select_evidence("mcu-keil", "编译报错 error C1234", "log") == []


def test_mcu_empty_log_triggers_jlink_first():
    r = select_evidence("mcu-keil", "设备不动", "", {})
    assert r and r[0].source == "jlink"


def test_mcu_dead_symptom_triggers_jlink_even_with_log():
    r = select_evidence("mcu-keil", "运行一会儿就死机", "boot ok\n...", {})
    assert any(x.source == "jlink" for x in r)


def test_mcu_serial_tail_when_serial_configured():
    r = select_evidence("mcu-keil", "死机", "", {"serial_port": "COM3"})
    assert any(x.source == "serial_tail" for x in r)


def test_linux_crash_triggers_core_dump_and_journalctl():
    r = select_evidence("linux-arm", "服务闪退 段错误", "", {})
    sources = [x.source for x in r]
    assert "core_dump" in sources
    assert "journalctl" in sources
    assert r[0].source == "core_dump"


def test_linux_hang_triggers_gdb_first():
    r = select_evidence("qt-cmake", "界面卡死无响应", "log", {})
    assert r and r[0].source == "gdb"


def test_physical_keyword_triggers_vision():
    r = select_evidence("mcu-keil", "I2C 不通，示波器看波形", "log", {})
    assert any(x.source == "vision" for x in r)


def test_params_collect_physical_triggers_vision():
    r = select_evidence("linux-arm", "普通问题", "log", {"collect_physical": True})
    assert any(x.source == "vision" for x in r)


def test_priority_order_and_no_duplicate_sources():
    r = select_evidence("linux-arm", "闪退 波形", "", {})
    sources = [x.source for x in r]
    assert len(sources) == len(set(sources))
    assert [x.priority for x in r] == sorted(x.priority for x in r)


def test_jlink_requires_chip_model_context():
    r = select_evidence("mcu-keil", "死机", "", {})
    jlink = next(x for x in r if x.source == "jlink")
    assert "chip_model" in jlink.requires_context
