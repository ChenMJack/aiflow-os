"""gdbserver 远程调试工具（W1-5）。

位置：aiflow/tools/debug_gdbserver.py。
依赖：subprocess、shlex、time、pathlib、aiflow.core.profile、
      aiflow.core.policy、aiflow.core.result、aiflow.tools.ssh。
被依赖：cli.py（debug 子命令）。
"""
from __future__ import annotations

import shlex
import subprocess
import time
from pathlib import Path

from aiflow.core.proc import decode_output, run_capture
from aiflow.core import paths, policy
from aiflow.core.profile import load_profile
from aiflow.core.result import (
    ToolResult,
    make_denied,
    make_failure,
    make_success,
)
from aiflow.tools.ssh import ssh_run

_TOOL = "debug_gdbserver"


def _parse_pid(raw) -> int | None:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def gdbserver_attach(
    profile_path: str,
    pid: int | str | None = None,
    process_name: str | None = None,
    port: int | None = None,
    timeout: int = 60,
) -> ToolResult:
    """在目标板启动 gdbserver --attach，主机交叉 gdb 抓 threads/bt/regs。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(_TOOL, errors=[{"type": "env", "message": str(e)}])

    dbg = (prof.debug or {}).get("target") or {}
    host = str(dbg.get("host") or prof.deploy.host or "").strip()
    gdbserver = str(dbg.get("gdbserver") or "/usr/bin/gdbserver").strip()
    gdb = str(dbg.get("gdb") or "").strip()
    sysroot = str(dbg.get("sysroot") or "").strip()
    sysroot_mode = str(dbg.get("sysroot_mode") or "target").strip().lower()
    elf = str(dbg.get("elf") or "").strip()
    port = int(port or dbg.get("port") or 10000)

    if not host:
        return make_failure(_TOOL, errors=[{"type": "env", "message": "debug.target.host / deploy.host missing"}])
    if not gdb:
        return make_failure(_TOOL, errors=[{"type": "env", "message": "debug.target.gdb missing"}])
    if not Path(gdb).exists():
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": f"gdb not found: {gdb}"}],
            next_actions=["check debug.target.gdb"],
        )
    if not elf or not Path(elf).exists():
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": f"debug.target.elf not found: {elf}"}],
            next_actions=["build the target first, then set debug.target.elf"],
        )
    if sysroot_mode != "target" and sysroot and not Path(sysroot).exists():
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": f"debug.target.sysroot not found: {sysroot}"}],
        )

    # policy：attach_gdb 默认 always_ask；ask/deny 都阻断
    ctx = policy.ActionContext(
        action="attach_gdb",
        command=f"gdbserver --attach {pid or process_name or 'service'}",
        project_root=Path(prof.root),
    )
    decision = policy.check(ctx)
    if decision.action in ("deny", "ask"):
        return make_denied(
            _TOOL,
            message=(
                f"attach_gdb requires confirmation: {decision.reason}. "
                "Approve with: aiflow policy approve attach_gdb --scope project"
            ),
            policy_decision=decision,
        )

    # 1) 解析 PID
    target_pid = None
    if pid is not None:
        target_pid = _parse_pid(pid)
        if target_pid is None:
            return make_failure(_TOOL, errors=[{"type": "env", "message": f"invalid pid: {pid!r}"}])
    elif process_name:
        # 先 systemd MainPID；fallback pgrep 必须排除脚本自身与父 shell（避免抓到 bash）。
        q = shlex.quote(process_name)
        resolve_cmd = (
            f"PID=$(systemctl show -p MainPID --value {q} 2>/dev/null); "
            f"if [ -z \"$PID\" ] || [ \"$PID\" = \"0\" ]; then "
            f"PID=$(pgrep -f -- {q} | grep -vx \"$$\" | grep -vx \"$PPID\" | head -n 1); "
            f"fi; echo $PID"
        )
        r = ssh_run(profile_path, resolve_cmd, timeout=15)
        if not r.ok:
            return r
        target_pid = _parse_pid((r.data or {}).get("stdout", ""))
    else:
        service = (prof.deploy.service or "").strip()
        if service:
            r = ssh_run(
                profile_path,
                f"systemctl show {shlex.quote(service)} -p MainPID --value",
                timeout=15,
            )
            if not r.ok:
                return r
            target_pid = _parse_pid((r.data or {}).get("stdout", ""))
    if target_pid is None:
        return make_failure(
            _TOOL,
            errors=[{"type": "env", "message": "cannot resolve target pid (pass pid/process_name or set deploy.service)"}],
            next_actions=["aiflow debug --profile <p> --pid <pid>", "aiflow debug --profile <p> --process <name>"],
        )

    # 2) 目标板启动 gdbserver --once（gdb detach 后自动退出）
    log_remote = f"/tmp/aiflow-gdbserver-{port}.log"
    start_cmd = (
        f"nohup {shlex.quote(gdbserver)} --once --attach 0.0.0.0:{port} {target_pid} "
        f">{shlex.quote(log_remote)} 2>&1 & echo $!"
    )
    r = ssh_run(profile_path, start_cmd, timeout=15)
    if not r.ok:
        return r
    out_lines = (r.data or {}).get("stdout", "").strip().splitlines()
    gdbserver_pid = _parse_pid(out_lines[-1]) if out_lines else None
    time.sleep(1.0)

    # 3) 主机交叉 gdb 批处理
    gdb_argv = [
        gdb, "-batch",
        "-ex", "set pagination off",
    ]
    if sysroot_mode == "target":
        # 从 gdbserver 远端读取板端库，符号/源码行最准确
        gdb_argv += ["-ex", "set sysroot target:"]
    elif sysroot:
        gdb_argv += ["-ex", f"set sysroot {sysroot}"]
    gdb_argv += [
        "-ex", f"file {elf}",
        "-ex", f"target remote {host}:{port}",
        "-ex", "info threads",
        "-ex", "thread apply all bt",
        "-ex", "info registers",
        "-ex", "detach",
        "-ex", "quit",
    ]
    try:
        try:
            p = run_capture(
                gdb_argv, capture_output=True, 
                timeout=timeout, start_new_session=True,
            )
            output = (p.stdout or "") + (p.stderr or "")
            rc = p.returncode
        except subprocess.TimeoutExpired as e:
            output = decode_output(e.stdout) + decode_output(e.stderr)
            rc = -1
    finally:
        # 4) 清理 gdbserver（--once 正常会自行退出；kill 是兜底）
        if gdbserver_pid:
            ssh_run(profile_path, f"kill {gdbserver_pid} 2>/dev/null || true", timeout=10)

    art_dir = paths.default_workspace_dir(prof.root) / "artifacts"
    art_dir.mkdir(parents=True, exist_ok=True)
    artifact = art_dir / f"gdbserver-{time.strftime('%Y%m%d-%H%M%S')}.log"
    artifact.write_text(output, encoding="utf-8")

    data = {
        "host": host, "port": port, "pid": target_pid,
        "gdbserver_pid": gdbserver_pid, "gdb": gdb, "elf": elf,
        "sysroot": sysroot, "artifact": str(artifact),
        "output_tail": output[-2000:],
    }
    if rc != 0:
        return make_failure(
            _TOOL,
            errors=[{"type": "debug", "message": f"gdb exited with {rc}"}],
            exit_code=rc,
            data=data,
            raw_tail=output,
            next_actions=["check gdbserver port/process", f"ssh {host} cat {log_remote}"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    return make_success(
        _TOOL, data=data, raw_tail=output,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )