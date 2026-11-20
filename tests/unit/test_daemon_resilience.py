"""W5-3 / P1-11：daemon_loop 不再吞异常，连续失败达上限后停止并记录。"""
from __future__ import annotations

import inspect
import logging

import pytest

from aiflow import daemon
from aiflow.core import state


def test_daemon_loop_stops_after_max_failures(tmp_path, monkeypatch, caplog):
    params = inspect.signature(daemon.daemon_loop).parameters
    if "max_failures" not in params:
        pytest.fail("daemon_loop 未实现 max_failures（P1-11 待修）")

    db = tmp_path / "aiflow.db"
    state.init_db(db)
    monkeypatch.setattr(daemon, "recover_on_startup", lambda *a, **k: None)

    calls = {"n": 0}

    def boom(*args, **kwargs):
        calls["n"] += 1
        raise RuntimeError("poll boom")

    monkeypatch.setattr(daemon, "poll_once", boom)

    with caplog.at_level(logging.ERROR, logger="aiflow.daemon"):
        daemon.daemon_loop(str(db), interval=0, max_failures=3)

    assert calls["n"] == 3
    assert caplog.records, "连续失败必须记录日志，不能静默 pass"
    assert any("poll" in (r.message or "").lower() for r in caplog.records)


def test_daemon_loop_resets_failure_count_on_success(tmp_path, monkeypatch):
    params = inspect.signature(daemon.daemon_loop).parameters
    if "max_failures" not in params:
        pytest.fail("daemon_loop 未实现 max_failures（P1-11 待修）")

    db = tmp_path / "aiflow.db"
    state.init_db(db)
    monkeypatch.setattr(daemon, "recover_on_startup", lambda *a, **k: None)

    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] in (1, 2):
            raise RuntimeError("transient")
        return 0

    monkeypatch.setattr(daemon, "poll_once", flaky)

    # 失败 2 次后成功，应清零计数；再失败 1 次不应触发 max_failures=3
    daemon.daemon_loop(str(db), interval=0, max_failures=3, max_polls=4)

    assert calls["n"] == 4