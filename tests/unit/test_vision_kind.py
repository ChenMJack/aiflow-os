"""vision.analyze_image 的 image_kind / 准入 / 置信约束单测（阶段 15 第四批）。"""
from pathlib import Path
from unittest.mock import patch, MagicMock

from aiflow.tools import vision


def _fake_client(content: str = '{"observation": "o", "interpretation": "i", "evidence_quality": "suggestive", "next_steps": []}'):
    client = MagicMock()
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = content
    resp.usage.total_tokens = 100
    client.chat.completions.create.return_value = resp
    return client


def _write_img(tmp_path, name="x.png", size=1024):
    p = Path(tmp_path) / name
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * size)
    return str(p)


def test_image_not_found():
    r = vision.analyze_image("/nonexistent.png", "q")
    assert r["ok"] is False
    assert "not found" in r["error"]


def test_image_too_large_rejected(tmp_path):
    img = _write_img(tmp_path, size=vision._MAX_IMAGE_BYTES + 1)
    r = vision.analyze_image(img, "q")
    assert r["ok"] is False
    assert "too large" in r["error"]


def test_image_kind_injects_hint(tmp_path):
    img = _write_img(tmp_path)
    with patch.object(vision, "_get_client", return_value=_fake_client()), \
         patch.object(vision, "load_skill_prompt", create=True) as _:
        # 通过 skill 模块路径 patch 失败时的 fallback，直接传 osc
        vision.analyze_image(img, "波形正常吗", image_kind="oscilloscope")
    # 验证 _load_vision_prompt 拼了 hint
    prompt = vision._load_vision_prompt("oscilloscope")
    assert "oscilloscope" in prompt.lower()


def test_confidence_guard_in_user_content(tmp_path):
    img = _write_img(tmp_path)
    captured = {}
    fake = _fake_client()
    def capture_create(**kwargs):
        captured["messages"] = kwargs["messages"]
        return fake.chat.completions.create.return_value
    fake.chat.completions.create.side_effect = capture_create
    with patch.object(vision, "_get_client", return_value=fake):
        vision.analyze_image(img, "数一下几个时钟", image_kind="oscilloscope")
    user_text = captured["messages"][1]["content"][0]["text"]
    assert "conclusive" in user_text
    assert "suggestive" in user_text


def test_response_includes_tokens_used(tmp_path):
    img = _write_img(tmp_path)
    with patch.object(vision, "_get_client", return_value=_fake_client()):
        r = vision.analyze_image(img, "q")
    assert r["ok"] is True
    assert r["tokens_used"] == 100
    assert r["evidence_quality"] == "suggestive"
