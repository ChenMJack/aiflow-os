"""`aiflow conductor status`：只读状态，与 dashboard 同源。

覆盖：从 profile 自动解析项目名、输出当前阶段/下一步、未知项目给可操作错误。
"""
from __future__ import annotations

import json

from aiflow import cli
from aiflow.core.paths import workspace_dir_for
from aiflow.core.vault_seed import seed_vault
from aiflow.tools.conductor import conductor_start, conductor_status


def _setup(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    src = root / "src"
    src.mkdir()
    (src / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")

    data = tmp_path / "data"
    ws = workspace_dir_for(root, data_root=data)
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        "  name: demo\n"
        "  type: c-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  adapter: qmake\n"
        "deploy:\n"
        "  adapter: ssh\n",
        encoding="utf-8",
    )
    vault = tmp_path / "vault"
    seed_vault(vault)
    return data, profile, vault


def test_status_resolves_project_from_profile(tmp_path):
    data, profile, vault = _setup(tmp_path)
    started = conductor_start(
        profile=str(profile),
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
    )
    assert started.ok, started.to_dict()

    r = conductor_status(
        profile=str(profile), vault_root=str(vault), data_root=str(data)
    )

    assert r.ok, r.to_dict()
    assert r.data["project"] == "demo"
    assert r.data["resolved_from"] == "profile"
    text = r.data["text"]
    assert "Project: demo" in text
    assert "Stage:" in text
    assert "Role:" in text


def test_status_unknown_project_is_actionable(tmp_path):
    data, _profile, vault = _setup(tmp_path)

    r = conductor_status(project="no-such-project", vault_root=str(vault))

    assert not r.ok
    assert any("--project" in a for a in r.to_dict()["next_actions"])


def test_status_cli_json(tmp_path, capsys):
    data, profile, vault = _setup(tmp_path)
    started = conductor_start(
        profile=str(profile),
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
    )
    assert started.ok, started.to_dict()

    rc = cli.main([
        "conductor", "status", "--project", "demo",
        "--vault-root", str(vault), "--json",
    ])

    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["data"]["project"] == "demo"
    assert "text" in payload["data"]