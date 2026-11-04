"""MCP 入口（§1.3 双入口之一）。

位置：aiflow/mcp_server.py —— CC 通过 MCP 协议发现和调用 aiflow 工具。
依赖：mcp.server.mcpserver.MCPServer、aiflow.tools.ping、标准库 importlib.metadata。
被依赖：aiflow/cli.py（延迟导入）。

与 cli.py 的接口契约（阶段 0 定死，勿改）：
  - list_tool_names() -> list[str]   # 同步返回已注册工具名
  - run() -> None                    # 启动 stdio MCP server，阻塞

阶段 0 工具清单：
  - ping（可运行）
  - start_workflow / get_task / submit_gate / cancel_task / list_tasks / list_artifacts
    （骨架，返回 not_implemented，阶段 3 补）
"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from typing import Any

from mcp.server.mcpserver import MCPServer

from aiflow.tools.ping import ping as ping_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


server = MCPServer(name="aiflow", version=_get_version())

_TOOL_NAMES: list[str] = []


def _ni(tool_name: str, message: str, task_id: str | None = None) -> dict:
    """MCP 侧统一返回 not_implemented 的 dict。"""
    from aiflow.core.result import make_not_implemented
    return make_not_implemented(tool_name, message=message, task_id=task_id).to_dict()


# ---------------------------------------------------------------------------
# 阶段 0 唯一可运行工具
# ---------------------------------------------------------------------------

@server.tool(
    description=(
        "Ping aiflow to verify the package is importable, the policy gate "
        "runs, and the return contract is intact. Returns a dict containing "
        "'pong': True, echoed 'message', and a 'policy_decision' object."
    )
)
def ping(message: str | None = None) -> dict:
    return ping_tool(message).to_dict()


_TOOL_NAMES.append("ping")


# ---------------------------------------------------------------------------
# 阶段 0 异步接口骨架（行为阶段 3 补）
# ---------------------------------------------------------------------------

@server.tool(
    description="[stage 3] Start a workflow in background, return {task_id, status}."
)
def start_workflow(name: str, params: dict[str, Any] | None = None) -> dict:
    return _ni("start_workflow", f"start_workflow(name={name!r}) — stage 3")


_TOOL_NAMES.append("start_workflow")


@server.tool(
    description="[stage 3] Query task status: {status, current_node, gate?, artifacts, summary?}."
)
def get_task(task_id: str) -> dict:
    return _ni("get_task", f"get_task({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("get_task")


@server.tool(
    description="[stage 3] Submit a human gate answer."
)
def submit_gate(task_id: str, gate_id: str, answer: dict[str, Any], scope: str = "once") -> dict:
    return _ni(
        "submit_gate",
        f"submit_gate({task_id!r}, {gate_id!r}, scope={scope!r}) — stage 3",
        task_id=task_id,
    )


_TOOL_NAMES.append("submit_gate")


@server.tool(
    description="[stage 3] Cancel a running task: terminate subprocess group, release locks."
)
def cancel_task(task_id: str) -> dict:
    return _ni("cancel_task", f"cancel_task({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("cancel_task")


@server.tool(
    description="[stage 3] List tasks filtered by status/project/time."
)
def list_tasks(filter: dict[str, Any] | None = None) -> dict:
    return _ni("list_tasks", "list_tasks — stage 3")


_TOOL_NAMES.append("list_tasks")


@server.tool(
    description="[stage 3] List artifacts produced by a task."
)
def list_artifacts(task_id: str) -> dict:
    return _ni("list_artifacts", f"list_artifacts({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("list_artifacts")


# ---------------------------------------------------------------------------
# 契约接口
# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    """同步返回已注册工具名。cli.py 的 serve --check 使用。"""
    return list(_TOOL_NAMES)


def run() -> None:
    """启动 stdio MCP server，阻塞到客户端断开。"""
    server.run(transport="stdio")
