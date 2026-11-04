"""MCP 入口（§1.3 双入口之一）。"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from aiflow.core import runner, state
from aiflow.doctor.checks import run_doctor
from aiflow.tools.build import build_cmake as build_cmake_tool
from aiflow.tools.init import init_project as init_project_tool
from aiflow.tools.ping import ping as ping_tool
from aiflow.tools.ssh import scp_put as scp_put_tool, ssh_run as ssh_run_tool
from aiflow.tools.telemetry import service_logs as service_logs_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def _ensure_db(db_path: str) -> None:
    if not Path(db_path).exists():
        state.init_db(db_path)


server = MCPServer(name="aiflow", version=_get_version())
_TOOL_NAMES: list[str] = []


# ---------------------------------------------------------------------------
# 核心：ping
# ---------------------------------------------------------------------------

@server.tool(description="Ping aiflow to verify the package and policy gate.")
def ping(message: str | None = None) -> dict:
    return ping_tool(message).to_dict()


_TOOL_NAMES.append("ping")


# ---------------------------------------------------------------------------
# 阶段 1：ssh_run / scp_put / build / logs
# ---------------------------------------------------------------------------

@server.tool(description="Run a shell command on target host over SSH.")
def ssh_run(profile: str, command: str, timeout: int = 60) -> dict:
    return ssh_run_tool(profile, command, timeout=timeout).to_dict()


_TOOL_NAMES.append("ssh_run")


@server.tool(description="Upload a local file to target host via SCP.")
def scp_put(profile: str, local_src: str, remote_dst: str) -> dict:
    return scp_put_tool(profile, local_src, remote_dst).to_dict()


_TOOL_NAMES.append("scp_put")


@server.tool(description="Build the project locally.")
def build(profile: str, timeout: int = 600) -> dict:
    return build_cmake_tool(profile, timeout=timeout).to_dict()


_TOOL_NAMES.append("build")


@server.tool(description="Fetch systemd service logs from target host.")
def logs(profile: str, service: str, lines: int = 100) -> dict:
    return service_logs_tool(profile, service, lines).to_dict()


_TOOL_NAMES.append("logs")


# ---------------------------------------------------------------------------
# 阶段 2：doctor / init
# ---------------------------------------------------------------------------

@server.tool(description="Check local/project/target environment.")
def doctor(profile: str | None = None, check_target: bool = False) -> dict:
    return run_doctor(profile, check_target_host=check_target).to_dict()


_TOOL_NAMES.append("doctor")


@server.tool(description="Scan a project dir and generate profile.yaml + profile.md.")
def init(project_dir: str, output: str | None = None, force: bool = False) -> dict:
    return init_project_tool(project_dir, output_dir=output, force=force).to_dict()


_TOOL_NAMES.append("init")


# ---------------------------------------------------------------------------
# 阶段 3：异步任务控制（真实实现）
# ---------------------------------------------------------------------------

@server.tool(description="Start a workflow in background and return task_id immediately.")
def start_workflow(
    name: str,
    project: str = "default",
    params: dict[str, Any] | None = None,
    db: str = ".aiflow/aiflow.db",
) -> dict:
    _ensure_db(db)
    return runner.start_workflow(db, name, project, params).to_dict()


_TOOL_NAMES.append("start_workflow")


@server.tool(description="Query task status by task_id.")
def get_task(task_id: str, db: str = ".aiflow/aiflow.db") -> dict:
    _ensure_db(db)
    return state.get_task(db, task_id).to_dict()


_TOOL_NAMES.append("get_task")


@server.tool(description="Submit a gate answer to resume a task.")
def submit_gate(
    task_id: str,
    gate_id: str,
    answer: dict[str, Any],
    scope: str = "once",
    db: str = ".aiflow/aiflow.db",
) -> dict:
    _ensure_db(db)
    return runner.submit_gate(db, task_id, gate_id, answer, scope).to_dict()


_TOOL_NAMES.append("submit_gate")


@server.tool(description="Cancel a running task.")
def cancel_task(task_id: str, db: str = ".aiflow/aiflow.db") -> dict:
    _ensure_db(db)
    return runner.cancel_task(db, task_id).to_dict()


_TOOL_NAMES.append("cancel_task")


@server.tool(description="List tasks filtered by status/project.")
def list_tasks(
    status: str | None = None,
    project: str | None = None,
    limit: int = 50,
    db: str = ".aiflow/aiflow.db",
) -> dict:
    _ensure_db(db)
    return state.list_tasks(db, status=status, project=project, limit=limit).to_dict()


_TOOL_NAMES.append("list_tasks")


@server.tool(description="List artifacts produced by a task.")
def list_artifacts(task_id: str, db: str = ".aiflow/aiflow.db") -> dict:
    _ensure_db(db)
    return state.list_artifacts(db, task_id).to_dict()


_TOOL_NAMES.append("list_artifacts")


# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    return list(_TOOL_NAMES)


def run() -> None:
    server.run(transport="stdio")
