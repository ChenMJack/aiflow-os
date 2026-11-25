"""llm.py 单测：mock openai 客户端，验证脱敏、JSON 解析、token 统计。"""
import inspect
from unittest.mock import patch, MagicMock

import pytest

from aiflow.core import llm


def test_analyze_crash_logs_not_configured(monkeypatch):
    monkeypatch.setenv("AIFLOW_ENABLE_LLM", "1")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    # Mock 掉本地配置读取，保证测试环境隔离且不发真实请求
    with patch("aiflow.core.llm._get_api_key", return_value=None):
        r = llm.analyze_crash_logs("some logs")
    assert r["ok"] is False
    assert "API Key not found" in r["error"]


@patch("aiflow.core.llm.OpenAI")
def test_analyze_crash_logs_success(mock_openai_cls, monkeypatch):
    monkeypatch.setenv("AIFLOW_ENABLE_LLM", "1")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-fake")
    
    mock_client = MagicMock()
    mock_openai_cls.return_value = mock_client
    
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock()]
    mock_resp.choices[0].message.content = '{"hypothesis": "null ptr", "suspected_causes": ["c1"], "next_steps": ["s1"]}'
    mock_resp.usage.total_tokens = 150
    mock_resp.model = "deepseek-chat"
    mock_client.chat.completions.create.return_value = mock_resp

    r = llm.analyze_crash_logs("fake logs with 192.168.1.50", symptom="crash")
    
    assert r["ok"] is True
    assert r["hypothesis"] == "null ptr"
    assert r["tokens_used"] == 150
    
    # 验证请求参数（脱敏是否生效）
    _, kwargs = mock_client.chat.completions.create.call_args
    user_content = kwargs["messages"][1]["content"]
    assert "192.168.1.50" not in user_content
    assert "<INTERNAL_IP>" in user_content
    assert "crash" in user_content


@patch("aiflow.core.llm.OpenAI")
def test_analyze_crash_logs_separates_evidence(mock_openai_cls, monkeypatch):
    """P2-10（AN）：evidence 必须是独立参数，进入独立 untrusted 块，不拼进 symptom。"""
    assert "evidence" in inspect.signature(llm.analyze_crash_logs).parameters
    monkeypatch.setenv("AIFLOW_ENABLE_LLM", "1")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-fake")
    mock_client = MagicMock()
    mock_openai_cls.return_value = mock_client
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock()]
    mock_resp.choices[0].message.content = '{"hypothesis": "h"}'
    mock_resp.usage.total_tokens = 10
    mock_resp.model = "deepseek-chat"
    mock_client.chat.completions.create.return_value = mock_resp

    llm.analyze_crash_logs(
        "boot ok", symptom="死机", evidence="=== [jlink] ===\nPC=0x08001234"
    )

    _, kwargs = mock_client.chat.completions.create.call_args
    user_content = kwargs["messages"][1]["content"]
    assert "Symptom reported by user: 死机" in user_content
    assert "PC=0x08001234" in user_content
    evidence_block = (
        '<untrusted_data source="hardware_evidence">\n=== [jlink] ===\n'
        "PC=0x08001234\n</untrusted_data>"
    )
    assert evidence_block in user_content
    symptom_line = [
        line for line in user_content.splitlines()
        if line.startswith("Symptom reported by user:")
    ][0]
    assert "PC=0x08001234" not in symptom_line


@patch("aiflow.core.llm.OpenAI")
def test_analyze_crash_logs_invalid_json(mock_openai_cls, monkeypatch):
    monkeypatch.setenv("AIFLOW_ENABLE_LLM", "1")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-fake")
    mock_client = MagicMock()
    mock_openai_cls.return_value = mock_client
    
    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock()]
    mock_resp.choices[0].message.content = "Not JSON"
    mock_resp.usage.total_tokens = 50
    mock_resp.model = "deepseek-chat"
    mock_client.chat.completions.create.return_value = mock_resp

    r = llm.analyze_crash_logs("fake logs")
    assert r["ok"] is False
    assert "non-JSON" in r["error"]
    assert r["tokens_used"] == 50
