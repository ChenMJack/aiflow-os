"""异步任务执行器（契约 §6.3 / §8 阶段 3-4）。"""
from __future__ import annotations

import logging
import queue

import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from aiflow.core import state, summary
from aiflow.core.profile import load_profile
from aiflow.core.gate import validate_answer
from aiflow.core.result import ToolResult, make_failure, make_success

_LOCK = threading.Lock()
_CANCEL_EVENTS: dict[str, threading.Event] = {}
_ACTIVE_THREADS: dict[str, threading.Thread] = {}



_DEFAULT_TOKEN_BUDGET = 50000


def _resolve_token_budget(params: dict[str, Any], workflow_name: str) -> int:
    """解析 token 预算，三级回退：params.token_budget > profile.token_budget > 默认。

    profile.token_budget 支持两种写法：整数，或 {default: N, <workflow>: M} 字典。
    任何一级解析失败静默降级，不因预算读不到而中断任务。
    """
    if "token_budget" in params:
        try:
            v = int(params["token_budget"])
            if v > 0:
                return v
        except (TypeError, ValueError):
            pass

    profile_path = params.get("profile")
    if profile_path:
        try:
            prof = load_profile(profile_path)
        except (ValueError, OSError):
            # 预期失败：profile 不存在/格式错/读不了 -> 降级到默认。
            # 不捕获 Exception：NameError 等代码 bug 必须暴露，不能被静默降级掩盖。
            return _DEFAULT_TOKEN_BUDGET
        tb = (prof.raw or {}).get("token_budget")
        if isinstance(tb, bool):
            tb = None
        if isinstance(tb, int) and tb > 0:
            return tb
        if isinstance(tb, dict):
            if workflow_name in tb:
                return int(tb[workflow_name])
            if "default" in tb:
                return int(tb["default"])

    return _DEFAULT_TOKEN_BUDGET


def _resolve_workflow(name: str) -> list[tuple[str, Callable[[dict], dict]]] | None:
    """从 engine 加载 workflow 定义。"""
    from aiflow.core import workflow_engine
    return workflow_engine.get_workflow(name)


def _cleanup(task_id: str) -> None:
    with _LOCK:
        _CANCEL_EVENTS.pop(task_id, None)
        _ACTIVE_THREADS.pop(task_id, None)


def _load_merged_state(db_path: str, task_id: str) -> dict[str, Any]:
    t = state.get_task(db_path, task_id)
    if not t.ok:
        raise RuntimeError(f"task {task_id} not found")
    merged = dict(t.data["state"])
    merged.setdefault("completed_nodes", [])
    merged.setdefault("gates", {})
    merged.setdefault("_pending_gate", None)
    merged["db_path"] = db_path
    merged["task_id"] = task_id
    merged["params"] = t.data["params"]
    return merged


def _save_merged_state(db_path: str, task_id: str, merged: dict[str, Any]) -> None:
    persisted = {k: v for k, v in merged.items() if k not in ("db_path", "task_id", "params")}
    state.update_task(db_path, task_id, state=persisted)


