"""记忆向量索引：build/search（用 fake embedder，不加载 bge-m3）。"""
from __future__ import annotations

import pytest

pytest.importorskip("lancedb")

from aiflow.cognition.rag import memory_index  # noqa: E402
from aiflow.tools.memory_store import append_memory  # noqa: E402
from aiflow.tools.project import attach_project  # noqa: E402


def _vault(tmp_path):
    code = tmp_path / "proj"
    code.mkdir()
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault


def _fake_embed(texts):
    out = []
    for text in texts:
        out.append([
            1.0 if "入口" in text else 0.0,
            1.0 if "指针" in text else 0.0,
            0.1,
        ])
    return out


def test_build_and_search_memory_index(tmp_path, monkeypatch):
    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "index-data")
    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="入口 app_init 初始化链",
        anchors=["入口"], task="T-1", stage="architecture", vault_root=vault,
    ).ok
    assert append_memory(
        "proj", type="risk", summary="指针 malloc 未判空",
        anchors=["指针"], task="T-1", stage="risks", vault_root=vault,
    ).ok

    built = memory_index.build_memory_index(
        "proj", vault_root=vault, embed_fn=_fake_embed,
    )
    assert built.ok, built.to_dict()
    assert built.data["count"] == 2

    found = memory_index.search_memory_index(
        "proj", "入口", top_k=2, embed_fn=_fake_embed,
    )
    assert found.ok, found.to_dict()
    top = found.data["results"][0]
    assert "入口" in top["summary"]
    assert top["vector_score"] > 0.9


def test_search_missing_index(tmp_path, monkeypatch):
    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "missing")
    found = memory_index.search_memory_index("proj", "x", embed_fn=_fake_embed)
    assert not found.ok
    assert "not found" in found.errors[0].message


def test_build_without_records(tmp_path, monkeypatch):
    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "empty")
    vault = _vault(tmp_path)
    built = memory_index.build_memory_index(
        "proj", vault_root=vault, embed_fn=_fake_embed,
    )
    assert built.ok
    assert built.data["status"] == "no_records"

def test_build_memory_index_surfaces_memory_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "guard-data")
    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="entry", vault_root=vault,
    ).ok

    def boom(_texts):
        raise RuntimeError("内存不足：test")

    built = memory_index.build_memory_index(
        "proj", vault_root=vault, embed_fn=boom,
    )
    assert not built.ok
    assert "内存不足" in built.errors[0].message
