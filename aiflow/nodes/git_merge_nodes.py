"""git_merge 工作流（阶段 4，冲突闭环）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aiflow.tools import git as git_tools
from aiflow.core.workflow_engine import register_node


@register_node("preflight")
def node_preflight(state_dict: dict[str, Any]) -> dict[str, Any]:
    profile = state_dict["params"].get("profile")
    if not profile:
        raise ValueError("git_merge requires params.profile")
    r = git_tools.git_status(profile)
    if not r.ok:
        raise RuntimeError(f"git status failed: {r.errors}")
    return {"preflight": {"dirty": r.data["dirty"], "count": r.data["count"]}}


@register_node("conflict_detect")
def node_conflict_detect(state_dict: dict[str, Any]) -> dict[str, Any]:
    profile = state_dict["params"]["profile"]
    r = git_tools.git_list_conflicts(profile)
    if not r.ok:
        raise RuntimeError(f"git list conflicts failed: {r.errors}")
    files = r.data["files"]
    return {"conflicts": {"count": len(files), "files": files}}


@register_node("conflict_summary")
def node_conflict_summary(state_dict: dict[str, Any]) -> dict[str, Any]:
    files = state_dict.get("conflicts", {}).get("files", [])
    if not files:
        return {}

    profile = state_dict["params"]["profile"]
    from aiflow.core.profile import load_profile
    prof = load_profile(profile)

    snippets: list[dict[str, Any]] = []
    for f in files[:5]:
        p = prof.root / f
        if not p.exists():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        conflict_lines = [
            line for line in text.splitlines()
            if line.startswith("<<<<<<<") or line.startswith("=======") or line.startswith(">>>>>>>")
        ][:20]
        snippets.append({"file": f, "conflict_markers": conflict_lines, "size": len(text)})

    summary = {
        "file_count": len(files),
        "files": snippets,
        "hint": "Use 'ours' to keep current branch, 'theirs' to take incoming, 'manual' for hand edit.",
    }
    return {"conflict_summary": summary}


@register_node("strategy_gate")
def node_strategy_gate(state_dict: dict[str, Any]) -> dict[str, Any]:
    if state_dict.get("gates", {}).get("g-strategy"):
        return {}
    conflicts = state_dict.get("conflicts", {})
    if conflicts.get("count", 0) == 0:
        return {}

    summary = state_dict.get("conflict_summary", {})
    return {
        "_gate": {
            "gate_id": "g-strategy",
            "gate_type": "conflict_strategy",
            "question": {
                "text": f"检测到 {conflicts['count']} 个冲突文件。请选择处理策略：",
                "context_summary": json.dumps(
                    {"file_count": summary.get("file_count", 0),
                     "files": [s["file"] for s in summary.get("files", [])]},
                    ensure_ascii=False,
                ),
                "artifact_ref": None,
            },
            "options": [
                {"value": "ours", "label": "全用当前分支"},
                {"value": "theirs", "label": "全用对方分支"},
                {"value": "ai_suggest", "label": "看 AI 建议"},
                {"value": "manual", "label": "我手动改"},
            ],
        }
    }


@register_node("apply_strategy")
def node_apply_strategy(state_dict: dict[str, Any]) -> dict[str, Any]:
    conflicts = state_dict.get("conflicts", {})
    if conflicts.get("count", 0) == 0:
        return {"applied": {"count": 0}}

    answer = state_dict.get("gates", {}).get("g-strategy", {})
    strategy = answer.get("value", "manual")

    if strategy in ("manual", "ai_suggest"):
        return {"applied": {"count": 0, "manual": True, "strategy": strategy}}

    profile = state_dict["params"]["profile"]
    results = []
    for f in conflicts["files"]:
        r = git_tools.git_apply_strategy(profile, f, strategy)
        results.append({
            "file": f, "ok": r.ok,
            "error": r.errors[0].message if not r.ok else None,
        })
    return {"applied": {"count": len(results), "results": results, "strategy": strategy}}


@register_node("verify_clean")
def node_verify_clean(state_dict: dict[str, Any]) -> dict[str, Any]:
    applied = state_dict.get("applied", {})
    if applied.get("manual"):
        return {"verify": {"ok": False, "reason": "manual edit pending"}}

    profile = state_dict["params"]["profile"]
    r = git_tools.git_list_conflicts(profile)
    if not r.ok:
        return {"verify": {"ok": False, "error": str(r.errors)}}
    remaining = r.data["files"]
    return {"verify": {"ok": len(remaining) == 0, "remaining": remaining}}


@register_node("push_gate")
def node_push_gate(state_dict: dict[str, Any]) -> dict[str, Any]:
    if state_dict.get("gates", {}).get("g-push"):
        return {}
    applied = state_dict.get("applied", {})
    if applied.get("count", 0) == 0:
        return {}
    verify = state_dict.get("verify", {})
    if not verify.get("ok", False):
        return {}

    branch = state_dict["params"].get("target_branch", "")
    return {
        "_gate": {
            "gate_id": "g-push",
            "gate_type": "push_approval",
            "question": {
                "text": f"冲突已解决。是否 push 到 {branch or 'current branch'}？",
                "context_summary": f"verify_ok={verify.get('ok')}",
                "artifact_ref": None,
            },
            "options": [
                {"value": "approve", "label": "Push"},
                {"value": "reject", "label": "不 push"},
            ],
        }
    }


@register_node("push")
def node_push(state_dict: dict[str, Any]) -> dict[str, Any]:
    verify = state_dict.get("verify", {})
    if not verify.get("ok", False):
        return {"push": {"skipped": True, "reason": "verify failed or manual edit pending"}}
    applied = state_dict.get("applied", {})
    if applied.get("count", 0) == 0:
        return {"push": {"skipped": True, "reason": "no conflicts applied"}}
    answer = state_dict.get("gates", {}).get("g-push", {})
    if answer.get("value") != "approve":
        return {"push": {"skipped": True, "reason": "user rejected push"}}

    profile = state_dict["params"]["profile"]
    branch = state_dict["params"].get("target_branch", "")
    r = git_tools.git_push(profile, branch=branch)
    return {
        "push": {
            "ok": r.ok,
            "branch": branch,
            "error": r.errors[0].message if not r.ok else None,
            "policy": r.policy_decision.to_dict() if r.policy_decision else None,
        }
    }
