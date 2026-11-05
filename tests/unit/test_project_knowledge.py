"""project_knowledge 的单元测试：load/save/校验。"""
from __future__ import annotations

import pytest
import yaml

from aiflow.core.project_knowledge import (
    ModuleInfo,
    ProjectInfo,
    ProjectKnowledge,
    load_project,
    save_project,
)


def _write(tmp_path, data: dict):
    p = tmp_path / "project.yaml"
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return p


def test_load_valid(tmp_path):
    p = _write(tmp_path, {
        "version": 1,
        "scanned_at": "2026-11-05T10:00:00Z",
        "fingerprint": "abc123",
        "project": {"type": "linux-arm", "chip": "RK3568", "board": "TQ3568"},
        "modules": [
            {"path": "app/", "files": 153, "symbols_count": 12421, "source_available": True},
            {"path": "libcore/", "files": 20, "symbols_count": 0, "source_available": False},
        ],
        "symbols_count": 12421,
        "index_path": ".aiflow/index/symbols.jsonl",
    })
    k = load_project(p)
    assert k.version == 1
    assert k.project.type == "linux-arm"
    assert k.project.chip == "RK3568"
    assert len(k.modules) == 2
    assert k.modules[1].source_available is False
    assert k.symbols_count == 12421
    assert k.index_path == ".aiflow/index/symbols.jsonl"


def test_load_missing_file(tmp_path):
    with pytest.raises(ValueError, match="not found"):
        load_project(tmp_path / "nope.yaml")


def test_load_bad_version(tmp_path):
    p = _write(tmp_path, {"version": 2, "project": {"type": "x"}})
    with pytest.raises(ValueError, match="unsupported project version"):
        load_project(p)


def test_load_missing_project_section(tmp_path):
    p = _write(tmp_path, {"version": 1})
    with pytest.raises(ValueError, match="'project' mapping"):
        load_project(p)


def test_load_module_without_path(tmp_path):
    p = _write(tmp_path, {
        "version": 1,
        "project": {"type": "x"},
        "modules": [{"files": 1}],
    })
    with pytest.raises(ValueError, match="'path'"):
        load_project(p)


def test_project_type_defaults_unknown(tmp_path):
    p = _write(tmp_path, {"version": 1, "project": {}})
    k = load_project(p)
    assert k.project.type == "unknown"


def test_save_load_roundtrip(tmp_path):
    k = ProjectKnowledge(
        version=1,
        scanned_at="2026-11-05T10:00:00Z",
        fingerprint="fp",
        project=ProjectInfo(type="qt-cmake", chip="RK3568", board="TQ3568"),
        modules=[ModuleInfo(path="app/", files=10, symbols_count=100, source_available=True)],
        symbols_count=100,
        index_path=".aiflow/index/symbols.jsonl",
    )
    out = tmp_path / ".aiflow" / "project.yaml"
    ret = save_project(k, out)
    assert ret == out.resolve()
    assert out.exists()

    k2 = load_project(out)
    assert k2.project.type == "qt-cmake"
    assert k2.modules[0].path == "app/"
    assert k2.modules[0].symbols_count == 100
    assert k2.symbols_count == 100
