"""P1-4 红阶段：classify_symptom schema 校验 + validate-repair-retry。

位置：tests/unit/test_classify_symptom_schema.py
依赖：aiflow/core/llm.py 的 classify_symptom / _extract_valid_tags
      skills/classify_symptom/prompt.md（合法标签来源）
被依赖：无（独立测试）

对应 TESTING.md T-6.1 / T-6.2。
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from aiflow.core import llm


VALID_TAGS = {
    "mcu_dead",
    "linux_crash",
    "linux_hang",
    "comm_failure",
    "fast_track",
    "physical",
    "unknown",
}


def _make_resp(content: str) -> MagicMock:
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = content
    return resp


def _install_mock_client(monkeypatch, contents: list[str]) -> MagicMock:
    """安装 mock LLM 客户端，按 contents 顺序返回响应。"""
    client = MagicMock()
    client.chat.completions.create = MagicMock(
        side_effect=[_make_resp(c) for c in contents]
    )
    monkeypatch.setattr("aiflow.core.llm._get_client", lambda beta=False: client)
    return client


# ===== T-6.1: schema 校验（非法标签过滤） =====

def test_extract_valid_tags_from_prompt() -> None:
    """合法标签集从 prompt.md 解析，不硬编码。"""
    extractor = getattr(llm, "_extract_valid_tags", None)
    if extractor is None:
        pytest.fail("未实现 _extract_valid_tags（P1-4 待修）")
    tags = extractor()
    assert set(tags) == VALID_TAGS, f"解析出的标签集不对：{set(tags)} vs {VALID_TAGS}"


def test_classify_filters_invalid_tags(monkeypatch) -> None:
    """LLM 返回非法标签时，tags 被过滤为合法子集，warnings 记录被过滤的标签。"""
    _install_mock_client(
        monkeypatch,
        ['{"tags": ["mcu_dead", "\u778e\u7f16\u7684\u6807\u7b7e", "linux_crash"], "reason": "test"}'],
    )
    result = llm.classify_symptom("linux", "\u8dd1\u9a6c\u706f\u4e0d\u8dd1\u4e86")
    assert result["ok"] is True
    assert result["tags"] == ["mcu_dead", "linux_crash"]
    assert "\u778e\u7f16\u7684\u6807\u7b7e" not in result["tags"]
    assert "warnings" in result, "\u7f3a\u5c11 warnings \u5b57\u6bb5"
    assert any("\u778e\u7f16\u7684\u6807\u7b7e" in w for w in result["warnings"])


def test_classify_all_valid_tags_pass_through(monkeypatch) -> None:
    """保护性：全部合法标签原样通过，warnings 为空。"""
    _install_mock_client(
        monkeypatch,
        ['{"tags": ["mcu_dead", "linux_crash"], "reason": "test"}'],
    )
    result = llm.classify_symptom("linux", "\u6b7b\u673a")
    assert result["ok"] is True
    assert result["tags"] == ["mcu_dead", "linux_crash"]
    assert result.get("warnings", []) == []


def test_classify_empty_tags_ok(monkeypatch) -> None:
    """保护性：空 tags 列表不报错。"""
    _install_mock_client(
        monkeypatch,
        ['{"tags": [], "reason": "unknown"}'],
    )
    result = llm.classify_symptom("linux", "test")
    assert result["ok"] is True
    assert result["tags"] == []


def test_classify_non_list_tags_treated_as_empty(monkeypatch) -> None:
    """保护性：tags 不是 list 时返回空列表（现有行为不变）。"""
    _install_mock_client(
        monkeypatch,
        ['{"tags": "not_a_list", "reason": "test"}'],
    )
    result = llm.classify_symptom("linux", "test")
    assert result["ok"] is True
    assert result["tags"] == []


# ===== T-6.2: validate-repair-retry =====

def test_classify_json_error_retries_once(monkeypatch) -> None:
    """首次 JSON 解析失败，附错误重试一次；第二次合法 → ok=True。"""
    client = _install_mock_client(
        monkeypatch,
        [
            "not valid json at all",
            '{"tags": ["mcu_dead"], "reason": "fixed"}',
        ],
    )
    result = llm.classify_symptom("linux", "\u8dd1\u9a6c\u706f\u4e0d\u8dd1\u4e86")
    assert client.chat.completions.create.call_count == 2, "\u5e94\u8be5\u91cd\u8bd5\u4e00\u6b21"
    assert result["ok"] is True
    assert result["tags"] == ["mcu_dead"]


def test_classify_json_error_twice_fails(monkeypatch) -> None:
    """两次 JSON 解析都失败 → ok=False，且确实重试了一次。"""
    client = _install_mock_client(
        monkeypatch,
        ["not json 1", "not json 2"],
    )
    result = llm.classify_symptom("linux", "\u8dd1\u9a6c\u706f\u4e0d\u8dd1\u4e86")
    assert client.chat.completions.create.call_count == 2, "\u5e94\u8be5\u91cd\u8bd5\u4e00\u6b21\u540e\u653e\u5f03"
    assert result["ok"] is False
