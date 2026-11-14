"""qt_debug_crash 专属节点：真 retrieve_context / apply_patch + review_diff gate + 未实现骨架。
位置：aiflow/nodes/qt_debug_nodes.py —— 阶段 9-10 Qt 深链，复用 debug_crash_nodes 的
      collect_evidence/analyze_crash/verify，本模块补 qt yaml 独有的节点。
依赖：cognition/retrieve.py、core/policy.py、core/profile.py、core/state.py、core/workflow_engine.py。
被依赖：engine.discover_nodes()（经 nodes/__init__）、runner（经 engine）。

已全部真实现：retrieve_context（阶段 9）、apply_patch（10a）、build_x86/build_cross（10b）、
propose_fix（10d）、deploy、summarize、locate（二次检索）。
骨架节点不挂 gate，只把名字追加进 state["not_implemented_steps"] 透传，让工作流能跑到 gate。
"""
from __future__ import annotations

import hashlib
import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.cognition.retrieve import retrieve_context as _retrieve_tool
from aiflow.core import llm, policy, state
from aiflow.core.text_patch import apply_unified_diff
from aiflow.core.profile import load_profile
from aiflow.core.workflow_engine import register_node
from aiflow.tools.build import build as _build_tool
from aiflow.tools.deploy import deploy as _deploy_tool

# 骨架节点名（阶段 10 逐个真实现；apply_patch 已实现，从此表移除）
_SKELETON_NODES: tuple[str, ...] = ()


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


# 注册 6 个骨架节点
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


def _file_digest(path: Path) -> str:
    """文件 sha256；不存在返回空串。用于 no-op patch 检测。"""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _parse_patch_paths(patch: str) -> list[str]:
    """从 unified diff 提取目标文件路径（+++ b/<path> 行），保序去重。"""
    paths: list[str] = []
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            p = line[6:].strip()
            if p and p != "/dev/null" and p not in paths:
                paths.append(p)
    return paths


def _backup_files(root: Path, paths: list[str], backup_dir: Path) -> list[dict]:
    """把 paths 里每个文件的当前内容备份到 backup_dir；记录原本是否存在。

    覆盖 git / 非 git 项目：与版本控制无关，纯文件内容快照。
    返回 [{path, existed}]，供回退时恢复（存在→拷回，不存在→删除）。
    """
    manifest: list[dict] = []
    for rel in paths:
        src_file = root / rel
        existed = src_file.is_file()
        manifest.append({"path": rel, "existed": existed})
        if existed:
            dst = backup_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src_file.read_bytes())
    return manifest


