"""物理证据采集节点：gate 让用户提供图片，调 DS 视觉分析。
位置：aiflow/nodes/physical_nodes.py —— VISION §2 C/D 类（物理世界证据），
      用于"软件证据都对但与实机不符"和"需仪器介入"的场景。
依赖：tools/vision.py、core/state.py、core/workflow_engine.py。
被依赖：engine.discover_nodes()（经 nodes/__init__）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from aiflow.core import state
from aiflow.core.workflow_engine import register_node
from aiflow.tools.vision import analyze_image


def _artifact_dir(db_path: str, task_id: str) -> Path:
    p = Path(db_path).parent / "artifacts" / task_id
    p.mkdir(parents=True, exist_ok=True)
    return p


@register_node("collect_physical")
def node_collect_physical(state_dict: dict[str, Any]) -> dict[str, Any]:
    """gate 让用户提供图片，调 DS 视觉分析，结论进 state。

    gate answer schema:
      {"value": "accept", "image_path": "/path/to/img.png", "question": "波形正常吗？"}
      {"value": "skip"}
    """
    gates = state_dict.get("gates", {}) or {}
    answer = gates.get("g-physical")

    # Qt 链场景：本节点挂在 verify 之后。verify 通过/跳过 → 不需要物理证据；
    # verify 失败但用户放行（accepted_by_human）→ 才触发物理证据 gate（VISION C 类）。
    verify = state_dict.get("verify")
    if verify is not None:
        if verify.get("ok") or verify.get("skipped"):
            return {"collect_physical": {
                "ok": False, "skipped": True,
                "reason": "verify passed or skipped; no physical evidence needed",
            }}
        if not verify.get("accepted_by_human"):
            return {"collect_physical": {
                "ok": False, "skipped": True,
                "reason": "verify not accepted; physical evidence gate deferred",
            }}

    # 无答案：发 gate
    if not answer:
        analyze = state_dict.get("analyze", {}) or {}
        hypothesis = analyze.get("hypothesis", "")
        lines = [
            "软件日志分析不够，需要物理证据。",
            "",
            f"当前假设：{hypothesis or '(无)'}",
            "",
            "请提供一张图片（示波器波形 / 万用表读数 / 逻辑分析仪 / IDE 错误栈截图 /",
            "调试器窗口截图 / 实机照片 / UI 截图 / 串口截图），并附一个具体问题。",
            "",
            "回填格式：",
            '{"value": "accept", "image_path": "/abs/path.png", "question": "你的问题", "image_kind": "oscilloscope", "gap_id": "g-physical"}',
            "image_kind 可选：oscilloscope / multimeter / logic_analyzer / ide_error_stack / debugger_view / hardware_photo / generic",
            '或 {"value": "skip", "gap_id": "g-physical"} 跳过物理证据，继续用软件分析。',
        ]
        return {
            "_gate": {
                "gate_id": "g-physical",
                "gate_type": "gap_answer",
                "question": {
                    "text": "\n".join(lines),
                    "artifact_ref": None,
                    "context_summary": "physical evidence collection",
                },
                "options": [
                    {"value": "accept", "label": "提供图片"},
                    {"value": "skip", "label": "跳过物理证据"},
                ],
            }
        }

    # 有答案：skip 或 accept
    if answer.get("value") == "skip":
        return {"collect_physical": {"ok": False, "skipped": True, "reason": "user skipped"}}

    image_path = (answer.get("image_path") or "").strip()
    question = (answer.get("question") or "请分析这张图片在调试场景下的意义").strip()
    image_kind = (answer.get("image_kind") or "generic").strip() or "generic"
    if not image_path:
        return {"collect_physical": {
            "ok": False, "skipped": True,
            "reason": "value=accept but image_path missing",
        }}

    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    analyze = state_dict.get("analyze", {}) or {}
    context = analyze.get("hypothesis", "")

    r = analyze_image(image_path, question, context=context, image_kind=image_kind)

    # P1-1：LLM 已消耗 token，无论成功失败都累加进 tasks.token_used
    _tokens = int(r.get("tokens_used", 0) or 0)
    if _tokens > 0:
        state.update_task(db_path, task_id, token_used_delta=_tokens)

    if not r["ok"]:
        return {"collect_physical": {
            "ok": False,
            "error": r.get("error", "unknown"),
            "tokens_used": r.get("tokens_used", 0),
        }}

    # 落 artifact：结论 JSON + 原图路径记录
    art_dir = _artifact_dir(db_path, task_id)
    conclusion_path = art_dir / "physical_conclusion.json"
    import json as _json
    conclusion_path.write_text(
        _json.dumps({
            "image_path": image_path,
            "question": question,
            "observation": r["observation"],
            "interpretation": r["interpretation"],
            "evidence_quality": r["evidence_quality"],
            "next_steps": r["next_steps"],
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    state.write_artifact(
        db_path, task_id, node="collect_physical",
        type="physical_evidence", path=str(conclusion_path),
    )

    return {"collect_physical": {
        "ok": True,
        "image_path": image_path,
        "question": question,
        "image_kind": image_kind,
        "observation": r["observation"],
        "interpretation": r["interpretation"],
        "evidence_quality": r["evidence_quality"],
        "next_steps": r["next_steps"],
        "artifact": str(conclusion_path),
        "tokens_used": r.get("tokens_used", 0),
    }}
