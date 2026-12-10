"""V-3 扩展：aiflow state show/set（Phase 1 P1-2）。

位置：tests/contract/test_state_cli.py
契约：
  1) show 只读 state.yaml；
  2) set 的阶段转移走 core.state_machine；非法转移拒绝且不写盘；
  3) role/mode 走 vault_schema 枚举；
  4) 写前备份 state.yaml.bak，原子写；--dry-run 不落盘；
  5) 更新后的 state 仍通过 state.schema；
  6) CLI `aiflow state show/set` 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from aiflow.tools.project import attach_project
from aiflow.tools.state import load_state, set_state
from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
STATE_SCHEMA = yaml.safe_load(
    (ROOT / "docs" / "schema" / "state.schema.yaml").read_text(encoding="utf-8")
)


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault, vault / "projects" / name / "state.yaml"


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _valid(state: dict) -> bool:
    return validate(state, STATE_SCHEMA) == []


def test_show_reads_state(tmp_path):
    vault, state_path = _setup(tmp_path)
    r = load_state("proj", vault_root=vault)
    assert r.ok
    assert r.data["path"] == str(state_path)
    assert r.data["state"]["project"]["phase"] == "code_init"
    assert _valid(r.data["state"])


def test_set_allowed_transition_writes_backup(tmp_path):
    vault, state_path = _setup(tmp_path)
    r = set_state("proj", phase="requirement", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["changed"]["phase"] == {"from": "code_init", "to": "requirement"}
    assert state_path.with_name("state.yaml.bak").is_file()
    state = _read(state_path)
    assert state["project"]["phase"] == "requirement"
    assert _valid(state)


def test_illegal_transition_rejected_and_not_written(tmp_path):
    vault, state_path = _setup(tmp_path)
    before = state_path.read_text(encoding="utf-8")
    r = set_state("proj", phase="done", vault_root=vault)
    assert not r.ok
    assert "illegal transition" in r.errors[0].message
    assert state_path.read_text(encoding="utf-8") == before
    assert not state_path.with_name("state.yaml.bak").exists()


def test_same_phase_is_noop(tmp_path):
    vault, state_path = _setup(tmp_path)
    before = state_path.read_text(encoding="utf-8")
    r = set_state("proj", phase="code_init", vault_root=vault)
    assert r.ok
    assert r.data["changed"] == {}
    assert r.data["state"] == "unchanged"
    assert state_path.read_text(encoding="utf-8") == before


def test_set_role_mode_playbook(tmp_path):
    vault, state_path = _setup(tmp_path)
    r = set_state(
        "proj", role="reviewer", mode="field",
        playbook="feature_development", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    state = _read(state_path)
    assert state["role"] == "reviewer"
    assert state["mode"] == "field"
    assert state["project"]["playbook"] == "feature_development"
    assert _valid(state)


def test_invalid_role_rejected(tmp_path):
    vault, state_path = _setup(tmp_path)
    before = state_path.read_text(encoding="utf-8")
    r = set_state("proj", role="robot", vault_root=vault)
    assert not r.ok
    assert "unknown role" in r.errors[0].message
    assert state_path.read_text(encoding="utf-8") == before


def test_missing_project_rejected(tmp_path):
    vault = tmp_path / "vault"
    r = load_state("nope", vault_root=vault)
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_invalid_project_name_rejected(tmp_path):
    vault = tmp_path / "vault"
    assert not load_state("../evil", vault_root=vault).ok
    assert not set_state("../evil", phase="requirement", vault_root=vault).ok


def test_dry_run_does_not_write(tmp_path):
    vault, state_path = _setup(tmp_path)
    before = state_path.read_text(encoding="utf-8")
    r = set_state("proj", phase="requirement", vault_root=vault, dry_run=True)
    assert r.ok
    assert r.data["dry_run"] is True
    assert state_path.read_text(encoding="utf-8") == before
    assert not state_path.with_name("state.yaml.bak").exists()


def test_cli_state_show_and_set(tmp_path, capsys):
    from aiflow.cli import main
    vault, state_path = _setup(tmp_path)

    rc = main(["state", "show", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert payload["data"]["state"]["project"]["phase"] == "code_init"

    rc = main([
        "state", "set", "--project", "proj", "--phase", "requirement",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert _read(state_path)["project"]["phase"] == "requirement"

def test_cli_state_set_refreshes_project_md(tmp_path, capsys):
    from aiflow.cli import main

    vault, _state_path = _setup(tmp_path)
    rc = main([
        "state", "set", "--project", "proj",
        "--role", "architect", "--vault-root", str(vault),
    ])
    capsys.readouterr()
    assert rc == 0
    md = (vault / "projects" / "proj" / "PROJECT.md").read_text(encoding="utf-8")
    assert "- role: architect" in md


def test_state_update_recipe_flag_removed():
    """--recipe 已删除：argparse 必须拒绝（exit 2）。"""
    from aiflow.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["state", "update", "--project", "proj", "--recipe", "host=make"])
    assert exc.value.code == 2
