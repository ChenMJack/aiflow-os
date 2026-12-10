"""P1-12 红阶段：retrieve_context 的 RAG fallback 附加 warnings。

位置：tests/unit/test_retrieve_rag_fallback_warning.py
依赖：aiflow/cognition/retrieve.py 的 retrieve_context
      aiflow/cognition/rag/retriever.py 的 search_code（被 patch）
被依赖：无（独立测试）

对应 docs/HISTORY/TESTING_2026-11-30.md T-6.3。
三种 warning：rag_unavailable（import 失败）/ rag_failed（search_code 异常或 ok=False）/ rag_empty（ok=True 但无结果）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

from aiflow.cognition.analyze import analyze_project
from aiflow.cognition.retrieve import retrieve_context


def _mk_indexed_project(tmp_path: Path, files: dict[str, str]) -> Path:
    """同 test_retrieve.py 的 fixture：建项目 → 写 profile → analyze 生成索引。"""
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    af = tmp_path / ".aiflow"
    af.mkdir(exist_ok=True)
    prof = {
        "version": 1,
        "project": {"name": "demo", "type": "linux-arm", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "modules": [{"path": "app/", "source_available": True}],
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    r = analyze_project(str(pp))
    assert r.ok, r.to_dict()
    return pp


# ===== 4 条红：RAG fallback 三种失败路径都要有 warnings =====

def test_retrieve_rag_unavailable_warns(monkeypatch, tmp_path):
    """RAG 模块 import 失败 → warnings 含 rag_unavailable。"""
    pp = _mk_indexed_project(tmp_path, {"app/dummy.py": "def foo():\n    pass\n"})
    monkeypatch.setitem(sys.modules, "aiflow.cognition.rag.retriever", None)
    r = retrieve_context(str(pp), "ZZZ_NOMATCH_TOKEN")
    assert r.ok
    assert r.data["count"] == 0
    warnings = r.data.get("warnings", [])
    assert any("rag_unavailable" in w for w in warnings), f"warnings: {warnings}"


def test_retrieve_rag_raises_warns(monkeypatch, tmp_path):
    """search_code 抛异常 → warnings 含 rag_failed。"""
    pp = _mk_indexed_project(tmp_path, {"app/dummy.py": "def foo():\n    pass\n"})
    from aiflow.cognition.rag import retriever as _rag_retriever

    def fake_search_code(*a, **kw):
        raise RuntimeError("RAG service down")

    monkeypatch.setattr(_rag_retriever, "search_code", fake_search_code)
    r = retrieve_context(str(pp), "ZZZ_NOMATCH_TOKEN")
    assert r.ok
    assert r.data["count"] == 0
    warnings = r.data.get("warnings", [])
    assert any("rag_failed" in w for w in warnings), f"warnings: {warnings}"


def test_retrieve_rag_returns_failure_warns(monkeypatch, tmp_path):
    """search_code 返回 ok=False → warnings 含 rag_failed。"""
    pp = _mk_indexed_project(tmp_path, {"app/dummy.py": "def foo():\n    pass\n"})
    from aiflow.core.result import make_failure
    from aiflow.cognition.rag import retriever as _rag_retriever

    def fake_search_code(*a, **kw):
        return make_failure("rag_search", errors=[{"type": "env", "message": "no index"}])

    monkeypatch.setattr(_rag_retriever, "search_code", fake_search_code)
    r = retrieve_context(str(pp), "ZZZ_NOMATCH_TOKEN")
    assert r.ok
    assert r.data["count"] == 0
    warnings = r.data.get("warnings", [])
    assert any("rag_failed" in w for w in warnings), f"warnings: {warnings}"


def test_retrieve_rag_returns_empty_warns(monkeypatch, tmp_path):
    """RAG 返回空结果 → warnings 含 rag_empty。"""
    pp = _mk_indexed_project(tmp_path, {"app/dummy.py": "def foo():\n    pass\n"})
    from aiflow.core.result import make_success
    from aiflow.cognition.rag import retriever as _rag_retriever

    def fake_search_code(*a, **kw):
        return make_success("rag_search", data={"query": "x", "results": []})

    monkeypatch.setattr(_rag_retriever, "search_code", fake_search_code)
    r = retrieve_context(str(pp), "ZZZ_NOMATCH_TOKEN")
    assert r.ok
    assert r.data["count"] == 0
    warnings = r.data.get("warnings", [])
    assert any("rag_empty" in w for w in warnings), f"warnings: {warnings}"


# ===== 2 条保护性绿：正常路径不要误报 warning =====

def test_retrieve_rag_hit_no_warning(monkeypatch, tmp_path):
    """RAG 返回结果 → warnings 为空，count>0。"""
    pp = _mk_indexed_project(tmp_path, {"app/dummy.py": "def foo():\n    pass\n"})
    from aiflow.core.result import make_success
    from aiflow.cognition.rag import retriever as _rag_retriever

    def fake_search_code(*a, **kw):
        return make_success("rag_search", data={
            "query": "x",
            "results": [{"file": "app/dummy.py", "score": 0.1, "snippet": "def foo()"}],
        })

    monkeypatch.setattr(_rag_retriever, "search_code", fake_search_code)
    r = retrieve_context(str(pp), "ZZZ_NOMATCH_TOKEN")
    assert r.ok
    assert r.data["count"] == 1
    assert r.data.get("warnings", []) == []


def test_retrieve_regular_hit_skips_rag(monkeypatch, tmp_path):
    """常规检索命中 → RAG 不调用，warnings 为空。"""
    pp = _mk_indexed_project(tmp_path, {
        "app/ui.py": "class PageStack:\n    def pop(self):\n        return None\n",
    })
    from aiflow.cognition.rag import retriever as _rag_retriever
    called = {"n": 0}

    def fake_search_code(*a, **kw):
        called["n"] += 1
        raise RuntimeError("should not be called")

    monkeypatch.setattr(_rag_retriever, "search_code", fake_search_code)
    r = retrieve_context(str(pp), "PageStack pop")
    assert r.ok
    assert r.data["count"] >= 1
    assert called["n"] == 0
    assert r.data.get("warnings", []) == []