@register_node("apply_patch")
def node_apply_patch(state_dict: dict[str, Any]) -> dict[str, Any]:
    """真节点：把 state['patch']（unified diff）应用到项目。

    流程：解析路径 → 逐路径 workspace 检查（越界 deny 不动文件）→
          写 artifact → 备份原文件 → git apply --recount --check 预验 → git apply --recount 真应用。
    --recount：LLM 生成的 patch 行号常不准，按上下文重新计算（端到端真机发现）。
    不自动 commit：verify 失败会回 propose_fix，_apply_retry 根据 applied_patch.side_effects_started
    判断是否需要恢复备份（P0-3：失败路径也携带补偿信息，成功/失败都标 side_effects_started）。
    """
    t0 = time.monotonic()
    patch = state_dict.get("patch", "")
    if not patch:
        return {"applied_patch": {"ok": False, "reason": "no patch in state",
                                   "side_effects_started": False}}

    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"applied_patch": {"ok": False, "reason": "no profile in params",
                                   "side_effects_started": False}}

    try:
        prof = load_profile(profile_path)
    except ValueError as e:
        return {"applied_patch": {"ok": False, "reason": f"profile load failed: {e}",
                                   "side_effects_started": False}}

    root = prof.root
    paths = _parse_patch_paths(patch)
    if not paths:
        return {"applied_patch": {"ok": False, "reason": "no file paths in patch (+++ b/ missing)",
                                   "side_effects_started": False}}

    # workspace 越界检查：readonly 直接拒，write_paths 外按 allow_modify_outside 走 ask/deny
    ws = policy.WorkspacePolicy(
        write_paths=prof.workspace.write_paths,
        readonly_paths=prof.workspace.readonly_paths,
        allow_modify_outside_write_paths=prof.workspace.allow_modify_outside_write_paths,
    )
    for p in paths:
        abs_path = str((root / p).resolve())
        decision = policy.check_workspace(abs_path, ws)
        if decision is not None and decision.action == "deny":
            return {"applied_patch": {
                "ok": False,
                "reason": f"workspace denied: {p}: {decision.reason}",
                "denied_path": p,
                "side_effects_started": False,
            }}

    # no-op 检测基线：记录 patch 涉及文件当前内容摘要
    pre_digests = {p: _file_digest(root / p) for p in paths}

    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    art_dir = Path(db_path).resolve().parent / "artifacts" / task_id
    art_dir.mkdir(parents=True, exist_ok=True)

    # 应用前备份原文件内容（回退时恢复；git/none 通用，端到端真机发现回退需还原脏文件）
    # 备份必须早于任何可能改文件的操作（git apply 真应用、python fallback 逐文件写）
    backup_dir = art_dir / "backup"
    backup_manifest = _backup_files(root, paths, backup_dir)
    patch_path = art_dir / "applied.patch"
    patch_path.write_text(patch, encoding="utf-8")
    state.write_artifact(
        db_path, task_id, node="apply_patch", type="patch",
        path=str(patch_path), size_bytes=len(patch.encode("utf-8")),
    )

    # 备份完成后，失败路径统一携带补偿信息（P0-3）。
    # started: 该失败点是否可能已改文件（决定 _restore_applied_backup 是否执行）。
    # retry: 是否触发 _retry_from=propose_fix。
    def _fail(reason: str, *, started: bool, retry: bool = False, **extra: Any) -> dict[str, Any]:
        ap = {
            "ok": False,
            "reason": reason,
            "side_effects_started": started,
            "backup_dir": str(backup_dir),
            "backup_manifest": backup_manifest,
            "artifact": str(patch_path),
        }
        ap.update(extra)
        out: dict[str, Any] = {"applied_patch": ap}
        if retry:
            out["_retry_from"] = "propose_fix"
            out["_retry_kind"] = "apply"  # P0-7：apply_patch 失败独立计数
            out["max_retries"] = int(params.get("build_max_retries", 3))
        return out

    # 判断是否走 Git
    use_git = (root / ".git").exists()

    if use_git:
        # git apply --check 预验（不通过就不动文件）
        try:
            chk = subprocess.run(
                ["git", "apply", "--recount", "--check", str(patch_path)],
                cwd=str(root), capture_output=True, text=True, timeout=60,
            )
        except subprocess.TimeoutExpired:
            return _fail("git apply --check timed out", started=False)
        if chk.returncode != 0:
            return _fail(f"git apply --check failed: {chk.stderr.strip()[:500]}",
                         started=False, retry=True)

        # 真应用
        try:
            ap = subprocess.run(
                ["git", "apply", "--recount", str(patch_path)],
                cwd=str(root), capture_output=True, text=True, timeout=60,
            )
        except subprocess.TimeoutExpired:
            return _fail("git apply timed out", started=True)
        if ap.returncode != 0:
            return _fail(f"git apply failed: {ap.stderr.strip()[:500]}",
                         started=True, retry=True)
    else:
        # 非 Git 环境，使用纯 Python 降级应用
        ok, msg = apply_unified_diff(patch, root)
        if not ok:
            return _fail(f"python patch apply failed: {msg}",
                         started=True, retry=True)

    # no-op 检测：patch 应用后文件内容无变化 = 假修复，拒收（端到端真机发现）
    changed = [p for p in paths if _file_digest(root / p) != pre_digests.get(p)]
    if not changed:
        return _fail("patch is a no-op: applied but no file content changed",
                     started=True, retry=True, files=paths)

    return {"applied_patch": {
        "ok": True,
        "side_effects_started": True,
        "files": paths,
        "changed_files": changed,
        "backup_dir": str(backup_dir),
        "backup_manifest": backup_manifest,
        "artifact": str(patch_path),
        "duration_ms": int((time.monotonic() - t0) * 1000),
    }}

def _run_native_build(prof: Any, timeout: int = 600) -> dict[str, Any]:
    """跑 profile.build.native（可选）：steps 或 command；未配置返回 skipped。"""
    native = (prof.raw.get("build") or {}).get("native") or {}
    steps = native.get("steps") or []
    command = native.get("command")
    if not steps and not command:
        return {"ok": False, "skipped": True,
                "reason": "no build.native in profile (optional); x86 native build skipped"}
    root = str(prof.root)
    if steps:
        for step in steps:
            argv = step.get("argv") if isinstance(step, dict) else None
            if not argv:
                return {"ok": False, "reason": f"invalid native step: {step!r}"}
            try:
                pr = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return {"ok": False, "reason": f"native step timed out: {argv}"}
            if pr.returncode != 0:
                tail = ((pr.stdout or "") + (pr.stderr or ""))[-2000:]
                return {"ok": False, "exit_code": pr.returncode, "reason": tail}
        return {"ok": True, "steps": len(steps)}
    # command 模式：先过 policy（与 cmake adapter 一致）
    ctx = policy.ActionContext(action="build", command=command)
    if policy.check(ctx).action == "deny":
        return {"ok": False, "reason": "policy denied native build command"}
    try:
        pr = subprocess.run(command, cwd=root, shell=True, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "reason": "native command timed out"}
    if pr.returncode != 0:
        return {"ok": False, "exit_code": pr.returncode,
                "reason": ((pr.stdout or "") + (pr.stderr or ""))[-2000:]}
    return {"ok": True, "command": command}


