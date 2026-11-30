"""ping 工具（阶段 0 唯一工具，双入口共用）。

位置：aiflow/tools/ping.py —— 验证 aiflow 包可被导入、policy 生效、返回结构完整。
依赖：aiflow.core.policy（check / ActionContext）、aiflow.core.result（make_success / make_denied）。
被依赖：aiflow/cli.py、aiflow/mcp_server.py。
"""
from __future__ import annotations

import time

from aiflow.core.result import ToolResult, make_denied, make_success

TOOL_NAME = "ping"


def __getattr__(name: str):
    """惰性暴露 policy。

    `aiflow.cli` 在启动时只应加载轻量模块：policy 会 import yaml，而 Windows
    上绿色运行时启动后再覆盖 `pylib/yaml/_yaml.*.pyd` 会被文件锁拒绝。
    保留属性访问（测试会 monkeypatch `ping.policy`），但不随 import 加载。
    """
    if name == "policy":
        from aiflow.core import policy

        return policy
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def ping(message: str | None = None) -> ToolResult:
    """最小可运行工具：走 policy，返回完整结构，双入口共用。

    阶段 0 说明：
      - ping 无副作用，policy 默认档是 allow
      - 若 policy 被改成 deny，则返回 denied
      - ask 场景阶段 0 未实现 gate，按 allow 处理（见设计决定 2）
    """
    from aiflow.core import policy

    t0 = time.monotonic()

    decision = policy.check(policy.ActionContext(action=TOOL_NAME))
    if decision.action == "deny":
        return make_denied(
            TOOL_NAME,
            message=decision.reason,
            policy_decision=decision,
        )

    duration_ms = int((time.monotonic() - t0) * 1000)
    return make_success(
        TOOL_NAME,
        data={"pong": True, "message": message or "pong"},
        policy_decision=decision,
        duration_ms=duration_ms,
    )
