"""MCP 入口（§1.3 双入口之一）。"""
from __future__ import annotations

import os

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from aiflow.core import runner
from aiflow.core import state
from aiflow.core.paths import default_db_path
from aiflow.core.policy import make_policy_store
from aiflow.core.profile import load_profile
from aiflow.doctor.checks import run_doctor
from aiflow.tools.build import build as build_tool
from aiflow.tools.git import (
    git_apply_strategy as git_apply_strategy_tool,
    git_commit as git_commit_tool,
    git_diff as git_diff_tool,
    git_list_conflicts as git_list_conflicts_tool,
    git_push as git_push_tool,
    git_status as git_status_tool,
)
from aiflow.tools.init import init_project as init_project_tool
from aiflow.cognition.analyze import analyze_project as analyze_project_tool
from aiflow.cognition.retrieve import retrieve_context as retrieve_context_tool
from aiflow.tools.ping import ping as ping_tool
from aiflow.tools.ssh import scp_put as scp_put_tool, ssh_run as ssh_run_tool
from aiflow.tools.telemetry import service_logs as service_logs_tool
from aiflow.tools.debug_gdb import gdb_attach as gdb_attach_tool
from aiflow.tools.debug_jlink import run_jlink_script as run_jlink_tool
from aiflow.cognition.rag.retriever import search_code as search_code_tool
from aiflow.cognition.rag.retriever import search_datasheet as search_datasheet_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def _ensure_db(db_path: str) -> None:
    if not Path(db_path).exists():
        state.init_db(db_path)


def _project_root_from_profile(profile: str | None) -> Path | None:
    if not profile:
        return None
    try:
        return load_profile(profile).root
    except Exception:
        return None


_NAMESPACE = os.environ.get("AIFLOW_MCP_NAMESPACE", "").strip()
_SERVER_NAME = f"aiflow_{_NAMESPACE}" if _NAMESPACE else "aiflow"

server = MCPServer(name=_SERVER_NAME, version=_get_version())
_TOOL_NAMES: list[str] = []


# ---------------------------------------------------------------------------
# 核心
# ---------------------------------------------------------------------------

@server.tool(description="Ping aiflow to verify the package and policy gate.")
def ping(message: str | None = None) -> dict:
    return ping_tool(message).to_dict()


_TOOL_NAMES.append("ping")

@server.tool(description="【深度诊断必用】通过 GDB attach 到目标机的运行中进程，自动抓取所有线程的调用栈（Backtrace）和状态。当程序无响应、卡死、多线程死锁时，必须调用此工具获取铁证。")
def gdb_attach(profile: str, process_name: str, timeout: int = 30) -> dict:
    return gdb_attach_tool(profile, process_name, timeout=timeout).to_dict()

_TOOL_NAMES.append("gdb_attach")

@server.tool(description="【MCU 终极调试】通过 JLink 命令行静默执行断点/读内存脚本。当 MCU 死机、无日志、需要看真实寄存器或调用栈时，优先调用此工具。")
def debug_jlink(profile: str, script_path: str, timeout: int = 30) -> dict:
    return run_jlink_tool(profile, script_path, timeout=timeout).to_dict()

_TOOL_NAMES.append("debug_jlink")

@server.tool(description="【语义代码检索】当常规的关键词检索（grep）找不到目标代码时，调用此工具。不需要寻找 profile 路径，直接传 query 即可。")
def rag_search_code(query: str, top_k: int = 5) -> dict:
    from aiflow.core.profile import resolve_profile_path
    p = resolve_profile_path()
    if not p:
        return {"ok": False, "error": "未找到当前项目的 profile.yaml，请先在项目根目录执行 aiflow init ."}
    return search_code_tool(str(p), query, top_k=top_k).to_dict()

_TOOL_NAMES.append("rag_search_code")

@server.tool(description="【芯片手册检索必用】当需要查阅芯片寄存器、引脚、时序时，必须调用此工具。不需要寻找 profile 路径，直接传 query 即可。严禁使用 bash 的 pdftotext 或 ls！")
def rag_search_datasheet(query: str, top_k: int = 5) -> dict:
    from aiflow.core.profile import resolve_profile_path
    p = resolve_profile_path()
    if not p:
        return {"ok": False, "error": "未找到当前项目的 profile.yaml，请先在项目根目录执行 aiflow init ."}
    return search_datasheet_tool(str(p), query, top_k=top_k).to_dict()

