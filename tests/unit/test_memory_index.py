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
    meta = memory_index.read_memory_index_meta("proj")
    assert meta is not None
    assert meta["record_count"] == 2
    assert meta["model"] == "bge-m3"
    assert meta["source_hash"]
    assert built.data["meta_path"] == str(memory_index.memory_meta_path("proj"))

    found = memory_index.search_memory_index(
        "proj", "入口", top_k=2, embed_fn=_fake_embed, vault_root=vault,
    )
    assert found.ok, found.to_dict()
    top = found.data["results"][0]
    assert "入口" in top["summary"]
    assert top["vector_score"] > 0.9
    assert found.data["stale"] is False


def test_memory_index_reports_stale_after_change(tmp_path, monkeypatch):
    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "stale-data")
    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="入口 app_init", vault_root=vault,
    ).ok
    built = memory_index.build_memory_index("proj", vault_root=vault, embed_fn=_fake_embed)
    assert built.ok, built.to_dict()
    status = memory_index.memory_index_status("proj", vault_root=vault)
    assert status["stale"] is False

    assert append_memory(
        "proj", type="risk", summary="新增风险", vault_root=vault,
    ).ok
    status = memory_index.memory_index_status("proj", vault_root=vault)
    assert status["stale"] is True
    assert "memory file changed" in status["reasons"]
    assert "active record count changed" in status["reasons"]

    found = memory_index.search_memory_index(
        "proj", "入口", embed_fn=_fake_embed, vault_root=vault,
    )
    assert found.ok, found.to_dict()
    assert found.data["stale"] is True


def test_doctor_reports_stale_index(tmp_path, monkeypatch):
    from aiflow.tools.memory_store import doctor_memory

    monkeypatch.setattr(memory_index, "DATA_DIR", tmp_path / "doctor-index")
    monkeypatch.setattr("aiflow.core.paths.DATA_DIR", tmp_path / "doctor-index")
    models = tmp_path / "models"
    (models / "bge-m3").mkdir(parents=True)
    (models / "bge-m3" / "config.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr("aiflow.core.paths.MODELS_DIR", models)
    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "0")
    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="入口 app_init", vault_root=vault,
    ).ok
    assert memory_index.build_memory_index("proj", vault_root=vault, embed_fn=_fake_embed).ok
    assert append_memory(
        "proj", type="risk", summary="新增风险", vault_root=vault,
    ).ok

    checked = doctor_memory("proj", vault_root=vault)
    assert checked.ok, checked.to_dict()
    assert checked.data["rag"]["index_stale"] is True
    assert any("stale" in item for item in checked.data["recommendations"])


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
