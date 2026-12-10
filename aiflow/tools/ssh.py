"""ssh 和 scp 工具（契约 §8 阶段 1）。

位置：aiflow/tools/ssh.py —— 提供 ssh_run / scp_put 能力。
依赖：subprocess / aiflow.core.policy / aiflow.core.profile / aiflow.core.result。
被依赖：cli.py、mcp_server.py。
"""
from __future__ import annotations

import posixpath
import subprocess
import time
from pathlib import Path, PurePosixPath

from aiflow.core.proc import run_capture
from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success


def _run_cmd(cmd_list: list[str], timeout: int = 60) -> tuple[int, str, str]:
    """执行外部命令，返回 (exit_code, stdout, stderr)。"""
    try:
        p = run_capture(
            cmd_list,
            capture_output=True,
            timeout=timeout,
            start_new_session=True,
        )
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"Command timed out after {timeout}s"
    except Exception as e:
        return -1, "", str(e)


def _posix_within(child: str, parent: str) -> bool:
    """远程 POSIX 路径层级匹配（P0-2）。

    child 必须在 parent 目录下（含 parent 本身）。用 posixpath.normpath 规范化
    处理 ../，再用 PurePosixPath.relative_to 按路径组件比较，避免字符串前缀绕过。
    """
    try:
        norm_child = posixpath.normpath(child)
        norm_parent = posixpath.normpath(parent)
        PurePosixPath(norm_child).relative_to(PurePosixPath(norm_parent))
        return True
    except ValueError:
        return False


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

    # 1. 安全检查（P0-10：ask 必须阻断，不能只加 warning 就执行）
    ctx = policy.ActionContext(
        action="ssh_run",
        command=command,
        project_root=Path(prof.root),
    )
    decision = policy.check(ctx)
    if decision.action == "deny":
        return make_denied(tool_name, message=decision.reason, policy_decision=decision)
    if decision.action == "ask":
        return make_denied(
            tool_name,
            message=(
                f"ssh_run requires confirmation: {decision.reason}. "
                f"{policy.approval_hint('ssh_run')}"
            ),
            policy_decision=decision,
        )

    warnings = []

    # 2. 执行 ssh
    # -o BatchMode=yes 确保如果免密没配好直接报错，不会卡住
    port = int(prof.deploy.port or 22)
    cmd = [
        "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
        "-p", str(port), host_str, command,
    ]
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
    # 检查源文件必须在项目根目录下（P0-2：路径层级匹配，非字符串前缀）
    if not src_path.is_relative_to(Path(prof.root).resolve()):
        decision = policy.PolicyDecision(action="deny", mode="deny", reason=f"source outside project root: {src_path}")
        return make_denied(tool_name, message=decision.reason, policy_decision=decision, error_type="workspace_denied")

    # 检查目标路径必须在 target_dir 下（P0-2：posix 路径层级匹配）
    tgt_dir = prof.deploy.target_dir
    if not _posix_within(remote_dst, tgt_dir):
        decision = policy.PolicyDecision(action="deny", mode="deny", reason=f"remote target outside {tgt_dir}: {remote_dst}")
        return make_denied(tool_name, message=decision.reason, policy_decision=decision, error_type="workspace_denied")

    # 2. P0-9：policy 层 source_path 校验（workspace.write_paths ∪ readonly_paths）
    ws_cfg = prof.workspace
    ws = policy.WorkspacePolicy(
        write_paths=list(ws_cfg.write_paths),
        readonly_paths=list(ws_cfg.readonly_paths),
        allow_modify_outside_write_paths=ws_cfg.allow_modify_outside_write_paths,
    )
    ctx = policy.ActionContext(
        action="scp_put",
        source_path=str(src_path),
        workspace=ws,
        source_root=Path(prof.root),
    )
    decision = policy.check(ctx)
    if decision.action in ("deny", "ask"):
        message = decision.reason
        if decision.action == "ask":
            message = (
                f"{message}; add the source to workspace.write_paths or return a patch"
            )
        return make_denied(
            tool_name, message=message, policy_decision=decision,
            error_type="workspace_denied",
        )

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
