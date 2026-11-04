"""locks.py 单测：dataclass 结构、四个 API not_implemented。"""
from aiflow.core import locks
from aiflow.core.locks import ResourceLock


def test_resource_lock_to_dict():
    rl = ResourceLock(
        resource_id="board-rk3568",
        task_id="T1",
        acquired_at="2026-11-04T10:00:00Z",
        lease_expires_at="2026-11-04T10:10:00Z",
        heartbeat_at="2026-11-04T10:02:00Z",
    )
    d = rl.to_dict()
    assert d["resource_id"] == "board-rk3568"
    assert d["task_id"] == "T1"


def test_all_locks_not_implemented():
    for fn in (locks.acquire, locks.release, locks.heartbeat, locks.list_locks):
        r = fn()
        assert r.status.value == "not_implemented"
