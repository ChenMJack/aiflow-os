"""P1-5 红阶段：classify_symptom prompt 必须含多标签/unknown 显式规则。

位置：tests/unit/test_classify_prompt_rules.py
依赖：skills/classify_symptom/prompt.md（外置知识文件）
被依赖：无（独立测试）

设计：测 prompt 文件的结构完整性（规则是否登记），不测 LLM 行为。
行为由 P1-4 之后的测试覆盖。对应 TESTING.md T-6.5（待新增）。
"""
from __future__ import annotations

import re
from pathlib import Path

_SKILLS_ROOT = Path(__file__).resolve().parent.parent.parent / "skills"
_PROMPT = _SKILLS_ROOT / "classify_symptom" / "prompt.md"


def _read_prompt() -> str:
    return _PROMPT.read_text(encoding="utf-8")


def test_prompt_defines_all_seven_tags() -> None:
    """prompt 必须完整定义 7 个合法标签（- `tag`: 格式）。"""
    text = _read_prompt()
    expected = {
        "mcu_dead",
        "linux_crash",
        "linux_hang",
        "comm_failure",
        "fast_track",
        "physical",
        "unknown",
    }
    found = set(re.findall(r"`([a-z_]+)`\s*:", text))
    assert found == expected, (
        f"prompt 标签定义不全：缺 {sorted(expected - found)}，多 {sorted(found - expected)}"
    )


def test_prompt_has_multi_label_rule() -> None:
    """prompt 必须明确多标签规则：多个症状同时出现时全部列出。"""
    text = _read_prompt()
    markers = ["多个症状", "多标签", "全部列出", "不要只挑一个", "不要只选一个"]
    assert any(m in text for m in markers), (
        f"prompt 缺多标签规则（应含以下之一：{markers}）"
    )


def test_prompt_has_unknown_explicit_rule() -> None:
    """prompt 必须明确：不确定/证据不足时主动返回 unknown，不要硬塞。"""
    text = _read_prompt()
    assert "unknown" in text, "prompt 缺 unknown 标签"
    uncertainty_markers = ["不确定", "证据不足", "拿不准"]
    assert any(m in text for m in uncertainty_markers), (
        f"prompt 的 unknown 缺'不确定时使用'的显式规则（应含以下之一：{uncertainty_markers}）"
    )


def test_prompt_output_format_unchanged() -> None:
    """保护性：prompt 的 JSON 输出契约（tags + reason + 只输出 JSON）不能破坏。"""
    text = _read_prompt()
    assert '"tags"' in text, "prompt 缺输出 JSON 的 tags 字段"
    assert '"reason"' in text, "prompt 缺输出 JSON 的 reason 字段"
    assert "只能输出一个 JSON" in text or "必须且只能输出一个 JSON" in text, (
        "prompt 缺'只输出 JSON'的约束"
    )
