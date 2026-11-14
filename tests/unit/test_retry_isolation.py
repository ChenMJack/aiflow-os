"""P0-7: retry_counts 按 (target, retry_kind) 隔离测试（红阶段）。

覆盖 ARCHITECTURE.md §8 P0-7：
- retry_counts 的 key 从 target 改为 f"{target}:{kind}"
- apply / build / verify 三类失败各自独立计数，互不蚕食
- 同一 kind 超限仍抛 RuntimeError（保护性）

当前实现（修复前）：
- 3 个 _retry_from 返回点共享 retry_counts["propose_fix"]
- build 用尽次数后 verify 无法重试

红阶段预期：3 failed + 1 passed（保护性）。
"""
from __future__ import annotations

import pytest

from aiflow.core.runner import _apply_retry


def _wf():
    return [
        ("collect_evidence", None),
        ("propose_fix", None),
        ("apply_patch", None),
        ("build_cross", None),
        ("deploy", None),
        ("verify", None),
    ]


def _merged():
    return {
        "completed_nodes": ["collect_evidence", "propose_fix"],
        "retry_counts": {},
        "gates": {},
        "params": {},
    }


# ---------- T-P0-7-1: 不同 _retry_kind 用不同 key ----------

def test_p07_different_kind_different_key():
    merged = _merged()
    wf = _wf()

    _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "build", "max_retries": 3}, wf)
    _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "verify", "max_retries": 2}, wf)
    _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "apply", "max_retries": 3}, wf)

    counts = merged["retry_counts"]
    assert counts.get("propose_fix:build") == 1, f"build 独立计数，实际 {counts}"
    assert counts.get("propose_fix:verify") == 1, f"verify 独立计数，实际 {counts}"
    assert counts.get("propose_fix:apply") == 1, f"apply 独立计数，实际 {counts}"
    assert "propose_fix" not in counts, f"不应再写裸 target key，实际 {counts}"


# ---------- T-P0-7-2: build 用尽后 verify 仍能重试 ----------

def test_p07_build_exhausted_does_not_block_verify():
    merged = _merged()
    wf = _wf()

    for _ in range(3):
        _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "build", "max_retries": 3}, wf)
    assert merged["retry_counts"].get("propose_fix:build") == 3, (
        f"build 应计到 3，实际 {merged['retry_counts']}"
    )

    _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "verify", "max_retries": 2}, wf)
    assert merged["retry_counts"].get("propose_fix:verify") == 1, (
        f"verify 应独立计到 1，实际 {merged['retry_counts']}"
    )


# ---------- T-P0-7-3: apply_patch 失败用 "apply" kind ----------

def test_p07_apply_kind():
    merged = _merged()
    wf = _wf()
    _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "apply", "max_retries": 3}, wf)
    assert merged["retry_counts"].get("propose_fix:apply") == 1, (
        f"apply 独立计数，实际 {merged['retry_counts']}"
    )


# ---------- T-P0-7-4: 保护性，同 kind 超限仍抛 RuntimeError ----------

def test_p07_same_kind_exceeded_raises():
    merged = _merged()
    wf = _wf()
    for _ in range(2):
        _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "verify", "max_retries": 2}, wf)
    with pytest.raises(RuntimeError, match="retry limit exceeded"):
        _apply_retry(merged, {"_retry_from": "propose_fix", "_retry_kind": "verify", "max_retries": 2}, wf)
