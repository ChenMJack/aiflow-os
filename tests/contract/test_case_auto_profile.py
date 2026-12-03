"""`case` 自动解析 profile：在项目目录省略 --profile 也能 save/list。

真实使用测试（2026-12-03）发现首次 `case list` 不带 --profile 会失败。
"""
from __future__ import annotations

import json

from aiflow import cli


def _profile_workspace(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    root.mkdir()
    workspaces = tmp_path / "data" / "workspaces"
    ws = workspaces / "proj_deadbeef"
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        "  name: case-auto\n"
        "  type: unknown\n"
        f"  root: {root}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("aiflow.core.paths.WORKSPACES_DIR", workspaces)
    monkeypatch.chdir(root)
    return profile


def test_case_save_and_list_resolve_profile_from_cwd(tmp_path, monkeypatch, capsys):
    _profile_workspace(tmp_path, monkeypatch)

    rc = cli.main([
        "case", "save",
        "--title", "auto profile",
        "--symptom", "UART garbage",
    ])
    saved = json.loads(capsys.readouterr().out)
    assert rc == 0, saved
    assert saved["ok"] is True

    rc = cli.main(["case", "list", "--json"])
    listed = json.loads(capsys.readouterr().out)
    assert rc == 0, listed
    assert listed["data"]["count"] == 1
    assert listed["data"]["cases"][0]["title"] == "auto profile"


def test_case_without_profile_fails_cleanly(tmp_path, monkeypatch, capsys):
    root = tmp_path / "empty"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setattr(
        "aiflow.core.paths.WORKSPACES_DIR", tmp_path / "no-workspaces"
    )

    rc = cli.main(["case", "list", "--json"])

    assert rc == 2
    assert "no profile found" in capsys.readouterr().err