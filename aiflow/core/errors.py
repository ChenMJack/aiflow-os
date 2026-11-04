"""错误类型枚举与重试策略（契约 §5.1 + 附录 C.2）。

位置：aiflow/core/errors.py —— 错误分类与重试决策的唯一来源。
依赖：标准库（dataclasses / enum / typing）。
被依赖：core/policy.py、tools/*、graphs/*。
备注：result.py 不导入本模块，保持单向依赖，避免循环。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ErrorType(str, Enum):
    ENV = "env"
    BUILD = "build"
    DEPLOY = "deploy"
    NETWORK = "network"
    PERMISSION = "permission"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    LLM_SCHEMA = "llm_schema"
    POLICY_DENIED = "policy_denied"
    WORKSPACE_DENIED = "workspace_denied"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RetryPolicy:
    retryable: bool
    max_retries: int = 0
    backoff: bool = False
    graph_action: str = "stop"


# 附录 C.2：错误类型 → 图重试策略
# graph_action 取值：
#   stop              结束任务
#   pause             暂停，等人工介入
#   go_fix_code       回到修复节点（build 失败专用）
#   retry             原地重试
#   retry_then_pause  deploy 重试一次后仍失败则暂停
#   retry_then_degrade llm_schema 重试两次后降级
#   gate_or_stop      workspace_denied 走 override gate 或结束
_POLICIES: dict[ErrorType, RetryPolicy] = {
    ErrorType.ENV:               RetryPolicy(False, 0, False, "pause"),
    ErrorType.BUILD:             RetryPolicy(True,  3, False, "go_fix_code"),
    ErrorType.DEPLOY:            RetryPolicy(True,  1, False, "retry_then_pause"),
    ErrorType.NETWORK:           RetryPolicy(True,  3, True,  "retry"),
    ErrorType.PERMISSION:        RetryPolicy(False, 0, False, "pause"),
    ErrorType.TIMEOUT:           RetryPolicy(False, 0, False, "pause"),
    ErrorType.CANCELLED:         RetryPolicy(False, 0, False, "stop"),
    ErrorType.LLM_SCHEMA:        RetryPolicy(True,  2, False, "retry_then_degrade"),
    ErrorType.POLICY_DENIED:     RetryPolicy(False, 0, False, "stop"),
    ErrorType.WORKSPACE_DENIED:  RetryPolicy(False, 0, False, "gate_or_stop"),
    ErrorType.UNKNOWN:           RetryPolicy(False, 0, False, "pause"),
}


def get_policy(error_type: str | ErrorType) -> RetryPolicy:
    """严格查询：未知类型抛 ValueError，帮助尽早发现拼写错误。"""
    key = ErrorType(error_type) if not isinstance(error_type, ErrorType) else error_type
    try:
        return _POLICIES[key]
    except KeyError as exc:
        raise ValueError(f"unknown error_type: {error_type!r}") from exc


def get_policy_or_default(error_type: str | ErrorType) -> RetryPolicy:
    """宽容查询：未知类型按 UNKNOWN 处理，适合处理外部数据。"""
    try:
        return get_policy(error_type)
    except ValueError:
        return _POLICIES[ErrorType.UNKNOWN]


def is_retryable(error_type: str | ErrorType) -> bool:
    return get_policy_or_default(error_type).retryable


def all_error_types() -> frozenset[ErrorType]:
    return frozenset(ErrorType)
