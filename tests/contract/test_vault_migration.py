"""V-7 契约：记忆迁移 data/workspaces -> vault/projects（Phase 1 P1-5）。

位置：tests/contract/test_vault_migration.py
契约：
  1) 只 move knowledge/cases/references；profile/db/ledger/artifacts 留 data；
  2) 默认 dry-run 不落盘；--yes 才移动；
  3) 合并 move：vault 已有骨架目录不视为冲突；同名文件冲突跳过并报告；
  4) 生成 MIGRATION.md + file-level manifest；
  5) rollback 能把文件移回；
  6) 不写公司代码目录。
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from aiflow.tools.migrate import migrate_project, rollback_migration
from aiflow.tools.project import attach_project

NAME = "proj"


def _snapshot(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _setup(tmp_path: Path):
    code = tmp_path / "company" / NAME
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name=NAME, vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()

    ws = tmp_path / "ws"
    (ws / "knowledge").mkdir(parents=True)
    (ws / "knowledge" / "decisions.md").write_text("DEC-1\n", encoding="utf-8")
    (ws / "cases").mkdir()
    (ws / "cases" / "c1.md").write_text("case 1\n", encoding="utf-8")
    (ws / "references").mkdir()
    (ws / "references" / "index.json").write_text('{"references": []}\n', encoding="utf-8")
    (ws / "profile.yaml").write_text("version: 2\n", encoding="utf-8")
    (ws / "aiflow.db").write_text("db\n", encoding="utf-8")
    (ws / "ledger.jsonl").write_text("{}\n", encoding="utf-8")
    (ws / "artifacts").mkdir()
    (ws / "artifacts" / "a.txt").write_text("artifact\n", encoding="utf-8")
    return vault, ws, code


def _project_dir(vault: Path) -> Path:
    return vault / "projects" / NAME


def test_dry_run_writes_nothing(tmp_path):
    vault, ws, _ = _setup(tmp_path)
    r = migrate_project(NAME, vault_root=vault, workspace=ws, dry_run=True)
    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is True
    assert len(r.data["moves"]) == 3
    assert (ws / "knowledge" / "decisions.md").is_file()
    assert not (_project_dir(vault) / "knowledge" / "decisions.md").exists()


def test_migrate_moves_assets_but_keeps_execution_files(tmp_path):
    vault, ws, code = _setup(tmp_path)
    before_code = _snapshot(code)
    r = migrate_project(NAME, vault_root=vault, workspace=ws, dry_run=False)
    assert r.ok, r.to_dict()
    assert r.data["moved"] == 3

    project_dir = _project_dir(vault)
    assert (project_dir / "knowledge" / "decisions.md").is_file()
    assert (project_dir / "cases" / "c1.md").is_file()
    assert (project_dir / "references" / "index.json").is_file()
    assert not (ws / "knowledge").exists()
    assert not (ws / "cases").exists()
    assert not (ws / "references").exists()

    for keep in ("profile.yaml", "aiflow.db", "ledger.jsonl", "artifacts/a.txt"):
        assert (ws / keep).is_file(), f"{keep} 不应被迁移"

    assert (project_dir / "MIGRATION.md").is_file()
    manifest = Path(r.data["manifest"])
    assert manifest.is_file()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert len(data["moves"]) == 3
    assert _snapshot(code) == before_code


def test_rollback_restores_files(tmp_path):
    vault, ws, _ = _setup(tmp_path)
    r = migrate_project(NAME, vault_root=vault, workspace=ws, dry_run=False)
    assert r.ok
    manifest = r.data["manifest"]
    assert not (ws / "knowledge" / "decisions.md").exists()

    rb = rollback_migration(NAME, manifest, vault_root=vault)
    assert rb.ok, rb.to_dict()
    assert rb.data["restored"] == 3
    assert (ws / "knowledge" / "decisions.md").is_file()
    assert (ws / "cases" / "c1.md").is_file()
    assert (ws / "references" / "index.json").is_file()
    assert not (_project_dir(vault) / "knowledge" / "decisions.md").exists()


def test_conflict_is_skipped_and_reported(tmp_path):
    vault, ws, _ = _setup(tmp_path)
    existing = _project_dir(vault) / "knowledge" / "decisions.md"
    existing.write_text("existing\n", encoding="utf-8")

    r = migrate_project(NAME, vault_root=vault, workspace=ws, dry_run=False)
    assert r.ok
    assert r.data["conflicts"]
    assert existing.read_text(encoding="utf-8") == "existing\n"
    assert (ws / "knowledge" / "decisions.md").is_file(), "冲突文件应留在原处"


def test_missing_workspace_rejected(tmp_path):
    vault, _, _ = _setup(tmp_path)
    r = migrate_project(NAME, vault_root=vault, workspace=tmp_path / "nope", dry_run=True)
    assert not r.ok
    assert "workspace not found" in r.errors[0].message


def test_missing_project_rejected(tmp_path):
    vault = tmp_path / "vault"
    r = migrate_project("ghost", vault_root=vault, workspace=tmp_path, dry_run=True)
    assert not r.ok
    assert "state.yaml not found" in r.errors[0].message


def test_cli_dry_run_then_yes(tmp_path, capsys):
    from aiflow.cli import main
    vault, ws, _ = _setup(tmp_path)

    rc = main(["project", "migrate", "--project", NAME, "--workspace", str(ws),
               "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert (ws / "knowledge" / "decisions.md").is_file()

    rc = main(["project", "migrate", "--project", NAME, "--workspace", str(ws),
               "--vault-root", str(vault), "--yes"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is False
    assert (_project_dir(vault) / "knowledge" / "decisions.md").is_file()