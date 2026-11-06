"""测试 runner 的资源锁介入。"""
import pytest
import time
import os
from aiflow.core import state, runner


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


def test_runner_lock_conflict(db, monkeypatch):
    # 强制走线程逻辑，避免被 daemon 干扰
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: False)

    # 1. 手动占住锁
    res_id = f"proj:{os.path.abspath(db)}"
    state.acquire_lock(db, res_id, "blocker_task")

    # 2. 尝试启动任务，应该报错（无法获取锁）
    r = runner.start_workflow(db, "qt_debug_crash", "proj")
    tid = r.data["task_id"]

    # 轮询等待 failed
    for _ in range(40):
        t = state.get_task(db, tid)
        if t.data["status"] == "failed":
            break
        time.sleep(0.05)

    assert t.data["status"] == "failed"
    assert "无法获取项目锁" in t.data["state"]["error"]

    # 3. 释放被占的锁
    state.release_lock(db, res_id, "blocker_task")

    # 4. 再次启动，这次应该能成功拿到锁并跑起来
    r2 = runner.start_workflow(db, "qt_debug_crash", "proj")
    tid2 = r2.data["task_id"]

    # 轮询等待
    for _ in range(40):
        t2 = state.get_task(db, tid2)
        if t2.data["status"] != "created":
            break
        time.sleep(0.05)

    # 只要不是 created 就说明线程成功启动了。
    # 并且错误信息里不能包含"无法获取项目锁"（因为此时锁已释放）。
    err = t2.data.get("state", {}).get("error", "")
    assert t2.data["status"] != "created"
    assert "无法获取项目锁" not in err
