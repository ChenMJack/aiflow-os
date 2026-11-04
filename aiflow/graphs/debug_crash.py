"""debug_crash 工作流（阶段 3，真实工具版）。

位置：aiflow/graphs/debug_crash.py —— 图节点实现。
依赖：aiflow.tools.telemetry、aiflow.tools.build、aiflow.core.state、aiflow.core.profile。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from aiflow.core import state
from aiflow.core.profile import load_profile
from aiflow.tools.telemetry import service_logs


def _artifact_dir(db_path: str, task_id: str) -> Path:
    """artifact 存储目录：.aiflow/artifacts/<task_id>/"""
    p = Path(db_path).parent / "artifacts" / task_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def node_collect_evidence(state_dict: dict[str, Any]) -> dict[str, Any]:
    """节点 1：采集真实证据（板子日志）。"""
    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    profile_path = state_dict["params"].get("profile")

    if not profile_path:
        raise ValueError("params.profile is required for debug_crash")

    prof = load_profile(profile_path)
    service_name = state_dict["params"].get("service", "ssh")  # 默认拉 ssh 日志做演示

    art_dir = _artifact_dir(db_path, task_id)

    # 真实拉取日志
    r = service_logs(profile_path, service_name, lines=50)
    logs_text = r.data.get("logs", "") if r.ok else f"FAILED: {r.raw_tail}"

    log_path = art_dir / "service_logs.txt"
    log_path.write_text(logs_text, encoding="utf-8")

    # 入库
    state.write_artifact(
        db_path, task_id, node="collect_evidence", type="runtime_log",
        path=str(log_path), size_bytes=len(logs_text.encode("utf-8")),
    )

    return {
        "collect": {
            "service": service_name,
            "log_path": str(log_path),
            "line_count": len(logs_text.splitlines()),
            "tool_ok": r.ok,
        }
    }


def node_review_gate(state_dict: dict[str, Any]) -> dict[str, Any]:
    """节点 2：进入人工审批 gate，把日志路径作为 artifact_ref。"""
    collect = state_dict.get("collect", {})
    log_path = collect.get("log_path", "")

    return {
        "review": {
            "gate_id": "g-review",
            "gate_type": "review_diff",
            "question": {
                "text": f"已采集 {collect.get('line_count', 0)} 行日志，是否继续？",
                "artifact_ref": log_path,
                "context_summary": f"service={collect.get('service')}, tool_ok={collect.get('tool_ok')}",
            },
            "options": [
                {"value": "accept", "label": "继续"},
                {"value": "reject", "label": "终止"},
            ],
        }
    }


def node_verify(state_dict: dict[str, Any]) -> dict[str, Any]:
    """节点 3：验证与总结。"""
    return {
        "verify": {
            "ok": True,
            "summary": f"任务 {state_dict['task_id']} 已完成 debug_crash 流程",
        }
    }
