"""W6-3 契约：per-company data root、purge 与隔离。

位置：tests/contract/test_company_isolation.py
契约：
  1) ledger/collect 写 per-company workspace，不写项目目录；
  2) 两个 company root 的数据互不混写；
  3) company purge 只删 <data-root>/workspaces，dry-run 默认；危险路径拒绝；
  4) CLI `aiflow company show/purge` 可用。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
import yaml

from aiflow.core import ledger, paths
from aiflow.core.result import make_success


def _company_mod():
    try:
        return importlib.import_module("aiflow.tools.company")
    except ModuleNotFoundError:
        pytest.fail("aiflow.tools.company 未实现（W6-3 待修）")


def _profile(tmp_path: Path, company_root: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""\
version: 2
project: {{name: demo, type: qt-qmake, root: {tmp_path}}}
company: {{name: acme, data_root: {company_root}}}
build: {{host: {{adapter: qmake, qmake: /opt/qmake, pro_file: demo.pro}}}}
deploy: {{adapter: ssh, host: 10.0.0.2, target_dir: /opt/app, service: demo.service}}
telemetry:
  - {{type: service_logs, service: demo.service}}
  - {{type: dmesg}}
""",
        encoding="utf-8",
    )
    return p


def test_ledger_roots_are_isolated(tmp_path):
    root_a = tmp_path / "company-a"
    root_b = tmp_path / "company-b"
    pa = _profile(tmp_path / "a", root_a)
    pb = _profile(tmp_path / "b", root_b)

    path_a = ledger.ledger_path_for_profile(pa)
    path_b = ledger.ledger_path_for_profile(pb)
    assert str(root_a) in str(path_a)
    assert str(root_b) in str(path_b)
    assert path_a != path_b


def test_collect_writes_under_company_root(tmp_path, monkeypatch):
    from aiflow.tools.collect import collect
    import aiflow.tools.collect as collect_mod

    monkeypatch.setattr(
        collect_mod, "service_logs",
        lambda *a, **k: make_success("service_logs", data={}, raw_tail="journal\n"),
    )
    monkeypatch.setattr(
        collect_mod, "dmesg",
        lambda *a, **k: make_success("dmesg", data={}, raw_tail="dmesg\n"),
    )

    company_root = tmp_path / "company-acme"
    profile = _profile(tmp_path, company_root)
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))

    r = collect(str(profile))
    assert r.ok, r.to_dict()
    assert str(company_root) in r.data["bundle"]

    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))

    def _under_company(path: str) -> bool:
        return path == "company-acme" or path.startswith("company-acme/")

    # 只允许工具侧 company_root 下新增；项目目录本身不变
    project_added = [p for p in after if not _under_company(p)]
    assert project_added == [p for p in before if not _under_company(p)]


def test_purge_dry_run_and_delete_only_workspaces(tmp_path):
    company = _company_mod()
    root = tmp_path / "acme"
    ws = root / "workspaces" / "demo_abcd"
    ws.mkdir(parents=True)
    keep = root / "models"
    keep.mkdir()
    (keep / "m.bin").write_text("x")

    dry = company.purge_company_data(str(root), yes=False)
    assert dry.ok
    assert dry.data["dry_run"] is True
    assert ws.exists()

    done = company.purge_company_data(str(root), yes=True)
    assert done.ok
    assert not ws.exists()
    assert keep.exists(), "只删 workspaces，不动 company root 其他资产"


def test_purge_removes_company_rag_indexes(tmp_path, monkeypatch):
    company = _company_mod()
    root = tmp_path / "acme"
    (root / "workspaces" / "demo_abcd").mkdir(parents=True)
    vault = tmp_path / "vault"
    projects = vault / "projects"
    (projects / "proj").mkdir(parents=True)
    (projects / "index.yaml").write_text(
        yaml.safe_dump({
            "version": 1,
            "projects": [{"name": "proj", "company": "acme", "code_root": "/tmp/x"}],
        }),
        encoding="utf-8",
    )
    data = tmp_path / "data"
    rag = data / "rag_db" / "proj"
    rag.mkdir(parents=True)
    (rag / "chunk").write_text("x", encoding="utf-8")
    monkeypatch.setattr("aiflow.core.paths.DATA_DIR", data)

    dry = company.purge_company_data(
        str(root), yes=False, company="acme", vault_root=vault,
    )
    assert dry.ok, dry.to_dict()
    assert dry.data["rag_would_delete"] == ["proj"]

    done = company.purge_company_data(
        str(root), yes=True, company="acme", vault_root=vault, confirm="acme",
    )
    assert done.ok, done.to_dict()
    assert not rag.exists()


def test_purge_rejects_dangerous_paths(tmp_path):
    company = _company_mod()
    for bad in ("/", str(Path.home())):
        r = company.purge_company_data(bad, yes=True)
        assert r.ok is False, bad


def test_purge_requires_existing_workspaces(tmp_path):
    company = _company_mod()
    root = tmp_path / "empty"
    root.mkdir()
    r = company.purge_company_data(str(root), yes=True)
    assert r.ok is False


def test_cli_company_show_and_purge_dry_run(tmp_path, capsys):
    import aiflow.cli as cli_mod

    parser = cli_mod._build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd")
    if "company" not in (sub.choices or {}):
        pytest.fail("CLI company 子命令未实现（W6-3 待修）")

    company_root = tmp_path / "acme"
    profile = _profile(tmp_path, company_root)

    rc = cli_mod.main(["company", "show", "--profile", str(profile), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["data"]["name"] == "acme"
    assert str(company_root) in payload["data"]["workspace_dir"]

    ws = company_root / "workspaces" / "x"
    ws.mkdir(parents=True)
    rc = cli_mod.main(["company", "purge", "--data-root", str(company_root), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["data"]["dry_run"] is True
    assert ws.exists()