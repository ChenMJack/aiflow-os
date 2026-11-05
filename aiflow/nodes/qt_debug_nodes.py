"""qt_debug_crash 专属节点：真 retrieve_context + review_diff gate + 未实现骨架。
位置：aiflow/nodes/qt_debug_nodes.py —— 阶段 9 Qt 深链骨架，复用 debug_crash_nodes 的
      collect_evidence/analyze_crash/verify，本模块只补 qt yaml 独有的 9 个节点。
依赖：cognition/retrieve.py、core/workflow_engine.py、core/state.py。
被依赖：engine.discover_nodes()（经 nodes/__init__）、runner（切片 7 经 engine）。

未实现骨架说明（阶段 9 决策）：骨架节点不挂 gate，只把自身名追加进
state["not_implemented_steps"] 透传，让工作流能跑到 review_diff gate；
gate 与 summarize 展示这些步骤，信息透明。真实现留阶段 10。
"""
from __future__ import annotations

from typing import Any

from aiflow.cognition.retrieve import retrieve_context as _retrieve_tool
from aiflow.core.workflow_engine import register_node

# 骨架节点名（阶段 10 逐个真实现）
_SKELETON_NODES = (
    "locate", "propose_fix", "apply_patch",
    "build_x86", "build_cross", "deploy", "summarize",
)


def _append_not_impl(state_dict: dict[str, Any], name: str) -> list[str]:
    prev = list(state_dict.get("not_implemented_steps", []))
    if name not in prev:
        prev.append(name)
    return prev


def _mk_skeleton(name: str):
    """生成一个透传 not_implemented 的骨架节点函数。"""
    def fn(state_dict: dict[str, Any]) -> dict[str, Any]:
        return {"not_implemented_steps": _append_not_impl(state_dict, name)}
    fn.__name__ = f"node_{name}"
    fn.__doc__ = f"骨架节点：{name}（阶段 10 实现），透传 not_implemented_steps。"
    return fn


# 注册 7 个骨架节点
for _n in _SKELETON_NODES:
    register_node(_n)(_mk_skeleton(_n))


@register_node("retrieve_context")
def node_retrieve_context(state_dict: dict[str, Any]) -> dict[str, Any]:
    """真节点：用 symptom 检索相关代码片段，写入 state['retrieved']。"""
    params = state_dict.get("params", {})
    profile = params.get("profile")
    symptom = params.get("symptom", "")
    if not profile:
        return {"retrieved": {"ok": False, "reason": "no profile in params"}}
    r = _retrieve_tool(profile, symptom, top_k=10)
    if not r.ok:
        return {"retrieved": {"ok": False, "reason": r.raw_tail}}
    return {
        "retrieved": {
            "ok": True,
            "count": r.data["count"],
            "tokens": r.data["tokens"],
            "results": r.data["results"],
        }
    }


@register_node("review_diff")
def node_review_diff(state_dict: dict[str, Any]) -> dict[str, Any]:
    """gate：展示分析假设 + 未实现步骤清单，等人 accept/reject。"""
    if state_dict.get("gates", {}).get("g-review-diff"):
        return {}

    analyze = state_dict.get("analyze", {})
    retrieved = state_dict.get("retrieved", {})
    not_impl = state_dict.get("not_implemented_steps", [])

    text = (
        f"假设：{analyze.get('hypothesis', 'N/A')}\n"
        f"已检索代码片段：{retrieved.get('count', 0)} 个\n"
        f"未实现步骤：{', '.join(not_impl) if not_impl else '(none)'}\n"
        f"接受这个分析结果继续吗？（阶段 9 仅骨架，patch/编译/部署阶段 10 实现）"
    )

    return {
        "_gate": {
            "gate_id": "g-review-diff",
            "gate_type": "review_diff",
            "question": {
                "text": text,
                "artifact_ref": analyze.get("artifact_ref"),
                "context_summary": (
                    f"tokens={analyze.get('tokens_used', 0)}, "
                    f"not_implemented={len(not_impl)}"
                ),
            },
            "options": [
                {"value": "accept", "label": "接受"},
                {"value": "reject", "label": "拒绝并终止"},
            ],
        }
    }
