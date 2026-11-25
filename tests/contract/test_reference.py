"""C4：外部资料索引 reference add/list/index 契约。

位置：tests/contract/test_reference.py
依赖：pytest、aiflow.tools.reference、aiflow.cli。
被依赖：无。

契约：
  - 默认只记原路径，不复制公司文件；--copy 才复制到工具侧 references/；
  - index.json 原子写；重复登记幂等；
  - index 只刷新元数据（大小/哈希/是否缺失），不建 RAG；
  - 项目目录零写入；CLI 可用。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow import cli
from aiflow.tools.reference import add_reference, index_references, list_references


@pytest.fixture
def profile_file(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    data_root = tmp_path / "companydata"
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: reference-test\n"
        "  type: mcu-keil\n"
        f"  root: {root}\n"
        "company:\n"
        "  name: acme\n"
        f"  data_root: {data_root}\n",
        encoding="utf-8",
    )
    return p, root, data_root


def _pdf(tmp_path: Path) -> Path:
    d = tmp_path / "docs"
    d.mkdir()
    p = d / "hc32.pdf"
    p.write_bytes(b"%PDF-1.4\nfake datasheet\n")
    return p


def test_add_path_only_does_not_copy(profile_file, tmp_path):
    p, project_root, data_root = profile_file
    src = _pdf(tmp_path)

    r = add_reference(str(p), path=str(src), title="HC32 手册", ref_type="datasheet")

    assert r.ok, r.to_dict()
    entry = r.data["reference"]
    assert entry["source_path"] == str(src.resolve())
    assert entry["stored_path"] == ""
    assert entry["rag_eligible"] is True
    assert Path(r.data["index_path"]).is_file()
    assert list(project_root.rglob("*")) == []
    assert not list((data_root / "workspaces").glob("*/references/hc32.pdf"))


def test_add_copy_writes_tool_side_file(profile_file, tmp_path):
    p, _project_root, data_root = profile_file
    src = _pdf(tmp_path)

    r = add_reference(str(p), path=str(src), title="HC32 手册", ref_type="datasheet", copy=True)

    assert r.ok, r.to_dict()
    stored = Path(r.data["reference"]["stored_path"])
    assert stored.is_file()
    assert stored.parent.name == "references"
    assert str(data_root) in str(stored)
    assert stored.read_bytes() == src.read_bytes()


def test_add_is_idempotent(profile_file, tmp_path):
    p, _project_root, _data_root = profile_file
    src = _pdf(tmp_path)

    first = add_reference(str(p), path=str(src), title="HC32", ref_type="datasheet")
    second = add_reference(str(p), path=str(src), title="HC32", ref_type="datasheet")

    assert first.ok and second.ok
    assert second.data["duplicate"] is True
    listed = list_references(str(p))
    assert listed.data["count"] == 1


def test_index_refreshes_metadata_and_detects_missing(profile_file, tmp_path):
    p, _project_root, _data_root = profile_file
    src = _pdf(tmp_path)
    r = add_reference(str(p), path=str(src), title="HC32", ref_type="datasheet", copy=True)
    stored = Path(r.data["reference"]["stored_path"])
    stored.write_bytes(b"%PDF-1.4\nupdated datasheet\n")

    r2 = index_references(str(p))
    assert r2.ok
    assert r2.data["refreshed"] == 1
    assert r2.data["missing"] == 0
    assert r2.data["rag_eligible"] == 1
    entry = list_references(str(p)).data["references"][0]
    assert entry["size"] == stored.stat().st_size

    stored.unlink()
    src.unlink()
    r3 = index_references(str(p))
    assert r3.ok
    assert r3.data["missing"] == 1


def test_add_missing_file_fails(profile_file, tmp_path):
    p, _project_root, _data_root = profile_file
    r = add_reference(str(p), path=str(tmp_path / "nope.pdf"))
    assert not r.ok


def test_cli_add_list_index(profile_file, tmp_path, capsys):
    p, _project_root, _data_root = profile_file
    src = _pdf(tmp_path)

    rc = cli.main([
        "reference", "add", "--profile", str(p), "--path", str(src),
        "--title", "HC32", "--type", "datasheet", "--copy", "--json",
    ])
    assert rc == 0
    add_out = json.loads(capsys.readouterr().out)
    assert add_out["ok"] is True
    assert add_out["data"]["reference"]["stored_path"]

    rc = cli.main(["reference", "list", "--profile", str(p), "--json"])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["data"]["count"] == 1

    rc = cli.main(["reference", "index", "--profile", str(p), "--json"])
    assert rc == 0
    idx = json.loads(capsys.readouterr().out)
    assert idx["data"]["refreshed"] == 1