"""ssh 和 scp 工具（契约 §8 阶段 1）。

位置：aiflow/tools/ssh.py —— 提供 ssh_run / scp_put 能力。
依赖：subprocess / aiflow.core.policy / aiflow.core.profile / aiflow.core.result。
被依赖：cli.py、mcp_server.py。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success


def _run_cmd(cmd_list: list[str], timeout: int = 60) -> tuple[int, str, str]:
    """执行外部命令，返回 (exit_code, stdout, stderr)。"""
    try:
        p = subprocess.run(
            cmd_list,
            capture_output=True,
            text=True,
            timeout=timeout,
            start_new_session=True,
        )
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"Command timed out after {timeout}s"
    except Exception as e:
        return -1, "", str(e)


def ssh_run(profile_path: str, command: str, timeout: int = 60) -> ToolResult:
    """在目标板执行命令。"""
    t0 = time.monotonic()
    tool_name = "ssh_run"
    
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    host_str = prof.get_target_host()
    if not host_str:
        return make_failure(tool_name, errors=[{"type": "env", "message": "profile deploy.host not set"}])

    # 1. 安全检查
    ctx = policy.ActionContext(action="ssh_run", command=command)
    decision = policy.check(ctx)
    if decision.action == "deny":
        return make_denied(tool_name, message=decision.reason, policy_decision=decision)

    warnings = []
    if decision.action == "ask":
        warnings.append(f"Policy asked for confirmation but stage 1 allows it. mode={decision.mode}")

    # 2. 执行 ssh
    # -o BatchMode=yes 确保如果免密没配好直接报错，不会卡住
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host_str, command]
    rc, out, err = _run_cmd(cmd, timeout=timeout)
    
    duration_ms = int((time.monotonic() - t0) * 1000)
    raw = out if out else err

    if rc != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "network" if "Connection" in err else "unknown", "message": err}],
            exit_code=rc,
            raw_tail=raw,
            policy_decision=decision,
            duration_ms=duration_ms,
            warnings=warnings,
        )

    return make_success(
        tool_name,
        data={"stdout": out, "stderr": err},
        raw_tail=raw,
        policy_decision=decision,
        duration_ms=duration_ms,
        warnings=warnings,
    )


def scp_put(profile_path: str, local_src: str, remote_dst: str) -> ToolResult:
    """推送文件到目标板。"""
    t0 = time.monotonic()
    tool_name = "scp_put"

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    host_str = prof.get_target_host()
    if not host_str:
        return make_failure(tool_name, errors=[{"type": "env", "message": "profile deploy.host not set"}])

    # 1. 越界检查（文档 §4.2）
    src_path = Path(local_src).resolve()
    # 检查源文件必须在项目根目录下
    if not str(src_path).startswith(str(prof.root)):
        decision = policy.PolicyDecision(action="deny", mode="deny", reason="source outside project root")
        return make_denied(tool_name, message=decision.reason, policy_decision=decision, error_type="workspace_denied")

    # 检查目标路径必须在 target_dir 下
    tgt_dir = prof.deploy.target_dir
    if not remote_dst.startswith(tgt_dir):
        decision = policy.PolicyDecision(action="deny", mode="deny", reason=f"remote target outside {tgt_dir}")
        return make_denied(tool_name, message=decision.reason, policy_decision=decision, error_type="workspace_denied")

    # 2. 安全策略检查（如无特殊命令，只是传文件，默认放行）
    # 也可以在这里把整个 scp 命令传给 policy 扫一下，但文档规定按路径检查为主
    decision = policy.PolicyDecision(action="allow", mode="allow", reason="scp path check passed")

    # 3. 执行 scp
    cmd = ["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", str(src_path), f"{host_str}:{remote_dst}"]
    rc, out, err = _run_cmd(cmd)
    
    duration_ms = int((time.monotonic() - t0) * 1000)
    raw = out if out else err

    if rc != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "network", "message": err}],
            exit_code=rc,
            raw_tail=raw,
            policy_decision=decision,
            duration_ms=duration_ms,
        )

    return make_success(
        tool_name,
        data={"src": str(src_path), "dst": remote_dst},
        raw_tail=raw,
        policy_decision=decision,
        duration_ms=duration_ms,
    )
