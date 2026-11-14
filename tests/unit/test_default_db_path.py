"""T-1.4：默认 --db 路径在 data/workspaces/<name>_<hash>/ 下，不在 CWD。"""
from __future__ import annotations

from pathlib import Path


def test_default_db_path_is_under_workspaces(tmp_path, monkeypatch):
    from aiflow.core import paths

    monkeypatch.chdir(tmp_path)
    db = Path(paths.default_db_path())

    assert db.name == "aiflow.db"
    assert db.is_relative_to(paths.WORKSPACES_DIR), f"{db} 不在 {paths.WORKSPACES_DIR} 下"
    assert not db.is_relative_to(tmp_path), f"{db} 污染了 CWD {tmp_path}"


def test_default_db_path_is_deterministic(tmp_path, monkeypatch):
    from aiflow.core import paths

    monkeypatch.chdir(tmp_path)
    assert paths.default_db_path() == paths.default_db_path()


def test_default_db_path_differs_for_different_cwd(tmp_path, monkeypatch):
    from aiflow.core import paths

    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()

    monkeypatch.chdir(a)
    da = paths.default_db_path()
    monkeypatch.chdir(b)
    db = paths.default_db_path()

    assert da != db, "不同项目应生成不同 db 路径"
