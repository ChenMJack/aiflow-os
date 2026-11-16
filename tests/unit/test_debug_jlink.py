"""debug_jlink 的 parsed / profile 脚本单测（阶段 16 修正）。"""
from unittest.mock import patch, MagicMock
import pytest
from pathlib import Path

from aiflow.tools.debug_jlink import (
    parse_jlink_regs, get_default_script, _read_device_from_uvprojx, _DEFAULT_SCRIPT
)


def test_parse_regs_plain_format():
    out = "PC = 0x08001234\nLR = 0x08005678\nSP = 0x20001000"
    r = parse_jlink_regs(out)
    assert r == {"PC": "0x08001234", "LR": "0x08005678", "SP": "0x20001000"}


def test_default_script_profile_load_fails():
    with patch("aiflow.tools.debug_jlink.load_profile", side_effect=FileNotFoundError):
        assert get_default_script("/nonexistent.yaml") == _DEFAULT_SCRIPT


def test_default_script_override():
    m = MagicMock()
    m.raw = {"debug": {"jlink_script": "connect\nhalt\nmem32 0x20000000, 16\nexit\n"}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        assert "mem32" in get_default_script("x.yaml")


def test_default_script_ignores_project_chip():
    # 现在逻辑：绝不自动从 project.chip 或 uvprojx 读 device
    m = MagicMock()
    m.raw = {"project": {"chip": "STM32F103"}, "debug": {}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        s = get_default_script("x.yaml")
        assert "device STM32F103" not in s
        assert "connect" in s


def test_read_device_from_uvprojx(tmp_path):
    xml = """<?xml version="1.0"?>
    <Project>
      <Targets>
        <Target><TargetName>Gateway</TargetName>
        <Device>HC32L110C4UA</Device>
        </Target>
      </Targets>
    </Project>"""
    f = tmp_path / "test.uvprojx"
    f.write_text(xml, encoding="utf-8")
    assert _read_device_from_uvprojx(f) == "HC32L110C4UA"


def test_default_script_does_not_read_uvprojx(tmp_path):
    """P1-13：get_default_script 不读 .uvprojx 的 <Device> 静默当 JLink device 名。

    历史：本测试原名 test_default_script_ignores_uvprojx，但断言曾被改成 `in`，
    与测试名相反（代码加了 fallback 但测试名没改）。P1-13 删回退后，
    恢复测试名原意 + 翻断言为 `not in`。_read_device_from_uvprojx 函数本身保留。
    """
    m = MagicMock()
    m.raw = {"build": {"keil": {"project": "test.uvprojx"}}}
    m.root = str(tmp_path)

    xml = """<?xml version="1.0"?>
    <Project><Targets><Target><Device>HC32L110C4UA</Device></Target></Targets></Project>"""
    f = tmp_path / "test.uvprojx"
    f.write_text(xml, encoding="utf-8")

    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        s = get_default_script("x.yaml")
        assert "device HC32L110C4UA" not in s
        assert "connect" in s
        assert "halt" in s


def test_default_script_manual_device():
    m = MagicMock()
    m.raw = {"debug": {"jlink_device": "HC32L110"}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        s = get_default_script("x.yaml")
        assert "device HC32L110" in s
