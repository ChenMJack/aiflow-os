"""Stage 级会话锁（UI 工作台 P1）。

一个项目同时只允许一个 stage 运行；锁在 stage start 获取、stage finish 释放，
role start/end 刷新心跳。UI 在锁新鲜时只允许 preview，apply 转 pending 草稿。

锁文件：vault/projects/<p>/.locks/stage.lock（JSON，原子写）。
过期：心跳超过 stale_minutes（默认 45）视为过期，可由下一个 stage 接管。
不依赖 CC 进程 pid（CLI 会退出）；pid 仅用于诊断。
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

LOCK_NAME = "stage.lock"
DEFAULT_STALE_MINUTES = 45


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lock_path(vault: str | Path, project: str) -> Path:
    return Path(vault) / "projects" / project / ".locks" / LOCK_NAME


def read_lock(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _parse_ts(value: object) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def is_fresh(lock: dict | None, *, stale_minutes: int = DEFAULT_STALE_MINUTES) -> bool:
    if not lock:
        return False
    ts = _parse_ts(lock.get("heartbeat_at") or lock.get("started_at"))
    if ts is None:
        return False
    return (time.time() - ts) <= max(1, int(stale_minutes)) * 60


def _write(path: Path, lock: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def acquire(
    vault: str | Path,
    project: str,
    *,
    stage: str,
    task: str = "",
    owner: str = "conductor",
    stale_minutes: int = DEFAULT_STALE_MINUTES,
) -> tuple[dict | None, dict | None, str | None]:
    """Return (lock, existing_conflict, error).

    - same project+stage+task: refresh heartbeat and return lock.
    - fresh lock for another stage/task: return (None, existing, error).
    - stale/no lock: write new lock.
    """
    path = lock_path(vault, project)
    existing = read_lock(path)
    if is_fresh(existing, stale_minutes=stale_minutes):
        same = (
            existing.get("project") == project
            and existing.get("stage") == stage
            and (existing.get("task") or "") == (task or "")
        )
        if not same:
            return None, existing, (
                f"stage lock is held by project={existing.get('project')!r} "
                f"stage={existing.get('stage')!r} task={existing.get('task')!r}; "
                "finish that stage or wait for the lock to expire"
            )
        existing["heartbeat_at"] = _now()
        existing["pid"] = os.getpid()
        _write(path, existing)
        return existing, None, None
    lock = {
        "project": project,
        "stage": stage,
        "task": task or "",
        "owner": owner,
        "pid": os.getpid(),
        "started_at": _now(),
        "heartbeat_at": _now(),
        "stale_minutes": int(stale_minutes),
    }
    _write(path, lock)
    return lock, None, None


def heartbeat(vault: str | Path, project: str) -> dict | None:
    path = lock_path(vault, project)
    lock = read_lock(path)
    if not lock:
        return None
    lock["heartbeat_at"] = _now()
    lock["pid"] = os.getpid()
    _write(path, lock)
    return lock


def release(vault: str | Path, project: str) -> bool:
    path = lock_path(vault, project)
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def active_locks(vault: str | Path, *, stale_minutes: int = DEFAULT_STALE_MINUTES) -> list[dict]:
    vault = Path(vault)
    out: list[dict] = []
    projects = vault / "projects"
    if not projects.is_dir():
        return out
    for path in sorted(projects.glob(f"*/.locks/{LOCK_NAME}")):
        lock = read_lock(path)
        if is_fresh(lock, stale_minutes=stale_minutes):
            out.append(lock)
    return out