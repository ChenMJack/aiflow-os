"""P1-9 布局契约：vault/personal 的最小 Career 闭环模板。

位置：tests/contract/test_personal_layout.py
契约：
  1) thinking-profile.md 存在，含分析顺序/输出结构/提问偏好/证据标准/讨厌行为；
  2) career/{reflections,questions}/ 有 README；
  3) 复盘模板含 teach-back / 架构视角 / 跨行业对比 / 未解问题；
  4) 模板必须明确“待确认/不自动写入”，不能假装已是用户偏好。
vault 为 gitignored 本地资产；CI 无 vault 时跳过。
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PERSONAL = ROOT / "vault" / "personal"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_thinking_profile_template():
    if not PERSONAL.is_dir():
        pytest.skip("vault/personal 尚未创建")
    path = PERSONAL / "thinking-profile.md"
    assert path.is_file()
    text = _text(path)
    for phrase in ("分析顺序", "输出结构", "提问偏好", "证据标准", "讨厌的 AI 行为"):
        assert phrase in text, f"thinking-profile 缺少: {phrase}"
    assert "待" in text or "确认" in text, "模板必须标明待用户确认"


def test_career_layout():
    career = PERSONAL / "career"
    if not career.is_dir():
        pytest.skip("vault/personal/career 尚未创建")
    assert (career / "README.md").is_file()
    for sub in ("reflections", "questions"):
        assert (career / sub / "README.md").is_file(), f"缺少 {sub}/README.md"


def test_reflection_template_sections():
    path = PERSONAL / "career" / "reflections" / "README.md"
    if not path.is_file():
        pytest.skip("reflections 模板尚未创建")
    text = _text(path)
    for phrase in ("Teach-back", "架构视角", "跨行业对比", "未解问题"):
        assert phrase in text, f"复盘模板缺少: {phrase}"
    assert "不复制" in text or "派生" in text, "复盘模板必须声明不含公司原文"