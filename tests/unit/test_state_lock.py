"""state.py 资源锁并发测试。

验证 acquire_lock 的原子性：10 线程同时抢同一把锁，恰好 1 个成功，
其余返回 make_failure(permission)，且**零 sqlite3.IntegrityError 冒泡**
（这是修复前 SELECT-then-INSERT 竞态会崩的地方）。
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from aiflow.core import state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


def _make_task(db: str) -> str:
    r = state.create_task(db, "w", "p")
    assert r.ok
    return r.data["task_id"]


# ---------------------------------------------------------------------------
# 1. 并发抢锁：恰好 1 成功
# ---------------------------------------------------------------------------

def test_concurrent_acquire_exactly_one_wins(db):
    n = 10
    task_ids = [_make_task(db) for _ in range(n)]
    barrier = threading.Barrier(n)

    def worker(tid: str):
        barrier.wait()  # 所有线程同一刻起跑，最大化竞争
        return state.acquire_lock(db, "board1", tid, lease_minutes=10)

    with ThreadPoolExecutor(max_workers=n) as ex:
        results = list(ex.map(worker, task_ids))

    oks = [r for r in results if r.ok]
    fails = [r for r in results if not r.ok]
    assert len(oks) == 1, f"expected exactly 1 winner, got {len(oks)}"
    assert len(fails) == n - 1
    for f in fails:
        assert f.status == "failed"
        assert f.errors[0].type == "permission"


def test_concurrent_acquire_no_exception_leaks(db):
    """修复前的实现会在 INSERT 时抛 sqlite3.IntegrityError 冒泡出 _connect。"""
    n = 8
    task_ids = [_make_task(db) for _ in range(n)]
    barrier = threading.Barrier(n)
    exceptions: list[BaseException] = []

    def worker(tid: str):
        try:
            barrier.wait()
            state.acquire_lock(db, "board2", tid)
        except BaseException as e:  # noqa: BLE001
            exceptions.append(e)

    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(worker, task_ids))

    assert exceptions == [], f"unexpected exceptions leaked: {exceptions}"


# ---------------------------------------------------------------------------
# 2. 同一 task 重复获取 = 续租（不失败）
# ---------------------------------------------------------------------------

def test_same_task_reacquire_renews_lease(db):
    tid = _make_task(db)
    a1 = state.acquire_lock(db, "board3", tid, lease_minutes=1)
    assert a1.ok
    exp1 = a1.data["lease_expires_at"]

    a2 = state.acquire_lock(db, "board3", tid, lease_minutes=10)
    assert a2.ok
    exp2 = a2.data["lease_expires_at"]
    assert exp2 >= exp1


# ---------------------------------------------------------------------------
# 3. 租约过期可抢占
# ---------------------------------------------------------------------------

def test_expired_lease_can_be_taken_over(db):
    tid1 = _make_task(db)
    tid2 = _make_task(db)
    r1 = state.acquire_lock(db, "board4", tid1, lease_minutes=0)
    assert r1.ok

    r2 = state.acquire_lock(db, "board4", tid2, lease_minutes=10)
    assert r2.ok, f"expired lease should be preemptable, got {r2.to_json()}"

    g = state.get_lock(db, "board4")
    assert g.ok and g.data["held"] is True
    assert g.data["task_id"] == tid2


# ---------------------------------------------------------------------------
# 4. get_lock 反映真实持有者
# ---------------------------------------------------------------------------

def test_get_lock_reports_holder(db):
    tid = _make_task(db)
    g0 = state.get_lock(db, "board5")
    assert g0.ok and g0.data["held"] is False

    state.acquire_lock(db, "board5", tid, lease_minutes=5)
    g1 = state.get_lock(db, "board5")
    assert g1.ok and g1.data["held"] is True
    assert g1.data["task_id"] == tid
    assert g1.data["lease_expires_at"] > g1.data["acquired_at"]

    state.release_lock(db, "board5", tid)
    g2 = state.get_lock(db, "board5")
    assert g2.ok and g2.data["held"] is False


# ---------------------------------------------------------------------------
# 5. release 后可被他人获取
# ---------------------------------------------------------------------------

def test_release_then_other_can_acquire(db):
    tid1 = _make_task(db)
    tid2 = _make_task(db)
    assert state.acquire_lock(db, "board6", tid1).ok
    assert not state.acquire_lock(db, "board6", tid2).ok
    assert state.release_lock(db, "board6", tid1).ok
    assert state.acquire_lock(db, "board6", tid2).ok
