"""V-9 契约：aiflow export（Phase 2 P2-8）。

位置：tests/contract/test_export.py
契约：
  1) dry-run 不落盘，列出文件；
  2) 导出目录/tar 含 PROJECT/state/knowledge/requirements/MANIFEST；
  3) 文本按内置规则脱敏（密钥/IP），不导出代码；
  4) references 默认路径清单；state.yaml.bak 不导出；
  5) out 已存在需 --force；缺失项目拒绝；
  6) CLI 走通。
"""
from __future__ import annotations

import json
import tarfile
from pathlib import Path

from aiflow.tools.export import export_project
from aiflow.tools.project import attach_project

SECRET = "API_KEY=supersecretvalue1234567890"


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    project_dir = vault / "projects" / name
    (project_dir / "knowledge" / "decisions.md").write_text(
        f"# decisions\n{SECRET}\n", encoding="utf-8"
    )
    (project_dir / "requirements").mkdir(exist_ok=True)
    (project_dir / "requirements" / "REQ-1.md").write_text("# REQ-1\n", encoding="utf-8")
    (project_dir / "docs").mkdir(exist_ok=True)
    (project_dir / "docs" / "notes.md").write_text("# notes\n", encoding="utf-8")
    (project_dir / "references" / "index.json").write_text(
        '{"references": [{"path": "/x/doc.pdf"}]}\n', encoding="utf-8"
    )
    (project_dir / "events.jsonl").write_text(
        '{"event":"start"}\n', encoding="utf-8"
    )
    (project_dir / "state.yaml.bak").write_text("backup\n", encoding="utf-8")
    return vault, project_dir, code


def test_dry_run_lists_files_without_writing(tmp_path):
    vault, _project_dir, _code = _setup(tmp_path)
    out = tmp_path / "export-dir"
    r = export_project("proj", vault_root=vault, out=out, dry_run=True)
    assert r.ok and r.data["dry_run"] is True
    assert not out.exists()
    assert "PROJECT.md" in r.data["files"]
    assert "knowledge/decisions.md" in r.data["files"]
    assert r.data["profile"]


def test_export_directory_redacts_and_excludes_code(tmp_path):
    vault, project_dir, code = _setup(tmp_path)
    out = tmp_path / "export-dir"
    r = export_project("proj", vault_root=vault, out=out)
    assert r.ok, r.to_dict()
    assert (out / "PROJECT.md").is_file()
    assert (out / "state.yaml").is_file()
    assert (out / "requirements" / "REQ-1.md").is_file()
    assert (out / "MANIFEST.json").is_file()
    assert not (out / "state.yaml.bak").exists()
    assert not (out / "main.c").exists()
    assert not any(str(p).startswith(str(code)) for p in out.rglob("*"))

    text = (out / "knowledge" / "decisions.md").read_text(encoding="utf-8")
    assert "supersecretvalue" not in text
    assert "***" in text
    assert r.data["redacted"]

    manifest = json.loads((out / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["project"] == "proj"
    assert manifest["profile"]
    assert "redacted_files" in manifest


def test_export_tarball(tmp_path):
    vault, _project_dir, _code = _setup(tmp_path)
    out = tmp_path / "export.tar.gz"
    r = export_project("proj", vault_root=vault, out=out)
    assert r.ok, r.to_dict()
    assert out.is_file()
    with tarfile.open(out, "r:gz") as tar:
        names = tar.getnames()
    assert "proj/MANIFEST.json" in names
    assert "proj/PROJECT.md" in names


def test_existing_out_requires_force(tmp_path):
    vault, _project_dir, _code = _setup(tmp_path)
    out = tmp_path / "export-dir"
    out.mkdir()
    (out / "keep.txt").write_text("keep\n", encoding="utf-8")
    r = export_project("proj", vault_root=vault, out=out)
    assert not r.ok
    assert "already exists" in r.errors[0].message
    r2 = export_project("proj", vault_root=vault, out=out, force=True)
    assert r2.ok
    assert (out / "PROJECT.md").is_file()


def test_missing_project_rejected(tmp_path):
    r = export_project("ghost", vault_root=tmp_path / "vault", out=tmp_path / "x")
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_cli_export(tmp_path, capsys):
    from aiflow.cli import main
    vault, _project_dir, _code = _setup(tmp_path)
    out = tmp_path / "cli-export"

    rc = main(["export", "--project", "proj", "--vault-root", str(vault),
               "--out", str(out), "--dry-run"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert not out.exists()

    rc = main(["export", "--project", "proj", "--vault-root", str(vault),
               "--out", str(out)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert (out / "MANIFEST.json").is_file()