def _restore_applied_backup(merged: dict[str, Any]) -> None:
    """按 applied_patch.backup_manifest 恢复工作区到 patch 应用前。

    与版本控制无关（git/none 通用）：原本存在 -> 从备份拷回；原本不存在 -> 删除。
    P0-3：以 side_effects_started 判断是否发生过副作用，而非 ok——成功和失败路径
    都可能已改文件（git apply 中途失败、python fallback 逐文件写入失败）。
    旧 state 无该字段时退化为 ok（兼容）。备份缺失则跳过。
    IO 失败抛 RuntimeError——不能带着脏文件继续（那等于在错误前提上重试）。
    """
    ap = merged.get("applied_patch") or {}
    started = ap.get("side_effects_started")
    if started is None:
        started = bool(ap.get("ok"))  # 兼容旧 state（P0-3 之前没有该字段）
    if not started:
        return
    manifest = ap.get("backup_manifest")
    backup_dir = ap.get("backup_dir")
    if not manifest or not backup_dir:
        return
    # 从 params.profile 加载项目根（与节点内部一致，不额外维护字段）
    params = merged.get("params", {}) or {}
    profile_path = params.get("profile")
    if not profile_path:
        raise RuntimeError("cannot restore backup: no profile in params")
    try:
        prof = load_profile(profile_path)
    except (ValueError, OSError) as e:
        raise RuntimeError(f"cannot restore backup: profile load failed: {e}")
    root_p = prof.root

    from pathlib import Path as _P
    backup_p = _P(backup_dir)
    for item in manifest:
        rel = item["path"]
        target = root_p / rel
        if item.get("existed"):
            src_file = backup_p / rel
            if not src_file.is_file():
                raise RuntimeError(f"backup missing for {rel}: {src_file}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src_file.read_bytes())
        else:
            # 原本不存在（patch 新建的）-> 删除
            try:
                if target.exists():
                    target.unlink()
            except OSError as e:
                raise RuntimeError(f"failed to remove patch-created file {rel}: {e}")
    # 恢复后清掉 applied_patch，避免下次误判已完成/误恢复
    merged["applied_patch"] = {
        "ok": False,
        "side_effects_started": False,
        "reason": "rolled back before retry",
    }


def _apply_retry(
    merged: dict[str, Any],
    delta: dict[str, Any],
    wf: list[tuple[str, Callable[[dict], dict]]],
) -> int:
    """处理 _retry_from 信号：清下游 completed_nodes 与 gate，返回回退目标索引。

    - 清 target 及之后节点（要重跑）
    - 清 gate 答案（patch 变了下游决策失效），但保留 g-token-budget（预算一次性累计决策）
    - 重试计数落 state，超上限抛 RuntimeError（任务 failed，不假装成功）
    """
    target = delta["_retry_from"]
    # P0-7：按 (target, kind) 隔离计数。三类失败都回 propose_fix，
    # 若不区分 kind，build 用掉的次数会蚕食 verify 的重试预算。
    # key 用字符串（retry_counts 存 JSON，tuple 无法序列化）。
    kind = delta.get("_retry_kind", "default")
    key = f"{target}:{kind}"
    names = [n for n, _ in wf]
    if target not in names:
        raise RuntimeError(f"retry target {target!r} not in workflow {names}")
    max_retries = int(delta.get("max_retries", 3))

    counts = dict(merged.get("retry_counts", {}))
    cnt = counts.get(key, 0) + 1
    if cnt > max_retries:
        raise RuntimeError(
            f"retry limit exceeded for {key!r}: {cnt - 1} retries (max {max_retries})"
        )
    counts[key] = cnt

    completed = list(merged.get("completed_nodes", []))
    if target in completed:
        completed = completed[: completed.index(target)]

    # P0-3：只要发生过副作用（side_effects_started=True）且 apply_patch 会被重跑
    # （不在 completed 中——含成功后被清、以及失败从未完成两种场景），就恢复工作区。
    # 旧逻辑只覆盖"成功后被清"，漏了"失败"场景（apply_patch 从未进 completed）。
    ap = merged.get("applied_patch") or {}
    started = ap.get("side_effects_started")
    if started is None:
        started = bool(ap.get("ok"))  # 兼容旧 state
    if started and "apply_patch" not in completed:
        _restore_applied_backup(merged)

    merged["completed_nodes"] = completed

    merged["gates"] = {
        k: v for k, v in (merged.get("gates", {}) or {}).items() if k == "g-token-budget"
    }
    merged["retry_counts"] = counts
    merged["_pending_gate"] = None

    return names.index(target)


_hb_logger = logging.getLogger("aiflow.heartbeat")
_HEARTBEAT_LEASE_MINUTES = 30
_HEARTBEAT_INTERVAL_DEFAULT = _HEARTBEAT_LEASE_MINUTES * 60 / 3  # 每 lease/3 续租


def _heartbeat_loop(db_path: str, resource_id: str, task_id: str,
                    interval: float, stop_event: threading.Event) -> None:
    """P1-2 心跳线程：每 interval 秒续租一次，直到 stop_event 置位或锁丢失。

    - state.heartbeat 内部 _connect 新开连接，满足 SQLite 不能跨线程
    - 锁已丢失（非本任务持有）→ 停止心跳，续租无意义
    - 异常记 warning 后 continue（busy_timeout 瞬时竞争不中断任务，R29 不吞错）
    """
    while not stop_event.wait(interval):
        try:
            r = state.heartbeat(db_path, resource_id, task_id,
                                lease_minutes=_HEARTBEAT_LEASE_MINUTES)
        except Exception as e:
            _hb_logger.warning("heartbeat exception: %s", e)
            continue
        if not r.ok:
            _hb_logger.warning("heartbeat lost lock: %s", r.errors)
            stop_event.set()
            return


_NODE_TIMEOUT_DEFAULT = 600  # 单节点默认超时（秒），与 build_timeout / deploy_timeout 一致


def _run_node_with_timeout(fn, merged: dict, timeout: float):
    """P1-3 节点执行超时隔离：线程 + join(timeout)。

    - 超时：raise TimeoutError（由 run_workflow_sync 的 except 捕获标 failed）
    - 节点异常：透传给主线程（except BaseException 保证 SystemExit/KeyboardInterrupt 不卡死 q.get）
    - daemon 线程不阻塞进程退出；threading 无法强杀线程，超时后节点线程后台跑完为止
    """
    q: queue.Queue = queue.Queue(maxsize=1)

    def _target():
        try:
            q.put(("ok", fn(merged)))
        except BaseException as e:  # noqa: BLE001 - 透传给主线程
            q.put(("err", e))

    t = threading.Thread(target=_target, name="aiflow-node", daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"node execution timeout after {timeout}s")
    kind, payload = q.get()
    if kind == "err":
        raise payload
    return payload


def run_workflow_sync(
    db_path: str,
    task_id: str,
    workflow_name: str,
    cancel_event: threading.Event | None = None,
    heartbeat_interval_seconds: float | None = None,
    node_timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """同步驱动一个 workflow 直到终态或遇 gate。

    与线程解耦 —— daemon 主循环 / CLI / 线程包装器都能直接调用。
    返回: {"status", "current_node", "pending_gate", "error"}
    status ∈ {succeeded, failed, cancelled, awaiting_input}
    """
    if cancel_event is None:
        cancel_event = threading.Event()

    outcome: dict[str, Any] = {
        "status": "failed",
        "current_node": None,
        "pending_gate": None,
        "error": None,
    }

    res_id = f"proj:{os.path.abspath(db_path)}"
    lock_acquired = False
    hb_stop: threading.Event | None = None
    hb_thread: threading.Thread | None = None
    try:
        lock_res = state.acquire_lock(db_path, res_id, task_id, lease_minutes=30)
        if not lock_res.ok:
            raise RuntimeError(f"无法获取项目锁: {lock_res.errors}")
        lock_acquired = True

        _hb_interval = (heartbeat_interval_seconds
                        if heartbeat_interval_seconds is not None
                        else _HEARTBEAT_INTERVAL_DEFAULT)
        if _hb_interval and _hb_interval > 0:
            hb_stop = threading.Event()
            hb_thread = threading.Thread(
                target=_heartbeat_loop,
                args=(db_path, res_id, task_id, _hb_interval, hb_stop),
                name=f"aiflow-hb-{task_id}",
                daemon=True,
            )
            hb_thread.start()

        wf = _resolve_workflow(workflow_name)
        if not wf:
            # 找不到 workflow 或 workflow 无节点，直接失败，不能当成功。
            state.update_task(db_path, task_id, status="failed", current_node="error", finished=True)
            outcome["status"] = "failed"
            outcome["current_node"] = "error"
            return outcome

        # budget 循环前算一次（避免每节点重复 load_profile 的 IO）
        _initial_state = _load_merged_state(db_path, task_id)
        _budget = _resolve_token_budget(_initial_state.get("params", {}) or {}, workflow_name)
        _node_timeout = (node_timeout_seconds if node_timeout_seconds is not None
                         else _NODE_TIMEOUT_DEFAULT)

        idx = 0
        while idx < len(wf):
            node_name, fn = wf[idx]
            if cancel_event.is_set():
                state.update_task(db_path, task_id, status="cancelled", finished=True)
                outcome["status"] = "cancelled"
                outcome["current_node"] = node_name
                return outcome

            merged = _load_merged_state(db_path, task_id)
            if node_name in merged["completed_nodes"]:
                idx += 1
                continue

            state.update_task(db_path, task_id, status="running", current_node=node_name)
            merged = _load_merged_state(db_path, task_id)
            delta = _run_node_with_timeout(fn, merged, _node_timeout)

            if not isinstance(delta, dict):
                raise TypeError(f"node {node_name} must return dict, got {type(delta)}")

            if "_gate" in delta:
                merged["_pending_gate"] = delta["_gate"]
                _save_merged_state(db_path, task_id, merged)
                state.update_task(
                    db_path, task_id, status="awaiting_input", current_node=node_name,
                )
                outcome["status"] = "awaiting_input"
                outcome["current_node"] = node_name
                outcome["pending_gate"] = delta["_gate"]
                return outcome

            if "_retry_from" in delta:
                # 节点请求回退：合并其非下划线字段（如失败信息），清下游，跳回目标节点
                merged.update({k: v for k, v in delta.items() if not k.startswith("_")})
                idx = _apply_retry(merged, delta, wf)
                # W5-2：重试次数记账（按 (target, kind) 隔离）
                from aiflow.core import ledger as _ledger
                _retry_key = f"{delta['_retry_from']}:{delta.get('_retry_kind', 'default')}"
                _ledger.record_retry(
                    task_id, _retry_key,
                    merged.get("retry_counts", {}).get(_retry_key, 0),
                    db_path=db_path,
                )
                _save_merged_state(db_path, task_id, merged)
                state.update_task(db_path, task_id, status="running",
                                  current_node=delta["_retry_from"])
                continue

            merged.update(delta)
            merged["completed_nodes"].append(node_name)
            merged["_pending_gate"] = None
            _save_merged_state(db_path, task_id, merged)

            # token_budget 刹车
            t_now = state.get_task(db_path, task_id)
            used = t_now.data["token_used"] if t_now.ok else 0
            budget = _budget
            if used > budget and "g-token-budget" not in merged["gates"]:
                budget_gate = {
                    "gate_id": "g-token-budget",
                    "gate_type": "review_diff",
                    "question": {
                        "text": f"已用 token {used} 超过预算 {budget}，继续还是停止？",
                        "context_summary": f"token_used={used}, budget={budget}",
                    },
                    "options": [
                        {"value": "accept", "label": "继续"},
                        {"value": "reject", "label": "停止"},
                    ],
                }
                merged["_pending_gate"] = budget_gate
                _save_merged_state(db_path, task_id, merged)
                state.update_task(
                    db_path, task_id, status="awaiting_input", current_node="token_budget",
                )
                outcome["status"] = "awaiting_input"
                outcome["current_node"] = "token_budget"
                outcome["pending_gate"] = budget_gate
                return outcome

            idx += 1

        state.update_task(db_path, task_id, status="succeeded", current_node="done", finished=True)
        outcome["status"] = "succeeded"
        outcome["current_node"] = "done"
        try:
            summary.write_summary_artifact(db_path, task_id)
        except Exception:
            pass  # 摘要失败不影响任务成功
    except Exception as e:
        import traceback
        merged = _load_merged_state(db_path, task_id)
        merged["error"] = str(e)
        merged["traceback"] = traceback.format_exc()
        state.update_task(
            db_path, task_id, status="failed",
            current_node="error", finished=True, state=merged
        )
        outcome["status"] = "failed"
        outcome["current_node"] = "error"
        outcome["error"] = str(e)
    finally:
        if hb_stop is not None:
            hb_stop.set()
        if hb_thread is not None:
            hb_thread.join(timeout=5.0)
        if lock_acquired:
            state.release_lock(db_path, res_id, task_id)

    return outcome


def _workflow_thread(
    db_path: str, task_id: str, event: threading.Event, workflow_name: str,
) -> None:
    """线程包装器：薄壳，只负责 cleanup。逻辑全在 run_workflow_sync。"""
    try:
        run_workflow_sync(db_path, task_id, workflow_name, event)
    finally:
        _cleanup(task_id)


def recover_running_tasks(
    db_path: str,
    stale_seconds: int = 60,
) -> ToolResult:
    """识别卡在 running 的孤儿任务（进程崩过、无人接手）。

    只识别不执行 —— daemon / CLI 拿到清单后决定 resume 还是标 failed。
    过滤: status='running' AND updated_at < now - stale_seconds
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=stale_seconds)).isoformat(timespec="seconds")
    all_running = state.list_tasks(db_path, status="running", limit=10000)
    if not all_running.ok:
        return all_running
    orphans = [t for t in all_running.data["tasks"] if t["updated_at"] < cutoff]
    return make_success(
        "recover_running_tasks",
        data={
            "count": len(orphans),
            "stale_seconds": stale_seconds,
            "cutoff": cutoff,
            "orphans": [
                {
                    "task_id": t["task_id"],
                    "workflow_name": t["workflow_name"],
                    "current_node": t["current_node"],
                    "updated_at": t["updated_at"],
                    "completed_nodes": t["state"].get("completed_nodes", []),
                }
                for t in orphans
            ],
        },
    )


def start_workflow(
    db_path: str, workflow_name: str, project: str, params: dict[str, Any] | None = None,
    intent: str | None = None,
) -> ToolResult:
    from aiflow import daemon as _daemon
    if workflow_name == "auto":
        if not intent:
            intent = "debug_crash"
        profile_path = (params or {}).get("profile")
        if not profile_path:
            return make_failure("start_workflow", errors=[{"type": "env", "message": "auto workflow requires params.profile"}])
        from aiflow.core import workflow_engine
        prof = load_profile(profile_path)
        real_wf = workflow_engine.select_workflow(prof.type, intent)
        if not real_wf:
            return make_failure("start_workflow", errors=[{"type": "env", "message": f"cannot select workflow for type={prof.type}, intent={intent}"}])
        workflow_name = real_wf

    # P1-14：workflow 存在性前置检查（不再异步失败）
    from aiflow.core import workflow_engine as _wf_engine2
    try:
        _resolved = _resolve_workflow(workflow_name)
    except Exception as _we:
        _avail = _wf_engine2.list_workflows()
        _hint = f"available workflows: {', '.join(_avail)}" if _avail else "no workflows found"
        return make_failure(
            "start_workflow",
            errors=[{"type": "workflow", "message": f"cannot load workflow {workflow_name!r}: {_we}"}],
            next_actions=[_hint],
        )
    if _resolved is None:
        _avail = _wf_engine2.list_workflows()
        _hint = f"available workflows: {', '.join(_avail)}" if _avail else "no workflows found"
        return make_failure(
            "start_workflow",
            errors=[{"type": "workflow", "message": f"workflow not found: {workflow_name!r}"}],
            next_actions=[_hint],
        )

    # P1-10：workflow_requires 前置校验（project_type + profile_fields）
    from aiflow.core import workflow_engine as _wf_engine
    try:
        _req = _wf_engine.workflow_requires(workflow_name)
    except _wf_engine.WorkflowError:
        # YAML 不存在/解析失败：无法读 requires，跳过校验（workflow 存在性由后续 _resolve_workflow 报错）
        _req = {}
    if _req:
        _profile_path = (params or {}).get("profile")
        if _profile_path:
            try:
                _prof = load_profile(_profile_path)
            except Exception as _e:
                return make_failure(
                    "start_workflow",
                    errors=[{"type": "env",
                             "message": f"failed to load profile: {_e}"}],
                )
            _allowed_types = _req.get("project_type")
            if _allowed_types and _prof.type not in _allowed_types:
                return make_failure(
                    "start_workflow",
                    errors=[{"type": "env",
                             "message": f"project_type mismatch: {workflow_name} requires {_allowed_types}, got {_prof.type!r}"}],
                )
            _missing = _wf_engine.missing_required_fields(_prof.raw, _req)
            if _missing:
                return make_failure(
                    "start_workflow",
                    errors=[{"type": "env",
                             "message": (
                                 f"profile field missing: {'; '.join(_missing)} "
                                 f"(workflow {workflow_name} requires it)"
                             )}],
                )

    if _daemon.is_daemon_running(db_path):
        r = state.create_task(db_path, workflow_name, project, params)
        if not r.ok:
            return r
        return make_success(
            "start_workflow",
            data={"task_id": r.data["task_id"], "status": "created", "mode": "daemon"},
            task_id=r.data["task_id"],
        )
    r = state.create_task(db_path, workflow_name, project, params)
    if not r.ok:
        return r
    task_id = r.data["task_id"]

    event = threading.Event()
    with _LOCK:
        _CANCEL_EVENTS[task_id] = event

    t = threading.Thread(
        target=_workflow_thread,
        args=(db_path, task_id, event, workflow_name),
        daemon=True,
    )
    with _LOCK:
        _ACTIVE_THREADS[task_id] = t
    t.start()

    return make_success(
        "start_workflow", data={"task_id": task_id, "status": "running"}, task_id=task_id,
    )


def submit_gate(
    db_path: str, task_id: str, gate_id: str, answer: dict[str, Any], scope: str = "once",
) -> ToolResult:
    t = state.get_task(db_path, task_id)
    if not t.ok:
        return t
    if t.data["status"] != "awaiting_input":
        return make_failure(
            "submit_gate",
            errors=[{"type": "unknown",
                     "message": f"task not awaiting input (status={t.data['status']})"}],
            task_id=task_id,
        )

    merged = _load_merged_state(db_path, task_id)
    pending = merged.get("_pending_gate") or {}
    if pending.get("gate_id") != gate_id:
        return make_failure(
            "submit_gate",
            errors=[{"type": "unknown",
                     "message": f"gate_id mismatch: expected {pending.get('gate_id')!r}, got {gate_id!r}"}],
            task_id=task_id,
        )

    gate_type = pending.get("gate_type", "unknown")
    ok, verrs = validate_answer(gate_type, answer)
    if not ok:
        return make_failure(
            "submit_gate",
            errors=[{"type": "invalid_arguments",
                     "message": f"answer schema violation for gate_type={gate_type!r}: {'; '.join(verrs)}"}],
            task_id=task_id,
        )

    merged["gates"][gate_id] = answer
    merged["_pending_gate"] = None

    state.record_decision(
        db_path, task_id, gate_id,
        gate_type=pending.get("gate_type", "unknown"),
        question=pending.get("question", {}),
        answer=answer,
        scope=scope,
    )

    if answer.get("value") == "reject":
        _save_merged_state(db_path, task_id, merged)
        state.update_task(db_path, task_id, status="cancelled", finished=True)
        return make_success(
            "submit_gate", data={"task_id": task_id, "status": "cancelled"}, task_id=task_id,
        )

    _save_merged_state(db_path, task_id, merged)
    from aiflow import daemon as _daemon
    if _daemon.is_daemon_running(db_path):
        state.update_task(db_path, task_id, status="created")
        return make_success(
            "submit_gate",
            data={"task_id": task_id, "status": "created", "mode": "daemon"},
            task_id=task_id,
        )
    state.update_task(db_path, task_id, status="running")

    event = threading.Event()
    with _LOCK:
        _CANCEL_EVENTS[task_id] = event

    t_thread = threading.Thread(
        target=_workflow_thread,
        args=(db_path, task_id, event, t.data["workflow_name"]),
        daemon=True,
    )
    with _LOCK:
        _ACTIVE_THREADS[task_id] = t_thread
    t_thread.start()

    return make_success(
        "submit_gate", data={"task_id": task_id, "status": "running"}, task_id=task_id,
    )


def cancel_task(db_path: str, task_id: str) -> ToolResult:
    with _LOCK:
        event = _CANCEL_EVENTS.get(task_id)
        thread = _ACTIVE_THREADS.get(task_id)

    if event and thread and thread.is_alive():
        event.set()
        return make_success("cancel_task", data={"task_id": task_id}, task_id=task_id)

    t = state.get_task(db_path, task_id)
    if not t.ok:
        return t
    if t.data["status"] in ("running", "awaiting_input"):
        state.update_task(db_path, task_id, status="cancelled", finished=True)
        return make_success("cancel_task", data={"task_id": task_id}, task_id=task_id)

    return make_failure(
        "cancel_task",
        errors=[{"type": "unknown",
                 "message": f"task not running (status={t.data['status']})"}],
        task_id=task_id,
    )
