"""V-8 契约：clean 不删 vault；company purge 可同时清 data+vault 项目。

位置：tests/contract/test_vault_clean_purge.py
契约：
  1) `clean --purge --global-cache` 只删 data；vault 逐字节保留；
  2) DATA_DIR 与 vault 重叠时拒绝删除；
  3) `company purge --company` dry-run 列出 data + vault 目标；
  4) --yes 删除 data workspaces + 匹配 company 的 vault 项目，保留其他公司；
  5) 未指定 --company 时保持旧行为（只删 data）；
  6) 非法 vault index 项目名拒绝（防路径穿越），且不删任何东西。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core import paths
from aiflow.tools.company import purge_company_data

NAME = "acme1"


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    projects = vault / "projects"
    (projects / "acme1").mkdir(parents=True)
    (projects / "other").mkdir()
    index = {
        "version": 1,
        "projects": [
            {"name": "acme1", "company": "acme", "code_root": "/x/acme1"},
            {"name": "other", "company": "other", "code_root": "/x/other"},
        ],
    }
    (projects / "index.yaml").write_text(
        yaml.safe_dump(index, sort_keys=False), encoding="utf-8"
    )
    return vault


def _data_root(tmp_path: Path) -> Path:
    root = tmp_path / "data-root"
    (root / "workspaces" / "ws1").mkdir(parents=True)
    (root / "models").mkdir()
    return root


def _home(tmp_path: Path, monkeypatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    return home


def test_clean_purge_never_deletes_vault(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    tool_root = tmp_path / "tool"
    data = tool_root / "data"
    data.mkdir(parents=True)
    (data / "cache.bin").write_text("x", encoding="utf-8")
    vault = tool_root / "vault"
    (vault / "roles" / "r").mkdir(parents=True)
    (vault / "roles" / "r" / "role.yaml").write_text("name: r\n", encoding="utf-8")

    monkeypatch.setattr(paths, "TOOL_ROOT", tool_root)
    monkeypatch.setattr(paths, "DATA_DIR", data)

    from aiflow.cli import _cmd_clean
    rc = _cmd_clean(
        db=str(tmp_path / "db.sqlite"), artifacts_days=90,
        yes=True, purge=True, global_cache=True,
    )
    assert rc == 0
    assert not data.exists()
    assert (vault / "roles" / "r" / "role.yaml").is_file(), "vault 永不被 clean 删除"


def test_clean_refuses_data_dir_that_contains_vault(tmp_path, monkeypatch):
    _home(tmp_path, monkeypatch)
    tool_root = tmp_path / "tool"
    vault = tool_root / "vault"
    (vault / "roles").mkdir(parents=True)
    (vault / "keeper.md").write_text("keep\n", encoding="utf-8")

    monkeypatch.setattr(paths, "TOOL_ROOT", tool_root)
    monkeypatch.setattr(paths, "DATA_DIR", tool_root)  # DATA_DIR 是 vault 的父目录

    from aiflow.cli import _cmd_clean
    rc = _cmd_clean(
        db=str(tmp_path / "db.sqlite"), artifacts_days=90,
        yes=True, purge=True, global_cache=True,
    )
    assert rc == 2
    assert (vault / "keeper.md").is_file()


def test_company_purge_dry_run_lists_data_and_vault(tmp_path):
    vault = _vault(tmp_path)
    data = _data_root(tmp_path)
    r = purge_company_data(str(data), yes=False, company="acme", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is True
    assert r.data["would_delete"] == ["ws1"]
    assert r.data["vault_would_delete"] == ["acme1"]
    assert (vault / "projects" / "acme1").is_dir()
    assert (data / "workspaces" / "ws1").is_dir()


def test_company_purge_deletes_data_and_matching_vault_projects(tmp_path):
    vault = _vault(tmp_path)
    data = _data_root(tmp_path)
    r = purge_company_data(str(data), yes=True, company="acme", vault_root=vault, confirm="acme")
    assert r.ok, r.to_dict()
    assert not (data / "workspaces").exists()
    assert (data / "models").exists(), "只删 workspaces，不动 data root 其他资产"
    assert not (vault / "projects" / "acme1").exists()
    assert (vault / "projects" / "other").is_dir(), "其他公司项目保留"
    index = yaml.safe_load((vault / "projects" / "index.yaml").read_text(encoding="utf-8"))
    assert [p["name"] for p in index["projects"]] == ["other"]


def test_company_purge_without_company_keeps_vault(tmp_path):
    vault = _vault(tmp_path)
    data = _data_root(tmp_path)
    r = purge_company_data(str(data), yes=True)
    assert r.ok
    assert not (data / "workspaces").exists()
    assert (vault / "projects" / "acme1").is_dir(), "未指定 --company 时不动 vault"


def test_company_purge_missing_workspaces_with_company_is_ok(tmp_path):
    vault = _vault(tmp_path)
    data = tmp_path / "empty-root"
    data.mkdir()
    r = purge_company_data(str(data), yes=True, company="acme", vault_root=vault, confirm="acme")
    assert r.ok, r.to_dict()
    assert not (vault / "projects" / "acme1").exists()
    assert (vault / "projects" / "other").is_dir()


def test_company_purge_rejects_invalid_vault_project_name(tmp_path):
    vault = tmp_path / "vault"
    projects = vault / "projects"
    projects.mkdir(parents=True)
    (projects / "index.yaml").write_text(
        yaml.safe_dump({
            "version": 1,
            "projects": [{"name": "../evil", "company": "acme"}],
        }, sort_keys=False),
        encoding="utf-8",
    )
    data = _data_root(tmp_path)
    r = purge_company_data(str(data), yes=True, company="acme", vault_root=vault, confirm="acme")
    assert not r.ok
    assert (data / "workspaces" / "ws1").is_dir(), "校验失败时不得先删 data"


def test_cli_company_purge_with_company(tmp_path, capsys):
    from aiflow.cli import main
    vault = _vault(tmp_path)
    data = _data_root(tmp_path)
    rc = main([
        "company", "purge", "--data-root", str(data),
        "--company", "acme", "--vault-root", str(vault), "--json",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["vault_would_delete"] == ["acme1"]