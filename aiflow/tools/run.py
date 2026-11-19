"""run 工具（W1-2）：host 进程 / target systemd service。

位置：aiflow/tools/run.py。
依赖：subprocess、os、shlex、time、pathlib、aiflow.core.profile、
      aiflow.core.policy、aiflow.core.result。
被依赖：cli.py（run 子命令）。
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import time
from pathlib import Path

from aiflow.core import paths, policy
from aiflow.core.profile import load_profile
from aiflow.core.result import (
    Status,
    ToolResult,
    make_denied,
    make_failure,
    make_success,
)

_SERVICE_RE = re.compile(r"^[A-Za-z0-9_.@:\-]+$")
_TOOL = "run"


def _policy_gate(action: str, command: str, project_root: Path) -> tuple:
    ctx = policy.ActionContext(
        action=action, command=command, project_root=Path(project_root)
    )
    decision = policy.check(ctx)
    if decision.action in ("deny", "ask"):
        return None, make_denied(
            _TOOL,
            message=(
                f"{action} requires confirmation: {decision.reason}. "
                f"Approve with: aiflow policy approve {action} --scope global"
            ),
            policy_decision=decision,
        )
    return decision, None


def _resolve_cwd(profile, raw_cwd: str) -> Path:
    cwd = Path(raw_cwd) if raw_cwd else Path(profile.root)
    if not cwd.is_absolute():
        cwd = Path(profile.root) / cwd
    return cwd.resolve()


def run_host(
    profile_path: str, timeout: int = 30, background: bool = False,
) -> ToolResult:
    """运行 host 侧命令（argv 化，禁止 shell=True）。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(_TOOL, errors=[{"type": "env", "message": str(e)}])

    cfg = (prof.run or {}).get("host") or {}
    command = str(cfg.get("command") or "").strip()
    if not command:
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": "profile run.host.command missing"}],
            next_actions=["set run.host.command / args / cwd in profile"],
        )

    try:
        argv = shlex.split(command) + [str(a) for a in (cfg.get("args") or [])]
    except ValueError as e:
        return make_failure(
            _TOOL, errors=[{"type": "env", "message": f"invalid run.host.command: {e}"}],
        )
    if not argv:
        return make_failure(
            _TOOL, errors=[{"type": "env", "message": "run.host.command parsed to empty argv"}],
        )

    _, denied = _policy_gate("run", " ".join(argv), prof.root)
    if denied:
        return denied

    cwd = _resolve_cwd(prof, str(cfg.get("cwd") or ""))
    env = os.environ.copy()
    env.update({str(k): str(v) for k, v in (cfg.get("env") or {}).items()})

    if background:
        log_dir = paths.default_workspace_dir(prof.root) / "artifacts"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"run-host-{time.strftime('%Y%m%d-%H%M%S')}.log"
        with open(log_path, "w", encoding="utf-8") as log:
            try:
                p = subprocess.Popen(
                    argv, cwd=str(cwd), env=env,
                    stdout=log, stderr=subprocess.STDOUT,
                    text=True, start_new_session=True,
                )
            except FileNotFoundError as e:
                return make_failure(
                    _TOOL,
                    errors=[{"type": "env", "message": f"command not found: {e}"}],
                    next_actions=["check run.host.command / cwd"],
                )
        return make_success(
            _TOOL,
            data={
                "side": "host", "pid": p.pid, "background": True,
                "log": str(log_path), "argv": argv, "cwd": str(cwd),
            },
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    try:
        p = subprocess.run(
            argv, cwd=str(cwd), env=env,
            capture_output=True, text=True, timeout=timeout,
            start_new_session=True,
        )
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") if isinstance(e.stdout, str) else ""
        err = (e.stderr or "") if isinstance(e.stderr, str) else ""
        return make_failure(
            _TOOL,
            status=Status.TIMEOUT,
            exit_code=-1,
            errors=[{"type": "timeout", "message": f"run.host timed out after {timeout}s"}],
            data={"side": "host", "stdout": out, "stderr": err, "argv": argv},
            next_actions=["increase --timeout", "or use --background for long-running apps"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except FileNotFoundError as e:
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": f"command not found: {e}"}],
            next_actions=["check run.host.command / cwd"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    data = {
        "side": "host", "exit_code": p.returncode,
        "stdout": p.stdout, "stderr": p.stderr,
        "argv": argv, "cwd": str(cwd),
    }
    raw = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0:
        return make_failure(
            _TOOL,
            errors=[{
                "type": "run",
                "message": f"run.host exited with {p.returncode}",
            }],
            exit_code=p.returncode,
            data=data,
            raw_tail=raw,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    return make_success(
        _TOOL, data=data, raw_tail=raw,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


def _ssh_exec(remote: str, port: int, command: str, timeout: int = 30) -> tuple:
    """执行单条远端命令，返回 (rc, stdout, stderr)。"""
    cmd = [
        "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
        "-p", str(port), remote, command,
    ]
    try:
        p = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            start_new_session=True,
        )
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"ssh timed out after {timeout}s"
    except Exception as e:  # 网络/ssh 不可用
        return -1, "", str(e)


def run_target(profile_path: str, lines: int = 100) -> ToolResult:
    """通过 systemd service 运行目标板应用（restart + is-active + journal）。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(_TOOL, errors=[{"type": "env", "message": str(e)}])

    host = (prof.deploy.host or "").strip()
    user = (prof.deploy.user or "").strip()
    service = str(
        ((prof.run or {}).get("target") or {}).get("service")
        or prof.deploy.service
        or ""
    ).strip()
    if not host:
        return make_failure(
            _TOOL, errors=[{"type": "env", "message": "profile deploy.host missing"}],
        )
    if not service:
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": "profile run.target.service / deploy.service missing"}],
            next_actions=["set run.target.service in profile"],
        )
    if not _SERVICE_RE.match(service):
        return make_failure(
            _TOOL, errors=[{"type": "env", "message": f"invalid service name: {service!r}"}],
        )

    target_cfg = (prof.run or {}).get("target") or {}
    restart_cmd = str(
        target_cfg.get("restart_cmd")
        or prof.deploy.restart_cmd
        or f"systemctl restart {service}"
    ).strip()
    wait_seconds = int(
        target_cfg.get("wait_seconds")
        or prof.deploy.settle_seconds
        or 2
    )
    port = int(prof.deploy.port or 22)
    remote = f"{user}@{host}" if user else host

    _, denied = _policy_gate("restart_service", restart_cmd, prof.root)
    if denied:
        return denied

    # 板子本地时间用于 journalctl --since（取不到则退化为最近 N 行）
    since = None
    rc, out, _ = _ssh_exec(remote, port, 'date "+%Y-%m-%d %H:%M:%S"')
    if rc == 0 and out:
        since = out

    rc, out, err = _ssh_exec(remote, port, restart_cmd)
    if rc != 0:
        return make_failure(
            _TOOL,
            errors=[{"type": "service", "message": f"restart failed: {err or out}"}],
            exit_code=rc,
            data={"side": "target", "service": service, "restart_cmd": restart_cmd},
            next_actions=[f"aiflow logs --profile {profile_path} --service {service}"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    time.sleep(max(0, wait_seconds))

    rc, active_out, _ = _ssh_exec(remote, port, f"systemctl is-active {shlex.quote(service)}")
    active = (rc == 0 and active_out.strip() == "active")
    if since:
        journal_cmd = (
            f"journalctl -u {shlex.quote(service)} --since \"{since}\" "
            f"-n {int(lines)} --no-pager"
        )
    else:
        journal_cmd = (
            f"journalctl -u {shlex.quote(service)} -n {int(lines)} --no-pager"
        )
    _, journal_out, journal_err = _ssh_exec(remote, port, journal_cmd)
    journal_tail = journal_out or journal_err

    data = {
        "side": "target", "service": service, "service_active": active,
        "restart_cmd": restart_cmd, "wait_seconds": wait_seconds,
        "since": since, "journal_tail": journal_tail,
    }
    if not active:
        return make_failure(
            _TOOL,
            errors=[{
                "type": "service",
                "message": f"service {service} is not active after restart",
            }],
            data=data,
            raw_tail=journal_tail,
            next_actions=[
                f"aiflow logs --profile {profile_path} --service {service}",
                f"ssh {remote} systemctl status {service}",
            ],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    return make_success(
        _TOOL, data=data, raw_tail=journal_tail,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


def run(
    profile_path: str,
    side: str = "host",
    timeout: int = 30,
    background: bool = False,
    lines: int = 100,
) -> ToolResult:
    """按 side 分派：host 进程 / target systemd service。"""
    side = (side or "host").strip().lower()
    if side == "host":
        return run_host(profile_path, timeout=timeout, background=background)
    if side == "target":
        return run_target(profile_path, lines=lines)
    return make_failure(
        _TOOL,
        errors=[{"type": "env", "message": f"unknown run side: {side!r}; expected host or target"}],
    )