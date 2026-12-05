"""MCP stdio 传输契约：真实客户端握手、工具清单、调用与错误信封。

此前测试只验证 `isinstance(MCPServer)` 和 handler 函数直调；本文件用
`mcp.client.stdio` 启动真实 server 子进程，覆盖产品主入口的协议层。
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

mcp = pytest.importorskip("mcp")
stdio = pytest.importorskip("mcp.client.stdio")

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_TOOLS = {
    "brief", "doctor", "build", "run", "deploy",
    "serial", "debug", "logs", "collect", "workflow",
}


def _server_params() -> StdioServerParameters:
    env = os.environ.copy()
    env["AIFLOW_DEV_REPO"] = str(ROOT)
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(ROOT), env.get("PYTHONPATH", "")) if p
    )
    launcher = ROOT / "runtime" / "aiflow"
    if launcher.is_file():
        return StdioServerParameters(command=str(launcher), args=["serve"], env=env)
    return StdioServerParameters(
        command=sys.executable, args=["-m", "aiflow.cli", "serve"], env=env
    )


async def _handshake_and_list() -> set[str]:
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            assert init.server_info.name == "aiflow"
            tools = await session.list_tools()
            return {tool.name for tool in tools.tools}


async def _call(name: str, arguments: dict) -> tuple[bool, dict]:
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments)
            text = result.content[0].text if result.content else "{}"
            return result.is_error, json.loads(text)


def test_stdio_handshake_lists_ten_tools():
    names = asyncio.run(asyncio.wait_for(_handshake_and_list(), timeout=30))
    assert names == EXPECTED_TOOLS


def test_stdio_tool_call_returns_envelope():
    is_error, payload = asyncio.run(
        asyncio.wait_for(_call("workflow", {"action": "list"}), timeout=30)
    )
    assert is_error is False
    assert payload["ok"] is True
    assert payload["tool_name"] == "list_tasks"


def test_stdio_tool_failure_is_structured_not_protocol_error():
    is_error, payload = asyncio.run(
        asyncio.wait_for(
            _call("build", {"profile": "/tmp/does-not-exist-aiflow.yaml"}),
            timeout=30,
        )
    )
    assert is_error is False
    assert payload["ok"] is False
    assert payload["status"] == "failed"
    assert "profile not found" in payload["errors"][0]["message"]