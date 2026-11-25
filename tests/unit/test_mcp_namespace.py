"""MCP 多 namespace: server 名随 AIFLOW_MCP_NAMESPACE 变化, 工具名不变."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

pytestmark = pytest.mark.slow


def _server_info(env_value):
    env_setup = "" if env_value is None else f"import os; os.environ['AIFLOW_MCP_NAMESPACE']={env_value!r};"
    code = (
        f"{env_setup}"
        "from aiflow import mcp_server;"
        "import json;"
        "print(json.dumps({"
        "'name': mcp_server.get_server_name(),"
        "'tool_count': len(mcp_server.list_tool_names()),"
        "'has_workflow': 'workflow' in mcp_server.list_tool_names(),"
        "}))"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, f"subprocess failed: {proc.stderr}"
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_no_namespace_defaults_to_aiflow():
    assert _server_info(None)["name"] == "aiflow"


def test_vm_namespace_prefixes_server_name():
    assert _server_info("vm")["name"] == "aiflow_vm"


def test_win_namespace_prefixes_server_name():
    assert _server_info("win")["name"] == "aiflow_win"


def test_tool_names_unchanged_under_namespace():
    a = _server_info(None)
    b = _server_info("vm")
    assert a["tool_count"] == b["tool_count"] == 10
    assert a["has_workflow"] and b["has_workflow"]


def test_empty_namespace_treated_as_absent():
    assert _server_info("   ")["name"] == "aiflow"
