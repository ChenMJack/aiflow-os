"""Role skill composition P3：vault/skills + role/stage skills。"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from aiflow.tools.skills import list_skills, resolve_skills

ROOT = Path(__file__).resolve().parents[2]


def _seed_vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    shutil.copytree(ROOT / "vault_seed" / "skills", vault / "skills")
    shutil.copytree(ROOT / "vault_seed" / "roles", vault / "roles")
    shutil.copytree(ROOT / "vault_seed" / "playbooks", vault / "playbooks")
    return vault


def test_list_skills_reads_seed_library(tmp_path):
    vault = _seed_vault(tmp_path)
    r = list_skills(vault_root=vault)
    assert r.ok
    names = {s["name"] for s in r.data["skills"]}
    assert {"docs-first", "rules-extraction"} <= names


def test_resolve_role_and_stage_skills(tmp_path):
    vault = _seed_vault(tmp_path)
    r = resolve_skills(
        role="project-analyst", stage="rules",
        playbook="existing_code_onboarding",
        company="acme", industry="linux", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    by_name = {s["name"]: s for s in r.data["skills"]}
    assert by_name["docs-first"]["source"] == "role"
    assert "rules-extraction" in by_name
    assert by_name["rules-extraction"]["source"] == "role+stage"


def test_skill_applies_to_filters_company(tmp_path):
    vault = _seed_vault(tmp_path)
    skill_dir = vault / "skills" / "acme-only"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("# acme only\n", encoding="utf-8")
    (skill_dir / "skill.yaml").write_text(
        yaml.safe_dump({
            "name": "acme-only", "version": 1, "description": "acme",
            "applies_to": {"companies": ["acme"]},
        }, sort_keys=False),
        encoding="utf-8",
    )
    role_path = vault / "roles" / "project-analyst" / "role.yaml"
    role = yaml.safe_load(role_path.read_text(encoding="utf-8"))
    role["skills"] = [*role.get("skills", []), "acme-only"]
    role_path.write_text(yaml.safe_dump(role, allow_unicode=True, sort_keys=False), encoding="utf-8")

    other = resolve_skills(role="project-analyst", company="other", vault_root=vault)
    assert "acme-only" not in {s["name"] for s in other.data["skills"]}
    acme = resolve_skills(role="project-analyst", company="acme", vault_root=vault)
    assert "acme-only" in {s["name"] for s in acme.data["skills"]}


def test_missing_skill_warns(tmp_path):
    vault = _seed_vault(tmp_path)
    role_path = vault / "roles" / "project-analyst" / "role.yaml"
    role = yaml.safe_load(role_path.read_text(encoding="utf-8"))
    role["skills"] = ["ghost-skill"]
    role_path.write_text(yaml.safe_dump(role, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = resolve_skills(role="project-analyst", vault_root=vault)
    assert r.ok
    assert any("ghost-skill" in w for w in r.warnings)


def test_cli_skills_list_and_resolve_json(tmp_path, capsys):
    from aiflow.cli import main
    vault = _seed_vault(tmp_path)
    rc = main(["skills", "list", "--vault-root", str(vault), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True
    assert any(s["name"] == "docs-first" for s in out["data"]["skills"])

    rc = main([
        "skills", "resolve", "--role", "project-analyst", "--stage", "rules",
        "--playbook", "existing_code_onboarding", "--company", "acme",
        "--industry", "linux", "--vault-root", str(vault), "--json",
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True
    assert {s["name"] for s in out["data"]["skills"]} >= {"docs-first", "rules-extraction"}
