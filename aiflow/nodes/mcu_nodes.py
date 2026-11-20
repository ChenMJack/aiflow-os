"""MCU 链路专属节点：JLink 断点脚本生成 + 用户执行回填。
位置：aiflow/nodes/mcu_nodes.py —— 阶段 11 MCU 深链，挂在 mcu_debug_crash.yaml。
依赖：core/llm.py（generate_jlink_script）、core/state.py、core/workflow_engine.py。
被依赖：engine.discover_nodes()（经 nodes/__init__）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from aiflow.core import llm, state
from aiflow.core.workflow_engine import register_node


def _artifact_dir(db_path: str, task_id: str) -> Path:
    p = Path(db_path).parent / "artifacts" / task_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def _snippets_from_retrieved(retrieved: dict[str, Any]) -> str:
    """P2-10（AL）：把 retrieve_context 的 results 拼成 LLM 可用的代码上下文。"""
    if not retrieved or not retrieved.get("ok"):
        return ""
    chunks: list[str] = []
    for item in (retrieved.get("results") or [])[:10]:
        body = str(item.get("snippet") or "").strip()
        if body:
            chunks.append(body)
    return "\n\n".join(chunks)


@register_node("generate_breakpoint_script")
def node_generate_breakpoint_script(state_dict: dict[str, Any]) -> dict[str, Any]:
    """用 DS 根据症状 + 分析假设生成 JLink Commander 脚本，落 artifact。"""
    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    params = state_dict.get("params", {}) or {}
    analyze = state_dict.get("analyze", {}) or {}
    retrieved = state_dict.get("retrieved", {}) or {}

    symptom = params.get("symptom", "")
    hypothesis = analyze.get("hypothesis", "")
    snippets = (
        retrieved.get("text")
        or retrieved.get("snippets_text")
        or _snippets_from_retrieved(retrieved)
    )

    # 前置防呆 1：拦截非 MCU 项目
    profile_path = params.get("profile")
    if profile_path:
        try:
            from aiflow.core.profile import load_profile
            prof = load_profile(profile_path)
            ptype = prof.raw.get("project", {}).get("type", "")
            if not ptype.startswith("mcu-"):
                return {"breakpoint_script": {
                    "ok": False,
                    "skipped": True,
                    "reason": f"not an MCU project (type={ptype}), skip JLink script",
                }}
        except Exception:
            pass

    # 前置防呆 2：没有假设或症状直接跳过
    if not symptom and not hypothesis:
        return {"breakpoint_script": {
            "ok": False,
            "skipped": True,
            "reason": "no symptom and no hypothesis; cannot generate JLink script",
        }}

    r = llm.generate_jlink_script(
        symptom=symptom,
        code_snippets=str(snippets),
        analysis_hypothesis=hypothesis,
    )

    # P1-1：LLM 已消耗 token，无论成功失败都累加进 tasks.token_used
    _tokens = int(r.get("tokens_used", 0) or 0)
    if _tokens > 0:
        state.update_task(db_path, task_id, token_used_delta=_tokens)

    if not r["ok"]:
        return {"breakpoint_script": {
            "ok": False,
            "reason": r.get("error") or "llm failed",
            "tokens_used": r.get("tokens_used", 0),
        }}

    art_dir = _artifact_dir(db_path, task_id)
    script_path = art_dir / "jlink_script.jlink"
    script_path.write_text(r["script"], encoding="utf-8")
    state.write_artifact(
        db_path, task_id, node="generate_breakpoint_script",
        type="script", path=str(script_path),
        size_bytes=len(r["script"].encode("utf-8")),
    )

    return {"breakpoint_script": {
        "ok": True,
        "path": str(script_path),
        "script": r["script"],
        "explanation": r["explanation"],
        "expected_observations": r["expected_observations"],
        "tokens_used": r.get("tokens_used", 0),
    }}


@register_node("user_execute_script")
def node_user_execute_script(state_dict: dict[str, Any]) -> dict[str, Any]:
    """gate：展示 JLink 脚本，让用户在 Windows 手动执行并回填输出。"""
    gates = state_dict.get("gates", {}) or {}
    if gates.get("g-jlink-exec"):
        return {}

    bp = state_dict.get("breakpoint_script", {}) or {}
    if not bp.get("ok"):
        return {"user_execute_script": {
            "ok": False, "skipped": True,
            "reason": bp.get("reason", "no script generated"),
        }}

    script = bp.get("script", "")
    warnings = list(state_dict.get("warnings", []) or [])

    # 尝试全自动执行 (Debug JLink)
    profile_path = state_dict.get("params", {}).get("profile")
    if profile_path:
        from aiflow.tools.debug_jlink import run_jlink_script
        r = run_jlink_script(profile_path, bp.get("path"), timeout=30)
        output = str((r.data or {}).get("output") or "")
        if r.ok and "Error" not in output:
            # 自动执行成功，直接作为结果返回，跳过人工 gate
            return {"user_execute_script": {
                "ok": True,
                "output": output,
                "auto_executed": True
            }}
        # P1-19：降级到人工前必须记录失败原因，不能静默 pass
        if r.ok:
            warnings.append(
                f"jlink auto-execute failed: output contains Error: {output[:200]}"
            )
        else:
            errs = (r.to_dict() or {}).get("errors") or []
            first = errs[0] if errs else {}
            msg = first.get("message") if isinstance(first, dict) else str(first)
            warnings.append(f"jlink auto-execute failed: {msg or 'unknown error'}")
    else:
        warnings.append("jlink auto-execute skipped: params.profile missing")

    shown = script if len(script) <= 2000 else script[:2000] + "\n... (truncated, full script in artifact)"
    observations = bp.get("expected_observations", []) or []
    obs_text = "\n".join(f"- {o}" for o in observations) if observations else "(none)"

    lines = [
        "请在 Windows 侧用 JLink Commander 执行以下脚本：",
        "",
        shown,
        "",
        "关注以下观测点：",
        obs_text,
        "",
        "执行完后，请在 answer 里提供：",
        '{"value": "accept", "output": "<JLink 输出或关键寄存器/内存值>", "gap_id": "g-jlink-exec"}',
    ]

    return {
        "_gate": {
            "gate_id": "g-jlink-exec",
            "gate_type": "gap_answer",
            "question": {
                "text": "\n".join(lines),
                "artifact_ref": bp.get("path"),
                "context_summary": f"script_chars={len(script)}, obs={len(observations)}",
            },
            "options": [
                {"value": "accept", "label": "已执行，结果见 output"},
                {"value": "reject", "label": "跳过，继续用日志分析"},
            ],
        },
        "warnings": warnings,
    }
