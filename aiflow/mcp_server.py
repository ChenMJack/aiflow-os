"""MCP 入口（§1.3 双入口之一）。

W5-1：MCP 只暴露 10 个高层工具：
    brief / doctor / build / run / deploy / serial / debug / logs / collect / workflow
低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve/任务查询）走 CLI。
"""
from __future__ import annotations

import os
import time

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from aiflow.core import runner, state
from aiflow.core.paths import default_db_path, default_workspace_dir
from aiflow.core.profile import load_profile
from aiflow.core.result import make_failure, make_success
from aiflow.doctor.checks import run_doctor
from aiflow.tools.brief import brief as brief_tool
from aiflow.tools.build import build as build_tool
from aiflow.tools.collect import collect as collect_tool
from aiflow.tools.debug_gdbserver import gdbserver_attach
from aiflow.tools.debug_jlink import get_default_script, run_jlink_script
from aiflow.tools.deploy import deploy as deploy_tool
from aiflow.tools.ping import ping as ping_tool
from aiflow.tools.run import run as run_tool
from aiflow.tools.serial import list_serial_ports, serial_read
from aiflow.tools.telemetry import service_logs as service_logs_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def _ensure_db(db_path: str) -> None:
    if not Path(db_path).exists():
        state.init_db(db_path)


def ping(message: str | None = None) -> dict:
    """非 MCP 工具：保留供 CLI/契约测试与兼容调用。"""
    return ping_tool(message).to_dict()


_NAMESPACE = os.environ.get("AIFLOW_MCP_NAMESPACE", "").strip()
_SERVER_NAME = f"aiflow_{_NAMESPACE}" if _NAMESPACE else "aiflow"

server = MCPServer(name=_SERVER_NAME, version=_get_version())
_TOOL_NAMES: list[str] = []


# ---------------------------------------------------------------------------
# 只读侦察 / 环境
# ---------------------------------------------------------------------------

@server.tool(description="只读项目简报：verified / inferred / unknown、commands、fallback。无 profile 或无 adapter 也能用。")
def brief(project_dir: str | None = None, profile: str | None = None) -> dict:
    return brief_tool(project_dir=project_dir, profile_path=profile).to_dict()


_TOOL_NAMES.append("brief")


@server.tool(description="检查本机/工程/目标环境，输出 can_run / missing / unknown 与 adapter capabilities。")
def doctor(profile: str | None = None, check_target: bool = False) -> dict:
    return run_doctor(profile, check_target_host=check_target).to_dict()


_TOOL_NAMES.append("doctor")


# ---------------------------------------------------------------------------
# 执行原语
# ---------------------------------------------------------------------------

@server.tool(description="编译工程（不烧写）。side=host/target 对应 Profile v2 双 kit。")
def build(profile: str, timeout: int = 600, side: str | None = None) -> dict:
    return build_tool(profile, timeout=timeout, side=side).to_dict()


_TOOL_NAMES.append("build")


@server.tool(description="运行 host 进程或重启 target systemd service。")
def run(
    profile: str,
    side: str = "host",
    timeout: int = 30,
    background: bool = False,
    lines: int = 100,
) -> dict:
    return run_tool(
        profile, side=side, timeout=timeout, background=background, lines=lines,
    ).to_dict()


_TOOL_NAMES.append("run")


@server.tool(description="部署/烧写（deploy.adapter=ssh/jlink/keil）。不可逆动作，先过 policy。")
def deploy(profile: str, rebuild: bool = True, timeout: int = 600) -> dict:
    return deploy_tool(profile, rebuild=rebuild, timeout=timeout).to_dict()


_TOOL_NAMES.append("deploy")


@server.tool(description="读取本地串口（MCU 日志）。list_ports=True 列出可用串口。")
def serial(
    profile: str | None = None,
    port: str | None = None,
    baudrate: int = 115200,
    timeout: float = 5.0,
    max_bytes: int = 8192,
    list_ports: bool = False,
) -> dict:
    if list_ports:
        return make_success("serial", data={"ports": list_serial_ports()}).to_dict()

    if not port and profile:
        try:
            prof = load_profile(profile)
        except Exception as e:
            return make_failure(
                "serial", errors=[{"type": "env", "message": str(e)}],
            ).to_dict()
        for item in prof.telemetry or []:
            if isinstance(item, dict) and item.get("type") == "serial":
                port = str(item.get("port") or "").strip() or port
                baudrate = int(item.get("baudrate") or baudrate)
                break

    if not port:
        return make_failure(
            "serial",
            errors=[{
                "type": "env",
                "message": "serial port missing: pass port or set telemetry serial",
            }],
        ).to_dict()

    return serial_read(
        port, baudrate=baudrate, timeout_sec=timeout, max_bytes=max_bytes,
    ).to_dict()


