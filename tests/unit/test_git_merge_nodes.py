"""P2-13：git_merge 的 conflict_strategy gate 不得提供空壳 ai_suggest 选项。

位置：tests/unit/test_git_merge_nodes.py —— 验证 strategy_gate 只暴露
真实可执行的策略（ours/theirs/manual）。
依赖：pytest、aiflow.nodes.git_merge_nodes。
"""
from __future__ import annotations

from aiflow.nodes import git_merge_nodes


def test_strategy_gate_offers_only_executable_options():
    delta = git_merge_nodes.node_strategy_gate({
        "gates": {},
        "conflicts": {"count": 1, "files": ["a.c"]},
        "conflict_summary": {"file_count": 1, "files": [{"file": "a.c"}]},
    })
    values = [opt["value"] for opt in delta["_gate"]["options"]]
    assert values == ["ours", "theirs", "manual"]
    assert "ai_suggest" not in values