_TOOL_NAMES.append("rag_search_datasheet")



# ---------------------------------------------------------------------------
# 阶段 1
# ---------------------------------------------------------------------------

@server.tool(description="【底层原语】在目标主机上执行 SSH 命令。除非明确需要拉取特定系统信息，否则排查业务逻辑请优先使用 start_workflow。")
def ssh_run(profile: str, command: str, timeout: int = 60) -> dict:
    return ssh_run_tool(profile, command, timeout=timeout).to_dict()


_TOOL_NAMES.append("ssh_run")


@server.tool(description="Upload a local file to target host via SCP.")
def scp_put(profile: str, local_src: str, remote_dst: str) -> dict:
    return scp_put_tool(profile, local_src, remote_dst).to_dict()


_TOOL_NAMES.append("scp_put")


@server.tool(description="【底层原语】仅编译不烧写。除非用户仅要求“编译验证语法”，否则必须优先使用 start_workflow(intent='deploy') 以完成闭环。")
def build(profile: str, timeout: int = 600, side: str | None = None) -> dict:
    return build_tool(profile, timeout=timeout, side=side).to_dict()


_TOOL_NAMES.append("build")


@server.tool(description="【底层原语】部署/烧写固件。除非用户仅要求“把现有固件烧进去”，否则建议使用 start_workflow(intent='deploy')。")
def deploy(profile: str, rebuild: bool = True, timeout: int = 600) -> dict:
    from aiflow.tools.deploy import deploy as deploy_tool
    return deploy_tool(profile, rebuild=rebuild, timeout=timeout).to_dict()


_TOOL_NAMES.append("deploy")


@server.tool(description="Fetch systemd service logs from target host.")
def logs(profile: str, service: str, lines: int = 100) -> dict:
    return service_logs_tool(profile, service, lines).to_dict()


_TOOL_NAMES.append("logs")


# ---------------------------------------------------------------------------
# 阶段 2
# ---------------------------------------------------------------------------

@server.tool(description="Check local/project/target environment.")
def doctor(profile: str | None = None, check_target: bool = False) -> dict:
    return run_doctor(profile, check_target_host=check_target).to_dict()


_TOOL_NAMES.append("doctor")


@server.tool(description="Scan a project dir and generate profile.yaml + profile.md.")
def init(project_dir: str, output: str | None = None, force: bool = False) -> dict:
    return init_project_tool(project_dir, output_dir=output, force=force).to_dict()


_TOOL_NAMES.append("init")


@server.tool(description="【认知必需】扫描并建立项目符号索引。进入新项目或大改代码后，必须先调用此工具建立认知，然后再做检索或排错。")
def analyze_project(profile: str, force: bool = False) -> dict:
    return analyze_project_tool(profile, force=force).to_dict()


_TOOL_NAMES.append("analyze_project")


@server.tool(description="【精准检索必用】检索相关代码。当需要查找函数定义、变量使用、错误来源时，必须调用此工具。严禁使用 bash/grep 自己去翻查源码，直接用此工具即可获得精准结果。")
def retrieve_context(profile: str, query: str, top_k: int = 10) -> dict:
    return retrieve_context_tool(profile, query, top_k=top_k).to_dict()


_TOOL_NAMES.append("retrieve_context")


# ---------------------------------------------------------------------------
# 阶段 3
# ---------------------------------------------------------------------------

@server.tool(description="【复杂排错必用】启动 aiflow 工作流。当用户提出：修复 bug、排查崩溃、分析日志、编译烧写等需求时，必须调用此工具。严禁自行使用 bash/grep 检索代码，本工具会自动进行精准检索、分析和验证。参数 intent：debug_crash（排错）、deploy（编译烧写）、git_merge（冲突解决）。")
def start_workflow(
    name: str,
    project: str = "default",
    params: dict[str, Any] | None = None,
    db: str | None = None,
    intent: str = "debug_crash",
) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return runner.start_workflow(db, name, project, params, intent=intent).to_dict()


