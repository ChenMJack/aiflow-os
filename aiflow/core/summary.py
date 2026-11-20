"""任务总结生成器（契约 §8 阶段 5）。

位置：aiflow/core/summary.py
依赖：aiflow.core.state（读 tasks/artifacts/decisions）
被依赖：core/runner.py（任务完成时自动触发）、cli.py show

硬约束（§8 阶段 5）：
  总结的输入只有 SQLite 里的 tasks / artifacts / decisions 三张表。
  不读对话历史，不调 LLM。纯规则生成，可重复、0 token、无幻觉。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from aiflow.core import state


def _fmt_time(iso: str | None) -> str:
    """把存储的 UTC ISO 时间转成本机时区显示，带时区缩写。

    存储统一 UTC（国际标准、可比）；展示按运行环境本地时区。
    解析失败原样返回（不崩）——环境可能给出非预期格式。
    """
    if not iso:
        return "-"
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(iso)
        local = dt.astimezone()
        tzname = local.tzname() or ""
        return local.strftime("%Y-%m-%d %H:%M:%S") + (f" {tzname}" if tzname else "")
    except (ValueError, OSError):
        return iso.replace("T", " ")


def _state_summary_debug_crash(state: dict[str, Any]) -> list[str]:
    lines = []
    collect = state.get("collect", {})
    analyze = state.get("analyze", {})
    if collect:
        lines.append(f"- 日志来源: {collect.get('service', '?')}")
        lines.append(f"- 日志行数: {collect.get('line_count', 0)}")
        lines.append(f"- 规则命中: {analyze.get('rule_hits', 0)} 处")
        pats = analyze.get("pattern_types") or []
        if pats:
            lines.append(f"- 命中类型: {', '.join(pats)}")
        if analyze.get("llm_ok"):
            lines.append(f"- LLM 分析: 已参与（{analyze.get('tokens_used', 0)} tokens）")
            hyp = analyze.get("hypothesis", "")
            if hyp:
                lines.append(f"- LLM 假设: {hyp}")
        else:
            lines.append("- LLM 分析: 未参与或失败")
    return lines


def _state_summary_git_merge(state: dict[str, Any]) -> list[str]:
    lines = []
    pre = state.get("preflight", {})
    conflicts = state.get("conflicts", {})
    applied = state.get("applied", {})
    verify = state.get("verify", {})
    push = state.get("push", {})

    if pre:
        lines.append(f"- 初始 git 状态: {pre.get('count', 0)} 个变更文件")
    lines.append(f"- 冲突文件数: {conflicts.get('count', 0)}")
    if conflicts.get("files"):
        lines.append(f"- 冲突文件: {', '.join(conflicts['files'][:5])}")
    if applied:
        lines.append(f"- 处理策略: {applied.get('strategy', '-')}")
        if applied.get("manual"):
            lines.append("- 状态: 需手动解决")
        else:
            lines.append(f"- 已处理: {applied.get('count', 0)} 个文件")
    if verify:
        lines.append(f"- 冲突已清空: {'是' if verify.get('ok') else '否'}")
    if push:
        if push.get("skipped"):
            lines.append(f"- Push: 跳过（{push.get('reason', '?')}）")
        elif push.get("ok"):
            lines.append(f"- Push: 成功 → {push.get('branch', '?')}")
        else:
            lines.append(f"- Push: 失败（{push.get('error', '?')}）")
    return lines


def _state_summary_generic(state: dict[str, Any]) -> list[str]:
    keys = [
        k for k in state.keys()
        if not k.startswith("_")
        and k not in ("completed_nodes", "gates", "db_path", "task_id", "params")
    ]
    if not keys:
        return ["- (无结构化状态)"]
    return [f"- 状态键: {', '.join(keys)}"]


def _state_summary_qt_debug_crash(state: dict[str, Any]) -> list[str]:
    """qt_debug_crash 工作流的结构化摘要：检索/分析/patch/构建/部署/验证/未实现。"""
    out: list[str] = []

    retrieved = state.get("retrieved", {}) or {}
    if retrieved:
        if retrieved.get("ok"):
            out.append(f"- 检索代码片段: {retrieved.get('count', 0)} 个")
        else:
            out.append(f"- 检索: 未执行/失败（{retrieved.get('reason', 'n/a')}）")

    analyze = state.get("analyze", {}) or {}
    if analyze.get("hypothesis"):
        out.append(f"- 分析假设: {analyze['hypothesis']}")
    if analyze.get("tokens_used"):
        out.append(f"- 分析 token: {analyze['tokens_used']}")

    patch = state.get("patch", "")
    if patch:
        pf = state.get("propose_fix", {}) or {}
        out.append(f"- 生成 patch: {len(patch)} 字符（artifact: {pf.get('artifact', '-')}）")

    applied = state.get("applied_patch", {}) or {}
    if applied:
        if applied.get("ok"):
            out.append(f"- patch 已应用: {', '.join(applied.get('files', []))}")
        else:
            out.append(f"- patch 未应用: {applied.get('reason', '')}")

    for key, label in (
        ("build_x86", "x86 构建"),
        ("build_cross", "交叉构建"),
        ("deploy", "部署"),
    ):
        r = state.get(key, {}) or {}
        if not r:
            continue
        if r.get("skipped"):
            out.append(f"- {label}: skipped（{r.get('reason', '')}）")
        elif r.get("ok"):
            out.append(f"- {label}: 成功")
        else:
            out.append(f"- {label}: 失败（{r.get('reason', '')}）")

    verify = state.get("verify", {}) or {}
    if verify:
        if verify.get("accepted_by_human"):
            out.append("- 验证: 人工放行")
        elif verify.get("ok"):
            out.append(f"- 验证: 通过（crash_hits={verify.get('crash_hits', 0)}）")
        else:
            out.append(
                f"- 验证: 未通过（crash_hits={verify.get('crash_hits', 0)}, "
                f"soft_hits={verify.get('soft_hits', 0)}）"
            )

    not_impl = state.get("not_implemented_steps", [])
    if not_impl:
        out.append(f"- 未实现步骤: {', '.join(not_impl)}")

    return out or ["- (无结构化状态)"]


# P2-2：渲染器注册表。键由 workflow YAML 的 `summary` 字段引用，
# 核心不再按 workflow 名称硬编码映射。
_SUMMARY_RENDERERS = {
    "debug_crash": _state_summary_debug_crash,
    "git_merge":   _state_summary_git_merge,
    "qt_debug_crash": _state_summary_qt_debug_crash,
}


def generate_summary(db_path: str | Path, task_id: str) -> str | None:
    """生成 markdown 格式的任务总结。task 不存在时返回 None。"""
    t = state.get_task(db_path, task_id)
    if not t.ok:
        return None
    task = t.data

    a = state.list_artifacts(db_path, task_id)
    artifacts = a.data.get("artifacts", []) if a.ok else []

    from aiflow.core.state import _connect
    with _connect(Path(db_path)) as conn:
        rows = conn.execute(
            "SELECT gate_id, gate_type, answer_json, scope, operator, decided_at "
            "FROM decisions WHERE task_id = ? ORDER BY decided_at",
            (task_id,),
        ).fetchall()
    decisions = [
        {
            "gate_id": r["gate_id"],
            "gate_type": r["gate_type"],
            "answer": r["answer_json"],
            "scope": r["scope"],
            "operator": r["operator"],
            "decided_at": r["decided_at"],
        }
        for r in rows
    ]

    lines: list[str] = []

    lines.append(f"# Task Summary: {task_id}")
    lines.append("")
    lines.append("## Task")
    lines.append("")
    lines.append(f"- Workflow: `{task['workflow_name']}`")
    lines.append(f"- Project: `{task['project']}`")
    lines.append(f"- Status: **{task['status']}**")
    lines.append(f"- Final node: `{task.get('current_node') or '-'}`")
    lines.append(f"- Created: {_fmt_time(task['created_at'])}")
    lines.append(f"- Finished: {_fmt_time(task.get('finished_at'))}")
    lines.append(f"- Tokens used: {task['token_used']}")
    lines.append("")

    lines.append("## Decisions")
    lines.append("")
    if not decisions:
        lines.append("(无人工决策)")
    else:
        for d in decisions:
            lines.append(f"- **{d['gate_id']}** ({d['gate_type']})")
            lines.append(f"  - Answer: `{d['answer']}`")
            lines.append(f"  - Scope: {d['scope']}, operator: {d['operator']}")
            lines.append(f"  - At: {_fmt_time(d['decided_at'])}")
    lines.append("")

    lines.append("## Artifacts")
    lines.append("")
    if not artifacts:
        lines.append("(无 artifact)")
    else:
        for art in artifacts:
            size = art.get("size_bytes") or 0
            lines.append(f"- `{art['type']}` (node: {art.get('node') or '-'}, {size} bytes)")
            lines.append(f"  - Path: `{art['path']}`")
    lines.append("")

    lines.append("## State Summary")
    lines.append("")
    from aiflow.core import workflow_engine

    summary_key = ""
    try:
        wf = workflow_engine.load_workflow_yaml(task["workflow_name"])
        summary_key = str(wf.get("summary") or "")
    except workflow_engine.WorkflowError:
        summary_key = ""
    summarizer = _SUMMARY_RENDERERS.get(summary_key, _state_summary_generic)
    for line in summarizer(task.get("state", {})):
        lines.append(line)
    lines.append("")

    return "\n".join(lines)


def write_summary_artifact(db_path: str | Path, task_id: str) -> dict[str, Any] | None:
    """生成 summary.md 并写入 artifact 表 + 磁盘。返回 {path, bytes}。"""
    text = generate_summary(db_path, task_id)
    if text is None:
        return None

    task = state.get_task(db_path, task_id).data
    art_dir = Path(db_path).parent / "artifacts" / task_id
    art_dir.mkdir(parents=True, exist_ok=True)
    summary_path = art_dir / "summary.md"
    summary_path.write_text(text, encoding="utf-8")

    size = len(text.encode("utf-8"))
    state.write_artifact(
        db_path, task_id, node="summary", type="summary",
        path=str(summary_path), size_bytes=size,
    )
    return {"path": str(summary_path), "bytes": size, "project": task["project"]}
