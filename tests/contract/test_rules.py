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
    assert data["packs"]["path"].endswith("packs/mcu")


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
