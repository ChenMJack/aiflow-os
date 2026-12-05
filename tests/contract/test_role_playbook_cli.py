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
    _ref_errors, list_playbooks, show_playbook, validate_playbooks,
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
    item = r.data["roles"][0]
    assert item["purpose"] == "demo role"
    assert item["stages"] == ["requirement"]
    assert item["model"] == "default"
    assert item["read_only"] is False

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
    item = r.data["playbooks"][0]
    assert item["description"] == "demo playbook"
    assert item["stage_ids"] == ["s1"]
    assert item["roles"] == ["demo"]

    # conductor 是主 CC，不是可派发角色；索引里不列
    with_conductor = _playbook("with_conductor")
    with_conductor["stages"].append(
        {"id": "s2", "role": "conductor", "outputs": ["handoffs/<task>/y.md"]}
    )
    _write(vault / "playbooks" / "with_conductor.yaml", with_conductor)
    r = list_playbooks(vault_root=vault)
    entry = next(x for x in r.data["playbooks"] if x["name"] == "with_conductor")
    assert entry["stage_ids"] == ["s1", "s2"]
    assert entry["roles"] == ["demo"]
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


def _pb_with_next(target: str, phase: str = "requirement") -> dict:
    return {
        "name": "demo_pb",
        "version": 1,
        "description": "demo",
        "stages": [
            {"id": "s1", "role": "conductor", "entry": "true", "outputs": ["x.md"]}
        ],
        "budgets": {"max_review_loops": 3, "max_questions_per_role": 8},
        "next": {
            "default": "stay",
            "routes": [
                {"intent": "change", "playbook": target, "phase": phase, "note": "n"}
            ],
        },
    }


def test_next_route_references_are_checked(tmp_path):
    pb = _pb_with_next("target_pb")
    path = tmp_path / "demo_pb.yaml"
    path.write_text(yaml.safe_dump(pb, sort_keys=False), encoding="utf-8")
    (tmp_path / "target_pb.yaml").write_text(
        yaml.safe_dump(_pb_with_next("target_pb"), sort_keys=False), encoding="utf-8"
    )
    assert _ref_errors(pb, path, tmp_path / "roles") == []


def test_next_route_unknown_playbook_rejected(tmp_path):
    pb = _pb_with_next("ghost_pb")
    path = tmp_path / "demo_pb.yaml"
    path.write_text(yaml.safe_dump(pb, sort_keys=False), encoding="utf-8")
    errors = _ref_errors(pb, path, tmp_path / "roles")
    assert any("ghost_pb" in e and "not found" in e for e in errors)


def test_next_route_unknown_phase_rejected(tmp_path):
    pb = _pb_with_next("demo_pb", phase="shipping")
    path = tmp_path / "demo_pb.yaml"
    path.write_text(yaml.safe_dump(pb, sort_keys=False), encoding="utf-8")
    errors = _ref_errors(pb, path, tmp_path / "roles")
    assert any("unknown phase" in e and "shipping" in e for e in errors)


def test_onboarding_playbook_declares_next_routes_if_vault():
    path = REAL_VAULT / "playbooks" / "existing_code_onboarding.yaml"
    if not path.is_file():
        import pytest
        pytest.skip("existing_code_onboarding 尚未创建")
    pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    next_cfg = pb.get("next") or {}
    intents = {r.get("intent") for r in next_cfg.get("routes") or []}
    assert {"change", "architecture", "bug"} <= intents
    assert "code_init" in str(next_cfg.get("default") or "")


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
    assert payload["data"]["roles"][0]["purpose"] == "demo role"

    # `--json` 与默认输出一致（避免与 skills list 的用法冲突）。
    rc = main(["role", "list", "--vault-root", str(vault), "--json"])
    assert rc == 0 and json.loads(capsys.readouterr().out.strip())["ok"] is True

    rc = main(["playbook", "list", "--vault-root", str(vault), "--json"])
    assert rc == 0 and json.loads(capsys.readouterr().out.strip())["ok"] is True

    rc = main(["role", "validate", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True

    rc = main(["playbook", "show", "demo_pb", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["playbook"]["name"] == "demo_pb"

    rc = main(["playbook", "validate", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True