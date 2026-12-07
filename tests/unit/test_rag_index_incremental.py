"""P2-9：RAG 代码索引的增量更新契约。

位置：tests/unit/test_rag_index_incremental.py —— 用 fake lancedb 验证
build_index 使用 merge_insert 增量 upsert，不 drop 全表、不重复向量化。
依赖：pytest、tmp_path、aiflow.cognition.rag.indexer、fake lancedb。
"""
from __future__ import annotations

import json
import re
import sys
import types
from pathlib import Path

import pytest

from aiflow.core import paths
from aiflow.cognition.rag import embedder, indexer


class FakeMerge:
    def __init__(self, table: "FakeTable", key: str):
        self.table = table
        self.key = key
        self.matched = False
        self.not_matched = False

    def when_matched_update_all(self):
        self.matched = True
        return self

    def when_not_matched_insert_all(self):
        self.not_matched = True
        return self

    def execute(self, rows):
        self.table.merge_calls.append(
            (self.key, self.matched, self.not_matched, len(rows))
        )
        index = {row["id"]: i for i, row in enumerate(self.table.rows)}
        for row in rows:
            row = dict(row)
            if row["id"] in index:
                self.table.rows[index[row["id"]]] = row
            else:
                self.table.rows.append(row)


class FakeTable:
    def __init__(self, rows):
        self.rows = [dict(r) for r in (rows or [])]
        self.deletes: list[str] = []
        self.merge_calls: list[tuple] = []

    def delete(self, expr: str) -> None:
        self.deletes.append(expr)
        names = {m.replace("''", "'") for m in re.findall(r"'((?:[^']|'')*)'", expr)}
        self.rows = [r for r in self.rows if r.get("file") not in names]

    def merge_insert(self, key: str) -> FakeMerge:
        return FakeMerge(self, key)


class FakeDB:
    def __init__(self):
        self.tables: dict[str, FakeTable] = {}
        self.dropped: list[str] = []

    def table_names(self):
        return list(self.tables)

    def create_table(self, name, data):
        self.tables[name] = FakeTable(data)
        return self.tables[name]

    def open_table(self, name):
        return self.tables[name]

    def drop_table(self, name):
        self.dropped.append(name)
        self.tables.pop(name, None)


@pytest.fixture()
def project(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "profile.yaml").write_text(
        "version: 1\nproject:\n  name: demo\n  type: python\n  root: .\n",
        encoding="utf-8",
    )
    (proj / "a.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")

    dbs: dict[str, FakeDB] = {}
    fake_lancedb = types.SimpleNamespace(
        connect=lambda path: dbs.setdefault(str(path), FakeDB())
    )
    monkeypatch.setitem(sys.modules, "lancedb", fake_lancedb)

    embed_calls: list[list[str]] = []
    embed_state = {"dim": 4}

    def fake_embed(texts):
        embed_calls.append(list(texts))
        return [[0.1] * embed_state["dim"] for _ in texts]

    monkeypatch.setattr(embedder, "embed_texts", fake_embed)
    return {
        "path": proj / "profile.yaml",
        "root": proj,
        "dbs": dbs,
        "embed_calls": embed_calls,
        "embed_state": embed_state,
        "db_dir": tmp_path / "data" / "rag_db" / "demo",
    }


def _db(project) -> FakeDB:
    return next(iter(project["dbs"].values()))


def _table(project) -> FakeTable:
    return _db(project).tables["code_chunks"]


def test_first_index_creates_table_with_stable_ids_and_manifest(project):
    r = indexer.build_index(str(project["path"]))
    assert r.ok, r.errors

    rows = _table(project).rows
    assert rows, "应写入代码块"
    assert all("id" in row and "vector" in row for row in rows)
    assert len({row["id"] for row in rows}) == len(rows)
    manifest = project["db_dir"] / "index_manifest.json"
    assert manifest.exists()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert "a.py" in data["files"]


def test_max_files_and_chunks_bound_the_index(project):
    r = indexer.build_index(
        str(project["path"]), max_files=1, max_chunks=1, batch_size=1,
    )
    assert r.ok, r.errors
    assert "truncated" in r.data
    assert r.data["files_indexed"] <= 1
    assert r.data["chunks_indexed"] <= 1


def test_second_index_skips_unchanged_files_and_never_drops(project):
    assert indexer.build_index(str(project["path"])).ok
    first_embed_count = len(project["embed_calls"])
    rows_before = [dict(r) for r in _table(project).rows]

    def _boom(name):
        raise AssertionError("增量更新不应 drop 已存在的表")

    _db(project).drop_table = _boom
    r = indexer.build_index(str(project["path"]))
    assert r.ok, r.errors
    assert len(project["embed_calls"]) == first_embed_count, "未变化文件不应重新向量化"
    assert [dict(r) for r in _table(project).rows] == rows_before
    assert r.data["files_updated"] == 0
    assert r.data["chunks_updated"] == 0


def test_changed_file_upserts_without_duplicate_rows(project):
    assert indexer.build_index(str(project["path"])).ok
    (project["root"] / "a.py").write_text("def foo():\n    return 2\n", encoding="utf-8")

    r = indexer.build_index(str(project["path"]))
    assert r.ok, r.errors
    rows = _table(project).rows
    assert len({row["id"] for row in rows}) == len(rows)
    assert any("return 2" in row["content"] for row in rows)
    assert not any("return 1" in row["content"] for row in rows)
    assert _table(project).merge_calls, "应通过 merge_insert 写入变更块"
    assert r.data["files_updated"] == 1


def test_removed_file_rows_are_deleted(project):
    (project["root"] / "b.py").write_text("def bar():\n    return 3\n", encoding="utf-8")
    assert indexer.build_index(str(project["path"])).ok
    assert any(row["file"] == "b.py" for row in _table(project).rows)

    (project["root"] / "b.py").unlink()
    r = indexer.build_index(str(project["path"]))
    assert r.ok, r.errors
    assert not any(row["file"] == "b.py" for row in _table(project).rows)
    assert r.data["files_removed"] == 1
    manifest = json.loads(
        (project["db_dir"] / "index_manifest.json").read_text(encoding="utf-8")
    )
    assert "b.py" not in manifest["files"]


def test_model_signature_change_forces_full_rebuild(project, monkeypatch):
    """C6：旧 512 维索引遇到新 1024 维模型时必须整表重建，而不是跳过/merge。"""
    monkeypatch.setattr(
        embedder, "model_signature",
        lambda: {"name": "fake", "dim": project["embed_state"]["dim"]},
    )
    assert indexer.build_index(str(project["path"])).ok
    first_embed_calls = len(project["embed_calls"])
    assert all(len(row["vector"]) == 4 for row in _table(project).rows)

    project["embed_state"]["dim"] = 8
    r = indexer.build_index(str(project["path"]))

    assert r.ok, r.errors
    assert len(project["embed_calls"]) > first_embed_calls, "模型变化必须重新向量化"
    assert all(len(row["vector"]) == 8 for row in _table(project).rows)
    assert "code_chunks" in _db(project).dropped
    manifest = json.loads(
        (project["db_dir"] / "index_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["version"] == 2
    assert manifest["model"] == {"name": "fake", "dim": 8}