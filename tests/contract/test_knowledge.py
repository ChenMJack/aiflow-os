"""C4：项目知识库 knowledge add/list/search 契约。

位置：tests/contract/test_knowledge.py
依赖：pytest、aiflow.tools.knowledge、aiflow.cli。
被依赖：无。

契约：
  - 只写 <workspace_dir>/knowledge/，项目目录零写入；
  - architecture/decision/glossary 追加章节，session 写独立文件；
  - 自由文本先 redact；
  - 原子写（无 .tmp 残留）；
  - list/search 只读；CLI 可用。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow import cli
from aiflow.tools.knowledge import add_knowledge, list_knowledge, search_knowledge


@pytest.fixture
def profile_file(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    data_root = tmp_path / "companydata"
    p = tmp_path / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: knowledge-test\n"
        "  type: mcu-keil\n"
        f"  root: {root}\n"
        "company:\n"
        "  name: acme\n"
        f"  data_root: {data_root}\n",
        encoding="utf-8",
    )
    return p, root, data_root


def test_add_architecture_decision_glossary_and_session(profile_file):
    p, project_root, data_root = profile_file

    r1 = add_knowledge(str(p), kind="architecture", title="模块图", text="uart -> ringbuffer -> parser")
    r2 = add_knowledge(str(p), kind="decision", title="时钟", text="使用 16MHz 外部晶振")
    r3 = add_knowledge(str(p), kind="glossary", title="GATEWAY", text="网关启动行")
    r4 = add_knowledge(str(p), kind="session", title="2026-11-25 排错", text="串口无输出，补 SystemInit")

    assert r1.ok and r2.ok and r3.ok and r4.ok
    assert str(data_root) in r1.data["path"]
    assert project_root not in Path(r1.data["path"]).parents
    assert list(project_root.rglob("*")) == []

    arch_path = Path(r1.data["path"])
    text = arch_path.read_text(encoding="utf-8")
    assert "## 模块图" in text
    assert "uart -> ringbuffer" in text

    session_path = Path(r4.data["path"])
    assert session_path.parent.name == "sessions"
    assert session_path.read_text(encoding="utf-8").startswith("---\n")

    listed = list_knowledge(str(p))
    assert listed.ok
    assert listed.data["counts"]["sections"] == 3
    assert listed.data["counts"]["sessions"] == 1


def test_redacts_secrets_and_private_ips(profile_file):
    p, _project_root, _data_root = profile_file
    r = add_knowledge(
        str(p),
        kind="architecture",
        title="网络",
        text="连接 192.168.1.10 失败，token sk-abcdefghijklmnopqrstuvwxyz",
    )
    assert r.ok, r.to_dict()
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "192.168.1.10" not in text
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in text
    assert "<INTERNAL_IP>" in text
    assert r.data["redacted_hits"] > 0


def test_search_is_read_only_and_returns_line(profile_file):
    p, _project_root, _data_root = profile_file
    assert add_knowledge(str(p), kind="architecture", title="UART", text="UART 时钟未初始化").ok
    assert add_knowledge(str(p), kind="glossary", title="UART", text="UART 串口外设").ok

    r = search_knowledge(str(p), "uart")
    assert r.ok
    assert r.data["total_matched"] == 2
    assert all(m["line"] >= 1 for m in r.data["matches"])
    assert any("UART" in m["snippet"] for m in r.data["matches"])


def test_add_leaves_no_temp_file(profile_file):
    p, _project_root, _data_root = profile_file
    r = add_knowledge(str(p), kind="decision", title="t", text="body")
    assert r.ok
    assert list(Path(r.data["path"]).parent.glob("*.tmp")) == []
    assert list(Path(r.data["path"]).parent.glob(".*.tmp")) == []


def test_cli_add_list_search(profile_file, capsys):
    p, _project_root, _data_root = profile_file
    rc = cli.main([
        "knowledge", "add", "--profile", str(p),
        "--kind", "architecture", "--title", "CLI", "--text", "UART clock",
        "--json",
    ])
    assert rc == 0
    add_out = json.loads(capsys.readouterr().out)
    assert add_out["ok"] is True

    rc = cli.main(["knowledge", "list", "--profile", str(p), "--json"])
    assert rc == 0
    list_out = json.loads(capsys.readouterr().out)
    assert list_out["data"]["counts"]["sections"] == 1

    rc = cli.main(["knowledge", "search", "--profile", str(p), "uart", "--json"])
    assert rc == 0
    search_out = json.loads(capsys.readouterr().out)
    assert search_out["data"]["count"] == 1


def test_cli_requires_one_of_file_or_text(profile_file, capsys):
    p, _project_root, _data_root = profile_file
    rc = cli.main([
        "knowledge", "add", "--profile", str(p),
        "--kind", "architecture", "--title", "x",
    ])
    assert rc == 2

def test_company_purge_removes_knowledge(profile_file):
    p, _project_root, data_root = profile_file
    r = add_knowledge(str(p), kind="architecture", title="x", text="y")
    assert r.ok
    workspace = Path(r.data["workspace_dir"])
    assert workspace.is_dir()

    from aiflow.tools.company import purge_company_data

    dry = purge_company_data(str(data_root), yes=False)
    assert dry.ok and dry.data["dry_run"] is True
    assert workspace.is_dir()

    done = purge_company_data(str(data_root), yes=True)
    assert done.ok
    assert not workspace.exists()
