"""P3-5 契约：aiflow scaffold create/rollback。

位置：tests/contract/test_scaffold.py
契约：
  1) 默认 dry-run 不落盘；
  2) --yes 建新项目 + manifest；
  3) 已有非空目录/危险路径拒绝；
  4) rollback 只删未修改的 scaffold 文件；修改过拒绝；
  5) CLI create/rollback 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.tools.scaffold import MANIFEST_NAME, rollback_scaffold, scaffold_project


def test_dry_run_writes_nothing(tmp_path):
    dest = tmp_path / "app"
    r = scaffold_project(str(dest), "make-cpp", name="demo", dry_run=True)
    assert r.ok
    assert r.data["dry_run"] is True
    assert "Makefile" in r.data["files"]
    assert not dest.exists()


def test_create_writes_files_and_manifest(tmp_path):
    dest = tmp_path / "app"
    r = scaffold_project(str(dest), "make-cpp", name="demo", dry_run=False)
    assert r.ok, r.to_dict()
    for rel in ("Makefile", "src/main.cpp", "README.md", ".gitignore", MANIFEST_NAME):
        assert (dest / rel).is_file(), rel
    text = (dest / "README.md").read_text(encoding="utf-8")
    assert "demo" in text
    manifest = json.loads((dest / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert manifest["template"] == "make-cpp"
    assert "Makefile" in manifest["files"]


def test_existing_non_empty_dest_rejected(tmp_path):
    dest = tmp_path / "app"
    dest.mkdir()
    (dest / "keep.txt").write_text("keep\n", encoding="utf-8")
    r = scaffold_project(str(dest), "make-cpp", dry_run=False)
    assert not r.ok
    assert "not empty" in r.errors[0].message
    assert (dest / "keep.txt").is_file()


def test_dangerous_dest_rejected():
    r = scaffold_project(str(Path.home()), "make-cpp", dry_run=False)
    assert not r.ok
    assert "dangerous" in r.errors[0].message


def test_unknown_template_rejected(tmp_path):
    r = scaffold_project(str(tmp_path / "app"), "bogus", dry_run=True)
    assert not r.ok
    assert "unknown template" in r.errors[0].message


def test_rollback_removes_only_unmodified_files(tmp_path):
    dest = tmp_path / "app"
    assert scaffold_project(str(dest), "make-cpp", name="demo", dry_run=False).ok

    dry = rollback_scaffold(str(dest), dry_run=True)
    assert dry.ok
    assert "Makefile" in dry.data["would_delete"]
    assert (dest / "Makefile").is_file()

    done = rollback_scaffold(str(dest), dry_run=False)
    assert done.ok
    assert not (dest / "Makefile").exists()
    assert not (dest / MANIFEST_NAME).exists()


def test_rollback_refuses_modified_file(tmp_path):
    dest = tmp_path / "app"
    assert scaffold_project(str(dest), "make-cpp", name="demo", dry_run=False).ok
    (dest / "src" / "main.cpp").write_text("// changed\n", encoding="utf-8")
    r = rollback_scaffold(str(dest), dry_run=False)
    assert not r.ok
    assert any("modified" in c for c in r.data["conflicts"])
    assert (dest / "Makefile").is_file(), "有冲突时不得部分删除"


def test_cli_scaffold_create_and_rollback(tmp_path, capsys):
    from aiflow.cli import main
    dest = tmp_path / "app"

    rc = main(["scaffold", "create", "--dest", str(dest), "--template", "make-cpp"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert not dest.exists()

    rc = main(["scaffold", "create", "--dest", str(dest), "--template", "make-cpp", "--yes"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is False
    assert (dest / "Makefile").is_file()

    rc = main(["scaffold", "rollback", "--dest", str(dest), "--yes"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is False
    assert not (dest / "Makefile").exists()