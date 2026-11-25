"""C6：datasheet RAG 契约（真实 PDF 解析 + OCR 边界 + 检索入口）。

覆盖：
1) 文本型 PDF：页级统计、元数据、LanceDB 表；
2) 扫描型 PDF：明确 not_implemented + ocr_required，不假装成功；
3) 混合 PDF：索引文本页，警告空页；
4) 检索：embed_query 不再 ImportError，结果带 file/page/snippet；
5) 显式路径缺失/目录大小写 PDF；
6) 分块在边界断开并保留 overlap。
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from aiflow.core import paths
from aiflow.core.result import Status
from aiflow.cognition.rag import embedder, indexer, retriever

pymupdf = pytest.importorskip("pymupdf")


# ---------------------------------------------------------------------------
# fakes：不依赖真实 lancedb / 模型
# ---------------------------------------------------------------------------

class FakeQuery:
    def __init__(self, rows: list[dict]):
        self.rows = rows

    def limit(self, k: int) -> "FakeQuery":
        return FakeQuery(self.rows[:k])

    def to_list(self) -> list[dict]:
        return self.rows


class FakeTable:
    def __init__(self, rows: list[dict], vector_dim: int | None = None):
        self.rows = [dict(r) for r in rows]
        self.last_query_vector = None
        self.vector_dim = vector_dim

    def count_rows(self) -> int:
        return len(self.rows)

    def search(self, vector):
        self.last_query_vector = vector
        return FakeQuery(self.rows)


class FakeDB:
    def __init__(self):
        self.tables: dict[str, FakeTable] = {}
        self.dropped: list[str] = []

    def table_names(self) -> list[str]:
        return list(self.tables)

    def create_table(self, name: str, data: list[dict]) -> FakeTable:
        self.tables[name] = FakeTable(data)
        return self.tables[name]

    def open_table(self, name: str) -> FakeTable:
        return self.tables[name]

    def drop_table(self, name: str) -> None:
        self.dropped.append(name)
        self.tables.pop(name, None)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    proj.mkdir()
    profile = proj / "profile.yaml"
    profile.write_text(
        "version: 1\nproject:\n  name: demo\n  type: python\n  root: .\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")

    dbs: dict[str, FakeDB] = {}
    fake_lancedb = types.SimpleNamespace(
        connect=lambda path: dbs.setdefault(str(path), FakeDB())
    )
    monkeypatch.setitem(sys.modules, "lancedb", fake_lancedb)

    embed_calls: list[list[str]] = []

    def fake_embed(texts):
        embed_calls.append(list(texts))
        return [[0.1, 0.2] for _ in texts]

    monkeypatch.setattr(embedder, "embed_texts", fake_embed)
    monkeypatch.setattr(embedder, "embed_query", lambda q: [0.1, 0.2])

    return {
        "profile": profile,
        "proj": proj,
        "dbs": dbs,
        "embed_calls": embed_calls,
        "db_dir": tmp_path / "data" / "rag_db" / "demo_datasheet",
        "tmp_path": tmp_path,
    }


def _make_pdf(path: Path, texts: list[str | None]) -> Path:
    """生成 PDF；None 表示无文本页（用矩形模拟扫描/图片页）。"""
    doc = pymupdf.open()
    for text in texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
        else:
            page.draw_rect(pymupdf.Rect(50, 50, 300, 200), color=(0, 0, 0), fill=(0.6, 0.6, 0.6))
    doc.save(str(path))
    doc.close()
    return path


def _db(env) -> FakeDB:
    return next(iter(env["dbs"].values()))


# ---------------------------------------------------------------------------
# 索引 + 元数据
# ---------------------------------------------------------------------------

def test_text_pdf_reports_pages_and_writes_metadata(env):
    pdf = _make_pdf(env["tmp_path"] / "hc32.pdf", [
        "GPIO port register address 0x40000000. P00 P01 P02.",
        "SPI timing parameters: tc(SCK), tw(SCKH), tsu(MI).",
    ])

    r = indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(pdf))

    assert r.ok, r.errors
    data = r.data
    assert data["status"] == "ready"
    assert data["ocr_required"] is False
    assert data["files_indexed"] == 1
    assert data["pages_total"] == 2
    assert data["pages_with_text"] == 2
    assert data["pages_without_text"] == 0
    assert data["chunks_indexed"] >= 2

    stats = data["files"][0]
    assert stats["kind"] == "text"
    assert stats["name"] == "hc32.pdf"
    assert stats["pages_total"] == 2
    assert len(stats["sha256"]) == 64

    assert "datasheet_chunks" in _db(env).tables

    meta = json.loads((env["db_dir"] / "datasheet_meta.json").read_text(encoding="utf-8"))
    assert meta["version"] == 1
    assert meta["status"] == "ready"
    assert meta["model"]["name"] == "bge-m3"
    assert meta["model"]["dim"] == 2
    assert meta["files"][0]["kind"] == "text"


def test_scanned_pdf_returns_ocr_required_not_success(env):
    pdf = _make_pdf(env["tmp_path"] / "scanned.pdf", [None, None])

    r = indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(pdf))

    assert not r.ok
    assert r.status is Status.NOT_IMPLEMENTED
    assert r.exit_code == 3
    assert r.data["ocr_required"] is True
    assert r.data["status"] == "ocr_required"
    assert r.data["files"][0]["kind"] == "scanned"
    assert r.data["pages_without_text"] == 2
    assert any("OCR" in w for w in r.warnings)
    assert not env["dbs"], "OCR-only 不应创建 LanceDB 表"

    meta = json.loads((env["db_dir"] / "datasheet_meta.json").read_text(encoding="utf-8"))
    assert meta["status"] == "ocr_required"
    assert meta["ocr_required"] is True


def test_mixed_pdf_indexes_text_and_warns_about_empty_pages(env):
    pdf = _make_pdf(env["tmp_path"] / "mixed.pdf", [
        "Register map: CTRL at 0x00, STATUS at 0x04.",
        None,
    ])

    r = indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(pdf))

    assert r.ok, r.errors
    assert r.data["status"] == "partial"
    assert r.data["ocr_required"] is False
    assert r.data["pages_total"] == 2
    assert r.data["pages_with_text"] == 1
    assert r.data["pages_without_text"] == 1
    assert r.data["files"][0]["kind"] == "mixed"
    assert r.data["files"][0]["empty_pages"] == [2]
    assert any("页 2" in w or "[2]" in w for w in r.warnings)


def test_missing_explicit_path_fails(env):
    r = indexer.build_datasheet_index(
        str(env["profile"]), pdf_path=str(env["tmp_path"] / "nope.pdf")
    )
    assert not r.ok
    assert any("not found" in e.message for e in r.errors)


def test_directory_indexes_uppercase_and_lowercase_pdfs(env):
    d = env["tmp_path"] / "datasheets"
    d.mkdir()
    _make_pdf(d / "A.PDF", ["Alpha register 0x10"])
    _make_pdf(d / "b.pdf", ["Beta pin P00"])

    r = indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(d))

    assert r.ok, r.errors
    assert r.data["files_indexed"] == 2
    assert r.data["pages_total"] == 2
    assert {f["name"] for f in r.data["files"]} == {"A.PDF", "b.pdf"}


def test_no_pdf_found_is_explicit(env):
    r = indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(env["proj"]))
    assert r.ok
    assert r.data["status"] == "no_pdf_found"


# ---------------------------------------------------------------------------
# 检索
# ---------------------------------------------------------------------------

def test_search_datasheet_returns_file_page_snippet_and_meta(env):
    pdf = _make_pdf(env["tmp_path"] / "si24r1.pdf", [
        "SPI command register address 0x00 CONFIG.",
        "RF channel frequency 2402 MHz, power setting.",
    ])
    assert indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(pdf)).ok

    r = retriever.search_datasheet(str(env["profile"]), "SPI command", top_k=2)

    assert r.ok, r.errors
    assert r.data["status"] == "ready"
    assert r.data["ocr_required"] is False
    assert r.data["files"][0]["name"] == "si24r1.pdf"
    assert r.data["results"]
    first = r.data["results"][0]
    assert first["file"] == "si24r1.pdf"
    assert first["page"] == 1
    assert "SPI command" in first["snippet"]


def test_keyword_rerank_promotes_exact_register_name():
    rows = [
        {"content": "unrelated thermal data", "_distance": 0.50},
        {"content": "RF_CH register controls the channel", "_distance": 0.90},
    ]

    ranked = retriever._rerank_datasheet(rows, "RF_CH register")

    assert ranked[0]["content"].startswith("RF_CH")
    assert ranked[0]["_keyword_score"] > 0
    assert ranked[0]["_hybrid_score"] < ranked[1]["_hybrid_score"]


def test_search_datasheet_refuses_ocr_only_index(env):
    pdf = _make_pdf(env["tmp_path"] / "scanned.pdf", [None])
    assert not indexer.build_datasheet_index(str(env["profile"]), pdf_path=str(pdf)).ok

    r = retriever.search_datasheet(str(env["profile"]), "GPIO")

    assert not r.ok
    assert r.status is Status.NOT_IMPLEMENTED
    assert r.data["ocr_required"] is True
    assert r.next_actions


def test_search_code_uses_embed_query(env):
    """C6 回归：search_code 过去引用不存在的 embed_query 会 ImportError。"""
    db_path = paths.DATA_DIR / "rag_db" / "demo"
    db_path.mkdir(parents=True)
    db = FakeDB()
    db.tables["code_chunks"] = FakeTable([
        {"file": "main.c", "content": "void app_main(void) { }", "vector": [0.1, 0.2]},
    ])
    env["dbs"][str(db_path)] = db

    r = retriever.search_code(str(env["profile"]), "app_main")

    assert r.ok, r.errors
    assert r.data["results"][0]["file"] == "main.c"
    assert "app_main" in r.data["results"][0]["snippet"]


# ---------------------------------------------------------------------------
# 分块 / embed_query
# ---------------------------------------------------------------------------

def test_split_datasheet_text_cuts_on_newline_and_overlaps():
    text = "A" * 900 + "\n" + "B" * 900
    chunks = indexer._split_datasheet_text(text)

    assert len(chunks) == 2
    assert chunks[0].endswith("A")
    assert chunks[1].startswith("A"), "overlap 应保留上一块尾部"
    assert "B" * 900 in chunks[1]
    assert all(len(c) <= 1001 for c in chunks)


def test_split_datasheet_text_empty():
    assert indexer._split_datasheet_text("   \n  ") == []


def test_embed_query_uses_embed_texts(monkeypatch):
    monkeypatch.setattr(embedder, "embed_texts", lambda texts: [[1.0, 2.0] for _ in texts])
    assert embedder.embed_query("register") == [1.0, 2.0]


# ---------------------------------------------------------------------------
# 旧索引维度迁移（512 → 1024）
# ---------------------------------------------------------------------------

def test_search_code_reports_dimension_mismatch(env, monkeypatch):
    monkeypatch.setattr(
        retriever, "model_signature", lambda: {"name": "fake", "dim": 2}
    )
    db_path = paths.DATA_DIR / "rag_db" / "demo"
    db_path.mkdir(parents=True)
    db = FakeDB()
    db.tables["code_chunks"] = FakeTable(
        [{"file": "main.c", "content": "app", "vector": [0.1, 0.2]}],
        vector_dim=512,
    )
    env["dbs"][str(db_path)] = db

    r = retriever.search_code(str(env["profile"]), "app")

    assert not r.ok
    assert r.data["index_dim"] == 512
    assert r.data["model_dim"] == 2
    assert r.data["stale"] is True
    assert any("Rebuild" in a for a in r.next_actions)


def test_rag_status_reports_stale_and_fresh_indexes(env, monkeypatch):
    monkeypatch.setattr(
        retriever, "model_signature", lambda: {"name": "bge-m3", "dim": 1024}
    )
    code_path = paths.DATA_DIR / "rag_db" / "demo"
    ds_path = paths.DATA_DIR / "rag_db" / "demo_datasheet"
    code_path.mkdir(parents=True)
    ds_path.mkdir(parents=True)
    env["dbs"][str(code_path)] = FakeDB()
    env["dbs"][str(code_path)].tables["code_chunks"] = FakeTable(
        [{"file": "main.c", "content": "app", "vector": [0.1]}], vector_dim=512
    )
    env["dbs"][str(ds_path)] = FakeDB()
    env["dbs"][str(ds_path)].tables["datasheet_chunks"] = FakeTable(
        [{"file": "ds.pdf", "page": 1, "content": "reg", "vector": [0.1]}],
        vector_dim=1024,
    )

    r = retriever.rag_status(str(env["profile"]))

    assert r.ok, r.errors
    assert r.data["model"] == {"name": "bge-m3", "dim": 1024}
    code, datasheet = r.data["indexes"]
    assert code["vector_dim"] == 512
    assert code["stale"] is True
    assert "aiflow rag index" in code["next_action"]
    assert datasheet["vector_dim"] == 1024
    assert datasheet["stale"] is False