"""P1-17 红阶段：vision.analyze_image 对 evidence_quality 做后置校验。

方案 A：image_kind == "oscilloscope" 时，任何 conclusive 强制降级为 suggestive。
理由：示波器截图 = 单次采样，物理上不能证明"总是这样"，是 G7 确定性优先的判据。
不识别 question 关键词（避免 R-Meta-2 知识外置违约）。

对应 TESTING.md T-5.3 和 ARCHITECTURE.md §8 P1-17。
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from aiflow.tools import vision


def _fake_client_with_quality(quality: str):
    """构造 mock client，让 LLM 返回指定 evidence_quality。"""
    payload = {
        "observation": "o",
        "interpretation": "i",
        "evidence_quality": quality,
        "next_steps": [],
    }
    client = MagicMock()
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = json.dumps(payload)
    resp.usage.total_tokens = 100
    client.chat.completions.create.return_value = resp
    return client


def _write_img(tmp_path, name="x.png", size=1024):
    p = Path(tmp_path) / name
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * size)
    return str(p)


# ---------------------------------------------------------------------------
# T-5.3: oscilloscope + conclusive 必须被降级
# ---------------------------------------------------------------------------

class TestOscilloscopeEnforcement:
    def test_oscilloscope_conclusive_downgraded_to_suggestive(self, tmp_path):
        """image_kind=oscilloscope 时，LLM 自评 conclusive 必须被降级为 suggestive。"""
        img = _write_img(tmp_path)
        with patch.object(vision, "_get_client",
                          return_value=_fake_client_with_quality("conclusive")):
            r = vision.analyze_image(
                img, "这个波形看起来正常吗？", image_kind="oscilloscope",
            )

        assert r["ok"] is True
        assert r["evidence_quality"] != "conclusive", (
            "oscilloscope 截图的 conclusive 必须被强制降级（G7 确定性优先）；"
            "实际 evidence_quality=%r" % r["evidence_quality"]
        )
        assert r["evidence_quality"] == "suggestive", (
            "降级目标应为 suggestive；实际 %r" % r["evidence_quality"]
        )

    def test_oscilloscope_question_with_frequency_downgraded(self, tmp_path):
        """T-5.3 原始场景：oscilloscope + question 含"频率"时不为 conclusive。"""
        img = _write_img(tmp_path)
        with patch.object(vision, "_get_client",
                          return_value=_fake_client_with_quality("conclusive")):
            r = vision.analyze_image(
                img, "这个信号的频率是多少？", image_kind="oscilloscope",
            )

        assert r["ok"] is True
        assert r["evidence_quality"] != "conclusive", (
            "oscilloscope + 频率问题的 conclusive 必须被降级；"
            "实际 %r" % r["evidence_quality"]
        )


# ---------------------------------------------------------------------------
# 保护性：不该动的不能动
# ---------------------------------------------------------------------------

class TestEnforcementScopeGuard:
    def test_oscilloscope_already_suggestive_unchanged(self, tmp_path):
        """保护性：已经是 suggestive 时不改变。"""
        img = _write_img(tmp_path)
        with patch.object(vision, "_get_client",
                          return_value=_fake_client_with_quality("suggestive")):
            r = vision.analyze_image(
                img, "数一下几个时钟", image_kind="oscilloscope",
            )

        assert r["ok"] is True
        assert r["evidence_quality"] == "suggestive"

    def test_non_oscilloscope_conclusive_preserved(self, tmp_path):
        """保护性：非 oscilloscope 的 conclusive 保留不动（规则不能误伤 IDE 错误截图等）。"""
        img = _write_img(tmp_path)
        with patch.object(vision, "_get_client",
                          return_value=_fake_client_with_quality("conclusive")):
            r = vision.analyze_image(
                img, "这个报错堆栈是什么问题？", image_kind="ide_error_stack",
            )

        assert r["ok"] is True
        assert r["evidence_quality"] == "conclusive", (
            "ide_error_stack 的 conclusive 不应被降级；实际 %r" % r["evidence_quality"]
        )
