"""mcp_server.py 单测：注册、工具名清单、handler 行为。"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version

import pytest
from mcp.server.mcpserver import MCPServer

from aiflow import mcp_server

EXPECTED_TOOLS = [
    "ping",
    "gdb_attach",
    "debug_jlink",
    "rag_search_code",
    "rag_search_datasheet",
    "ssh_run",
    "scp_put",
    "build",
    "deploy",
    "logs",
    "doctor",
    "init",
    "analyze_project",
    "retrieve_context",
    "start_workflow",
    "get_task",
    "submit_gate",
    "cancel_task",
    "list_tasks",
    "list_artifacts",
    # 阶段 4 新增
    "git_status",
    "git_diff",
    "git_list_conflicts",
    "git_commit",
    "git_push",
    "git_apply_strategy",
    "policy_show",
    "policy_set",
    "policy_revoke",
    "policy_approve",
    # 阶段 5 新增
    "task_stats",
    "task_summary",
    "record_physical_measurement",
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
# 6 个异步接口
# ---------------------------------------------------------------------------

def test_start_workflow_tool_exists():
    assert callable(mcp_server.start_workflow)


def test_get_task_tool_exists():
    assert callable(mcp_server.get_task)


def test_submit_gate_tool_exists():
    assert callable(mcp_server.submit_gate)


def test_cancel_task_tool_exists():
    assert callable(mcp_server.cancel_task)


def test_list_tasks_tool_exists():
    assert callable(mcp_server.list_tasks)


def test_list_artifacts_tool_exists():
    assert callable(mcp_server.list_artifacts)


# ---------------------------------------------------------------------------
# 阶段 4 git 工具
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", [
    "git_status",
    "git_diff",
    "git_list_conflicts",
    "git_commit",
    "git_push",
    "git_apply_strategy",
    "policy_show",
    "policy_set",
    "policy_revoke",
    "policy_approve",
])
def test_git_tools_exist(name):
    assert callable(getattr(mcp_server, name))
