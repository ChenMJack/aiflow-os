"""C2：profile 按 cwd 自动解析（含父目录与嵌套项目）。

位置：tests/unit/test_profile_resolve_cwd.py
依赖：pytest、tmp_path、aiflow.core.profile、aiflow.core.paths。
被依赖：无。

契约：
  - 精确 cwd 命中保持原行为（索引 O(1)）；
  - cwd 在项目子目录时，向上找到最近的 profile；
  - 嵌套项目取最深（最具体）的 root；
  - 多候选按“深 → 浅”返回，供 MCP 选择并报告；
  - 解析不写项目目录。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.core import paths, profile as profile_mod
from aiflow.core.profile import resolve_profile_path


def _make_project(tmp_path: Path, rel: str) -> Path:
    proj = tmp_path / rel
    proj.mkdir(parents=True)
    return proj


def _make_workspace(workspaces: Path, dirname: str, root: Path) -> Path:
    ws = workspaces / dirname
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "profile.yaml").write_text(
        "version: 2\n"
        "project:\n"
        f"  name: {root.name}\n"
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


def _candidates(cwd):
    fn = getattr(profile_mod, "resolve_profile_candidates", None)
    if fn is None:
        pytest.fail("resolve_profile_candidates 未实现（C2 待做）")
    return fn(cwd)


def test_exact_cwd_still_resolves(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj")
    ws = _make_workspace(workspaces, "proj_aaaaaaaa", proj)

    assert resolve_profile_path(proj) == ws / "profile.yaml"


def test_subdir_resolves_parent_profile(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj")
    ws = _make_workspace(workspaces, "proj_bbbbbbbb", proj)
    sub = proj / "src" / "deep"
    sub.mkdir(parents=True)

    assert resolve_profile_path(sub) == ws / "profile.yaml"


def test_nested_projects_choose_deepest(workspaces, tmp_path):
    outer = _make_project(tmp_path, "outer")
    inner = outer / "inner"
    inner.mkdir()
    _make_workspace(workspaces, "outer_cccccccc", outer)
    inner_ws = _make_workspace(workspaces, "inner_dddddddd", inner)
    sub = inner / "src"
    sub.mkdir()

    assert resolve_profile_path(sub) == inner_ws / "profile.yaml"


def test_candidates_sorted_deepest_first(workspaces, tmp_path):
    outer = _make_project(tmp_path, "outer")
    inner = outer / "inner"
    inner.mkdir()
    outer_ws = _make_workspace(workspaces, "outer_eeeeeeee", outer)
    inner_ws = _make_workspace(workspaces, "inner_ffffffff", inner)
    sub = inner / "src"
    sub.mkdir()

    got = _candidates(sub)
    assert got == [inner_ws / "profile.yaml", outer_ws / "profile.yaml"]


def test_no_profile_returns_none(workspaces, tmp_path):
    lonely = _make_project(tmp_path, "lonely")

    assert resolve_profile_path(lonely) is None
    assert _candidates(lonely) == []


def test_subdir_resolution_repairs_stale_index(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj")
    ws = _make_workspace(workspaces, "proj_11223344", proj)
    (workspaces / "index.json").write_text(
        '{"version": 1, "projects": {"/elsewhere": "lost_00000000"}}',
        encoding="utf-8",
    )
    sub = proj / "sub"
    sub.mkdir()

    assert resolve_profile_path(sub) == ws / "profile.yaml"
    data = json.loads((workspaces / "index.json").read_text(encoding="utf-8"))
    assert str(proj.resolve()) in data["projects"]


def test_resolution_leaves_project_dir_untouched(workspaces, tmp_path):
    proj = _make_project(tmp_path, "proj")
    _make_workspace(workspaces, "proj_55667788", proj)
    sub = proj / "src"
    sub.mkdir()
    before = sorted(p.name for p in proj.iterdir())

    assert resolve_profile_path(sub) is not None
    assert _candidates(sub) != []

    assert sorted(p.name for p in proj.iterdir()) == before
    assert not (proj / ".aiflow").exists()