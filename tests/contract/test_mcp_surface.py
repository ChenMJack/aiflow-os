"""W5-1 契约：MCP 只保留 10 个高层工具，低层能力走 CLI。

位置：tests/contract/test_mcp_surface.py
契约：
  1) MCP 工具集合恰好是 10 个：brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow；
  2) 旧的平铺工具（ping/ssh_run/git_*/policy_*/rag_* 等）不再暴露；
  3) workflow 是多路复用器（start/status/submit/cancel/list/artifacts）；
  4) 被移出的低层能力在 CLI 有入口（git/rag/init/analyze/retrieve/ssh-run/scp-put/policy/...）。
"""
from __future__ import annotations

import importlib

import pytest

MCP_TOOLS = {
    "brief", "doctor", "build", "run", "deploy",
    "serial", "debug", "logs", "collect", "workflow",
}

LEGACY_TOOLS = {
    "ping", "gdb_attach", "debug_jlink", "rag_search_code", "rag_search_datasheet",
    "ssh_run", "scp_put", "init", "analyze_project", "retrieve_context",
    "start_workflow", "get_task", "submit_gate", "cancel_task", "list_tasks",
    "list_artifacts", "git_status", "git_diff", "git_list_conflicts",
    "git_commit", "git_push", "git_apply_strategy", "policy_show", "policy_set",
    "policy_revoke", "policy_approve", "task_stats", "task_summary",
    "record_physical_measurement",
}


def _mcp():
    return importlib.import_module("aiflow.mcp_server")


def test_mcp_surface_is_exactly_ten():
    names = _mcp().list_tool_names()
    assert len(names) == 10, names
    assert set(names) == MCP_TOOLS


def test_legacy_tools_not_exposed():
    names = set(_mcp().list_tool_names())
    leaked = names & LEGACY_TOOLS
    assert not leaked, f"旧工具仍在 MCP: {sorted(leaked)}"


def test_workflow_multiplexer_exists_and_rejects_unknown_action():
    fn = getattr(_mcp(), "workflow", None)
    if fn is None:
        pytest.fail("MCP workflow 多路复用器未实现（W5-1 待修）")
    r = fn("nope")
    assert r["ok"] is False
    assert "unknown workflow action" in (r["errors"][0]["message"] or "")


def test_cli_covers_removed_low_level_tools():
    from aiflow.cli import _build_parser

    parser = _build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd")
    choices = set(sub.choices or {})
    required = {
        "git", "rag", "init", "analyze", "retrieve", "ssh-run", "scp-put",
        "policy", "status", "submit", "cancel", "list", "show", "task-logs",
        "measurement",
    }
    assert required <= choices, f"CLI 缺少: {sorted(required - choices)}"


def test_serve_check_reports_ten(capsys):
    from aiflow.cli import main

    rc = main(["serve", "--check"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "10 tool" in out
    assert "workflow" in out and "brief" in out