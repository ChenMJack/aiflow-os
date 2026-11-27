"""V-12（Phase 2 完整部分）：pack 加载/requires/docs/引用。

位置：tests/contract/test_pack_loader.py
契约：
  1) packs/linux 与 packs/mcu 可加载，name/industry 正确；
  2) validate_pack 校验 schema、docs 存在、vault 引用、requires；
  3) requires.aiflow 版本比较（>= / == / >），不支持语法拒绝；
  4) 缺 docs 拒绝；
  5) CLI `aiflow pack list/validate` 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.core.packs import check_requires, load_pack, validate_pack
from aiflow.tools.packs import list_packs, validate_packs

ROOT = Path(__file__).resolve().parents[2]
PACKS = ROOT / "packs"
REAL_VAULT = ROOT / "vault"


INDUSTRY_PACKS = {
    "linux": "linux",
    "mcu": "mcu",
    "automotive": "automotive",
    "manufacturing": "manufacturing",
    "consumer": "consumer",
}


def test_load_all_industry_packs():
    for name, industry in INDUSTRY_PACKS.items():
        pack, pack_dir, err = load_pack(PACKS / name)
        assert err is None, err
        assert pack is not None and pack_dir is not None
        assert pack["name"] == name
        assert pack["industry"] == industry
        assert pack["areas"]


def test_all_pack_docs_exist():
    for name in INDUSTRY_PACKS:
        pack, pack_dir, err = load_pack(PACKS / name)
        assert err is None
        assert pack is not None and pack_dir is not None
        for area in pack["areas"]:
            for doc in area.get("docs", []):
                assert (pack_dir / doc).is_file(), f"{name}: 缺少 {doc}"


def test_validate_all_packs_with_vault():
    if not REAL_VAULT.is_dir():
        pytest.skip("vault 尚未创建")
    for name in INDUSTRY_PACKS:
        pack, pack_dir, err = load_pack(PACKS / name)
        assert err is None and pack is not None and pack_dir is not None
        errors = validate_pack(pack, pack_dir, vault_root=REAL_VAULT, aiflow_version="0.1.0")
        assert errors == [], f"{name}: {errors}"


def test_requires_version_check():
    assert check_requires({"requires": {"aiflow": ">=0.1"}}, "0.1.0") == []
    assert check_requires({"requires": {"aiflow": "==0.1.0"}}, "0.1.0") == []
    assert check_requires({"requires": {"aiflow": ">0.0.9"}}, "0.1.0") == []
    assert check_requires({"requires": {"aiflow": ">=0.2"}}, "0.1.0") != []
    assert check_requires({"requires": {"aiflow": "~0.1"}}, "0.1.0") != []


def test_missing_docs_rejected(tmp_path):
    pack = {
        "name": "bad",
        "version": 1,
        "description": "bad",
        "industry": "linux",
        "areas": [{"id": "a", "title": "A", "docs": ["missing.md"]}],
    }
    errors = validate_pack(pack, tmp_path)
    assert any("missing docs" in e for e in errors)


def test_cli_pack_list_and_validate(capsys):
    from aiflow.cli import main

    rc = main(["pack", "list"])
    payload = json.loads(capsys.readouterr().out.strip())
    names = {p["name"] for p in payload["data"]["packs"]}
    assert rc == 0
    assert set(INDUSTRY_PACKS) <= names

    rc = main(["pack", "validate"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0, payload
    assert payload["ok"] is True