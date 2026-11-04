"""telemetry 工具（契约 §8 阶段 1）。

位置：aiflow/tools/telemetry.py —— 拉取目标板日志。
依赖：aiflow.tools.ssh (ssh_run)
"""
from __future__ import annotations

from aiflow.core.result import ToolResult, make_success
from aiflow.tools.ssh import ssh_run


def service_logs(profile_path: str, service: str, lines: int = 100) -> ToolResult:
    """拉取 systemd 服务的日志。"""
    cmd = f"journalctl -u {service} -n {lines} --no-pager"
    r = ssh_run(profile_path, cmd)

    if not r.ok:
        # 如果 journalctl 不可用，尝试回退到 systemctl status
        if "No journal files" in r.raw_tail or "Failed to" in r.raw_tail:
            cmd_fallback = f"systemctl status {service} -n {lines} --no-pager"
            r = ssh_run(profile_path, cmd_fallback)
            if not r.ok:
                return r
        else:
            return r

    # 无论首发还是回退，都统一包装成 service_logs 结构
    return make_success(
        "service_logs",
        data={"service": service, "lines": lines, "logs": r.data.get("stdout", "")},
        raw_tail=r.raw_tail,
        policy_decision=r.policy_decision,
    )


def dmesg(profile_path: str, lines: int = 100) -> ToolResult:
    """拉取内核日志。"""
    cmd = f"dmesg | tail -n {lines}"
    r = ssh_run(profile_path, cmd)

    if not r.ok:
        return r

    return make_success(
        "dmesg",
        data={"lines": lines, "logs": r.data.get("stdout", "")},
        raw_tail=r.raw_tail,
        policy_decision=r.policy_decision,
    )
