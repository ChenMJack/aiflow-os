"""MCP 入口（§1.3 双入口之一）。

W5-1：MCP 只暴露 10 个高层工具：
    brief / doctor / build / run / deploy / serial / debug / logs / collect / workflow
低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve/任务查询）走 CLI。
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

from importlib.metadata import PackageNotFoundError, version as _pkg_version
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from aiflow.core import ledger, runner, state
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


# 代码指纹/运行状态：W-5.4 复验发现长驻 serve 会继续用旧模块。
# 不做整包热重载（不安全）；启动时记录指纹，工具返回时检测变化并警告。
_TOOL_PY_ROOT = Path(__file__).resolve().parent


def compute_code_fingerprint(root: str | Path | None = None) -> str:
    """对目录下所有 .py 的相对路径 + mtime + size 做指纹（不读内容）。"""
    import hashlib

    base = Path(root) if root is not None else _TOOL_PY_ROOT
    h = hashlib.sha1()
    try:
        files = sorted(base.rglob("*.py"))
    except OSError:
        return ""
    for p in files:
        try:
            st = p.stat()
            rel = p.relative_to(base).as_posix()
        except (OSError, ValueError):
            continue
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(str(st.st_mtime_ns).encode("ascii"))
        h.update(b"\0")
        h.update(str(st.st_size).encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()[:16]


_SERVER_STARTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")
_SERVER_FINGERPRINT = compute_code_fingerprint()


def server_stale() -> bool:
    return compute_code_fingerprint() != _SERVER_FINGERPRINT


def _default_status_path() -> Path:
    from aiflow.core.paths import DATA_DIR

    return DATA_DIR / "serve_status.json"


def write_serve_status(
    path: str | Path | None = None,
    *,
    pid: int,
    fingerprint: str,
    namespace: str = "",
    started_at: str | None = None,
) -> Path:
    import json

    p = Path(path) if path is not None else _default_status_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": int(pid),
        "fingerprint": fingerprint,
        "namespace": namespace,
        "started_at": started_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)
    return p


def read_serve_status(path: str | Path | None = None) -> dict:
    import json

    p = Path(path) if path is not None else _default_status_path()
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return obj if isinstance(obj, dict) else {}


def status_is_stale(status: dict, current: str) -> bool:
    fp = str(status.get("fingerprint") or "")
    return bool(fp) and fp != current


def pid_alive(pid: int | str | None) -> bool:
    # 统一走 core.process：Windows 上 os.kill(pid, 0) 会 TerminateProcess。
    from aiflow.core.process import pid_alive as _pid_alive

    try:
        return _pid_alive(int(pid))
    except (TypeError, ValueError):
        return False


def _finish(
    tool: str,
    result: dict[str, Any],
    started_at: float,
    *,
    profile: str | None = None,
    project_dir: str | None = None,
    db_path: str | None = None,
    action: str | None = None,
) -> dict[str, Any]:
    """记录 tool 事件到 session ledger，再返回结果（stale 时附加警告）。"""
    if server_stale():
        warning = (
            "aiflow server stale: code changed since start; restart "
            "aiflow serve (or the MCP client) to load new code"
        )
        warnings = result.setdefault("warnings", [])
        if isinstance(warnings, list) and warning not in warnings:
            warnings.append(warning)
        actions = result.setdefault("next_actions", [])
        action_hint = "restart the MCP server (restart Claude Code or rerun `aiflow serve`)"
        if isinstance(actions, list) and action_hint not in actions:
            actions.append(action_hint)
    ledger.record_tool(
        tool, result, started_at=started_at, profile_path=profile,
        project_dir=project_dir, db_path=db_path, action=action,
    )
    return result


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
    t0 = time.monotonic()
    result = brief_tool(project_dir=project_dir, profile_path=profile).to_dict()
    return _finish("brief", result, t0, profile=profile, project_dir=project_dir)


_TOOL_NAMES.append("brief")


@server.tool(description="检查本机/工程/目标环境，输出 can_run / missing / unknown 与 adapter capabilities。")
def doctor(profile: str | None = None, check_target: bool = False) -> dict:
    t0 = time.monotonic()
    result = run_doctor(profile, check_target_host=check_target).to_dict()
    return _finish("doctor", result, t0, profile=profile)


_TOOL_NAMES.append("doctor")


# ---------------------------------------------------------------------------
# 执行原语
# ---------------------------------------------------------------------------

@server.tool(description="编译工程（不烧写）。side=host/target 对应 Profile v2 双 kit。")
def build(profile: str, timeout: int = 600, side: str | None = None) -> dict:
    t0 = time.monotonic()
    result = build_tool(profile, timeout=timeout, side=side).to_dict()
    return _finish("build", result, t0, profile=profile)


_TOOL_NAMES.append("build")


@server.tool(description="运行 host 进程或重启 target systemd service。")
def run(
    profile: str,
    side: str = "host",
    timeout: int = 30,
    background: bool = False,
    lines: int = 100,
) -> dict:
    t0 = time.monotonic()
    result = run_tool(
        profile, side=side, timeout=timeout, background=background, lines=lines,
    ).to_dict()
    return _finish("run", result, t0, profile=profile)


_TOOL_NAMES.append("run")


@server.tool(description="部署/烧写（deploy.adapter=ssh/jlink/keil）。不可逆动作，先过 policy。")
def deploy(
    profile: str,
    rebuild: bool = True,
    timeout: int = 600,
    artifact: str | None = None,
) -> dict:
    t0 = time.monotonic()
    result = deploy_tool(
        profile, rebuild=rebuild, timeout=timeout, artifact=artifact
    ).to_dict()
    return _finish("deploy", result, t0, profile=profile)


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
    t0 = time.monotonic()

    def done(result: dict[str, Any]) -> dict[str, Any]:
        return _finish("serial", result, t0, profile=profile)

    if list_ports:
        return done(make_success("serial", data={"ports": list_serial_ports()}).to_dict())

    if not port and profile:
        try:
            prof = load_profile(profile)
        except Exception as e:
            return done(make_failure(
                "serial", errors=[{"type": "env", "message": str(e)}],
            ).to_dict())
        for item in prof.telemetry or []:
            if isinstance(item, dict) and item.get("type") == "serial":
                port = str(item.get("port") or "").strip() or port
                baudrate = int(item.get("baudrate") or baudrate)
                break

    if not port:
        return done(make_failure(
            "serial",
            errors=[{
                "type": "env",
                "message": "serial port missing: pass port or set telemetry serial",
            }],
        ).to_dict())

    return done(serial_read(
        port, baudrate=baudrate, timeout_sec=timeout, max_bytes=max_bytes,
    ).to_dict())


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
    t0 = time.monotonic()

    def done(result: dict[str, Any]) -> dict[str, Any]:
        return _finish("debug", result, t0, profile=profile)

    try:
        prof = load_profile(profile)
    except Exception as e:
        return done(make_failure(
            "debug", errors=[{"type": "env", "message": str(e)}],
        ).to_dict())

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
        return done(run_jlink_script(profile, script_path, timeout=timeout).to_dict())

    if mode_clean == "gdbserver":
        return done(gdbserver_attach(
            profile, pid=pid, process_name=process, port=port, timeout=timeout,
        ).to_dict())

    return done(make_failure(
        "debug",
        errors=[{
            "type": "env",
            "message": f"unknown debug mode: {mode_clean!r}; expected auto/jlink/gdbserver",
        }],
    ).to_dict())


_TOOL_NAMES.append("debug")


@server.tool(description="拉取 target systemd 服务日志。")
def logs(profile: str, service: str, lines: int = 100) -> dict:
    t0 = time.monotonic()
    result = service_logs_tool(profile, service, lines).to_dict()
    return _finish("logs", result, t0, profile=profile)


_TOOL_NAMES.append("logs")


@server.tool(description="采集最小现场证据包到工具侧（journal/dmesg/versions/profile summary），返回 evidence_id。")
def collect(profile: str, include: list[str] | None = None, lines: int = 200) -> dict:
    t0 = time.monotonic()
    result = collect_tool(profile, include=include, lines=lines).to_dict()
    return _finish("collect", result, t0, profile=profile)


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
    mode: str = "evidence",
) -> dict:
    db = db or default_db_path()
    _ensure_db(db)
    act = (action or "").strip().lower()
    t0 = time.monotonic()

    def done(result: dict[str, Any]) -> dict[str, Any]:
        return _finish("workflow", result, t0, db_path=db, action=act)

    if act == "start":
        mode_clean = (mode or "evidence").strip().lower()
        if mode_clean != "autonomous":
            return done(make_failure(
                "workflow",
                errors=[{
                    "type": "env",
                    "message": (
                        "evidence mode is default for MCP; autonomous workflow "
                        "requires mode='autonomous' (CLI: aiflow start)"
                    ),
                }],
                next_actions=[
                    "use build/run/deploy/serial/debug/logs/collect directly for evidence mode",
                    "pass mode='autonomous' only for an explicit autonomous workflow",
                ],
            ).to_dict())
        return done(runner.start_workflow(
            db, name, project, params, intent=intent,
        ).to_dict())
    if act == "status":
        if not task_id:
            return done(_workflow_missing("task_id"))
        return done(state.get_task(db, task_id).to_dict())
    if act == "submit":
        if not task_id or not gate_id or answer is None:
            return done(_workflow_missing("task_id, gate_id, answer"))
        return done(runner.submit_gate(db, task_id, gate_id, answer, scope).to_dict())
    if act == "cancel":
        if not task_id:
            return done(_workflow_missing("task_id"))
        return done(runner.cancel_task(db, task_id).to_dict())
    if act == "list":
        return done(state.list_tasks(
            db, status=status,
            project=None if project == "default" else project,
            limit=limit,
        ).to_dict())
    if act == "artifacts":
        if not task_id:
            return done(_workflow_missing("task_id"))
        return done(state.list_artifacts(db, task_id).to_dict())

    return done(make_failure(
        "workflow",
        errors=[{"type": "env", "message": f"unknown workflow action: {act!r}"}],
        next_actions=[
            "action must be one of: start, status, submit, cancel, list, artifacts",
        ],
    ).to_dict())


_TOOL_NAMES.append("workflow")


# ---------------------------------------------------------------------------

def list_tool_names() -> list[str]:
    return list(_TOOL_NAMES)


def get_server_name() -> str:
    """当前 MCP server 名（含 namespace 前缀），供 --check 与测试断言。"""
    return _SERVER_NAME


def run() -> None:
    status_path: Path | None = None
    try:
        status_path = write_serve_status(
            pid=os.getpid(),
            fingerprint=_SERVER_FINGERPRINT,
            namespace=_SERVER_NAME,
            started_at=_SERVER_STARTED_AT,
        )
    except Exception:
        status_path = None
    try:
        server.run(transport="stdio")
    finally:
        if status_path is not None:
            try:
                status = read_serve_status(status_path)
                if status.get("pid") == os.getpid():
                    status_path.unlink()
            except OSError:
                pass