@register_node("build_x86")
def node_build_x86(state_dict: dict[str, Any]) -> dict[str, Any]:
    """本地 x86 构建（可选 build.native）；未配置 skipped 透传，配置了失败则抛异常。"""
    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"build_x86": {"ok": False, "skipped": True, "reason": "no profile in params"}}
    try:
        prof = load_profile(profile_path)
    except ValueError as e:
        return {"build_x86": {"ok": False, "reason": f"profile load failed: {e}"}}
    res = _run_native_build(prof, timeout=int(params.get("build_timeout", 600)))
    if res.get("ok") or res.get("skipped"):
        return {"build_x86": res}
    raise RuntimeError(f"build_x86 failed: {res.get('reason', '')[:500]}")


@register_node("build_cross")
def node_build_cross(state_dict: dict[str, Any]) -> dict[str, Any]:
    """交叉编译：复用 build dispatcher（profile.build 已配 toolchain）。失败抛异常，防止部署坏构建。"""
    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"build_cross": {"ok": False, "skipped": True, "reason": "no profile in params"}}
    r = _build_tool(profile_path, timeout=int(params.get("build_timeout", 600)))
    if not r.ok:
        tail = (r.raw_tail or "")[-2000:]
        msgs = [e.get("message", "") for e in r.to_dict().get("errors", [])][:5]
        detail = str(msgs or tail[:300])
        # 编译失败回退到 propose_fix 重新生成 patch（最多 3 次，架构 §6.1）；
        # 超限由 runner 抛 RuntimeError -> 任务 failed。不静默继续部署坏构建。
        return {
            "_retry_from": "propose_fix",
            "_retry_kind": "build",  # P0-7：build 失败独立计数
            "max_retries": int(params.get("build_max_retries", 3)),
            "build_cross": {"ok": False, "reason": f"build failed: {detail}"},
        }
    return {"build_cross": {
        "ok": True,
        "exit_code": r.exit_code,
        "artifact": (r.data or {}).get("artifact"),
    }}


@register_node("propose_fix")
def node_propose_fix(state_dict: dict[str, Any]) -> dict[str, Any]:
    """真节点：症状 + 分析假设 + 已检索代码 → 调 DS 生成 unified diff。

    无 profile → skipped；DS 失败/无合法 diff → 抛异常（防止带未修复代码去 build/deploy）。
    patch 写入 state["patch"]，供 apply_patch 应用（review_diff 展示 patch 留下一轮）。
    """
    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"propose_fix": {"ok": False, "skipped": True, "reason": "no profile in params"}}

    symptom = params.get("symptom", "")
    analyze = state_dict.get("analyze", {}) or {}
    hypothesis = analyze.get("hypothesis", "")
    # snippets 合并两轮检索：首轮 symptom 检索 + locate 的二次检索（llm_causes），按 file:line 去重。
    # 中文 symptom 首轮检索会失败，此时 locate 的英文 causes 检索结果是唯一来源。
    snippets: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for src_key in ("retrieved", "located"):
        block = state_dict.get(src_key, {}) or {}
        if not block.get("ok"):
            continue
        for s in block.get("results", []):
            key = (str(s.get("file", "")), int(s.get("line", 0)))
            if key in seen:
                continue
            seen.add(key)
            snippets.append(s)

    r = llm.propose_fix(symptom, hypothesis, snippets)
    tokens = int(r.get("tokens_used", 0) or 0)

    db_path = state_dict.get("db_path")
    task_id = state_dict.get("task_id")
    if tokens > 0 and db_path and task_id:
        state.update_task(db_path, task_id, token_used_delta=tokens)

    if not r.get("ok"):
        raise RuntimeError(f"propose_fix failed: {r.get('error', 'unknown')}")
    patch = r.get("patch", "")
    if not patch:
        raise RuntimeError("propose_fix produced empty patch")

    patch_path = None
    if db_path and task_id:
        art_dir = Path(db_path).resolve().parent / "artifacts" / task_id
        art_dir.mkdir(parents=True, exist_ok=True)
        patch_path = art_dir / "proposed.patch"
        patch_path.write_text(patch, encoding="utf-8")
        state.write_artifact(
            db_path, task_id, node="propose_fix", type="patch",
            path=str(patch_path), size_bytes=len(patch.encode("utf-8")),
        )

    return {
        "patch": patch,
        "propose_fix": {
            "ok": True,
            "model": r.get("model"),
            "tokens_used": tokens,
            "artifact": str(patch_path) if patch_path else None,
        },
    }


