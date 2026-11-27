"""P3-6 契约：aiflow import（export 往返）。

位置：tests/contract/test_import.py
契约：
  1) dry-run 不落盘；
  2) --yes 导入新项目 + IMPORT.json；
  3) 已有非空项目拒绝；
  4) 缺角色/剧本依赖拒绝；版本不同 warning；
  5) tar 路径穿越拒绝；
  6) CLI 走通。
"""
from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import yaml

from aiflow.tools.export import export_project
from aiflow.tools.importer import import_bundle
from aiflow.tools.project import attach_project


def _seed_vault(root: Path, role_version: int = 1, playbook_version: int = 1) -> Path:
    vault = root / "vault"
    (vault / "roles" / "demo").mkdir(parents=True)
    (vault / "roles" / "demo" / "role.yaml").write_text(
        yaml.safe_dump({"name": "demo", "version": role_version}), encoding="utf-8"
    )
    (vault / "playbooks").mkdir(parents=True)
    (vault / "playbooks" / "demo.yaml").write_text(
        yaml.safe_dump({"name": "demo", "version": playbook_version}), encoding="utf-8"
    )
    return vault


def _project(tmp: Path, name: str = "proj"):
    _seed_vault(tmp)
    code = tmp / "code" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp / "data").ok
    (vault / "projects" / name / "knowledge" / "decisions.md").write_text(
        "# decisions\n", encoding="utf-8"
    )
    return vault, vault / "projects" / name


def _bundle_dir(tmp: Path, name: str = "proj") -> Path:
    vault, project_dir = _project(tmp, name)
    out = tmp / "bundle"
    r = export_project(name, vault_root=vault, out=out)
    assert r.ok, r.to_dict()
    return out


def test_import_dry_run_and_apply(tmp_path):
    bundle = _bundle_dir(tmp_path)
    target_vault = _seed_vault(tmp_path / "target")
    r = import_bundle(str(bundle), vault_root=target_vault, project="imported", dry_run=True)
    assert r.ok and r.data["dry_run"] is True
    assert not (target_vault / "projects" / "imported").exists()

    r = import_bundle(str(bundle), vault_root=target_vault, project="imported", dry_run=False)
    assert r.ok, r.to_dict()
    dest = target_vault / "projects" / "imported"
    assert (dest / "PROJECT.md").is_file()
    assert (dest / "state.yaml").is_file()
    assert (dest / "knowledge" / "decisions.md").is_file()
    assert (dest / "IMPORT.json").is_file()


def test_import_existing_project_refused(tmp_path):
    bundle = _bundle_dir(tmp_path)
    target_vault = _seed_vault(tmp_path / "target")
    (target_vault / "projects" / "proj").mkdir(parents=True)
    (target_vault / "projects" / "proj" / "keep").write_text("x", encoding="utf-8")
    r = import_bundle(str(bundle), vault_root=target_vault, dry_run=False)
    assert not r.ok
    assert "already exists" in r.errors[0].message


def test_import_missing_role_dependency_refused(tmp_path):
    bundle = _bundle_dir(tmp_path)
    target_vault = _seed_vault(tmp_path / "target")
    (target_vault / "roles" / "demo" / "role.yaml").unlink()
    r = import_bundle(str(bundle), vault_root=target_vault, project="imported", dry_run=False)
    assert not r.ok
    assert "missing role" in r.errors[0].message


def test_import_version_mismatch_warns(tmp_path):
    bundle = _bundle_dir(tmp_path)
    target_vault = _seed_vault(tmp_path / "target", role_version=2, playbook_version=2)
    r = import_bundle(str(bundle), vault_root=target_vault, project="imported", dry_run=False)
    assert r.ok, r.to_dict()
    assert any("demo" in w for w in r.data["warnings"])


def test_import_tar_bundle(tmp_path):
    vault, _ = _project(tmp_path)
    out = tmp_path / "bundle.tar.gz"
    assert export_project("proj", vault_root=vault, out=out).ok
    target_vault = _seed_vault(tmp_path / "target")
    r = import_bundle(str(out), vault_root=target_vault, project="imported", dry_run=False)
    assert r.ok, r.to_dict()
    assert (target_vault / "projects" / "imported" / "PROJECT.md").is_file()


def test_import_tar_traversal_rejected(tmp_path):
    bad = tmp_path / "bad.tar.gz"
    with tarfile.open(bad, "w:gz") as tar:
        data = b"evil"
        info = tarfile.TarInfo("../evil.txt")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    target_vault = _seed_vault(tmp_path / "target")
    r = import_bundle(str(bad), vault_root=target_vault, dry_run=False)
    assert not r.ok
    assert "unsafe tar member" in r.errors[0].message
    assert not (tmp_path / "evil.txt").exists()


def test_cli_import(tmp_path, capsys):
    from aiflow.cli import main
    bundle = _bundle_dir(tmp_path)
    target_vault = _seed_vault(tmp_path / "target")
    dest = target_vault / "projects" / "imported"
    proj_json = str(bundle / "PROJECT.md")

    rc = main(["import", "--bundle", str(bundle), "--project", "imported",
               "--vault-root", str(target_vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert not dest.exists()

    rc = main(["import", "--bundle", str(bundle), "--project", "imported",
               "--vault-root", str(target_vault), "--yes"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is False
    assert (dest / "IMPORT.json").is_file()