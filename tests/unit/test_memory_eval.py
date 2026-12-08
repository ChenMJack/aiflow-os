"""记忆评测脚本的评分逻辑（不依赖真实 vault/RAG）。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "memory_eval.py"


def _load():
    spec = importlib.util.spec_from_file_location("memory_eval_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_evaluate_scores_evidence_and_memory(monkeypatch):
    module = _load()

    class FakeResult:
        ok = True
        data = {"results": [{
            "kind": "memory",
            "title": "[summary] arch",
            "summary": "入口 app_init",
            "anchors": ["入口"],
            "evidence_refs": ["app.c:37"],
        }]}

    monkeypatch.setattr(module, "recall", lambda *a, **k: FakeResult())
    report = module.evaluate(
        "proj",
        [{"question": "入口是什么？", "expect_any": ["app_init"], "expect_kind": "memory"}],
        top_k=5,
    )
    assert report["recall_at_k"] == 1.0
    assert report["memory_hit_rate"] == 1.0
    assert report["rows"][0]["memory_hit"] is True
    assert report["rows"][0]["hit_rank"] == 1
    assert report["mrr"] == 1.0
    assert report["precision_at_1"] == 1.0


def test_evaluate_misses_when_expected_token_absent(monkeypatch):
    module = _load()

    class FakeResult:
        ok = True
        data = {"results": [{"kind": "session", "summary": "other"}]}

    monkeypatch.setattr(module, "recall", lambda *a, **k: FakeResult())
    report = module.evaluate(
        "proj",
        [{"question": "入口是什么？", "expect_any": ["app_init"]}],
        top_k=5,
    )
    assert report["recall_at_k"] == 0.0
    assert report["rows"][0]["hit"] is False
    assert report["rows"][0]["hit_rank"] is None
    assert report["mrr"] == 0.0
    assert report["precision_at_1"] == 0.0


def test_evaluate_mrr_uses_hit_rank(monkeypatch):
    module = _load()

    class FakeResult:
        ok = True
        data = {"results": [
            {"kind": "memory", "summary": "other"},
            {"kind": "memory", "summary": "入口 app_init"},
        ]}

    monkeypatch.setattr(module, "recall", lambda *a, **k: FakeResult())
    report = module.evaluate(
        "proj",
        [{"question": "入口是什么？", "expect_any": ["app_init"]}],
        top_k=5,
    )
    assert report["recall_at_k"] == 1.0
    assert report["rows"][0]["hit_rank"] == 2
    assert report["mrr"] == 0.5
    assert report["precision_at_1"] == 0.0