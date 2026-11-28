"""P4-9 契约：审计日志 + 导出加密/导入解密 + company purge 二次确认。

位置：tests/contract/test_audit_crypto.py
契约：
  1) AIFLOW-ENC1 AES-GCM round-trip；错口令/篡改失败；
  2) export --encrypt → import --decrypt；明文 tar 不残留；
  3) audit 记录 export/import/purge，且不含 passphrase；
  4) company purge --yes 必须 --confirm <company>，否则不删。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("cryptography")

from aiflow.core.audit import read_audit
from aiflow.core.crypto import MAGIC, decrypt_bytes, encrypt_bytes
from aiflow.tools.company import purge_company_data
from aiflow.tools.export import export_project
from aiflow.tools.importer import import_bundle
from aiflow.tools.project import attach_project


def _project(tmp_path: Path, name: str = "proj") -> tuple[Path, Path]:
    code = tmp_path / f"company-{name}"
    code.mkdir(parents=True)
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    return vault, code


def test_crypto_roundtrip_and_failures(tmp_path):
    blob = encrypt_bytes(b"hello aiflow", "correct horse")
    assert blob.startswith(MAGIC)
    assert decrypt_bytes(blob, "correct horse") == b"hello aiflow"

    with pytest.raises(ValueError):
        decrypt_bytes(blob, "wrong")
    tampered = blob[:-1] + bytes([blob[-1] ^ 1])
    with pytest.raises(ValueError):
        decrypt_bytes(tampered, "correct horse")
    with pytest.raises(ValueError):
        decrypt_bytes(b"not encrypted", "x")


def test_export_encrypt_import_decrypt(tmp_path, monkeypatch):
    audit_log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AIFLOW_AUDIT_LOG", str(audit_log))
    vault, _code = _project(tmp_path)
    bundle = tmp_path / "bundle.tar.gz"
    passphrase = "s3cret-pass"

    exported = export_project(
        "proj", vault_root=vault, out=bundle, encrypt=True, passphrase=passphrase,
    )
    assert exported.ok, exported.to_dict()
    assert exported.data["encrypted"] is True
    assert bundle.read_bytes().startswith(MAGIC)
    assert not list(tmp_path.glob("bundle.tar.gz.plain-*"))

    target_vault = tmp_path / "target-vault"
    imported = import_bundle(
        str(bundle), vault_root=target_vault, project="imported",
        dry_run=False, decrypt=True, passphrase=passphrase,
    )
    assert imported.ok, imported.to_dict()
    assert (target_vault / "projects" / "imported" / "MANIFEST.json").is_file()

    events = read_audit(20)
    assert any(e.get("event") == "export" and e.get("encrypted") is True for e in events)
    assert any(e.get("event") == "import" and e.get("decrypted") is True for e in events)
    assert passphrase not in audit_log.read_text(encoding="utf-8")


def test_import_wrong_passphrase_rejected(tmp_path):
    vault, _code = _project(tmp_path)
    bundle = tmp_path / "bundle.tar.gz"
    assert export_project(
        "proj", vault_root=vault, out=bundle, encrypt=True, passphrase="right",
    ).ok

    result = import_bundle(
        str(bundle), vault_root=tmp_path / "target", project="imported",
        dry_run=False, decrypt=True, passphrase="wrong",
    )
    assert not result.ok
    assert "decrypt" in result.errors[0].message


def test_encrypt_requires_tar_output(tmp_path):
    vault, _code = _project(tmp_path)
    assert not export_project(
        "proj", vault_root=vault, out=tmp_path / "outdir", encrypt=True, passphrase="x",
    ).ok
    assert not export_project(
        "proj", vault_root=vault, out=None, encrypt=True, passphrase="x",
    ).ok


def test_company_purge_requires_second_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    data = tmp_path / "data"
    (data / "workspaces" / "ws").mkdir(parents=True)
    vault = tmp_path / "vault"
    _project(tmp_path)
    # re-create project under this vault to make it a purge target
    code = tmp_path / "company-proj"
    code.mkdir(exist_ok=True)
    assert attach_project(code, name="proj", company="acme", vault_root=vault,
                          data_root=tmp_path / "other-data").ok

    missing = purge_company_data(
        str(data), yes=True, company="acme", vault_root=vault,
    )
    assert not missing.ok
    assert "confirmation" in missing.errors[0].message
    assert (vault / "projects" / "proj").is_dir()

    wrong = purge_company_data(
        str(data), yes=True, company="acme", vault_root=vault, confirm="other",
    )
    assert not wrong.ok
    assert (vault / "projects" / "proj").is_dir()

    done = purge_company_data(
        str(data), yes=True, company="acme", vault_root=vault, confirm="acme",
    )
    assert done.ok, done.to_dict()
    assert not (vault / "projects" / "proj").exists()


def test_cli_export_encrypt_audit(tmp_path, capsys, monkeypatch):
    from aiflow.cli import main

    monkeypatch.setenv("AIFLOW_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    vault, _code = _project(tmp_path)
    bundle = tmp_path / "cli.tar.gz"
    key = tmp_path / "key.txt"
    key.write_text("cli-pass\n", encoding="utf-8")

    rc = main([
        "export", "--project", "proj", "--vault-root", str(vault),
        "--out", str(bundle), "--encrypt", "--passphrase-file", str(key),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["encrypted"] is True
    assert bundle.read_bytes().startswith(MAGIC)

    rc = main(["audit", "list", "--json"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert any(e["event"] == "export" for e in payload["data"]["events"])