_TOOL_NAMES.append("serial")


@server.tool(description="调试：mode=auto 按 profile 选 jlink/gdbserver；jlink 读寄存器，gdbserver 抓线程/栈。")
def debug(
    profile: str,
    pid: int | None = None,
    process: str | None = None,
    port: int | None = None,
    timeout: int = 60,
    mode: str = "auto",
    script_path: str | None = None,
) -> dict:
    try:
        prof = load_profile(profile)
    except Exception as e:
        return make_failure(
            "debug", errors=[{"type": "env", "message": str(e)}],
        ).to_dict()

    mode_clean = (mode or "auto").strip().lower()
    if mode_clean == "auto":
        dbg = prof.debug_target
        probe = prof.probe if isinstance(prof.probe, dict) else {}
        is_jlink = (
            str(dbg.get("adapter") or "").lower() == "jlink"
            or str(probe.get("adapter") or "").lower() == "jlink"
        )
        mode_clean = "jlink" if is_jlink else "gdbserver"

    if mode_clean == "jlink":
        if not script_path:
            workspace = default_workspace_dir(prof.root) / "debug"
            workspace.mkdir(parents=True, exist_ok=True)
            script = workspace / f"jlink_{time.time_ns()}.jlink"
            script.write_text(get_default_script(profile), encoding="utf-8")
            script_path = str(script)
        return run_jlink_script(profile, script_path, timeout=timeout).to_dict()

    if mode_clean == "gdbserver":
        return gdbserver_attach(
            profile, pid=pid, process_name=process, port=port, timeout=timeout,
        ).to_dict()

    return make_failure(
        "debug",
        errors=[{
            "type": "env",
            "message": f"unknown debug mode: {mode_clean!r}; expected auto/jlink/gdbserver",
        }],
    ).to_dict()


_TOOL_NAMES.append("debug")


@server.tool(description="拉取 target systemd 服务日志。")
def logs(profile: str, service: str, lines: int = 100) -> dict:
    return service_logs_tool(profile, service, lines).to_dict()


_TOOL_NAMES.append("logs")


@server.tool(description="采集最小现场证据包到工具侧（journal/dmesg/versions/profile summary），返回 evidence_id。")
def collect(profile: str, include: list[str] | None = None, lines: int = 200) -> dict:
    return collect_tool(profile, include=include, lines=lines).to_dict()


_TOOL_NAMES.append("collect")


# ---------------------------------------------------------------------------
# 工作流多路复用
# ---------------------------------------------------------------------------

def _workflow_missing(fields: str) -> dict:
    return make_failure(
        "workflow",
        errors=[{"type": "env", "message": f"{fields} required for this action"}],
    ).to_dict()


@server.tool(description="工作流多路复用：action=start|status|submit|cancel|list|artifacts。")
def workflow(
    action: str,
    name: str = "auto",
    project: str = "default",
    params: dict[str, Any] | None = None,
    db: str | None = None,
    intent: str = "debug_crash",
    task_id: str | None = None,
    gate_id: str | None = None,
    answer: dict[str, Any] | None = None,
    scope: str = "once",
    status: str | None = None,
    limit: int = 50,
) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    act = (action or "").strip().lower()

    if act == "start":
        return runner.start_workflow(
            db, name, project, params, intent=intent,
        ).to_dict()
    if act == "status":
        if not task_id:
            return _workflow_missing("task_id")
        return state.get_task(db, task_id).to_dict()
    if act == "submit":
        if not task_id or not gate_id or answer is None:
            return _workflow_missing("task_id, gate_id, answer")
        return runner.submit_gate(db, task_id, gate_id, answer, scope).to_dict()
    if act == "cancel":
        if not task_id:
            return _workflow_missing("task_id")
        return runner.cancel_task(db, task_id).to_dict()
    if act == "list":
        return state.list_tasks(
            db, status=status,
            project=None if project == "default" else project,
            limit=limit,
        ).to_dict()
    if act == "artifacts":
        if not task_id:
            return _workflow_missing("task_id")
        return state.list_artifacts(db, task_id).to_dict()

    return make_failure(
        "workflow",
        errors=[{"type": "env", "message": f"unknown workflow action: {act!r}"}],
        next_actions=[
            "action must be one of: start, status, submit, cancel, list, artifacts",
        ],
    ).to_dict()


_TOOL_NAMES.append("workflow")


# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    return list(_TOOL_NAMES)


def get_server_name() -> str:
    """当前 MCP server 名（含 namespace 前缀），供 --check 与测试断言。"""
    return _SERVER_NAME


def run() -> None:
    server.run(transport="stdio")