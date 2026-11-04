"""MCP 入口（§1.3 双入口之一）。"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from typing import Any

from mcp.server.mcpserver import MCPServer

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


server = MCPServer(name="aiflow", version=_get_version())
_TOOL_NAMES: list[str] = []


def _ni(tool_name: str, message: str, task_id: str | None = None) -> dict:
    from aiflow.core.result import make_not_implemented
    return make_not_implemented(tool_name, message=message, task_id=task_id).to_dict()


# ---------------------------------------------------------------------------
# 核心：ping
# ---------------------------------------------------------------------------

@server.tool(
    description=(
        "Ping aiflow to verify the package is importable, the policy gate "
        "runs, and the return contract is intact."
    )
)
def ping(message: str | None = None) -> dict:
    return ping_tool(message).to_dict()


_TOOL_NAMES.append("ping")


# ---------------------------------------------------------------------------
# 阶段 1：ssh_run / scp_put / build / logs
# ---------------------------------------------------------------------------

@server.tool(
    description=(
        "Run a shell command on the target host over SSH (batch mode, no "
        "password prompt). Dangerous patterns denied by policy."
    )
)
def ssh_run(profile: str, command: str, timeout: int = 60) -> dict:
    return ssh_run_tool(profile, command, timeout=timeout).to_dict()


_TOOL_NAMES.append("ssh_run")


@server.tool(
    description=(
        "Upload a local file to the target host via SCP. Source must be "
        "inside profile.project.root; destination must be inside "
        "profile.deploy.target_dir."
    )
)
def scp_put(profile: str, local_src: str, remote_dst: str) -> dict:
    return scp_put_tool(profile, local_src, remote_dst).to_dict()


_TOOL_NAMES.append("scp_put")


@server.tool(
    description=(
        "Build the project locally by running the profile's build steps. "
        "Injects profile.build.toolchain.path into PATH. Does NOT deploy."
    )
)
def build(profile: str, timeout: int = 600) -> dict:
    return build_cmake_tool(profile, timeout=timeout).to_dict()


_TOOL_NAMES.append("build")


@server.tool(
    description=(
        "Fetch systemd service logs from the target host. Falls back to "
        "'systemctl status' if journalctl is unavailable on the board."
    )
)
def logs(profile: str, service: str, lines: int = 100) -> dict:
    return service_logs_tool(profile, service, lines).to_dict()


_TOOL_NAMES.append("logs")


# ---------------------------------------------------------------------------
# 阶段 2：doctor / init
# ---------------------------------------------------------------------------

@server.tool(
    description=(
        "Check local/project/target environment. Set check_target=True to "
        "also probe SSH auth and target host (requires profile). Returns a "
        "structured {ok, items[]} report."
    )
)
def doctor(profile: str | None = None, check_target: bool = False) -> dict:
    report = run_doctor(profile, check_target_host=check_target)
    return report.to_dict()


_TOOL_NAMES.append("doctor")


@server.tool(
    description=(
        "Scan a project directory and generate .aiflow/profile.yaml + profile.md "
        "drafts. Refuses to overwrite existing profile unless force=True. "
        "Returns {build_system, write_paths, readonly_paths, gaps[]}."
    )
)
def init(project_dir: str, output: str | None = None, force: bool = False) -> dict:
    return init_project_tool(project_dir, output_dir=output, force=force).to_dict()


_TOOL_NAMES.append("init")


# ---------------------------------------------------------------------------
# 阶段 3 骨架
# ---------------------------------------------------------------------------

@server.tool(description="[stage 3] Start workflow.")
def start_workflow(name: str, params: dict[str, Any] | None = None) -> dict:
    return _ni("start_workflow", f"start_workflow(name={name!r}) — stage 3")


_TOOL_NAMES.append("start_workflow")


@server.tool(description="[stage 3] Get task status.")
def get_task(task_id: str) -> dict:
    return _ni("get_task", f"get_task({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("get_task")


@server.tool(description="[stage 3] Submit a gate answer.")
def submit_gate(task_id: str, gate_id: str, answer: dict[str, Any], scope: str = "once") -> dict:
    return _ni(
        "submit_gate",
        f"submit_gate({task_id!r}, {gate_id!r}) — stage 3",
        task_id=task_id,
    )


_TOOL_NAMES.append("submit_gate")


@server.tool(description="[stage 3] Cancel a task.")
def cancel_task(task_id: str) -> dict:
    return _ni("cancel_task", f"cancel_task({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("cancel_task")


@server.tool(description="[stage 3] List tasks.")
def list_tasks(filter: dict[str, Any] | None = None) -> dict:
    return _ni("list_tasks", "list_tasks — stage 3")


_TOOL_NAMES.append("list_tasks")


@server.tool(description="[stage 3] List artifacts of a task.")
def list_artifacts(task_id: str) -> dict:
    return _ni("list_artifacts", f"list_artifacts({task_id!r}) — stage 3", task_id=task_id)


_TOOL_NAMES.append("list_artifacts")


# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    return list(_TOOL_NAMES)


def run() -> None:
    server.run(transport="stdio")
