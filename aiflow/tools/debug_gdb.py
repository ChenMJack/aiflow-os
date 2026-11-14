"""GDB 动态调试能力。
位置：aiflow/tools/debug_gdb.py —— 提供目标机运行时的进程抓栈、线程分析能力。
依赖：aiflow.tools.ssh。
被依赖：aiflow/mcp_server.py、aiflow/cli.py。
"""
from __future__ import annotations

import shlex
import time
from aiflow.core import policy
from aiflow.core.result import ToolResult, make_denied, make_success, make_failure
from aiflow.tools.ssh import ssh_run

TOOL_NAME = "gdb_attach"

def gdb_attach(
    profile_path: str,
    process_name: str,
    timeout: int = 30
) -> ToolResult:
    t0 = time.monotonic()
    
    # 1) policy 检查
    ctx = policy.ActionContext(action="attach_gdb", command=f"gdb attach {process_name}")
    decision = policy.check(ctx)
    if decision.action == "deny":
        return make_denied(TOOL_NAME, message=decision.reason, policy_decision=decision)

    # 2) 构造 GDB 命令：寻找 PID -> attach -> 打印所有线程栈 -> detach
    # 使用 bash 脚本处理 PID 查找逻辑，避免多次 SSH 往返
    if process_name.isdigit():
        pid_lookup = 'echo "$1"'
    else:
        pid_lookup = 'pgrep -f "$1" | head -n 1'

    script = f"""
    PID=$({pid_lookup})
    if [ -z "$PID" ]; then
        echo "ERROR: Process $1 not found"
        exit 1
    fi
    echo "Found PID: $PID"
    
    # 执行 gdb batch 命令
    # thread apply all bt: 抓取所有线程的调用栈（排查死锁神器）
    # info threads: 查看线程状态（是否在休眠等）
    gdb -p $PID -batch \
        -ex "set pagination off" \
        -ex "info threads" \
        -ex "thread apply all bt" \
        -ex "detach" \
        -ex "quit" 2>&1 | head -n 200
    """
    
    # 3) 远程执行
    remote_cmd = f"bash -c {shlex.quote(script)} -- {shlex.quote(process_name)}"
    r = ssh_run(profile_path, remote_cmd, timeout=timeout)
    
    if not r.ok:
        # 透传 ssh_run 的 errors（含 policy_denied），不把 policy 拒绝包装成 network
        return make_failure(
            TOOL_NAME,
            errors=r.errors or [{"type": "network", "message": "SSH command failed", "location": "target"}],
            raw_tail=r.raw_tail,
            policy_decision=r.policy_decision,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    output = r.raw_tail
    if "Process" in output and "not found" in output:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"Process '{process_name}' not running on target."}],
            raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    return make_success(
        TOOL_NAME,
        data={
            "process": process_name,
            "backtrace": output,
        },
        policy_decision=decision,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
