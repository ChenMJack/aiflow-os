"""统一工具返回结构（契约 §5.1）。

位置：aiflow/core/result.py —— 所有工具函数共用的返回契约。
依赖：标准库（dataclasses / enum / json）。
被依赖：core/policy.py、core/redact.py、tools/*、cli.py、mcp_server.py、graphs/*。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable

# §5.1：raw_tail 默认 2000 字符
RAW_TAIL_LIMIT = 2000


class Status(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    AWAITING_INPUT = "awaiting_input"
    CANCELLED = "cancelled"
    DENIED = "denied"
    TIMEOUT = "timeout"
    NOT_IMPLEMENTED = "not_implemented"


@dataclass
class ErrorItem:
    type: str
    message: str
    location: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "message": self.message, "location": self.location}


@dataclass
class PolicyDecision:
    action: str  # allow | ask | deny
    mode: str    # allow | ask_once_then_allow | always_ask | deny
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"action": self.action, "mode": self.mode, "reason": self.reason}


@dataclass
class ToolResult:
    status: Status
    tool_name: str
    task_id: str | None = None
    exit_code: int = 0
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[ErrorItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    raw_tail: str = ""
    truncated: bool = False
    artifact_ids: list[str] = field(default_factory=list)
    policy_decision: PolicyDecision | None = None
    next_actions: list[str] = field(default_factory=list)
    duration_ms: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.status, Status):
            self.status = Status(self.status)
        if len(self.raw_tail) > RAW_TAIL_LIMIT:
            self.raw_tail = self.raw_tail[-RAW_TAIL_LIMIT:]
            self.truncated = True

    @property
    def ok(self) -> bool:
        return self.status is Status.SUCCESS

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status.value,
            "tool_name": self.tool_name,
            "task_id": self.task_id,
            "exit_code": self.exit_code,
            "data": self.data,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": list(self.warnings),
            "raw_tail": self.raw_tail,
            "truncated": self.truncated,
            "artifact_ids": list(self.artifact_ids),
            "policy_decision": (
                self.policy_decision.to_dict() if self.policy_decision else None
            ),
            "next_actions": list(self.next_actions),
            "duration_ms": self.duration_ms,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, default=str)


# ---------------------------------------------------------------------------
# 工厂函数：阶段 0 所有工具都通过这些构造，保证返回结构一致
# ---------------------------------------------------------------------------

def make_success(
    tool_name: str,
    *,
    data: dict[str, Any] | None = None,
    policy_decision: PolicyDecision | None = None,
    raw_tail: str = "",
    exit_code: int = 0,
    duration_ms: int = 0,
    warnings: Iterable[str] | None = None,
    task_id: str | None = None,
) -> ToolResult:
    return ToolResult(
        status=Status.SUCCESS,
        tool_name=tool_name,
        task_id=task_id,
        exit_code=exit_code,
        data=data or {},
        warnings=list(warnings or []),
        raw_tail=raw_tail,
        policy_decision=policy_decision,
        duration_ms=duration_ms,
    )


def make_failure(
    tool_name: str,
    *,
    errors: Iterable[ErrorItem | dict[str, Any]],
    status: Status = Status.FAILED,
    exit_code: int = -1,
    data: dict[str, Any] | None = None,
    raw_tail: str = "",
    duration_ms: int = 0,
    warnings: Iterable[str] | None = None,
    task_id: str | None = None,
    policy_decision: PolicyDecision | None = None,
    next_actions: Iterable[str] | None = None,  # P1-14：失败时的可恢复建议
) -> ToolResult:
    # 兼容传入 dict 的情况
    err_items = []
    for e in errors:
        if isinstance(e, dict):
            err_items.append(ErrorItem(**e))
        else:
            err_items.append(e)

    return ToolResult(
        status=status,
        tool_name=tool_name,
        task_id=task_id,
        exit_code=exit_code,
        data=data or {},
        errors=err_items,
        warnings=list(warnings or []),
        raw_tail=raw_tail,
        duration_ms=duration_ms,
        policy_decision=policy_decision,
        next_actions=list(next_actions or []),
    )


def make_denied(
    tool_name: str,
    *,
    message: str,
    policy_decision: PolicyDecision,
    error_type: str = "policy_denied",
    location: str | None = None,
    exit_code: int = -1,
) -> ToolResult:
    return ToolResult(
        status=Status.DENIED,
        tool_name=tool_name,
        exit_code=exit_code,
        errors=[ErrorItem(type=error_type, message=message, location=location)],
        policy_decision=policy_decision,
    )


def make_not_implemented(
    tool_name: str,
    *,
    message: str = "not implemented in stage 0",
    task_id: str | None = None,
) -> ToolResult:
    return ToolResult(
        status=Status.NOT_IMPLEMENTED,
        tool_name=tool_name,
        task_id=task_id,
        errors=[ErrorItem(type="unknown", message=message)],
    )
