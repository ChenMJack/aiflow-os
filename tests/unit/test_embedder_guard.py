"""RAG embedder 内存护栏与线程限制（不加载真实模型）。"""
from __future__ import annotations

import pytest

from aiflow.cognition.rag import embedder


def test_memory_guard_rejects_low_available(monkeypatch):
    monkeypatch.setattr(embedder, "_available_mb", lambda: 1000)
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "3500")
    with pytest.raises(RuntimeError, match="内存不足"):
        embedder._check_memory()


def test_memory_guard_can_be_disabled(monkeypatch):
    monkeypatch.setattr(embedder, "_available_mb", lambda: 1000)
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "0")
    embedder._check_memory()  # 不抛异常


def test_memory_guard_allows_enough(monkeypatch):
    monkeypatch.setattr(embedder, "_available_mb", lambda: 4096)
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "3500")
    embedder._check_memory()


def test_thread_config_sets_defaults(monkeypatch):
    for key in embedder._THREAD_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("AIFLOW_RAG_THREADS", "3")
    embedder._configure_threads()
    for key in embedder._THREAD_KEYS:
        assert embedder.os.environ[key] == "3"


def test_invalid_threshold_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "nope")
    assert embedder._min_free_mb() == embedder._MIN_FREE_MB_DEFAULT
