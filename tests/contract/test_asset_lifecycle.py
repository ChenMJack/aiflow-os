"""UI P2：角色/剧本新建与删除。"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core import session_lock
from aiflow.tools.asset_edit import create_asset, delete_asset
from aiflow.tools.playbooks import validate_playbooks
from aiflow.tools.roles import show_role


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    (vault / "roles").mkdir(parents=True)
    (vault / "playbooks").mkdir(parents=True)
    return vault


def test_create_role_dry_run_then_write(tmp_path):
    vault = _vault(tmp_path)
    dry = create_asset("role", "new-role", vault_root=vault)
    assert dry.ok and dry.data["dry_run"] is True
    assert not (vault / "roles" / "new-role").exists()

    wet = create_asset("role", "new-role", vault_root=vault, yes=True)
    assert wet.ok, wet.to_dict()
    assert (vault / "roles" / "new-role" / "role.yaml").is_file()
    assert (vault / "roles" / "new-role" / "SKILL.md").is_file()
    assert show_role("new-role", vault_root=vault).ok


def test_create_playbook_writes_valid_asset(tmp_path):
    vault = _vault(tmp_path)
    (vault / "roles" / "reviewer").mkdir()
    (vault / "roles" / "reviewer" / "role.yaml").write_text(
        "name: reviewer\nversion: 1\n", encoding="utf-8",
    )
    r = create_asset("playbook", "new_playbook", vault_root=vault, yes=True)
    assert r.ok, r.to_dict()
    assert (vault / "playbooks" / "new_playbook.yaml").is_file()
    result = validate_playbooks(vault_root=vault)
    assert result.ok, result.to_dict()


def test_create_existing_requires_force_or_from(tmp_path):
    vault = _vault(tmp_path)
    assert create_asset("role", "new-role", vault_root=vault, yes=True).ok
    again = create_asset("role", "new-role", vault_root=vault, yes=True)
    assert not again.ok
    force_no_source = create_asset("role", "new-role", vault_root=vault, yes=True, force=True)
    assert not force_no_source.ok


def test_delete_moves_to_trash(tmp_path):
    vault = _vault(tmp_path)
    assert create_asset("role", "new-role", vault_root=vault, yes=True).ok
    dry = delete_asset("role", "new-role", vault_root=vault)
    assert dry.ok and dry.data["dry_run"] is True
    assert (vault / "roles" / "new-role").exists()

    wet = delete_asset("role", "new-role", vault_root=vault, yes=True)
    assert wet.ok, wet.to_dict()
    assert not (vault / "roles" / "new-role").exists()
    assert Path(wet.data["trash"]).exists()


def test_delete_blocked_by_stage_lock(tmp_path):
    vault = _vault(tmp_path)
    assert create_asset("role", "new-role", vault_root=vault, yes=True).ok
    session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    r = delete_asset("role", "new-role", vault_root=vault, yes=True)
    assert not r.ok
    assert "stage" in r.errors[0].message
    assert (vault / "roles" / "new-role").exists()


def test_cli_create_and_delete(tmp_path, capsys):
    from aiflow.cli import main
    vault = _vault(tmp_path)
    rc = main([
        "edit", "create", "role", "cli-role", "--vault-root", str(vault), "--yes",
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True
    assert (vault / "roles" / "cli-role" / "role.yaml").is_file()

    rc = main([
        "edit", "delete", "role", "cli-role", "--vault-root", str(vault), "--yes",
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True
    assert not (vault / "roles" / "cli-role").exists()
