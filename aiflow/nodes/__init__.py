"""nodes 包：workflow 节点实现（阶段 9 起）。
位置：aiflow/nodes/ —— 各节点函数在此定义并用 @register_node 自注册。
依赖：core/workflow_engine.py。被依赖：engine.discover_nodes()。
"""
from aiflow.nodes import debug_crash_nodes  # noqa: F401  （import 触发 @register_node）
from aiflow.nodes import qt_debug_nodes  # noqa: F401
from aiflow.nodes import git_merge_nodes  # noqa: F401
from aiflow.nodes import mcu_nodes  # noqa: F401
from aiflow.nodes import physical_nodes  # noqa: F401