@register_node("deploy")
def node_deploy(state_dict: dict[str, Any]) -> dict[str, Any]:
    """部署/烧写：复用 deploy dispatcher。rebuild=False（工作流前面已 build_cross）。

    无 profile → skipped；deploy 失败 → 抛异常（不假装成功，与 build_cross 同哲学）。
    """
    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"deploy": {"ok": False, "skipped": True, "reason": "no profile in params"}}

    # 优先用 build_cross 产出的 artifact（真实链路：build 产出 → deploy 消费）
    bc = state_dict.get("build_cross", {}) or {}
    artifact = bc.get("artifact")
    r = _deploy_tool(
        profile_path, rebuild=False,
        timeout=int(params.get("deploy_timeout", 600)),
        artifact=artifact,
    )
    if not r.ok:
        tail = (r.raw_tail or "")[-2000:]
        msgs = [e.get("message", "") for e in r.to_dict().get("errors", [])][:5]
        raise RuntimeError(f"deploy failed: {msgs or tail[:300]}")
    return {"deploy": {
        "ok": True,
        "exit_code": r.exit_code,
        "remote_path": (r.data or {}).get("remote_path"),
        "completed_at": (r.data or {}).get("completed_at"),
    }}


@register_node("summarize")
def node_summarize(state_dict: dict[str, Any]) -> dict[str, Any]:
    """汇总：读 artifact + decisions 生成 summary.md（不调 DS、不改代码）。

    注：节点执行时任务仍 running，写出的 summary status=running；
        runner 成功后自动再写一次（status=succeeded）覆盖同文件，内容一致无害。
    """
    db_path = state_dict.get("db_path")
    task_id = state_dict.get("task_id")
    if not db_path or not task_id:
        return {"summarize": {"ok": False, "reason": "no db_path/task_id"}}

    from aiflow.core import summary as summary_mod
    info = summary_mod.write_summary_artifact(db_path, task_id)
    if not info:
        return {"summarize": {"ok": False, "reason": "summary generation failed"}}

    return {"summarize": {"ok": True, "artifact": info["path"], "bytes": info["bytes"]}}


@register_node("locate")
def node_locate(state_dict: dict[str, Any]) -> dict[str, Any]:
    """二次定位：用 analyze.llm_causes（可疑原因）再检索一轮，与首轮 symptom 检索互补。

    无 profile / 无可疑原因 → skipped；检索失败（如原因为纯中文）→ ok=False 但不阻塞，
    首轮 retrieved 结果仍在，propose_fix 照用。不花 token。
    """
    params = state_dict.get("params", {})
    profile_path = params.get("profile")
    if not profile_path:
        return {"located": {"ok": False, "skipped": True, "reason": "no profile in params"}}

    analyze = state_dict.get("analyze", {}) or {}
    causes = analyze.get("llm_causes") or []
    query = " ".join(str(c) for c in causes if c).strip()
    if not query:
        return {"located": {"ok": False, "skipped": True, "reason": "no llm_causes to locate"}}

    r = _retrieve_tool(profile_path, query, top_k=5)
    if not r.ok:
        return {"located": {"ok": False, "reason": r.raw_tail, "query": query}}

    return {
        "located": {
            "ok": True,
            "query": query,
            "count": r.data["count"],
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
    patch = state_dict.get("patch", "")
    propose_info = state_dict.get("propose_fix", {}) or {}

    lines = [
        f"假设：{analyze.get('hypothesis', 'N/A')}",
        f"已检索代码片段：{retrieved.get('count', 0)} 个",
        f"未实现步骤：{', '.join(not_impl) if not_impl else '(none)'}",
    ]
    if patch:
        # 截断展示，完整 patch 走 artifact_ref
        shown = patch if len(patch) <= 2000 else patch[:2000] + "\n... (truncated, full diff in artifact)"
        lines.append("")
        lines.append("待审 patch：")
        lines.append(shown)
    else:
        lines.append("（无 patch：未走 propose_fix 或未生成 diff）")
    lines.append("")
    lines.append("接受并继续吗？")

    artifact_ref = propose_info.get("artifact") or analyze.get("artifact_ref")

    return {
        "_gate": {
            "gate_id": "g-review-diff",
            "gate_type": "review_diff",
            "question": {
                "text": "\n".join(lines),
                "artifact_ref": artifact_ref,
                "context_summary": (
                    f"tokens={analyze.get('tokens_used', 0)}, "
                    f"not_implemented={len(not_impl)}, "
                    f"patch_chars={len(patch)}"
                ),
            },
            "options": [
                {"value": "accept", "label": "接受"},
                {"value": "reject", "label": "拒绝并终止"},
            ],
        }
    }
