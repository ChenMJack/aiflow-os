"""Human Gate 协议（契约 §5.4）。

位置：aiflow/core/gate.py —— 人工卡点的数据结构与答案校验。
依赖：aiflow.core.result（make_not_implemented）。
被依赖：阶段 3 图节点、mcp_server.submit_gate。

阶段 0 范围：
  - Gate / GateQuestion / GateOption dataclass 完整定义
  - 6 种 gate_type 的 answer schema 校验（validate_answer）
  - 创建/提交 gate 的行为函数返回 not_implemented，行为阶段 3 补

6 种 gate_type：
  review_diff / conflict_strategy / push_approval
  / gap_answer / hardware_anomaly / workspace_override
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aiflow.core.result import ToolResult, make_not_implemented

GATE_TYPES = frozenset({
    "review_diff",
    "conflict_strategy",
    "push_approval",
    "gap_answer",
    "hardware_anomaly",
    "workspace_override",
})


@dataclass
class GateOption:
    value: str
    label: str


@dataclass
class GateQuestion:
    text: str
    artifact_ref: str | None = None
    context_summary: str | None = None


@dataclass
class Gate:
    gate_id: str
    gate_type: str
    question: GateQuestion
    options: list[GateOption] = field(default_factory=list)
    task_id: str | None = None
    expires_at: str | None = None
    default_on_expire: str = "reject"

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_id": self.gate_id,
            "gate_type": self.gate_type,
            "task_id": self.task_id,
            "question": {
                "text": self.question.text,
                "artifact_ref": self.question.artifact_ref,
                "context_summary": self.question.context_summary,
            },
            "options": [{"value": o.value, "label": o.label} for o in self.options],
            "expires_at": self.expires_at,
            "default_on_expire": self.default_on_expire,
        }


# ---------------------------------------------------------------------------
# answer schema 校验（§5.4）
# ---------------------------------------------------------------------------

_ALLOWED_VALUES: dict[str, frozenset[str]] = {
    "review_diff":       frozenset({"accept", "reject", "edit"}),
    "conflict_strategy": frozenset({"ours", "theirs", "manual", "ai_suggest"}),
    "push_approval":     frozenset({"approve", "reject"}),
    "hardware_anomaly":  frozenset({"continue", "abort"}),
    "workspace_override": frozenset({"allow_once", "deny"}),
}

_REQUIRED_EXTRA_KEYS: dict[str, tuple[str, ...]] = {
    "gap_answer": ("gap_id",),
    "push_approval": ("target_branch",),
    "workspace_override": ("path",),
    "hardware_anomaly": ("note",),
}


def validate_answer(gate_type: str, answer: dict[str, Any]) -> tuple[bool, list[str]]:
    """校验 answer 是否符合该 gate_type 的 schema。返回 (ok, errors)。"""
    errors: list[str] = []
    if gate_type not in GATE_TYPES:
        return False, [f"unknown gate_type: {gate_type}"]
    if not isinstance(answer, dict):
        return False, ["answer must be a dict"]

    if gate_type == "gap_answer":
        if not isinstance(answer.get("value"), str) or not answer["value"]:
            errors.append("gap_answer.value must be a non-empty string")
    else:
        allowed = _ALLOWED_VALUES[gate_type]
        v = answer.get("value")
        if v not in allowed:
            errors.append(f"answer.value must be one of {sorted(allowed)}")

    for k in _REQUIRED_EXTRA_KEYS.get(gate_type, ()):
        if k not in answer:
            errors.append(f"missing required key: {k}")

    return (len(errors) == 0), errors


# ---------------------------------------------------------------------------
# 行为占位（阶段 3 补）
# ---------------------------------------------------------------------------

def create_gate(
    gate_type: str,
    question: GateQuestion,
    options: list[GateOption] | None = None,
    task_id: str | None = None,
) -> ToolResult:
    return make_not_implemented(
        "create_gate",
        message=f"create_gate({gate_type}) — stage 3",
        task_id=task_id,
    )


def submit_gate(
    task_id: str, gate_id: str, answer: dict[str, Any], scope: str = "once"
) -> ToolResult:
    return make_not_implemented(
        "submit_gate",
        message=f"submit_gate({gate_id}, scope={scope}) — stage 3",
        task_id=task_id,
    )
