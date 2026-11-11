"""debug_jlink 的 parsed / profile 脚本单测（阶段 15 第三批 3a）。"""
from unittest.mock import patch, MagicMock

from aiflow.tools.debug_jlink import (
    parse_jlink_regs, get_default_script, _DEFAULT_SCRIPT,
)


def test_parse_regs_plain_format():
    out = "PC = 0x08001234\nLR = 0x08005678\nSP = 0x20001000"
    r = parse_jlink_regs(out)
    assert r == {"PC": "0x08001234", "LR": "0x08005678", "SP": "0x20001000"}


def test_parse_regs_r_number_format():
    out = "R15 (PC) = 0x08001234\nR14 (LR) = 0x08005678"
    r = parse_jlink_regs(out)
    assert r.get("PC") == "0x08001234"
    assert r.get("LR") == "0x08005678"
    assert "SP" not in r


def test_parse_regs_empty_on_garbage():
    assert parse_jlink_regs("Connect...\nHalt...\nexit") == {}
    assert parse_jlink_regs("") == {}
    assert parse_jlink_regs(None) == {}


def test_default_script_when_profile_load_fails():
    with patch("aiflow.tools.debug_jlink.load_profile", side_effect=FileNotFoundError):
        assert get_default_script("/nonexistent.yaml") == _DEFAULT_SCRIPT


def test_default_script_when_profile_has_no_override():
    m = MagicMock()
    m.raw = {"project": {"type": "mcu-keil"}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        assert get_default_script("x.yaml") == _DEFAULT_SCRIPT


def test_default_script_profile_override():
    m = MagicMock()
    m.raw = {"debug": {"jlink_script": "connect\nhalt\nmem32 0x20000000, 16\nexit\n"}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        assert "mem32" in get_default_script("x.yaml")


def test_default_script_empty_override_falls_back():
    m = MagicMock()
    m.raw = {"debug": {"jlink_script": "   "}}
    with patch("aiflow.tools.debug_jlink.load_profile", return_value=m):
        assert get_default_script("x.yaml") == _DEFAULT_SCRIPT
