"""后台任务 daemon（阶段 6）。

设计：
- 用 SQLite 作任务队列，不引入 IPC server
- poll_once: 扫 status=created -> claim_task 原子 CAS -> run_workflow_sync
- 启动时 recover_on_startup: 扫陈旧的 running 任务，续跑或标 failed
- pidfile: <db 所在目录>/daemon.pid（JSON）
- daemon_loop 前台阻塞，由 `aiflow daemon start` 调用；不自 daemonize
"""
from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from aiflow.core import runner, state
from aiflow.core.result import ToolResult, make_failure, make_success

logger = logging.getLogger("aiflow.daemon")


def _pidfile_path(db_path: str) -> Path:
    return Path(db_path).resolve().parent / "daemon.pid"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _pid_alive_windows(pid: int, kernel32=None) -> bool:
    """Windows 安全探活：OpenProcess + GetExitCodeProcess。

    不能用 os.kill(pid, 0)：Windows 上它是 TerminateProcess，会把目标进程杀掉
    （包括 pytest 自己）。
    """
    import ctypes

    if kernel32 is None:
        kernel32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong(0)
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        return _pid_alive_windows(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def write_pidfile(db_path: str, pid: int | None = None) -> None:
    p = _pidfile_path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps({"pid": pid if pid is not None else os.getpid(), "started_at": _now_iso()}),
        encoding="utf-8",
    )


def read_pidfile(db_path: str) -> dict | None:
    p = _pidfile_path(db_path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def remove_pidfile(db_path: str) -> None:
    p = _pidfile_path(db_path)
    try:
        p.unlink()
    except FileNotFoundError:
        pass


def is_daemon_running(db_path: str) -> bool:
    info = read_pidfile(db_path)
    if not info:
        return False
    return _pid_alive(int(info["pid"]))


def poll_once(db_path: str) -> int:
    """扫一次 created 任务并执行。返回本轮处理数。"""
    tasks = state.list_tasks(db_path, status="created", limit=100)
    if not tasks.ok:
        return 0
    handled = 0
    for t in tasks.data["tasks"]:
        claim = state.claim_task(db_path, t["task_id"])
        if not claim.ok or not claim.data.get("claimed"):
            continue
        runner.run_workflow_sync(db_path, t["task_id"], t["workflow_name"])
        handled += 1
    return handled


def recover_on_startup(db_path: str, stale_seconds: int = 60) -> ToolResult:
    """daemon 启动时把孤儿 running 任务续跑或标 failed。"""
    r = runner.recover_running_tasks(db_path, stale_seconds=stale_seconds)
    if not r.ok:
        return r
    resumed = 0
    failed = 0
    for o in r.data["orphans"]:
        try:
            runner.run_workflow_sync(db_path, o["task_id"], o["workflow_name"])
            resumed += 1
        except Exception:
            state.update_task(db_path, o["task_id"], status="failed", finished=True)
            failed += 1
    return make_success(
        "recover_on_startup",
        data={"count": r.data["count"], "resumed": resumed, "failed": failed},
    )


def daemon_loop(
    db_path: str,
    interval: float = 2.0,
    stop_event: threading.Event | None = None,
    max_failures: int = 5,
    max_polls: int | None = None,
) -> None:
    """前台 daemon 循环。

    P1-11：poll 异常不能静默吞掉——记录日志；连续失败达到 max_failures
    后停止，避免 daemon 永久空转。成功一次即清零连续失败计数。
    max_polls 仅用于测试/一次性运行。
    """
    if stop_event is None:
        stop_event = threading.Event()
    recover_on_startup(db_path)
    failures = 0
    polls = 0
    while not stop_event.is_set():
        try:
            poll_once(db_path)
            failures = 0
        except Exception as e:
            failures += 1
            logger.exception(
                "daemon poll failed (%d/%d): %s", failures, max_failures, e
            )
            if failures >= max_failures:
                logger.error(
                    "daemon stopping after %d consecutive poll failures", failures
                )
                stop_event.set()
                break
        polls += 1
        if max_polls is not None and polls >= max_polls:
            break
        stop_event.wait(interval)


def start_daemon(db_path: str, interval: float = 2.0) -> ToolResult:
    """前台阻塞运行。已有 daemon 时返回失败。"""
    if is_daemon_running(db_path):
        return make_failure(
            "start_daemon",
            errors=[{"type": "permission", "message": "daemon already running"}],
        )
    write_pidfile(db_path)
    try:
        daemon_loop(db_path, interval=interval)
    finally:
        remove_pidfile(db_path)
    return make_success("start_daemon", data={"pid": os.getpid()})


def stop_daemon(db_path: str, timeout: float = 5.0) -> ToolResult:
    info = read_pidfile(db_path)
    if not info:
        return make_failure(
            "stop_daemon",
            errors=[{"type": "unknown", "message": "daemon not running (no pidfile)"}],
        )
    pid = int(info["pid"])
    if not _pid_alive(pid):
        remove_pidfile(db_path)
        return make_success("stop_daemon", data={"pid": pid, "note": "stale pidfile removed"})
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        remove_pidfile(db_path)
        return make_success("stop_daemon", data={"pid": pid, "note": "process already gone"})
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not _pid_alive(pid):
            break
        time.sleep(0.1)
    remove_pidfile(db_path)
    return make_success("stop_daemon", data={"pid": pid})


def daemon_status(db_path: str) -> ToolResult:
    info = read_pidfile(db_path)
    running = bool(info and _pid_alive(int(info["pid"])))
    return make_success(
        "daemon_status",
        data={"running": running, "pidfile": info, "db": db_path},
    )
