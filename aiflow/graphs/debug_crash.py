"""debug_crash 图节点的兼容 shim。
位置：aiflow/graphs/debug_crash.py —— 节点实现已迁移到 aiflow/nodes/debug_crash_nodes.py。
依赖：aiflow.nodes.debug_crash_nodes。被依赖：core/runner.py（_WORKFLOWS 旧路径）、旧测试。
说明：保留本模块以兼容 `from aiflow.graphs import debug_crash` 的旧引用；
      节点函数内调用的 service_logs 等符号在 nodes 模块级，patch 请指向 nodes 模块。
"""
from __future__ import annotations

from aiflow.nodes.debug_crash_nodes import (
    node_analyze_crash,
    node_collect_evidence,
    node_review_gate,
    node_verify,
)

__all__ = [
    "node_analyze_crash",
    "node_collect_evidence",
    "node_review_gate",
    "node_verify",
]