_TOOL_NAMES.append("start_workflow")


@server.tool(description="【状态查询】查询工作流任务的当前状态（running/awaiting_input/failed）。")
def get_task(task_id: str, db: str | None = None) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return state.get_task(db, task_id).to_dict()


_TOOL_NAMES.append("get_task")


@server.tool(description="【恢复执行】在人工审批后，向挂起的工作流提交确认答案（如 accept/reject）以继续执行。")
def submit_gate(
    task_id: str,
    gate_id: str,
    answer: dict[str, Any],
    scope: str = "once",
    db: str | None = None,
) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return runner.submit_gate(db, task_id, gate_id, answer, scope).to_dict()


_TOOL_NAMES.append("submit_gate")


@server.tool(description="【终止任务】取消正在运行的工作流。如果发现任务有误，请立刻调用。")
def cancel_task(task_id: str, db: str | None = None) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return runner.cancel_task(db, task_id).to_dict()


_TOOL_NAMES.append("cancel_task")


@server.tool(description="【任务列表】列出历史任务。")
def list_tasks(
    status: str | None = None,
    project: str | None = None,
    limit: int = 50,
    db: str | None = None,
) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return state.list_tasks(db, status=status, project=project, limit=limit).to_dict()


_TOOL_NAMES.append("list_tasks")


@server.tool(description="【产物查询】获取任务产生的所有工件（日志、diff、报告等）。")
def list_artifacts(task_id: str, db: str | None = None) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    return state.list_artifacts(db, task_id).to_dict()


_TOOL_NAMES.append("list_artifacts")


# ---------------------------------------------------------------------------
# 阶段 4：Git
# ---------------------------------------------------------------------------

@server.tool(description="Get git status (porcelain). Returns {dirty, files, count}.")
def git_status(profile: str) -> dict:
    return git_status_tool(profile).to_dict()


_TOOL_NAMES.append("git_status")


@server.tool(description="Get git diff (working tree or staged).")
def git_diff(profile: str, staged: bool = False) -> dict:
    return git_diff_tool(profile, staged=staged).to_dict()


_TOOL_NAMES.append("git_diff")


@server.tool(description="List files with unresolved merge conflicts.")
def git_list_conflicts(profile: str) -> dict:
    return git_list_conflicts_tool(profile).to_dict()


_TOOL_NAMES.append("git_list_conflicts")


@server.tool(description="Commit changes. Enforces write_paths.")
def git_commit(profile: str, message: str, files: list[str] | None = None) -> dict:
    return git_commit_tool(profile, message, files).to_dict()


_TOOL_NAMES.append("git_commit")


@server.tool(description="Push to remote. force=True is always denied. review mode not implemented.")
def git_push(profile: str, remote: str = "origin", branch: str = "", force: bool = False) -> dict:
    return git_push_tool(profile, remote, branch, force).to_dict()


_TOOL_NAMES.append("git_push")


@server.tool(description="Apply ours/theirs strategy to a single conflict file (with backup).")
def git_apply_strategy(profile: str, file_path: str, strategy: str) -> dict:
    return git_apply_strategy_tool(profile, file_path, strategy).to_dict()


_TOOL_NAMES.append("git_apply_strategy")


# ---------------------------------------------------------------------------
# 阶段 4：policy 管理
# ---------------------------------------------------------------------------

@server.tool(description="Show effective policy (global + project rules).")
def policy_show(profile: str | None = None) -> dict:
    root = _project_root_from_profile(profile)
    store = make_policy_store(root)
    return {"ok": True, "data": store.show()}


_TOOL_NAMES.append("policy_show")


@server.tool(description="Set a policy rule for an action.")
def policy_set(action: str, mode: str, scope: str, profile: str | None = None) -> dict:
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        return {
            "ok": False,
            "errors": [{"type": "env", "message": "scope=project requires profile"}],
        }
    store = make_policy_store(root)
    try:
        store.set_rule(action, mode, scope)
    except ValueError as e:
        return {"ok": False, "errors": [{"type": "env", "message": str(e)}]}
    return {"ok": True, "data": {"action": action, "mode": mode, "scope": scope}}


