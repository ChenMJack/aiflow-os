"""Company context model P1：规则来源解析（rules show）。"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.tools.project import attach_project
from aiflow.tools.rules import resolve_rules, show_rules

ROOT = Path(__file__).resolve().parents[2]


def _setup(tmp_path: Path, *, company: str = "personal", industry: str = "linux"):
    code = tmp_path / "code"
    code.mkdir()
    (code / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(
        code, name="proj", company=company, industry=industry,
        vault_root=vault, data_root=tmp_path / "data",
    )
    assert r.ok, r.to_dict()
    project_dir = vault / "projects" / "proj"
    return vault, project_dir


def test_rules_show_builtin_defaults_and_precedence(tmp_path):
    vault, _ = _setup(tmp_path)
    r = show_rules("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    data = r.data
    assert data["precedence"] == ["safety", "task", "project", "company", "personal", "packs"]
    assert data["personal"]["defaults_exists"] is False
    assert data["personal"]["defaults"]["interaction"]["replies"] == "panel"
    assert "no-trace" in data["safety"]
    assert "Precedence:" in data["markdown"]


def test_rules_show_includes_project_and_company_files(tmp_path):
    vault, project_dir = _setup(tmp_path, company="acme", industry="mcu")
    (project_dir / "standards").mkdir(parents=True, exist_ok=True)
    (project_dir / "standards" / "coding.md").write_text("# coding\n", encoding="utf-8")
    company_rules = vault / "companies" / "acme" / "rules"
    company_rules.mkdir(parents=True)
    (company_rules / "limits.md").write_text("# limits\n", encoding="utf-8")
    (vault / "personal").mkdir(parents=True)
    (vault / "personal" / "thinking-profile.md").write_text("# profile\n", encoding="utf-8")

    data, err = resolve_rules("proj", vault_root=vault)
    assert err is None
    assert data["company"] == "acme"
    assert data["industry"] == "mcu"
    assert data["project_rules"]["count"] == 1
    assert data["company_rules"]["count"] == 1
    assert data["personal"]["thinking_profile_exists"] is True
    assert Path(data["packs"]["path"]).as_posix().endswith("packs/mcu")


def test_personal_defaults_override_and_deep_merge(tmp_path):
    vault, _ = _setup(tmp_path)
    personal = vault / "personal"
    personal.mkdir(parents=True)
    (personal / "defaults.yaml").write_text(
        yaml.safe_dump({
            "language": "en-US",
            "platforms": ["linux"],
            "interaction": {"replies": "text"},
        }, sort_keys=False),
        encoding="utf-8",
    )
    data, err = resolve_rules("proj", vault_root=vault)
    assert err is None
    defaults = data["personal"]["defaults"]
    assert defaults["language"] == "en-US"
    assert defaults["platforms"] == ["linux"]
    assert defaults["interaction"]["replies"] == "text"
    # 未覆盖的字段保留内置值
    assert defaults["confirmation"]["deploy"] is True
    assert defaults["defaults"]["no_trace"] is True


def test_rules_show_missing_project_fails(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    r = show_rules("ghost", vault_root=vault)
    assert not r.ok


def test_cli_rules_show_json(tmp_path, capsys):
    from aiflow.cli import main
    vault, _ = _setup(tmp_path)
    rc = main(["rules", "show", "--project", "proj", "--vault-root", str(vault), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["ok"] is True
    assert out["data"]["project"] == "proj"


def test_company_init_dry_run_and_write(tmp_path):
    from aiflow.tools.company import init_company

    vault = tmp_path / "vault"
    dry = init_company("Acme", vault_root=vault, dry_run=True)
    assert dry.ok
    assert not (vault / "companies" / "Acme").exists()

    wet = init_company("Acme", vault_root=vault)
    assert wet.ok
    base = vault / "companies" / "Acme"
    assert (base / "RULES.md").is_file()
    assert (base / "rules" / "README.md").is_file()
    assert (base / "knowledge" / "README.md").is_file()

    again = init_company("Acme", vault_root=vault)
    assert again.ok
    assert not (again.data or {}).get("created")
    assert again.data["skipped"]


def test_company_init_rejects_invalid_name(tmp_path):
    from aiflow.tools.company import init_company
    r = init_company("../evil", vault_root=tmp_path / "vault")
    assert not r.ok


def test_onboarding_playbooks_include_rules_stage():
    for name in ("existing_code_onboarding", "project_onboarding_docs"):
        data = yaml.safe_load(
            (ROOT / "vault_seed" / "playbooks" / f"{name}.yaml").read_text(encoding="utf-8")
        )
        stages = {s["id"]: s for s in data["stages"]}
        assert "rules" in stages, name
        assert stages["rules"]["role"] == "project-analyst"
        assert any("rules.md" in out for out in stages["rules"]["outputs"])
    role = yaml.safe_load(
        (ROOT / "vault_seed" / "roles" / "project-analyst" / "role.yaml").read_text(encoding="utf-8")
    )
    assert "rules" in role["stages"]
    assert any("rules.md" in out for out in role["outputs"])


def test_conductor_stage_start_creates_rules_handoff(tmp_path):
    import shutil
    from aiflow.tools.conductor import conductor_stage_start

    vault = tmp_path / "vault"
    shutil.copytree(ROOT / "vault_seed" / "playbooks", vault / "playbooks")
    shutil.copytree(ROOT / "vault_seed" / "roles", vault / "roles")
    project_dir = vault / "projects" / "proj"
    project_dir.mkdir(parents=True)
    state = {
        "version": 1,
        "project": {
            "name": "proj", "company": "acme", "root": str(tmp_path / "code"),
            "phase": "code_init", "goals": [], "stack": [], "constraints": [],
            "open_questions": [], "active_task": "T-1", "active_stage": "rules",
            "roles_used": [], "playbook": "existing_code_onboarding",
            "route_overrides": [], "git_profile": "default", "model_policy": "default",
            "execution": {"profile": str(tmp_path / "profile.yaml")},
            "updated_at": "2026-12-02",
        },
        "workspace": {
            "code_root": str(tmp_path / "code"), "docs_mode": "readonly",
            "docs_paths": [], "copy_policy": "never_auto",
        },
        "mode": "standard", "industry": "linux", "role": "project-analyst",
    }
    (project_dir / "state.yaml").write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8",
    )
    r = conductor_stage_start(project="proj", stage_id="rules", vault_root=vault)
    assert r.ok, r.to_dict()
    path = project_dir / "handoffs" / "T-1" / "rules.md"
    assert path.is_file()
    fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["author_role"] == "project-analyst"
