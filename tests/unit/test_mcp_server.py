"""mcp_server.py 单测：注册、工具名清单、handler 行为。"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version

import pytest
from mcp.server.mcpserver import MCPServer

from aiflow import mcp_server

EXPECTED_TOOLS = [
    "brief",
    "doctor",
    "build",
    "run",
    "deploy",
    "serial",
    "debug",
    "logs",
    "collect",
    "workflow",
]


def test_server_is_mcpserver_instance():
    assert isinstance(mcp_server.server, MCPServer)


def test_server_name_is_aiflow():
    assert getattr(mcp_server.server, "name", "aiflow") == "aiflow"


def test_list_tool_names_contains_all():
    names = mcp_server.list_tool_names()
    assert names == EXPECTED_TOOLS


def test_list_tool_names_returns_copy():
    names = mcp_server.list_tool_names()
    names.append("mutated")
    assert "mutated" not in mcp_server.list_tool_names()


def test_ping_handler_returns_dict():
    d = mcp_server.ping()
    assert isinstance(d, dict)
    assert d["ok"] is True
    assert d["status"] == "success"
    assert d["policy_decision"]["action"] == "allow"


def test_ping_handler_with_message():
    d = mcp_server.ping("hello")
    assert d["data"]["message"] == "hello"


def test_ping_handler_matches_tool_ping_structure():
    from aiflow.tools.ping import ping as tool_ping

    a = mcp_server.ping()
    b = tool_ping().to_dict()
    assert set(a.keys()) == set(b.keys())
    assert a["status"] == b["status"]
    assert a["policy_decision"] == b["policy_decision"]


def test_run_is_callable():
    assert callable(mcp_server.run)


def test_version_from_metadata():
    try:
        expected = _pkg_version("aiflow")
    except PackageNotFoundError:
        expected = "0.0.0+unknown"
    assert mcp_server._get_version() == expected


def test_get_version_fallback(monkeypatch):
    def boom(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(mcp_server, "_pkg_version", boom)
    assert mcp_server._get_version() == "0.0.0+unknown"


# ---------------------------------------------------------------------------
# W5-1：10 个高层工具 + workflow 多路复用
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", EXPECTED_TOOLS)
def test_high_level_tool_exists(name):
    assert callable(getattr(mcp_server, name))


@pytest.mark.parametrize("name", [
    "start_workflow", "get_task", "submit_gate", "cancel_task",
    "list_tasks", "list_artifacts", "git_status", "policy_show",
    "rag_search_code", "ssh_run",
])
def test_legacy_tools_absent(name):
    assert not hasattr(mcp_server, name)


def test_workflow_rejects_unknown_action():
    r = mcp_server.workflow("nope")
    assert r["ok"] is False
    assert "unknown workflow action" in r["errors"][0]["message"]
