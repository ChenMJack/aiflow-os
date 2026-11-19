"""T-1.3：clean --purge 后，~/.claude.json 无 aiflow 注册，data/ 已删，项目目录毫发无损。

红阶段预期：
  - test_clean_purge_keeps_project_files  FAIL（当前会删 CLAUDE.md/.mcp.json）
  - test_clean_purge_unregisters_from_claude_json  PASS（当前已注销，作为回归保护）
"""
from __future__ import annotations

import json
from pathlib import Path


def test_clean_purge_keeps_project_files(tmp_path, monkeypatch):
    """T-1.3：clean --purge 不删项目目录的 CLAUDE.md / .mcp.json。"""
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "CLAUDE.md").write_text("# project rules\n", encoding="utf-8")
    (proj / ".mcp.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    (fake_home / ".claude.json").write_text(
        json.dumps({"mcpServers": {"aiflow": {"command": "aiflow"}}}), encoding="utf-8"
    )
    monkeypatch.setenv("HOME", str(fake_home))
    # Windows: pathlib.Path.home() 用 USERPROFILE，不是 HOME
    monkeypatch.setenv("USERPROFILE", str(fake_home))

    from aiflow.cli import _cmd_clean

    db = str(proj / ".aiflow" / "aiflow.db")
    _cmd_clean(db=db, artifacts_days=90, yes=True, purge=True, global_cache=True)

    assert (proj / "CLAUDE.md").exists(), "clean --purge 不应删 CLAUDE.md"
    assert (proj / ".mcp.json").exists(), "clean --purge 不应删 .mcp.json"


def test_clean_purge_unregisters_from_claude_json(tmp_path, monkeypatch):
    """T-1.3 的回归保护：clean --purge 从 ~/.claude.json 注销 aiflow，保留其他 server。"""
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    (fake_home / ".claude.json").write_text(
        json.dumps({"mcpServers": {"aiflow": {"command": "aiflow"}, "other": {}}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(fake_home))
    # Windows: pathlib.Path.home() 用 USERPROFILE，不是 HOME
    monkeypatch.setenv("USERPROFILE", str(fake_home))

    from aiflow.cli import _cmd_clean

    db = str(tmp_path / "proj" / ".aiflow" / "aiflow.db")
    _cmd_clean(db=db, artifacts_days=90, yes=True, purge=True, global_cache=True)

    data = json.loads((fake_home / ".claude.json").read_text(encoding="utf-8"))
    assert "aiflow" not in data.get("mcpServers", {})
    assert "other" in data.get("mcpServers", {}), "不应误删其他 MCP server"
