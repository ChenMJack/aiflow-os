"""V-11 契约：aiflow project attach（Phase 1 P1-1）。

位置：tests/contract/test_project_attach.py
契约：
  1) attach 只写 vault/ 与 data/，绝不写 code_root（代码只存指针）；
  2) 生成 index.yaml / PROJECT.md / state.yaml，且 state 通过 state.schema；
  3) 重复 attach 幂等：index 不重复、已有 state 不被重置；
  4) --dry-run 不落盘；
  5) 非法 name / 缺失 code_root / 同名不同根 被拒绝；
  6) CLI `aiflow project attach` 走通。
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from aiflow.tools.project import attach_project
from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
STATE_SCHEMA = yaml.safe_load(
    (ROOT / "docs" / "schema" / "state.schema.yaml").read_text(encoding="utf-8")
)


def _snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _code_dir(tmp_path: Path, name: str = "proj") -> Path:
    d = tmp_path / "company" / name
    d.mkdir(parents=True)
    (d / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    (d / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    return d


def _attach(code: Path, **kwargs):
    tmp_path = code.parents[1]
    return attach_project(
        code,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
        **kwargs,
    )


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_attach_creates_pointer_files_and_valid_state(tmp_path):
    code = _code_dir(tmp_path)
    r = _attach(code)
    assert r.ok, r.to_dict()

    project_dir = tmp_path / "vault" / "projects" / "proj"
    index = _read(tmp_path / "vault" / "projects" / "index.yaml")
    state = _read(project_dir / "state.yaml")

    assert r.data["state"] == "created"
    assert (project_dir / "PROJECT.md").is_file()
    assert len(index["projects"]) == 1
    entry = index["projects"][0]
    assert entry["name"] == "proj"
    assert entry["code_root"] == str(code.resolve())
    assert validate(state, STATE_SCHEMA) == []
    assert state["project"]["root"] == str(code.resolve())
    assert state["workspace"]["code_root"] == str(code.resolve())
    assert state["workspace"]["copy_policy"] == "never_auto"
    assert state["project"]["execution"]["profile"]
    for sub in ("knowledge", "requirements", "standards", "handoffs", "cases", "references", "docs"):
        assert (project_dir / sub).is_dir()


def test_attach_never_writes_code_root(tmp_path):
    code = _code_dir(tmp_path)
    before = _snapshot(code)
    r = _attach(code)
    assert r.ok
    assert _snapshot(code) == before


def test_attach_is_idempotent_and_keeps_existing_state(tmp_path):
    code = _code_dir(tmp_path)
    assert _attach(code).ok
    state_path = tmp_path / "vault" / "projects" / "proj" / "state.yaml"
    state = _read(state_path)
    state["project"]["phase"] = "development"
    state_path.write_text(yaml.safe_dump(state, sort_keys=False), encoding="utf-8")

    r = _attach(code)
    assert r.ok
    assert r.data["state"] == "kept"
    assert _read(state_path)["project"]["phase"] == "development"
    index = _read(tmp_path / "vault" / "projects" / "index.yaml")
    assert len(index["projects"]) == 1


def test_dry_run_writes_nothing(tmp_path):
    code = _code_dir(tmp_path)
    r = _attach(code, dry_run=True)
    assert r.ok
    assert r.data["dry_run"] is True
    assert not (tmp_path / "vault").exists()
    assert not (tmp_path / "data").exists()


def test_missing_code_root_is_rejected(tmp_path):
    r = _attach(tmp_path / "does-not-exist")
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_invalid_name_is_rejected(tmp_path):
    code = _code_dir(tmp_path)
    r = _attach(code, name="../evil")
    assert not r.ok
    assert "invalid project name" in r.errors[0].message


def test_same_name_different_root_is_rejected(tmp_path):
    code1 = _code_dir(tmp_path, "one")
    code2 = _code_dir(tmp_path, "two")
    assert _attach(code1, name="shared").ok
    r = _attach(code2, name="shared")
    assert not r.ok
    assert "already attached" in r.errors[0].message


def test_index_preserves_other_projects(tmp_path):
    code1 = _code_dir(tmp_path, "one")
    code2 = _code_dir(tmp_path, "two")
    assert _attach(code1, name="one").ok
    assert _attach(code2, name="two").ok
    index = _read(tmp_path / "vault" / "projects" / "index.yaml")
    assert {p["name"] for p in index["projects"]} == {"one", "two"}


def test_cli_project_attach(tmp_path, capsys):
    from aiflow.cli import main
    code = _code_dir(tmp_path)
    rc = main([
        "project", "attach", str(code),
        "--vault-root", str(tmp_path / "vault"),
        "--data-root", str(tmp_path / "data"),
    ])
    out = capsys.readouterr().out.strip()
    payload = json.loads(out)
    assert rc == 0
    assert payload["ok"] is True
    assert payload["data"]["project"] == "proj"
    assert (tmp_path / "vault" / "projects" / "proj" / "state.yaml").is_file()