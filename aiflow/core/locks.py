"""Resource Lock（契约 N3 / §5.3 resource_locks 表）。

位置：aiflow/core/locks.py —— 板子/串口/工具链的独占访问接口。
依赖：aiflow.core.result（make_not_implemented）。
被依赖：阶段 6 的并发控制。

阶段 0 范围：
  - ResourceLock dataclass 定义
  - acquire / release / heartbeat / list_locks 全部 not_implemented
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aiflow.core.result import ToolResult, make_not_implemented


@dataclass
class ResourceLock:
    resource_id: str
    task_id: str
    acquired_at: str
    lease_expires_at: str
    heartbeat_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "resource_id": self.resource_id,
            "task_id": self.task_id,
            "acquired_at": self.acquired_at,
            "lease_expires_at": self.lease_expires_at,
            "heartbeat_at": self.heartbeat_at,
        }


def acquire(*args: Any, **kwargs: Any) -> ToolResult:
    return make_not_implemented("acquire_lock", message="acquire — stage 6")


def release(*args: Any, **kwargs: Any) -> ToolResult:
    return make_not_implemented("release_lock", message="release — stage 6")


def heartbeat(*args: Any, **kwargs: Any) -> ToolResult:
    return make_not_implemented("lock_heartbeat", message="heartbeat — stage 6")


def list_locks(*args: Any, **kwargs: Any) -> ToolResult:
    return make_not_implemented("list_locks", message="list_locks — stage 6")


def release_all_for_task(db_path: str, task_id: str) -> None:
    """释放某个任务占用的所有锁（用于 cancel）。"""
    import sqlite3
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM resource_locks WHERE task_id = ?", (task_id,))
        conn.commit()
    finally:
        conn.close()