_TOOL_NAMES.append("policy_set")


@server.tool(description="Revoke a policy rule.")
def policy_revoke(action: str, scope: str, profile: str | None = None) -> dict:
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        return {
            "ok": False,
            "errors": [{"type": "env", "message": "scope=project requires profile"}],
        }
    store = make_policy_store(root)
    ok = store.revoke(action, scope)
    return {
        "ok": ok,
        "data": {"action": action, "scope": scope, "revoked": ok},
        "errors": [] if ok else [{"type": "unknown", "message": "rule not found"}],
    }


_TOOL_NAMES.append("policy_revoke")


@server.tool(description="Mark ask_once_then_allow rule as approved.")
def policy_approve(action: str, scope: str, profile: str | None = None) -> dict:
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        return {
            "ok": False,
            "errors": [{"type": "env", "message": "scope=project requires profile"}],
        }
    store = make_policy_store(root)
    ok = store.mark_approved(action, scope)
    return {
        "ok": ok,
        "data": {"action": action, "scope": scope, "approved": ok},
        "errors": [] if ok else [{"type": "unknown", "message": "rule not found (set it first)"}],
    }


_TOOL_NAMES.append("policy_approve")

# ---------------------------------------------------------------------------
# 阶段 5：观测工具
# ---------------------------------------------------------------------------

@server.tool(description="Global task statistics: totals, by status, by workflow, tokens, success rate.")
def task_stats(db: str | None = None) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    all_tasks = state.list_tasks(db, limit=10000)
    if not all_tasks.ok:
        return all_tasks.to_dict()
    tasks = all_tasks.data["tasks"]
    by_status: dict[str, int] = {}
    by_workflow: dict[str, int] = {}
    total_tokens = 0
    for t in tasks:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
        by_workflow[t["workflow_name"]] = by_workflow.get(t["workflow_name"], 0) + 1
        total_tokens += t["token_used"]
    finished = [t for t in tasks if t["status"] in ("succeeded", "failed")]
    succeeded = sum(1 for t in finished if t["status"] == "succeeded")
    rate = (succeeded / len(finished)) if finished else 0.0
    return {
        "ok": True,
        "data": {
            "total_tasks": len(tasks),
            "by_status": by_status,
            "by_workflow": by_workflow,
            "total_tokens": total_tokens,
            "success_rate": round(rate, 3),
        },
    }


_TOOL_NAMES.append("task_stats")


@server.tool(description="【总结报告】获取任务最终的结构化总结，可直接作为用户的交付报告。")
def task_summary(task_id: str, db: str | None = None) -> dict:
    from aiflow.core import summary as summary_mod
    db = db or default_db_path()
    _ensure_db(db)
    md = summary_mod.generate_summary(db, task_id)
    if md is None:
        return {
            "ok": False,
            "errors": [{"type": "unknown", "message": f"task not found: {task_id}"}],
        }
    return {"ok": True, "data": {"task_id": task_id, "markdown": md}}


_TOOL_NAMES.append("task_summary")


# ---------------------------------------------------------------------------
# 阶段 7：物理测量记录
# ---------------------------------------------------------------------------

@server.tool(description="【物理证据】记录示波器/万用表等仪器的测量数据或照片。当软件日志无法解释实机异常时，请调用此工具向用户索要硬件证据。")
def record_physical_measurement(
    instrument: str,
    target: str,
    observed: str = "",
    unit: str = "",
    expected: str = "",
    notes: str = "",
    label: str = "",
    attachment_path: str = "",
    task_id: str | None = None,
    db: str | None = None,
) -> dict:
    db = db or default_db_path()
    from aiflow.tools.measurement import record_physical_measurement as _m
    return _m(
        instrument, target, observed,
        unit=unit, expected=expected, notes=notes, label=label,
        attachment_path=attachment_path, task_id=task_id, db=db,
    ).to_dict()


_TOOL_NAMES.append("record_physical_measurement")


# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    return list(_TOOL_NAMES)


def get_server_name() -> str:
    """当前 MCP server 名（含 namespace 前缀），供 --check 与测试断言。"""
    return _SERVER_NAME


def run() -> None:
    server.run(transport="stdio")
