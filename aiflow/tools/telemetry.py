"""telemetry 工具（契约 §8 阶段 1）。

位置：aiflow/tools/telemetry.py —— 拉取目标板日志。
依赖：aiflow.tools.ssh (ssh_run)
"""
from __future__ import annotations

import re

from aiflow.core.result import ToolResult, make_success
from aiflow.tools.ssh import ssh_run

# since 只允许日期时间字符（防 shell 注入）；空/None 表示不限制
_SINCE_RE = re.compile(r"^[0-9A-Za-z: .\-]+$")


def make_failure_since(bad: str):
    from aiflow.core.result import make_failure
    return make_failure(
        "service_logs",
        errors=[{"type": "env", "message": f"invalid since format: {bad!r}"}],
    )


def service_logs(
    profile_path: str, service: str, lines: int = 100,
    since: str | None = None,
) -> ToolResult:
    """拉取 systemd 服务的日志。since 非空时只取该时间之后的日志（journalctl --since）。"""
    since_clean = (since or "").strip()
    if since_clean and not _SINCE_RE.match(since_clean):
        return make_failure_since(since_clean)

    cmd = f"journalctl -u {service} -n {lines} --no-pager"
    if since_clean:
        cmd += f' --since "{since_clean}"'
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
        data={"service": service, "lines": lines, "since": since_clean or None,
              "logs": r.data.get("stdout", "")},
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
