"""P4-2 契约：安全 YAML 资产编辑（role/playbook/state）。

位置：tests/contract/test_asset_edit.py
契约：
  1) 默认 dry-run，`--yes` 才写；
  2) role/playbook/state schema 校验；state 阶段转移默认受限；
  3) 写前备份到 vault/.history；history/rollback 可恢复；
  4) 非法名称/缺文件/源 YAML 错误拒绝；
  5) CLI 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.tools.asset_edit import edit, history, rollback
from aiflow.tools.project import attach_project


def _role(name: str = "test-role", **overrides) -> dict:
    data = {
        "name": name,
        "version": 1,
        "purpose": "test role",
        "stages": ["dev"],
        "inputs": ["requirement.md"],
        "outputs": ["summary.md"],
        "read_first": ["role.yaml"],
        "do_not_read": [],
        "recommended_tools": ["Read"],
        "forbidden_actions": ["write_project"],
        "question_protocol": {"batch": True, "max_rounds": 3, "max_questions_per_round": 8},
        "stop_rules": {"max_tool_calls": 10},
        "handoff": {"to": ["reviewer"], "files": ["summary.md"]},
    }
    data.update(overrides)
    return data


def _playbook(name: str = "test_playbook", role: str = "test-role") -> dict:
    return {
        "name": name,
        "version": 1,
        "description": "test playbook",
        "stages": [{
            "id": "dev",
            "role": role,
            "entry": "start",
            "outputs": ["summary.md"],
        }],
        "budgets": {"max_review_loops": 3, "max_questions_per_role": 8},
    }


def _write_yaml(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def _setup(tmp_path: Path) -> tuple[Path, Path]:
    vault = tmp_path / "vault"
    _write_yaml(vault / "roles" / "test-role" / "role.yaml", _role())
    _write_yaml(vault / "playbooks" / "test_playbook.yaml", _playbook())
    code = tmp_path / "company" / "proj"
    code.mkdir(parents=True)
    assert attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data").ok
    return vault, tmp_path / "data"


def _source(tmp_path: Path, name: str, data: dict) -> Path:
    return _write_yaml(tmp_path / "incoming" / name, data)


def test_role_dry_run_does_not_write(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()
    source = _source(tmp_path, "role.yaml", _role(purpose="changed purpose"))

    result = edit("role", "test-role", from_file=source, vault_root=vault)

    assert result.ok, result.to_dict()
    assert result.data["dry_run"] is True
    assert result.data["changed"] is True
    assert "changed purpose" in result.data["diff"]
    assert path.read_bytes() == before
    assert not (vault / ".history").exists()


def test_role_edit_and_rollback(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "roles" / "test-role" / "role.yaml"
    original = path.read_text(encoding="utf-8")
    source = _source(tmp_path, "role.yaml", _role(purpose="changed purpose"))

    edited = edit("role", "test-role", from_file=source, vault_root=vault, yes=True)
    assert edited.ok, edited.to_dict()
    assert "changed purpose" in path.read_text(encoding="utf-8")
    assert Path(edited.data["backup"]).is_file()

    versions = history("role", "test-role", vault_root=vault)
    assert versions.ok and len(versions.data["versions"]) == 1

    dry = rollback("role", "test-role", vault_root=vault)
    assert dry.ok and dry.data["dry_run"] is True
    assert dry.data["version"] == versions.data["versions"][0]["version"]

    restored = rollback("role", "test-role", vault_root=vault, yes=True)
    assert restored.ok
    assert path.read_text(encoding="utf-8") == original


def test_role_schema_and_name_errors(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "roles" / "test-role" / "role.yaml"
    before = path.read_bytes()

    bad = _role()
    bad.pop("purpose")
    result = edit("role", "test-role", from_file=_source(tmp_path, "bad.yaml", bad), vault_root=vault)
    assert not result.ok
    assert result.data["validation_errors"]

    mismatch = edit(
        "role", "test-role",
        from_file=_source(tmp_path, "mismatch.yaml", _role(name="other")),
        vault_root=vault,
    )
    assert not mismatch.ok
    assert path.read_bytes() == before


def test_playbook_unknown_role_rejected(tmp_path):
    vault, _data = _setup(tmp_path)
    result = edit(
        "playbook", "test_playbook",
        from_file=_source(tmp_path, "pb.yaml", _playbook(role="ghost")),
        vault_root=vault,
    )
    assert not result.ok
    assert any("not found in vault/roles" in e for e in result.data["validation_errors"])


def test_playbook_valid_dry_run(tmp_path):
    vault, _data = _setup(tmp_path)
    result = edit(
        "playbook", "test_playbook",
        from_file=_source(tmp_path, "pb2.yaml", _playbook()),
        vault_root=vault,
    )
    assert result.ok
    assert result.data["dry_run"] is True
    assert result.data["validation_errors"] == []


def test_state_valid_transition_and_rollback_force(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "projects" / "proj" / "state.yaml"
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    state["project"]["phase"] = "requirement"
    source = _source(tmp_path, "state.yaml", state)

    edited = edit("state", "proj", from_file=source, vault_root=vault, yes=True)
    assert edited.ok, edited.to_dict()
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["project"]["phase"] == "requirement"

    blocked = rollback("state", "proj", vault_root=vault)
    assert not blocked.ok
    assert "unsafe phase transition" in " ".join(blocked.data["validation_errors"])

    forced = rollback("state", "proj", vault_root=vault, yes=True, force=True)
    assert forced.ok, forced.to_dict()
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["project"]["phase"] == "code_init"


def test_state_invalid_transition_rejected(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "projects" / "proj" / "state.yaml"
    before = path.read_bytes()
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    state["project"]["phase"] = "done"

    result = edit(
        "state", "proj",
        from_file=_source(tmp_path, "state2.yaml", state),
        vault_root=vault,
    )
    assert not result.ok
    assert any("unsafe phase transition" in e for e in result.data["validation_errors"])
    assert path.read_bytes() == before


def test_state_project_name_mismatch(tmp_path):
    vault, _data = _setup(tmp_path)
    path = vault / "projects" / "proj" / "state.yaml"
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    state["project"]["name"] = "other"

    result = edit(
        "state", "proj",
        from_file=_source(tmp_path, "state3.yaml", state),
        vault_root=vault,
    )
    assert not result.ok
    assert any("project.name" in e for e in result.data["validation_errors"])


def test_invalid_names_and_missing_asset(tmp_path):
    vault, _data = _setup(tmp_path)
    source = _source(tmp_path, "role.yaml", _role())

    assert not edit("role", "../evil", from_file=source, vault_root=vault).ok
    assert not edit("state", "..", from_file=source, vault_root=vault).ok
    missing = edit("role", "ghost", from_file=source, vault_root=vault)
    assert not missing.ok
    assert "not found" in missing.errors[0].message


def test_cli_edit_dry_run_and_history(tmp_path, capsys):
    from aiflow.cli import main

    vault, _data = _setup(tmp_path)
    source = _source(tmp_path, "role.yaml", _role(purpose="cli changed"))

    rc = main([
        "edit", "role", "test-role", "--from", str(source), "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True

    rc = main([
        "edit", "role", "test-role", "--from", str(source), "--vault-root", str(vault), "--yes",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is False

    rc = main(["edit", "history", "role", "test-role", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and len(payload["data"]["versions"]) == 1