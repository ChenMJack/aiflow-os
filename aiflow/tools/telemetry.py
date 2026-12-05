"""telemetry 工具（契约 §8 阶段 1）。

位置：aiflow/tools/telemetry.py —— 拉取目标板日志。
依赖：aiflow.tools.ssh (ssh_run)
"""
from __future__ import annotations

import re
import shlex

from aiflow.core.redact import redact
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.tools.ssh import ssh_run

# since 只允许日期时间字符（防 shell 注入）；空/None 表示不限制
_SINCE_RE = re.compile(r"^[0-9A-Za-z: .\-]+$")
# systemd unit 名白名单（防远端 shell 注入）
_SERVICE_RE = re.compile(r"^[A-Za-z0-9_.@:\-]+$")
_LINES_MAX = 100_000


def make_failure_since(bad: str):
    return make_failure(
        "service_logs",
        errors=[{"type": "env", "message": f"invalid since format: {bad!r}"}],
    )


def _parse_lines(lines) -> int | None:
    try:
        value = int(lines)
    except (TypeError, ValueError):
        return None
    if value < 1 or value > _LINES_MAX:
        return None
    return value


def _redact_result(result: ToolResult, enabled: bool) -> ToolResult:
    """回传给模型/调用方前脱敏。

    `enabled=False` 只用于本地证据 artifact（collect bundle）：设计上本地保留
    原文，由 redact.py 的“发给模型前脱敏”边界负责；MCP logs / CLI / debug
    节点等模型可见路径默认开启。
    """
    if not enabled:
        return result
    if isinstance(result.raw_tail, str) and result.raw_tail:
        result.raw_tail = redact(result.raw_tail).text
    for key in ("logs", "stdout", "stderr"):
        value = result.data.get(key)
        if isinstance(value, str) and value:
            result.data[key] = redact(value).text
    return result


def service_logs(
    profile_path: str, service: str, lines: int = 100,
    since: str | None = None, *, redact_logs: bool = True,
) -> ToolResult:
    """拉取 systemd 服务的日志。since 非空时只取该时间之后的日志（journalctl --since）。"""
    since_clean = (since or "").strip()
    if since_clean and not _SINCE_RE.match(since_clean):
        return make_failure_since(since_clean)

    service_clean = (service or "").strip()
    if not _SERVICE_RE.match(service_clean):
        return make_failure(
            "service_logs",
            errors=[{"type": "env", "message": f"invalid service name: {service!r}"}],
        )
    lines_clean = _parse_lines(lines)
    if lines_clean is None:
        return make_failure(
            "service_logs",
            errors=[{"type": "env", "message": f"invalid lines value: {lines!r}"}],
        )

    svc = shlex.quote(service_clean)
    cmd = f"journalctl -u {svc} -n {lines_clean} --no-pager"
    if since_clean:
        cmd += f' --since "{since_clean}"'
    r = ssh_run(profile_path, cmd)

    if not r.ok:
        # 如果 journalctl 不可用，尝试回退到 systemctl status
        if "No journal files" in r.raw_tail or "Failed to" in r.raw_tail:
            cmd_fallback = f"systemctl status {svc} -n {lines_clean} --no-pager"
            r = ssh_run(profile_path, cmd_fallback)
            if not r.ok:
                return _redact_result(r, redact_logs)
        else:
            return _redact_result(r, redact_logs)

    # 无论首发还是回退，都统一包装成 service_logs 结构
    return _redact_result(make_success(
        "service_logs",
        data={"service": service_clean, "lines": lines_clean, "since": since_clean or None,
              "logs": r.data.get("stdout", "")},
        raw_tail=r.raw_tail,
        policy_decision=r.policy_decision,
    ), redact_logs)


def dmesg(
    profile_path: str, lines: int = 100, *, redact_logs: bool = True,
) -> ToolResult:
    """拉取内核日志。"""
    lines_clean = _parse_lines(lines)
    if lines_clean is None:
        return make_failure(
            "dmesg",
            errors=[{"type": "env", "message": f"invalid lines value: {lines!r}"}],
        )
    cmd = f"dmesg | tail -n {lines_clean}"
    r = ssh_run(profile_path, cmd)

    if not r.ok:
        return _redact_result(r, redact_logs)

    return _redact_result(make_success(
        "dmesg",
        data={"lines": lines_clean, "logs": r.data.get("stdout", "")},
        raw_tail=r.raw_tail,
        policy_decision=r.policy_decision,
    ), redact_logs)
