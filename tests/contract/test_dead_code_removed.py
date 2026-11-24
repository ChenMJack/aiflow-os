"""P2-1：死代码清理契约（locks.py 存根 / graphs/git_merge.py 旧 shim）。

位置：tests/contract/test_dead_code_removed.py —— 断言死模块已从包中移除，
且包内没有任何 Python 源文件重新引用它们。
依赖：importlib.util、pathlib、aiflow 包路径。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import aiflow

PACKAGE_ROOT = Path(aiflow.__file__).resolve().parent


def test_locks_stub_module_removed():
    assert not (PACKAGE_ROOT / "core" / "locks.py").exists()
    assert importlib.util.find_spec("aiflow.core.locks") is None


def test_graphs_git_merge_shim_removed():
    assert not (PACKAGE_ROOT / "graphs" / "git_merge.py").exists()
    try:
        spec = importlib.util.find_spec("aiflow.graphs.git_merge")
    except ModuleNotFoundError:  # 父包 aiflow.graphs 已整体删除
        spec = None
    assert spec is None


def test_no_source_references_dead_modules():
    patterns = (
        "aiflow.core.locks",
        "aiflow.graphs.git_merge",
        "from aiflow.graphs import git_merge",
    )
    hits: list[str] = []
    for path in PACKAGE_ROOT.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for pattern in patterns:
            if pattern in text:
                hits.append(f"{path.relative_to(PACKAGE_ROOT)}: {pattern}")
    assert not hits, hits