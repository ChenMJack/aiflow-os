"""异步任务执行器（契约 §6.3 / §8 阶段 3）。

位置：aiflow/core/runner.py —— 后台线程调度与任务生命周期管理。
依赖：aiflow.core.state (SQLite)、aiflow.graphs.*。
被依赖：cli.py、mcp_server.py。
"""
from __future__ import annotations

import threading
from typing import Any, Callable

from aiflow.core import state
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.graphs import debug_crash

_LOCK = threading.Lock()
_CANCEL_EVENTS: dict[str, threading.Event] = {}
_ACTIVE_THREADS: dict[str, threading.Thread] = {}

# workflow 注册表
# 结构：{workflow_name: {"collect": fn, "gate": fn, "verify": fn}}
_WORKFLOWS: dict[str, dict[str, Callable[[dict], dict]]] = {
    "debug_crash": {
        "collect": debug_crash.node_collect_evidence,
        "gate": debug_crash.node_review_gate,
        "verify": debug_crash.node_verify,
    },
}


def _cleanup(task_id: str) -> None:
    with _LOCK:
        _CANCEL_EVENTS.pop(task_id, None)
        _ACTIVE_THREADS.pop(task_id, None)


def _load_merged_state(db_path: str, task_id: str) -> dict[str, Any]:
    t = state.get_task(db_path, task_id)
    if not t.ok:
        raise RuntimeError(f"task {task_id} not found")
    merged = dict(t.data["state"])
    merged["db_path"] = db_path
    merged["task_id"] = task_id
    merged["params"] = t.data["params"]
    return merged


def _save_merged_state(db_path: str, task_id: str, merged: dict[str, Any]) -> dict[str, Any]:
    # 只持久化业务数据，不持久化 db_path / task_id / params 这些运行时注入
    persisted = {k: v for k, v in merged.items() if k not in ("db_path", "task_id", "params")}
    state.update_task(db_path, task_id, state=persisted)
    return merged


def _run_node(fn: Callable[[dict], dict], db_path: str, task_id: str, node_name: str) -> dict[str, Any]:
    state.update_task(db_path, task_id, status="running", current_node=node_name)
    merged = _load_merged_state(db_path, task_id)
    delta = fn(merged)
    if not isinstance(delta, dict):
        raise TypeError(f"node {node_name} must return dict, got {type(delta)}")
    merged.update(delta)
    _save_merged_state(db_path, task_id, merged)
    return merged


def _workflow_thread(db_path: str, task_id: str, event: threading.Event, start_node: str, workflow_name: str) -> None:
    try:
        wf = _WORKFLOWS.get(workflow_name)
        if not wf:
            # 未知 workflow：保留旧的 mock 行为
            if start_node == "collect":
                if event.wait(0.5):
                    state.update_task(db_path, task_id, status="cancelled", finished=True)
                    return
                state.update_task(db_path, task_id, status="awaiting_input", current_node="review")
            elif start_node == "verify":
                if event.wait(0.5):
                    state.update_task(db_path, task_id, status="cancelled", finished=True)
                    return
                state.update_task(db_path, task_id, status="succeeded", current_node="done", finished=True)
            return

        if start_node == "collect":
            _run_node(wf["collect"], db_path, task_id, "collect_evidence")
            if event.is_set():
                state.update_task(db_path, task_id, status="cancelled", finished=True)
                return
            _run_node(wf["gate"], db_path, task_id, "review_gate")
            state.update_task(db_path, task_id, status="awaiting_input", current_node="review")
        elif start_node == "verify":
            merged = _load_merged_state(db_path, task_id)
            # 读取 gate 决策（真实状态：在 submit_gate 里已记录 decisions）
            _run_node(wf["verify"], db_path, task_id, "verify")
            state.update_task(db_path, task_id, status="succeeded", current_node="done", finished=True)
    except Exception as e:
        state.update_task(db_path, task_id, status="failed", current_node=f"error:{type(e).__name__}", finished=True)
    finally:
        _cleanup(task_id)


def start_workflow(db_path: str, workflow_name: str, project: str, params: dict[str, Any] | None = None) -> ToolResult:
    r = state.create_task(db_path, workflow_name, project, params)
    if not r.ok:
        return r
    task_id = r.data["task_id"]

    event = threading.Event()
    with _LOCK:
        _CANCEL_EVENTS[task_id] = event

    t = threading.Thread(
        target=_workflow_thread,
        args=(db_path, task_id, event, "collect", workflow_name),
        daemon=True,
    )
    with _LOCK:
        _ACTIVE_THREADS[task_id] = t
    t.start()

    return make_success("start_workflow", data={"task_id": task_id, "status": "running"}, task_id=task_id)


def submit_gate(db_path: str, task_id: str, gate_id: str, answer: dict[str, Any], scope: str = "once") -> ToolResult:
    t = state.get_task(db_path, task_id)
    if not t.ok:
        return t
    if t.data["status"] != "awaiting_input":
        return make_failure(
            "submit_gate",
            errors=[{"type": "unknown", "message": f"task not awaiting input (status={t.data['status']})"}],
            task_id=task_id,
        )

    state.record_decision(db_path, task_id, gate_id, gate_type="review_diff", question={"text": "gate"}, answer=answer, scope=scope)

    if answer.get("value") == "reject":
        state.update_task(db_path, task_id, status="cancelled", finished=True)
        return make_success("submit_gate", data={"task_id": task_id, "status": "cancelled"}, task_id=task_id)

    event = threading.Event()
    with _LOCK:
        _CANCEL_EVENTS[task_id] = event

    t_thread = threading.Thread(
        target=_workflow_thread,
        args=(db_path, task_id, event, "verify", t.data["workflow_name"]),
        daemon=True,
    )
    with _LOCK:
        _ACTIVE_THREADS[task_id] = t_thread
    t_thread.start()

    return make_success("submit_gate", data={"task_id": task_id, "status": "running"}, task_id=task_id)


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

    return make_failure("cancel_task", errors=[{"type": "unknown", "message": f"task not running (status={t.data['status']})"}], task_id=task_id)
