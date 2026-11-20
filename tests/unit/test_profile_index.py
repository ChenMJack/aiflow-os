"""P2-17：resolve_profile_path 的 O(1) 工作区索引契约。

位置：tests/unit/test_profile_index.py —— 验证 WORKSPACES_DIR/index.json 的
建立、命中、失效回退与无痕属性。
依赖：pytest、tmp_path、aiflow.core.profile、aiflow.core.paths。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.core import paths
from aiflow.core.profile import resolve_profile_path


def _make_project(tmp_path: Path, name: str) -> Path:
    proj = tmp_path / name
    proj.mkdir()
    return proj


def _make_workspace(workspaces: Path, dirname: str, root: Path) -> Path:
    ws = workspaces / dirname
    ws.mkdir(parents=True)
    (ws / "profile.yaml").write_text(
        "version: 2\n"
        "project:\n"
        f"  name: {dirname}\n"
        "  type: qt-qmake\n"
        f"  root: {root}\n",
        encoding="utf-8",
    )
    return ws


@pytest.fixture()
def workspaces(tmp_path, monkeypatch):
    ws_dir = tmp_path / "workspaces"
    ws_dir.mkdir()
    monkeypatch.setattr(paths, "WORKSPACES_DIR", ws_dir)
    return ws_dir


def _index_file(workspaces: Path) -> Path:
    return workspaces / "index.json"


def test_first_resolve_builds_index_and_second_call_skips_scan(workspaces, tmp_path, monkeypatch):
    proj = _make_project(tmp_path, "proj_a")
    _make_workspace(workspaces, "proj_a_deadbeef", proj)

    first = resolve_profile_path(proj)
    assert first == workspaces / "proj_a_deadbeef" / "profile.yaml"
    assert _index_file(workspaces).exists(), "首次解析后应建立 index.json"
    data = json.loads(_index_file(workspaces).read_text(encoding="utf-8"))
    assert data["projects"][str(proj.resolve())] == "proj_a_deadbeef"

    def _boom(self):
        raise AssertionError("命中索引时不应线性扫描工作区目录")

    monkeypatch.setattr(Path, "iterdir", _boom)
    second = resolve_profile_path(proj)
    assert second == first


def test_index_miss_falls_back_to_scan_and_rebuilds(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj_b")
    _make_workspace(workspaces, "proj_b_cafebabe", proj)
    _index_file(workspaces).write_text(
        json.dumps({"version": 1, "projects": {"/somewhere/else": "else_00000000"}}),
        encoding="utf-8",
    )

    found = resolve_profile_path(proj)
    assert found == workspaces / "proj_b_cafebabe" / "profile.yaml"
    data = json.loads(_index_file(workspaces).read_text(encoding="utf-8"))
    assert data["projects"][str(proj.resolve())] == "proj_b_cafebabe"


def test_stale_index_entry_is_ignored_and_repaired(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj_c")
    _make_workspace(workspaces, "proj_c_11223344", proj)
    _index_file(workspaces).write_text(
        json.dumps(
            {
                "version": 1,
                "projects": {str(proj.resolve()): "deleted_deadbeef"},
            }
        ),
        encoding="utf-8",
    )

    found = resolve_profile_path(proj)
    assert found == workspaces / "proj_c_11223344" / "profile.yaml"
    data = json.loads(_index_file(workspaces).read_text(encoding="utf-8"))
    assert data["projects"][str(proj.resolve())] == "proj_c_11223344"


def test_resolve_leaves_project_dir_untouched(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj_d")
    _make_workspace(workspaces, "proj_d_55667788", proj)
    before = sorted(p.name for p in proj.iterdir())

    assert resolve_profile_path(proj) is not None

    after = sorted(p.name for p in proj.iterdir())
    assert after == before
    assert not (proj / ".aiflow").exists()
    assert _index_file(workspaces).is_relative_to(workspaces)