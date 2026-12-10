"""P1-3: 节点执行超时隔离（红阶段）。

覆盖 docs/HISTORY/TESTING_2026-11-30.md T-2.6：节点执行超时后，任务标 failed + timeout 错误，不永久 running。

当前实现（修复前）：
- run_workflow_sync 的 `delta = fn(merged)` 直接调用，无超时包装
- 卡死节点会永久占用 runner，任务停在 running，daemon 持续运行时永不清理（AUDIT 结论 I）

红阶段预期：4 条全部因 "P1-3 未实现：run_workflow_sync 缺 node_timeout_seconds 参数"
而 fail（pytest.fail，R12.2.2 认可的未实现红方式，非 TypeError）。
"""
from __future__ import annotations

import inspect
import os
import time

import pytest

from aiflow.core import runner, state
from aiflow.core.result import make_success


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True)
    state.init_db(str(p))
    return str(p)


def _run_with_node_timeout(db_path, tid, wf_name, *, timeout=0.1):
    """调用 run_workflow_sync 并注入节点超时。

    参数不存在时 pytest.fail（R12.2.2：红必须因未实现而红，不能 TypeError）。
    """
    sig = inspect.signature(runner.run_workflow_sync)
    if "node_timeout_seconds" not in sig.parameters:
        pytest.fail("P1-3 未实现：run_workflow_sync 缺 node_timeout_seconds 参数")
    return runner.run_workflow_sync(
        db_path, tid, wf_name, node_timeout_seconds=timeout
    )


def _slow_node(delay: float):
    def _fn(st):
        time.sleep(delay)
        return {}
    return _fn


# ---------- T-2.6-1: 慢节点超时 → 任务 failed + error 含 timeout ----------

def test_slow_node_times_out(db, monkeypatch):
    wf = [("slow", _slow_node(1.0))]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "nt_fake", "p").data["task_id"]

    out = _run_with_node_timeout(db, tid, "nt_fake", timeout=0.1)

    assert out["status"] == "failed", f"超时应 failed，实际 {out['status']}"
    err = (out.get("error") or "").lower()
    assert "timeout" in err or "超时" in err, f"error 应含 timeout，实际 {out.get('error')!r}"
    t = state.get_task(db, tid)
    assert t.data["status"] == "failed", f"tasks.status 应 failed，实际 {t.data['status']}"


# ---------- T-2.6-2（保护性）: 快节点不超时 → 任务 succeeded ----------

def test_fast_node_under_timeout_succeeds(db, monkeypatch):
    wf = [("fast", lambda st: {})]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "nt_fake2", "p").data["task_id"]

    out = _run_with_node_timeout(db, tid, "nt_fake2", timeout=5.0)

    assert out["status"] == "succeeded", f"快节点应 succeeded，实际 {out['status']}"


# ---------- T-2.6-3: 超时后锁被释放（复用 P1-2 的 finally） ----------

def test_timeout_releases_lock(db, monkeypatch):
    wf = [("slow", _slow_node(1.0))]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "nt_fake3", "p").data["task_id"]

    _run_with_node_timeout(db, tid, "nt_fake3", timeout=0.1)

    res_id = f"proj:{os.path.abspath(db)}"
    assert state.get_lock(db, res_id).data["held"] is False, "超时后锁应释放"


# ---------- T-2.6-4（联动 P1-2）: 超时后心跳线程停止 ----------

def test_timeout_stops_heartbeat(db, monkeypatch):
    calls = []
    def fake_heartbeat(*a, **kw):
        calls.append(time.monotonic())
        return make_success("heartbeat")
    monkeypatch.setattr(state, "heartbeat", fake_heartbeat)

    wf = [("slow", _slow_node(1.0))]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "nt_fake4", "p").data["task_id"]

    _run_with_node_timeout(db, tid, "nt_fake4", timeout=0.1)
    n_after = len(calls)
    time.sleep(0.3)
    assert len(calls) == n_after, (
        f"超时退出后心跳线程应停止，实际从 {n_after} 增到 {len(calls)}"
    )
