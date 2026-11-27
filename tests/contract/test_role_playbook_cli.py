"""V-1/V-2 扩展：aiflow role / playbook list|show|validate（Phase 1 P1-4）。

位置：tests/contract/test_role_playbook_cli.py
契约：
  1) list/show 读取 vault/roles 与 vault/playbooks；
  2) validate 用 docs/schema 实际校验；缺字段/未知角色/name 不匹配时失败；
  3) show 返回 schema_errors（读操作不因内容问题崩溃）；
  4) 真实 vault（若存在）4 角色 + 5 剧本全部通过；
  5) CLI 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.tools.playbooks import (
    list_playbooks, show_playbook, validate_playbooks,
)
from aiflow.tools.roles import list_roles, show_role, validate_roles

ROOT = Path(__file__).resolve().parents[2]
REAL_VAULT = ROOT / "vault"


def _role(name: str = "demo") -> dict:
    return {
        "name": name,
        "version": 1,
        "purpose": "demo role",
        "stages": ["requirement"],
        "model": "default",
        "inputs": ["state.yaml"],
        "outputs": ["handoffs/<task>/x.md"],
        "read_first": ["state.yaml"],
        "do_not_read": [],
        "recommended_tools": [],
        "forbidden_actions": ["write_project"],
        "question_protocol": {
            "batch": True,
            "max_rounds": 3,
            "max_questions_per_round": 8,
        },
        "stop_rules": {"max_tool_calls": 10},
        "handoff": {"to": ["developer"], "files": ["x.md"]},
        "eval": {"scenarios": ["S1"]},
    }


def _playbook(name: str = "demo_pb", role: str = "demo") -> dict:
    return {
        "name": name,
        "version": 1,
        "description": "demo playbook",
        "stages": [
            {
                "id": "s1",
                "role": role,
                "entry": "true",
                "outputs": ["handoffs/<task>/x.md"],
            }
        ],
        "budgets": {"max_review_loops": 3, "max_questions_per_role": 8},
    }


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _setup(tmp_path: Path):
    vault = tmp_path / "vault"
    _write(vault / "roles" / "demo" / "role.yaml", _role())
    _write(vault / "playbooks" / "demo_pb.yaml", _playbook())
    return vault


def test_list_and_show_role(tmp_path):
    vault = _setup(tmp_path)
    r = list_roles(vault_root=vault)
    assert r.ok
    assert [x["name"] for x in r.data["roles"]] == ["demo"]

    s = show_role("demo", vault_root=vault)
    assert s.ok
    assert s.data["schema_errors"] == []
    assert s.data["role"]["name"] == "demo"


def test_validate_roles_passes(tmp_path):
    vault = _setup(tmp_path)
    r = validate_roles(vault_root=vault)
    assert r.ok, r.to_dict()


def test_validate_roles_rejects_missing_field(tmp_path):
    vault = _setup(tmp_path)
    bad = _role("demo")
    del bad["purpose"]
    _write(vault / "roles" / "demo" / "role.yaml", bad)
    r = validate_roles(vault_root=vault)
    assert not r.ok
    assert any("purpose" in e.message for e in r.errors)


def test_show_role_reports_schema_errors_without_crashing(tmp_path):
    vault = _setup(tmp_path)
    bad = _role("demo")
    bad["model"] = "turbo"
    _write(vault / "roles" / "demo" / "role.yaml", bad)
    s = show_role("demo", vault_root=vault)
    assert s.ok
    assert any("model" in e for e in s.data["schema_errors"])


def test_validate_playbooks_passes(tmp_path):
    vault = _setup(tmp_path)
    r = validate_playbooks(vault_root=vault)
    assert r.ok, r.to_dict()


def test_validate_playbooks_rejects_unknown_role(tmp_path):
    vault = _setup(tmp_path)
    _write(vault / "playbooks" / "demo_pb.yaml", _playbook(role="ghost"))
    r = validate_playbooks(vault_root=vault)
    assert not r.ok
    assert any("not found in vault/roles" in e.message for e in r.errors)


def test_validate_playbooks_rejects_name_mismatch(tmp_path):
    vault = _setup(tmp_path)
    pb = _playbook(name="other_name")
    _write(vault / "playbooks" / "demo_pb.yaml", pb)
    r = validate_playbooks(vault_root=vault)
    assert not r.ok
    assert any("file stem" in e.message for e in r.errors)


def test_list_and_show_playbook(tmp_path):
    vault = _setup(tmp_path)
    r = list_playbooks(vault_root=vault)
    assert r.ok
    assert [x["name"] for x in r.data["playbooks"]] == ["demo_pb"]
    s = show_playbook("demo_pb", vault_root=vault)
    assert s.ok
    assert s.data["schema_errors"] == []


def test_architect_role_exists_if_vault():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    role_dir = REAL_VAULT / "roles" / "architect"
    assert (role_dir / "role.yaml").is_file()
    assert (role_dir / "SKILL.md").is_file()
    assert validate_roles(vault_root=REAL_VAULT).ok


def test_tech_lead_and_mentor_exist_if_vault():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    for name in ("tech_lead", "mentor"):
        role_dir = REAL_VAULT / "roles" / name
        assert (role_dir / "role.yaml").is_file(), f"缺少 {name}/role.yaml"
        assert (role_dir / "SKILL.md").is_file(), f"缺少 {name}/SKILL.md"
        assert (role_dir / "evals" / "scenarios.md").is_file(), f"缺少 {name}/evals"
    assert validate_roles(vault_root=REAL_VAULT).ok


def test_manager_role_exists_if_vault():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    role_dir = REAL_VAULT / "roles" / "manager"
    assert (role_dir / "role.yaml").is_file()
    assert (role_dir / "SKILL.md").is_file()
    assert (role_dir / "evals" / "scenarios.md").is_file()
    assert validate_roles(vault_root=REAL_VAULT).ok


def test_git_role_exists_if_vault():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    role_dir = REAL_VAULT / "roles" / "git"
    assert (role_dir / "role.yaml").is_file()
    assert (role_dir / "SKILL.md").is_file()
    assert (role_dir / "evals" / "scenarios.md").is_file()
    assert validate_roles(vault_root=REAL_VAULT).ok


def test_product_and_user_roles_exist_if_vault():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    for name in ("product", "user"):
        role_dir = REAL_VAULT / "roles" / name
        assert (role_dir / "role.yaml").is_file(), f"缺少 {name}/role.yaml"
        assert (role_dir / "SKILL.md").is_file()
        assert (role_dir / "evals" / "scenarios.md").is_file()
    assert validate_roles(vault_root=REAL_VAULT).ok


def test_reviewed_playbook_optional_if_vault():
    path = REAL_VAULT / "playbooks" / "feature_development_reviewed.yaml"
    if not path.is_file():
        import pytest
        pytest.skip("feature_development_reviewed 尚未创建")
    pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    roles = {stage["role"] for stage in pb["stages"]}
    assert {"product", "user"} <= roles
    assert pb["name"] == path.stem


def test_architecture_review_uses_architect_if_vault():
    path = REAL_VAULT / "playbooks" / "architecture_review.yaml"
    if not path.is_file():
        import pytest
        pytest.skip("architecture_review 尚未创建")
    pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    roles = {stage["role"] for stage in pb["stages"]}
    assert "architect" in roles


def test_real_vault_validates_if_present():
    if not REAL_VAULT.is_dir():
        import pytest
        pytest.skip("vault 尚未创建")
    assert validate_roles(vault_root=REAL_VAULT).ok
    assert validate_playbooks(vault_root=REAL_VAULT).ok


def test_cli_role_and_playbook(tmp_path, capsys):
    from aiflow.cli import main
    vault = _setup(tmp_path)

    rc = main(["role", "list", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["roles"][0]["name"] == "demo"

    rc = main(["role", "validate", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True

    rc = main(["playbook", "show", "demo_pb", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["playbook"]["name"] == "demo_pb"

    rc = main(["playbook", "validate", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True