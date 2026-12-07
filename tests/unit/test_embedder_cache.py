"""P1-7：embedder 模型模块级单例缓存。

位置：tests/unit/test_embedder_cache.py。
依赖：aiflow.cognition.rag.embedder。
契约：
  1) get_model() 在进程内只加载一次，后续调用返回同一实例；
  2) 加载失败不写入缓存，下一次调用会重试；
  3) embed_texts() 多次调用复用同一模型，但每次都执行 encode；
  4) 并发调用只触发一次加载（锁保护）。
"""
from __future__ import annotations

import importlib
import threading
import time

import pytest


def _mod():
    return importlib.import_module("aiflow.cognition.rag.embedder")


def _reset(embedder) -> None:
    cache = getattr(embedder, "_MODEL_CACHE", None)
    if cache is None:
        pytest.fail("_MODEL_CACHE 未实现（P1-7 待修）")
    cache.clear()


def _require_loader(embedder):
    loader = getattr(embedder, "_load_model", None)
    if loader is None or not callable(loader):
        pytest.fail("_load_model 未实现（P1-7 待修）")
    return loader


class _Encoded:
    def __init__(self, n: int):
        self.n = n

    def tolist(self) -> list[list[float]]:
        return [[0.0]] * self.n


class FakeModel:
    def __init__(self):
        self.calls: list[list[str]] = []

    def encode(self, texts, normalize_embeddings=True):
        self.calls.append(list(texts))
        return _Encoded(len(texts))


def test_get_model_is_cached(tmp_path, monkeypatch):
    embedder = _mod()
    _reset(embedder)
    _require_loader(embedder)
    fake = FakeModel()
    loads: list[int] = []

    def fake_load():
        loads.append(1)
        return fake

    monkeypatch.setattr(embedder, "_load_model", fake_load)

    assert embedder.get_model() is fake
    assert embedder.get_model() is fake
    assert len(loads) == 1


def test_failed_load_is_not_cached(tmp_path, monkeypatch):
    embedder = _mod()
    _reset(embedder)
    _require_loader(embedder)
    fake = FakeModel()
    calls = {"n": 0}

    def flaky_load():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("first load failed")
        return fake

    monkeypatch.setattr(embedder, "_load_model", flaky_load)

    with pytest.raises(RuntimeError, match="first load failed"):
        embedder.get_model()

    assert embedder.get_model() is fake
    assert calls["n"] == 2


def test_embed_texts_reuses_model(monkeypatch):
    embedder = _mod()
    _reset(embedder)
    _require_loader(embedder)
    fake = FakeModel()
    loads: list[int] = []

    def fake_load():
        loads.append(1)
        return fake

    monkeypatch.setattr(embedder, "_load_model", fake_load)

    out1 = embedder.embed_texts(["a"])
    out2 = embedder.embed_texts(["b", "c"])

    assert len(loads) == 1
    assert fake.calls == [["a"], ["b", "c"]]
    assert out1 == [[0.0]]
    assert out2 == [[0.0], [0.0]]


def test_concurrent_get_model_loads_once(monkeypatch):
    embedder = _mod()
    _reset(embedder)
    _require_loader(embedder)
    fake = FakeModel()
    loads: list[int] = []

    def slow_load():
        loads.append(1)
        time.sleep(0.05)
        return fake

    monkeypatch.setattr(embedder, "_load_model", slow_load)

    results: list[object] = []
    errors: list[BaseException] = []

    def worker():
        try:
            results.append(embedder.get_model())
        except BaseException as e:  # 记录线程内异常，主线程断言
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(loads) == 1
    assert all(r is fake for r in results)
    assert len(results) == 5

def test_model_signature_uses_models_dir(tmp_path, monkeypatch):
    """P4-10：模型签名必须读 AIFLOW_DATA_DIR/doctor 同一个 MODELS_DIR。"""
    embedder = _mod()
    models = tmp_path / "models"
    (models / "bge-m3").mkdir(parents=True)
    (models / "bge-m3" / "config.json").write_text('{"hidden_size": 768}', encoding="utf-8")
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", models)

    assert embedder.model_signature() == {"name": "bge-m3", "dim": 768}


def test_load_model_prefers_models_dir(tmp_path, monkeypatch):
    """P4-10：本地模型应优先从 MODELS_DIR 加载，不触发下载。"""
    import sys
    import types

    embedder = _mod()
    # 本用例验证模型路径选择，不依赖宿主机可用内存。
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "0")
    models = tmp_path / "models"
    local = models / "bge-m3"
    local.mkdir(parents=True)
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", models)

    calls: list[tuple[str, str]] = []

    class FakeST:
        def __init__(self, path, device="cpu"):
            calls.append((path, device))

    fake = types.ModuleType("sentence_transformers")
    fake.SentenceTransformer = FakeST
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake)
    monkeypatch.setattr(embedder, "_MODEL_CACHE", {})

    embedder._load_model()

    assert calls == [(str(local), "cpu")]


def test_load_model_refuses_implicit_download(tmp_path, monkeypatch):
    """缺模型时默认不联网下载；必须显式 AIFLOW_RAG_ALLOW_DOWNLOAD=1。"""
    pytest.importorskip("sentence_transformers")
    embedder = _mod()
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "0")
    monkeypatch.delenv("AIFLOW_RAG_ALLOW_DOWNLOAD", raising=False)
    monkeypatch.setattr("aiflow.core.rag_env.find_rag_model", lambda: None)

    with pytest.raises(RuntimeError, match="拒绝加载"):
        embedder._load_model()
