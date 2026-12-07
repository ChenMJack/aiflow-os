"""vault seed：空 vault 自动补齐 roles/playbooks。"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.paths import workspace_dir_for
from aiflow.core.vault_seed import ensure_vault_seeded, seed_vault
from aiflow.tools.conductor import conductor_start


def test_seed_empty_vault_copies_assets(tmp_path):
    vault = tmp_path / "vault"
    r = seed_vault(vault)
    assert r["ok"], r
    assert (vault / "roles" / "architect" / "role.yaml").is_file()
    assert (vault / "playbooks" / "architecture_review.yaml").is_file()
    assert {x["name"] for x in r["seeded"]} == {"roles", "playbooks", "skills"}
    assert (vault / "skills" / "docs-first" / "skill.yaml").is_file()


def test_seed_preserves_existing_files(tmp_path):
    vault = tmp_path / "vault"
    (vault / "roles" / "architect").mkdir(parents=True)
    custom = vault / "roles" / "architect" / "CUSTOM.md"
    custom.write_text("keep me", encoding="utf-8")

    r = seed_vault(vault)

    assert r["ok"], r
    assert custom.read_text(encoding="utf-8") == "keep me"
    # roles 已有文件 -> 整个目录跳过；playbooks 仍会补齐
    assert any(x["name"] == "playbooks" for x in r["seeded"])
    assert any(x["name"] == "roles" and "already" in x["reason"] for x in r["skipped"])


def test_seed_force_overwrites(tmp_path):
    vault = tmp_path / "vault"
    target = vault / "roles" / "architect" / "role.yaml"
    target.parent.mkdir(parents=True)
    target.write_text("broken", encoding="utf-8")

    r = seed_vault(vault, force=True)

    assert r["ok"], r
    assert "name: architect" in target.read_text(encoding="utf-8")


def test_ensure_is_noop_when_assets_present(tmp_path):
    vault = tmp_path / "vault"
    seed_vault(vault)

    r = ensure_vault_seeded(vault)

    assert r["ok"], r
    assert r["seeded"] == []


def test_conductor_start_seeds_empty_vault(tmp_path):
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
    r = conductor_start(
        profile=str(profile),
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
        intent="onboard",
    )

    assert r.ok, r.to_dict()
    assert (vault / "roles" / "architect" / "role.yaml").is_file()
    assert (vault / "playbooks" / "existing_code_onboarding.yaml").is_file()
    assert (vault / "skills" / "rules-extraction" / "skill.yaml").is_file()
    assert any("seeded missing vault assets" in w for w in r.data["warnings"])


def test_cli_setup_seed_vault(tmp_path, capsys):
    from aiflow.cli import _cmd_setup

    vault = tmp_path / "vault"
    rc = _cmd_setup(seed_vault=True, vault_root=str(vault))

    assert rc == 0
    out = capsys.readouterr().out
    assert "vault seed done" in out
    assert (vault / "roles" / "architect" / "role.yaml").is_file()


def test_cli_setup_seed_rejects_mixed_flags(tmp_path, capsys):
    from aiflow.cli import _cmd_setup

    rc = _cmd_setup(seed_vault=True, status=True, vault_root=str(tmp_path / "vault"))

    assert rc == 2
    assert "cannot be combined" in capsys.readouterr().err