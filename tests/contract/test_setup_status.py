"""`aiflow setup --status`：只读报告 MCP/skills/RAG 与下一步动作。"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.cli import main
from aiflow.tools.cc_skills import install_cc_skills, setup_status


def test_empty_home_reports_missing_mcp_and_skills(tmp_path):
    r = setup_status(home=tmp_path)
    assert r.ok, r.to_dict()
    d = r.data
    assert d["mcp"]["registered"] is False
    assert d["skills"]["missing"]
    assert any("aiflow setup" in a for a in d["actions"])
    assert d["issues"] >= 1


def test_after_install_reports_skills_and_mcp_mismatch(tmp_path):
    installed = install_cc_skills(home=tmp_path)
    assert installed.ok, installed.to_dict()

    fake = tmp_path / ("aiflow.exe" if __import__("os").name == "nt" else "aiflow")
    fake.write_text("", encoding="utf-8")
    fake.chmod(0o755)
    (tmp_path / ".claude.json").write_text(
        json.dumps({"mcpServers": {"aiflow": {"command": str(fake), "args": ["serve"]}}}),
        encoding="utf-8",
    )

    r = setup_status(home=tmp_path)
    assert r.ok, r.to_dict()
    d = r.data
    assert d["mcp"]["registered"] is True
    assert d["mcp"]["command_exists"] is True
    assert d["skills"]["missing"] == []
    assert d["skills"]["outdated"] == []
    assert any("MCP points to" in a for a in d["actions"])


def test_cli_status_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    # Windows: pathlib.Path.home() 用 USERPROFILE，不是 HOME
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    rc = main(["setup", "--status", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["ok"] is True
    assert payload["data"]["mcp"]["registered"] is False