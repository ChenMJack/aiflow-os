"""P1-2: run_workflow_sync 心跳线程（红阶段）。

覆盖 docs/HISTORY/TESTING_2026-11-30.md T-2.5：工作流运行超过锁租约时长，锁被心跳续租，其他任务无法抢占。

当前实现（修复前）：
- state.heartbeat() 定义在 state.py:434，存在但零调用（rg heartbeat 证实）
- run_workflow_sync 只 acquire_lock(lease_minutes=30) 一次，finally 里 release_lock
- 长任务（>30min）锁过期，其他任务可抢占

红阶段预期：4 条全部因 "P1-2 未实现：run_workflow_sync 缺 heartbeat_interval_seconds 参数"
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


def _run_with_hb(db_path, tid, wf_name, *, interval=0.05):
    """调用 run_workflow_sync 并注入心跳间隔。

    参数不存在时 pytest.fail（R12.2.2：红必须因断言失败/未实现而红，不能 TypeError）。
    """
    sig = inspect.signature(runner.run_workflow_sync)
    if "heartbeat_interval_seconds" not in sig.parameters:
        pytest.fail("P1-2 未实现：run_workflow_sync 缺 heartbeat_interval_seconds 参数")
    return runner.run_workflow_sync(
        db_path, tid, wf_name, heartbeat_interval_seconds=interval
    )


def _slow_node(delay: float):
    def _fn(st):
        time.sleep(delay)
        return {}
    return _fn


# ---------- T-2.5-1: 慢节点运行期间 heartbeat 被调用 ----------

def test_heartbeat_called_during_slow_node(db, monkeypatch):
    calls = []
    def fake_heartbeat(db_path, resource_id, task_id, lease_minutes=10):
        calls.append(time.monotonic())
        return make_success("heartbeat", data={"resource_id": resource_id})
    monkeypatch.setattr(state, "heartbeat", fake_heartbeat)

    wf = [("slow", _slow_node(0.3))]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "hb_fake", "p").data["task_id"]

    _run_with_hb(db, tid, "hb_fake", interval=0.05)

    assert len(calls) >= 2, f"慢节点 0.3s 内应至少心跳 2 次，实际 {len(calls)}"


# ---------- T-2.5-2: lease_expires_at 被延长 ----------

@pytest.mark.slow
def test_lease_expires_at_extended(db, monkeypatch):
    real_heartbeat = state.heartbeat
    leases = []
    def fake_heartbeat(db_path, resource_id, task_id, lease_minutes=10):
        r = real_heartbeat(db_path, resource_id, task_id, lease_minutes=lease_minutes)
        if r.ok:
            leases.append(state.get_lock(db_path, resource_id).data["lease_expires_at"])
        return r
    monkeypatch.setattr(state, "heartbeat", fake_heartbeat)

    wf = [("slow", _slow_node(1.5))]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "hb_fake2", "p").data["task_id"]

    _run_with_hb(db, tid, "hb_fake2", interval=0.05)

    assert len(leases) >= 2, f"1.5s 慢节点内应至少续租 2 次，实际 {len(leases)}"
    # lease_expires_at 是秒精度 ISO 串，同秒内多次续租字符串相同；跨秒刻度才有差异
    assert len(set(leases)) >= 2, f"lease 应被刷新过（跨秒），实际集合 {set(leases)}"


# ---------- T-2.5-3: 任务结束后心跳线程停止 ----------

def test_heartbeat_stops_after_completion(db, monkeypatch):
    calls = []
    def fake_heartbeat(*a, **kw):
        calls.append(time.monotonic())
        return make_success("heartbeat")
    monkeypatch.setattr(state, "heartbeat", fake_heartbeat)

    wf = [("slow", _slow_node(0.2)), ("fast", lambda st: {})]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "hb_fake3", "p").data["task_id"]

    _run_with_hb(db, tid, "hb_fake3", interval=0.05)
    n_after_run = len(calls)
    assert n_after_run >= 1, f"运行期间应至少心跳 1 次，实际 {n_after_run}"

    time.sleep(0.2)
    assert len(calls) == n_after_run, (
        f"任务结束后心跳线程应停止，实际从 {n_after_run} 增到 {len(calls)}"
    )


# ---------- T-2.5-4（保护性）: 节点异常时心跳线程停止 + 锁释放 ----------

def test_heartbeat_stops_on_node_exception(db, monkeypatch):
    calls = []
    def fake_heartbeat(*a, **kw):
        calls.append(time.monotonic())
        return make_success("heartbeat")
    monkeypatch.setattr(state, "heartbeat", fake_heartbeat)

    def boom(st):
        time.sleep(0.2)
        raise RuntimeError("boom")

    wf = [("boom", boom)]
    monkeypatch.setattr(runner, "_resolve_workflow", lambda x: wf)
    tid = state.create_task(db, "hb_fake4", "p").data["task_id"]

    out = _run_with_hb(db, tid, "hb_fake4", interval=0.05)
    assert out["status"] == "failed"
    n_after = len(calls)
    time.sleep(0.2)
    assert len(calls) == n_after, (
        f"异常退出后心跳线程应停止，实际从 {n_after} 增到 {len(calls)}"
    )
    res_id = f"proj:{os.path.abspath(db)}"
    assert state.get_lock(db, res_id).data["held"] is False, "异常退出后锁应被释放"
