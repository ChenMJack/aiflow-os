"""P2-6：LLM API key 只来自环境变量 DEEPSEEK_API_KEY。

位置：tests/unit/test_llm_api_key_source.py。
依赖：aiflow.core.llm._get_api_key / _get_client。
契约：
  1) 环境变量存在时返回它；
  2) 环境变量缺失时返回 None，**不读取** ~/.claude/settings.json 或 ~/.claude.json；
  3) 环境变量优先于任何本地配置；
  4) 无 key 时 _get_client 抛 LLMNotConfigured。
"""
from __future__ import annotations

import json

import pytest

from aiflow.core import llm


def _clear_env(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)


def _isolate_home(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))


def test_reads_env(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-env-key")
    assert llm._get_api_key() == "sk-test-env-key"


def test_missing_env_returns_none(monkeypatch, tmp_path) -> None:
    _clear_env(monkeypatch)
    _isolate_home(monkeypatch, tmp_path)
    assert llm._get_api_key() is None


def test_does_not_read_claude_settings(monkeypatch, tmp_path) -> None:
    _clear_env(monkeypatch)
    _isolate_home(monkeypatch, tmp_path)
    cfg = tmp_path / ".claude" / "settings.json"
    cfg.parent.mkdir()
    cfg.write_text(
        json.dumps({"env": {"ANTHROPIC_AUTH_TOKEN": "fake-token-from-cc"}}),
        encoding="utf-8",
    )
    assert llm._get_api_key() is None


def test_does_not_read_claude_json(monkeypatch, tmp_path) -> None:
    _clear_env(monkeypatch)
    _isolate_home(monkeypatch, tmp_path)
    cfg = tmp_path / ".claude.json"
    cfg.write_text(
        json.dumps({"ANTHROPIC_AUTH_TOKEN": "fake-token-from-cc"}),
        encoding="utf-8",
    )
    assert llm._get_api_key() is None


def test_does_not_read_deepseek_key_from_config(monkeypatch, tmp_path) -> None:
    _clear_env(monkeypatch)
    _isolate_home(monkeypatch, tmp_path)
    cfg = tmp_path / ".claude.json"
    cfg.write_text(
        json.dumps({"env": {"DEEPSEEK_API_KEY": "fake-token-from-config"}}),
        encoding="utf-8",
    )
    assert llm._get_api_key() is None


def test_env_wins_even_with_config(monkeypatch, tmp_path) -> None:
    _isolate_home(monkeypatch, tmp_path)
    cfg = tmp_path / ".claude.json"
    cfg.write_text(
        json.dumps({"ANTHROPIC_AUTH_TOKEN": "fake-token-from-cc"}),
        encoding="utf-8",
    )
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-env-wins")
    assert llm._get_api_key() == "sk-env-wins"


def test_get_client_without_key_raises(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("AIFLOW_ENABLE_LLM", "1")
    _clear_env(monkeypatch)
    _isolate_home(monkeypatch, tmp_path)
    with pytest.raises(llm.LLMNotConfigured):
        llm._get_client()

def test_get_client_requires_enable_flag(monkeypatch) -> None:
    """默认关闭：key 存在但未显式 AIFLOW_ENABLE_LLM=1 时，不创建客户端。"""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-fake")
    monkeypatch.delenv("AIFLOW_ENABLE_LLM", raising=False)
    with pytest.raises(llm.LLMNotConfigured, match="AIFLOW_ENABLE_LLM"):
        llm._get_client()
