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

ROOT = Path(__file__).resolve().parents[2]


def _temp_seed(tmp_path, monkeypatch):
    import shutil
    src = tmp_path / "seed"
    shutil.copytree(ROOT / "vault_seed", src)
    monkeypatch.setenv("AIFLOW_VAULT_SEED", str(src))
    return src


def test_seed_status_detects_missing_and_upgrades(tmp_path, monkeypatch):
    from aiflow.core.vault_seed import seed_status, seed_upgrade

    _temp_seed(tmp_path, monkeypatch)
    vault = tmp_path / "vault"
    assert seed_vault(vault)["ok"]
    target = vault / "roles" / "debugger" / "role.yaml"
    target.unlink()

    st = seed_status(vault)
    assert st["ok"]
    assert st["counts"].get("missing", 0) >= 1
    assert any(e["path"] == "roles/debugger/role.yaml" and e["status"] == "missing" for e in st["entries"])

    planned = seed_upgrade(vault, dry_run=True)
    assert "roles/debugger/role.yaml" in planned["copied"]
    assert not target.exists()

    applied = seed_upgrade(vault, dry_run=False)
    assert applied["ok"]
    assert target.is_file()


def test_seed_upgrade_updates_unmodified_and_skips_modified(tmp_path, monkeypatch):
    from aiflow.core.vault_seed import seed_status, seed_upgrade

    src = _temp_seed(tmp_path, monkeypatch)
    vault = tmp_path / "vault"
    assert seed_vault(vault)["ok"]
    live = vault / "roles" / "developer" / "SKILL.md"
    seed_file = src / "roles" / "developer" / "SKILL.md"

    seed_file.write_text(seed_file.read_text(encoding="utf-8") + "\n# v2\n", encoding="utf-8")
    st = seed_status(vault)
    assert any(e["path"] == "roles/developer/SKILL.md" and e["status"] == "outdated" for e in st["entries"])
    applied = seed_upgrade(vault, dry_run=False)
    assert "roles/developer/SKILL.md" in applied["copied"]
    assert "# v2" in live.read_text(encoding="utf-8")

    # Local edit: safe upgrade must not overwrite it.
    live.write_text(live.read_text(encoding="utf-8") + "\n# local edit\n", encoding="utf-8")
    seed_file.write_text(seed_file.read_text(encoding="utf-8") + "\n# v3\n", encoding="utf-8")
    st2 = seed_status(vault)
    assert any(e["path"] == "roles/developer/SKILL.md" and e["status"] == "modified" for e in st2["entries"])
    skipped = seed_upgrade(vault, dry_run=False)
    assert "roles/developer/SKILL.md" in skipped["conflicts"]
    assert "# local edit" in live.read_text(encoding="utf-8")
    forced = seed_upgrade(vault, dry_run=False, force=True)
    assert "roles/developer/SKILL.md" in forced["copied"]
    assert "# v3" in live.read_text(encoding="utf-8")


def test_ensure_adds_new_seed_file_to_existing_vault(tmp_path, monkeypatch):
    src = _temp_seed(tmp_path, monkeypatch)
    vault = tmp_path / "vault"
    assert seed_vault(vault)["ok"]
    new_file = src / "roles" / "debugger" / "NEW.md"
    new_file.write_text("new\n", encoding="utf-8")
    r = ensure_vault_seeded(vault)
    assert r["ok"]
    assert (vault / "roles" / "debugger" / "NEW.md").is_file()
    assert any("missing seed file" in w for w in r["warnings"])


def test_cli_seed_status_and_upgrade(tmp_path, monkeypatch, capsys):
    from aiflow.cli import _cmd_setup
    import json

    _temp_seed(tmp_path, monkeypatch)
    vault = tmp_path / "vault"
    assert seed_vault(vault)["ok"]
    (vault / "roles" / "debugger" / "role.yaml").unlink()

    rc = _cmd_setup(seed_status=True, vault_root=str(vault), json_out=True)
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["counts"].get("missing", 0) >= 1

    rc = _cmd_setup(seed_upgrade=True, vault_root=str(vault), yes=True, json_out=True)
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert "roles/debugger/role.yaml" in payload["copied"]
