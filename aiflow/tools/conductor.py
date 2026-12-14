"""Conductor start（P0）：把结构化流程变成默认路径。

一次调用完成：
  profile 解析 → brief / doctor / analyze → 选择 playbook →
  创建 task/handoff → 初始化 state/events → 输出 conductor packet。

设计原则：知识外置（playbook/role 来自 vault），本模块只做加载/调度/记录。
只写工具侧 vault/data；不写项目源码。
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

from aiflow.cognition.analyze import analyze_project
from aiflow.cognition.retrieve import retrieve_context
from aiflow.core.budgets import effective_budget
from aiflow.core.handoff_gate import (
    normalize_confidence as _normalize_confidence,
    normalize_frontmatter_text,
)
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.profile import load_profile, resolve_profile_path
from aiflow.core.project_knowledge import load_project
from aiflow.core.result import make_failure, make_success
from aiflow.core.textio import normalize_newlines, write_text_lf
from aiflow.core.role_guard import check_action, load_role
from aiflow.core.schema_lite import validate as validate_schema
from aiflow.core.vault_schema import (
    AGENT_ONLY,
    HAT_ELIGIBLE,
    INDUSTRIES,
    MODES,
    PROJECT_NAME_RE,
    ROLES,
)
from aiflow.core.vault_seed import ensure_vault_seeded, seed_source_dir
from aiflow.doctor.checks import run_doctor
from aiflow.tools.brief import brief
from aiflow.tools.handoff import init_handoff
from aiflow.tools.project import attach_project, update_project_md
from aiflow.tools.state import load_state, set_state

TOOL_NAME = "conductor"

INTENTS: tuple[str, ...] = ("onboard", "architecture", "change", "bug", "test")

_PLAYBOOK_BY_INTENT = {
    "onboard": "existing_code_onboarding",
    "architecture": "architecture_review",
    "change": "feature_development",
    "bug": "debug_crash",
    "test": "test_run",
}
QUICK_PLAYBOOK = "quick_change"
_PHASE_BY_INTENT = {
    "onboard": None,
    # architecture_review / test_run 是任务/剧本，不是项目生命周期 phase；
    # 用 state.active_stage 记录 scope/architecture/plan/..., 避免误改 phase。
    "architecture": None,
    "test": None,
    "change": "requirement",
    "bug": "requirement",
}
_ROLE_BY_INTENT = {
    "onboard": "project-analyst",
    "architecture": "architect",
    "change": "requirement",
    "bug": "debugger",
    "test": "tester",
}
_PLAYBOOK_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_TASK_ID_RE = re.compile(r"^T-[0-9A-Za-z-]+$")
# stage start 写入的占位正文；未替换就 finish 说明产物还是模板。
_PLACEHOLDER_MARKERS = (
    "created by `aiflow conductor stage start`",
    "created by aiflow conductor stage start",
)
_REVIEW_STATUSES = {"ready_for_review", "verified", "approved", "done"}


def _is_placeholder(body: str) -> bool:
    low = body.lower()
    return any(marker in low for marker in _PLACEHOLDER_MARKERS)


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _project_for_root(vault: Path, root: str | Path) -> str | None:
    """按 code_root 在 vault/projects/index.yaml 中找已 attach 的项目名。"""
    index_path = vault / "projects" / "index.yaml"
    if not index_path.is_file():
        return None
    try:
        data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    try:
        target = Path(root).expanduser().resolve()
    except (OSError, ValueError):
        return None
    for item in data.get("projects") or []:
        if not isinstance(item, dict):
            continue
        try:
            code_root = Path(str(item.get("code_root"))).expanduser().resolve()
        except (OSError, ValueError):
            continue
        if code_root == target:
            name = str(item.get("name") or "").strip()
            if name:
                return name
    return None


def _profile_in_data_root(data_root: str | Path | None, cwd: Path) -> Path | None:
    """在显式 --data-root 的 workspaces/ 中按 cwd 找最深匹配的 profile。

    `resolve_profile_path` 只看全局 WORKSPACES_DIR（AIFLOW_DATA_DIR），
    显式 --data-root 的隔离环境会找不到；这里补上。
    """
    if not data_root:
        return None
    base = Path(data_root).expanduser().resolve() / "workspaces"
    if not base.is_dir():
        return None
    cwd_path = Path(cwd).resolve()
    best: tuple[int, Path] | None = None
    for candidate in sorted(base.glob("*/profile.yaml")):
        try:
            prof = load_profile(candidate)
            root = Path(prof.root).resolve()
        except Exception:  # noqa: BLE001 - 坏 profile 跳过
            continue
        if cwd_path == root or root in cwd_path.parents:
            depth = len(root.parts)
            if best is None or depth > best[0]:
                best = (depth, candidate)
    return best[1] if best else None


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _append_event(project_dir: Path, row: dict) -> None:
    project_dir.mkdir(parents=True, exist_ok=True)
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _roles_from_events(project_dir: Path) -> list[str]:
    """Roles that actually appear in stage/conductor events (history, not plan)."""
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    roles: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict):
            continue
        if row.get("event") not in {"conductor_start", "role_start", "role_end"}:
            continue
        role = row.get("role")
        if role in ROLES and role not in roles:
            roles.append(role)
    return roles


def _last_role_start(
    project_dir: Path, task: str, stage_id: str, role: str,
) -> dict | None:
    """Return the most recent matching role_start, or None."""
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if (
            isinstance(row, dict)
            and row.get("event") == "role_start"
            and str(row.get("task_id") or "") == task
            and str(row.get("stage") or "") == stage_id
            and str(row.get("role") or "") == role
        ):
            return row
    return None


def _last_role_end(
    project_dir: Path, task: str, stage_id: str, role: str,
) -> dict | None:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if (
            isinstance(row, dict)
            and row.get("event") == "role_end"
            and str(row.get("task_id") or "") == task
            and str(row.get("stage") or "") == stage_id
            and str(row.get("role") or "") == role
        ):
            return row
    return None


def _last_stage_start_ts(project_dir: Path, task: str, stage_id: str) -> str | None:
    """Return the latest stage_start timestamp for this task+stage."""
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return None
    last: str | None = None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict):
            continue
        if (
            row.get("event") == "stage_start"
            and str(row.get("task_id") or "") == task
            and str(row.get("stage") or "") == stage_id
        ):
            ts = row.get("ts")
            if isinstance(ts, str) and ts:
                last = ts
    return last


def _state_profile_root(state: dict, vault: Path, project: str) -> str | None:
    """Resolve the profile root from state.execution.profile (for --latest)."""
    execution = ((state.get("project") or {}).get("execution") or {})
    raw = str(execution.get("profile") or "").strip()
    if not raw:
        return None
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = (vault / "projects" / project / candidate).resolve()
    if not candidate.is_file():
        return None
    try:
        return str(load_profile(candidate).root)
    except Exception:  # noqa: BLE001 - usage attribution must not break finish
        return None


def _stage_skipped(project_dir: Path, task: str, stage_id: str) -> bool:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return False
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if (
            isinstance(row, dict)
            and row.get("event") == "stage_skipped"
            and str(row.get("task_id") or "") == task
            and str(row.get("stage") or "") == stage_id
        ):
            return True
    return False


def _load_playbook(name: str, vault: Path) -> tuple[dict | None, str | None]:
    if not _PLAYBOOK_RE.fullmatch(name or ""):
        return None, f"invalid playbook name: {name!r}"
    path = vault / "playbooks" / f"{name}.yaml"
    if not path.is_file():
        # 首次使用 / --dry-run：vault 还没有 playbooks 时，从只读模板读取，
        # 让 packet 能产出；真正落盘仍由 ensure_vault_seeded 负责。
        seed_path = seed_source_dir() / "playbooks" / f"{name}.yaml"
        vault_playbooks = vault / "playbooks"
        vault_has_playbooks = vault_playbooks.is_dir() and any(
            vault_playbooks.glob("*.yaml")
        )
        if seed_path.is_file() and not vault_has_playbooks:
            path = seed_path
    if not path.is_file():
        return None, (
            f"playbook not found: {path} (vault root: {vault}; "
            "set AIFLOW_VAULT_ROOT or pass --vault-root)"
        )
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {path}: {e}"
    if not isinstance(data, dict) or not isinstance(data.get("stages"), list):
        return None, f"invalid playbook: {path}"
    return data, None


def _roles_from_playbook(pb: dict) -> tuple[str, list[str]]:
    stages = [s for s in pb.get("stages") or [] if isinstance(s, dict)]
    first = str(stages[0].get("role") or "") if stages else ""
    if first == "conductor" or first not in ROLES:
        first = "project-analyst"
    used: list[str] = []
    for s in stages:
        role = str(s.get("role") or "")
        if role in ROLES and role not in used:
            used.append(role)
    return first, used


def _task_id(intent: str) -> str:
    return f"T-{intent.upper()}-{datetime.now().strftime('%Y%m%d%H%M%S')}"


def _normalize_task_id(raw: str) -> str:
    """用户给的 task 名自动补 T- 前缀；非法字符转成 '-'。"""
    value = raw.strip()
    if not value:
        return ""
    if not value.startswith("T-"):
        value = "T-" + re.sub(r"[^0-9A-Za-z-]+", "-", value).strip("-")
    return value if _TASK_ID_RE.fullmatch(value) else ""


def _unique_task_id(intent: str, project_dir: Path) -> str:
    """同秒新建 task 时追加 -2/-3，避免 handoff 目录冲突。"""
    base = _task_id(intent)
    candidate = base
    index = 2
    handoffs = project_dir / "handoffs"
    while (handoffs / candidate).exists():
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def _packet_role_brief(
    *,
    vault: Path,
    project_dir: Path,
    project_name: str,
    task: str,
    playbook_name: str,
    playbook: dict,
    stage: dict,
    state: dict | None,
) -> list[str]:
    """Generate the role-brief material for the next stage.

    This is still material for the main CC; packet.md is a snapshot, not a
    substitute for the compact role brief.
    """
    role = str(stage.get("role") or "conductor")
    if role == "conductor":
        return [
            "",
            "## 角色包（role brief 素材）",
            "",
            "- conductor stage：由主 CC 执行，没有 role.yaml / SKILL。",
        ]

    lines = ["", "## 角色包（role brief 素材）", ""]
    role_cfg, role_err = load_role(role, vault_root=vault)
    if role_err or role_cfg is None:
        lines.append(f"- role contract: MISSING ({role_err})")
        return lines

    project_state = (state or {}).get("project") or {}
    company = str(project_state.get("company") or "")
    industry = str((state or {}).get("industry") or "")
    try:
        from aiflow.tools.skills import resolve_skills

        skill_r = resolve_skills(
            role=role, stage=str(stage.get("id") or ""), playbook=playbook_name,
            company=company, industry=industry, vault_root=vault,
        )
        skill_paths = [str(s.get("skill_md") or "") for s in (skill_r.data.get("skills") or [])]
    except Exception:  # noqa: BLE001 - packet must render without skill resolution
        skill_paths = []
    role_skill = vault / "roles" / role / "SKILL.md"
    if role_skill.is_file():
        skill_paths.insert(0, str(role_skill))
    skill_paths = [p for p in dict.fromkeys(skill_paths) if p]

    execution = str(stage.get("execution") or "agent")
    agent_type = "Explore" if role_cfg.get("read_only") else "general-purpose"
    lines.append(
        f"- stage=`{stage.get('id')}` role=`{role}` execution=`{execution}` "
        f"agent_type=`{agent_type}`"
    )
    lines.append(f"- role.yaml: `{vault / 'roles' / role / 'role.yaml'}`")
    lines.append(f"- SKILL: {', '.join(f'`{p}`' for p in skill_paths[:6]) or '(none)'}")

    read_first = role_cfg.get("read_first") or []
    if read_first:
        lines.append(f"- read_first: {', '.join(str(x) for x in read_first[:6])}")

    def _resolve_ref(raw: object) -> Path | None:
        text = str(raw).replace("<p>", project_name).replace("<task>", task)
        if text.startswith("vault/"):
            return vault / text[len("vault/"):]
        return None

    inputs = stage.get("inputs") or role_cfg.get("inputs") or []
    input_lines: list[str] = []
    for raw in inputs[:8]:
        path = _resolve_ref(raw)
        if path is None:
            input_lines.append(str(raw))
        else:
            input_lines.append(f"{raw} ({'exists' if path.is_file() else 'missing'})")
    if input_lines:
        lines.append("- inputs (bounded): " + "; ".join(input_lines))

    stages = [s for s in playbook.get("stages") or [] if isinstance(s, dict)]
    ids = [str(s.get("id") or "") for s in stages]
    idx = ids.index(str(stage.get("id") or "")) if str(stage.get("id") or "") in ids else -1
    prior: list[str] = []
    for prev in stages[:max(0, idx)]:
        for raw in prev.get("outputs") or []:
            path = _resolve_ref(raw)
            if path is not None and path.is_file():
                prior.append(str(raw))
    if prior:
        lines.append("- prior artifacts: " + "; ".join(dict.fromkeys(prior)))
    else:
        lines.append("- prior artifacts: (none yet)")

    stop = role_cfg.get("stop_rules") or {}
    budget_parts = []
    if stop.get("max_tool_calls") is not None:
        budget_parts.append(f"max_tool_calls={stop.get('max_tool_calls')}")
    if stop.get("max_wall_minutes") is not None:
        budget_parts.append(f"max_wall_minutes={stop.get('max_wall_minutes')}")
    if stage.get("budget"):
        budget_parts.append(f"stage_budget={stage.get('budget')}")
    if stage.get("model_hint"):
        budget_parts.append(f"model_hint={stage.get('model_hint')}")
    elif role_cfg.get("model"):
        budget_parts.append(f"model={role_cfg.get('model')}")
    lines.append("- budget: " + ("; ".join(budget_parts) or "(not declared)"))

    forbidden = role_cfg.get("forbidden_actions") or []
    lines.append(
        "- forbidden_actions: " + (", ".join(str(x) for x in forbidden) or "(none)")
    )
    lines.append(
        "- evidence: file:line / command + exit code / log; 无证据写 `unknown`；"
        "不手填 tokens。"
    )
    lines.append(
        "- note: packet.md 是项目快照；主 CC 仍需按本段组装 compact role brief。"
    )
    return lines


def _render_packet(
    *,
    prof: object,
    profile_path: Path,
    project_name: str,
    task: str,
    playbook_name: str,
    playbook: dict,
    state: dict | None,
    intent: str,
    brief_data: dict | None,
    doctor_data: dict | None,
    analyze_data: dict | None,
    vault: Path,
    assume_complete: set[str] | None = None,
) -> str:
    lines: list[str] = [
        "# Conductor packet",
        "",
        f"- project: `{project_name}`",
        f"- task: `{task}`",
        f"- intent: `{intent}`",
        f"- playbook: `{playbook_name}`",
        f"- profile: `{profile_path}`",
        f"- vault: `{vault}`",
    ]
    if state:
        p = state.get("project") or {}
        lines.append(
            f"- state: phase=`{p.get('phase')}` role=`{state.get('role')}` "
            f"active_task=`{p.get('active_task')}` "
            f"active_stage=`{p.get('active_stage') or ''}`"
        )
        lines.append(
            "- note: `phase` 只表示项目生命周期；当前剧本 stage 以 `active_stage` 为准。"
        )
        if str(p.get("phase") or "") == "requirement" and playbook_name == "architecture_review":
            lines.append(
                "- note: phase=`requirement` 可能是旧版本/attach 遗留，"
                "不是 architecture_review 的 stage。"
            )
        boot = p.get("bootstrap")
        if isinstance(boot, dict) and boot:
            lines.append(
                f"- bootstrap: status=`{boot.get('status')}` "
                f"mode=`{boot.get('mode')}` "
                f"artifacts={boot.get('artifacts') or []} "
                f"open_questions={boot.get('open_questions') or 0}"
            )
    lines += ["", "## 项目快照（已由 brief/doctor/analyze 生成，不要重复跑）", ""]
    if brief_data:
        proj = brief_data.get("project") or {}
        lines.append(
            f"- type=`{proj.get('type')}` root=`{proj.get('root')}`"
        )
        for item in (brief_data.get("inferred") or [])[:6]:
            why = f" ({item.get('why')})" if item.get("why") else ""
            lines.append(f"- inferred {item.get('item')}: {item.get('value')}{why}")
        for item in (brief_data.get("unknown") or [])[:6]:
            lines.append(f"- unknown: {item}")
        for gap in (brief_data.get("gaps") or [])[:8]:
            lines.append(f"- gap: {gap}")
    if doctor_data:
        ready = doctor_data.get("ready") or {}
        for cmd in (ready.get("can_run") or [])[:5]:
            lines.append(f"- can run: `{cmd.get('command')}`")
        for miss in (ready.get("missing") or [])[:8]:
            lines.append(f"- missing: {miss}")
        for unk in (ready.get("unknown") or [])[:8]:
            lines.append(f"- unknown: {unk}")
        for note in (ready.get("notes") or [])[:4]:
            lines.append(f"- note: {note}")
    if analyze_data:
        if analyze_data.get("skipped"):
            lines.append(
                f"- analyze: cached ({analyze_data.get('symbols_count')} symbols)"
            )
        else:
            lines.append(
                f"- analyze: {analyze_data.get('files_scanned')} files / "
                f"{analyze_data.get('symbols_count')} symbols"
            )

    from aiflow.tools.rules import resolve_rules

    rules_data, _rules_err = resolve_rules(project_name, vault_root=vault)
    if rules_data:
        personal = rules_data.get("personal") or {}
        defaults = personal.get("defaults") or {}
        lines += [
            "",
            "## 规则来源（安全 > 任务 > 项目 > 公司 > 个人 > 行业包）",
            "",
            f"- project: standards={rules_data['project_rules']['count']} file(s); "
            f"constraints={rules_data['project_rules']['constraints'] or '[]'}",
            f"- company: {rules_data['company_rules']['count']} file(s)"
            + (f" ({rules_data['company_rules']['rules_dir']})"
               if rules_data['company_rules']['rules_dir'] else ""),
            f"- personal: {'vault/personal/defaults.yaml' if personal.get('defaults_exists') else 'built-in'}; "
            f"interaction.replies={(defaults.get('interaction') or {}).get('replies')}",
            f"- packs: {rules_data['packs']['industry']} "
            f"({'exists' if rules_data['packs']['exists'] else 'missing'})",
            "- note: 这里只列来源；主 CC/角色需读文件，不会自动合并自然语言规则。",
        ]

    lines += ["", "## 剧本阶段", ""]
    project_dir = vault / "projects" / project_name
    stages = [s for s in playbook.get("stages") or [] if isinstance(s, dict)]
    next_stage = _next_stage(
        playbook, project_dir, task, assume_complete=assume_complete,
    )
    for stage in stages:
        outs = ", ".join(str(x) for x in (stage.get("outputs") or []))
        if (assume_complete and str(stage.get("id") or "") in assume_complete) \
                or _stage_complete(project_dir, task, stage):
            mark = " ✅"
        elif next_stage is not None and stage.get("id") == next_stage.get("id"):
            mark = " ← next"
        else:
            mark = ""
        lines.append(
            f"- `{stage.get('id')}` role=`{stage.get('role')}` "
            f"entry={stage.get('entry')} → {outs}{mark}"
        )

    lines += ["", "## 下一个动作（自动跳过已完成 stage）", ""]
    if next_stage is None:
        lines.append("- 所有 stage 已完成；汇总结果并更新记忆/state。")
        lines.append(f"- 查看产物：`aiflow handoff list --project {project_name} --vault-root \"{vault}\"`")
    else:
        lines.append(f"- stage: `{next_stage.get('id')}`")
        lines.append(f"- role: `{next_stage.get('role')}`")
        if str(next_stage.get("role") or "") == "conductor":
            lines.append(
                "- note: `role=conductor` 表示主 CC 执行；state.role 保留上一个 worker 角色。"
            )
        entry_text = str(next_stage.get("entry") or "")
        lines.append(f"- entry: {entry_text}")
        if "confirm" in entry_text.lower() or "确认" in entry_text:
            lines.append("- ⚠️ 该 entry 需要用户确认；vault 未记录确认事件时，先问用户再开始。")
        lines.append(f"- outputs: {', '.join(str(x) for x in (next_stage.get('outputs') or []))}")
        if str(next_stage.get("role") or "") == "conductor":
            lines.append("- 角色契约：conductor 由主 CC 执行，没有 role.yaml")
        else:
            lines.append(
                f"- 角色契约：`aiflow role show {next_stage.get('role')} --vault-root {vault}`"
            )
        lines.append(f"- 剧本全文：`aiflow playbook show {playbook_name} --vault-root {vault}`")
        lines.append(
            f"- 开始 stage：`aiflow conductor stage start --project {project_name} "
            f"--stage {next_stage.get('id')} --vault-root \"{vault}\"`"
        )
        lines.append(
            f"- 完成 stage：`aiflow conductor stage finish --project {project_name} "
            f"--stage {next_stage.get('id')} --status ready_for_review "
            f"--tool-calls <当前 stage 角色自己的调用数，不含子 agent> --tokens <n> "
            f"--vault-root \"{vault}\"`"
        )
    lines.append(
        f"- 追问/细化（不新增 stage）：`aiflow handoff add --project {project_name} "
        f"--task {task} --file <report> --vault-root \"{vault}\"`"
    )
    lines.append(
        f"- 一次定位：`aiflow conductor context \"<query>\" --profile {profile_path}`"
    )
    lines.append(
        f"- 需要更多上下文：`aiflow retrieve \"{profile_path}\" \"<query>\" --top-k 10`"
    )
    if next_stage is not None:
        lines += _packet_role_brief(
            vault=vault,
            project_dir=project_dir,
            project_name=project_name,
            task=task,
            playbook_name=playbook_name,
            playbook=playbook,
            stage=next_stage,
            state=state,
        )
    lines += [
        "",
        "## 约束",
        "",
        "- 不要再手工跑 brief/doctor/analyze；本 packet 已包含。",
        "- stage 开始/结束用 `aiflow conductor stage`；**不要用顶层 `aiflow stage advance`（旧 workflow）**。",
        "- 没有具体需求就留在当前 phase，不编需求、不改 UI。",
        "- 子 agent 只给只读权限；主 CC 负责写 handoff/state/events。",
        "- 提问批量中转：≤8/轮、≤3 轮；能查工具的不问用户。",
        "- 每完成一个 stage：`conductor stage finish` 会更新 handoff 状态/events。",
        "- RAG 路由：先用词法 recall/resume；`recall --rag` 是 opt-in；"
        "手册/寄存器用 `rag index-datasheet`/`search-datasheet`；"
        "代码定位优先 analyze 符号索引 + grep，不在 CPU 上建全量 code RAG。",
    ]
    return "\n".join(lines) + "\n"


def _refresh_packet(
    *,
    project_dir: Path,
    project_name: str,
    task: str,
    playbook_name: str,
    playbook: dict,
    state: dict,
    vault: Path,
) -> Path | None:
    """Update packet.md's state/stages/next-action after a stage transition.

    The project snapshot section from the original `conductor start` is preserved;
    only the state line, notes, stage markers and next action are refreshed.
    """
    path = project_dir / "handoffs" / task / "packet.md"
    if not path.is_file():
        return None
    execution = ((state.get("project") or {}).get("execution") or {})
    profile_path = Path(str(execution.get("profile") or ""))
    new = _render_packet(
        prof=None,
        profile_path=profile_path,
        project_name=project_name,
        task=task,
        playbook_name=playbook_name,
        playbook=playbook,
        state=state,
        intent="resume",
        brief_data=None,
        doctor_data=None,
        analyze_data=None,
        vault=vault,
    )
    try:
        old = path.read_text(encoding="utf-8")
    except OSError:
        return None
    marker = "\n## 剧本阶段"
    if marker not in old or marker not in new:
        return None
    old_head = old.split(marker, 1)[0]
    new_head = new.split(marker, 1)[0]
    new_tail = "## 剧本阶段" + new.split(marker, 1)[1]
    state_line = next((ln for ln in new_head.splitlines() if ln.startswith("- state: ")), None)
    if state_line:
        old_head = re.sub(r"(?m)^- state: .*$", state_line, old_head, count=1)
    old_head = re.sub(r"(?m)^- note: .*\n?", "", old_head)
    notes = [ln for ln in new_head.splitlines() if ln.startswith("- note: ")]
    if state_line and notes:
        old_head = old_head.replace(state_line, state_line + "\n" + "\n".join(notes), 1)
    try:
        write_text_lf(path, old_head + "\n" + new_tail)
    except OSError:
        return None
    return path


def _project_dir(vault: Path, project: str) -> Path:
    return vault / "projects" / project


def _load_state_or_fail(project: str, vault: Path):
    st = load_state(project, vault_root=vault)
    if not st.ok:
        return None, _failure(
            f"state.yaml not found for project {project!r}",
            actions=["run `aiflow conductor start` first"],
        )
    return st.data["state"], None


def _playbook_for_state(state: dict, vault: Path):
    name = str((state.get("project") or {}).get("playbook") or "").strip()
    if not name:
        return None, None, _failure(
            "state.playbook is empty",
            actions=["run `aiflow conductor start` first"],
        )
    pb, err = _load_playbook(name, vault)
    if err:
        return None, None, _failure(err)
    return pb, name, None


def _find_stage(pb: dict, stage_id: str) -> dict | None:
    for stage in pb.get("stages") or []:
        if isinstance(stage, dict) and str(stage.get("id")) == stage_id:
            return stage
    return None


def _stage_output_paths(project_dir: Path, task: str, stage: dict) -> list[Path]:
    paths: list[Path] = []
    marker = f"handoffs/{task}/"
    for raw in stage.get("outputs") or []:
        s = str(raw).replace("<task>", task)
        idx = s.find(marker)
        if idx >= 0:
            paths.append(project_dir / s[idx:])
        else:
            paths.append(project_dir / "handoffs" / task / Path(s).name)
    return paths


def _stage_complete(project_dir: Path, task: str, stage: dict) -> bool:
    """A stage is complete when all outputs exist and no Markdown is still draft."""
    files = _stage_output_paths(project_dir, task, stage)
    if not files:
        return False
    for path in files:
        if not path.is_file():
            return False
        if path.suffix.lower() == ".md":
            try:
                fm, _body = _frontmatter(path.read_text(encoding="utf-8"))
            except OSError:
                return False
            if fm.get("status") in {"draft", "needs_user_answers", "changes_requested", "blocked"}:
                return False
    return True


def _predecessor_errors(
    pb: dict, project_dir: Path, task: str, stage_id: str,
) -> list[str]:
    """Predecessor outputs must exist and not be draft/changes_requested.

    Optional/skip_if_clear predecessors may be skipped when a `stage_skipped`
    event exists for the task+stage.
    """
    stages = [s for s in pb.get("stages") or [] if isinstance(s, dict)]
    ids = [str(s.get("id") or "") for s in stages]
    if stage_id not in ids:
        return []
    idx = ids.index(stage_id)
    errors: list[str] = []
    incomplete = {"draft", "needs_user_answers", "changes_requested", "blocked"}
    for stage in stages[:idx]:
        sid = str(stage.get("id") or "")
        gate = str(stage.get("gate") or "required")
        if gate in {"optional", "skip_if_clear"} and _stage_skipped(
            project_dir, task, sid
        ):
            continue
        for path in _stage_output_paths(project_dir, task, stage):
            if not path.is_file():
                errors.append(f"predecessor {sid!r}: missing {path.name}")
                continue
            if path.suffix.lower() != ".md":
                continue
            try:
                fm, _body = _frontmatter(path.read_text(encoding="utf-8"))
            except OSError:
                errors.append(f"predecessor {sid!r}: cannot read {path.name}")
                continue
            if not fm:
                errors.append(
                    f"predecessor {sid!r}: {path.name}: missing frontmatter"
                )
                continue
            status = fm.get("status")
            if status in incomplete:
                errors.append(
                    f"predecessor {sid!r}: {path.name}: status {status!r} is not complete"
                )
    return errors


def _next_stage(
    pb: dict,
    project_dir: Path,
    task: str,
    *,
    assume_complete: set[str] | None = None,
) -> dict | None:
    """First not-yet-complete stage in playbook order (None when all done)."""
    for stage in pb.get("stages") or []:
        if not isinstance(stage, dict):
            continue
        if assume_complete and str(stage.get("id") or "") in assume_complete:
            continue
        if not _stage_complete(project_dir, task, stage):
            return stage
    return None


def _task_md_done(project_dir: Path, task: str) -> bool:
    """task.md 显式 done 时视为任务完成（兼容旧任务/共享输出）。"""
    path = project_dir / "handoffs" / task / "task.md"
    try:
        fm, _body = _frontmatter(path.read_text(encoding="utf-8"))
    except OSError:
        return False
    return fm.get("status") == "done"


def _task_done(project_dir: Path, task: str, pb: dict) -> bool:
    """All playbook stages complete; used to avoid reusing a finished task."""
    if _task_md_done(project_dir, task):
        return True
    stages = [s for s in (pb.get("stages") or []) if isinstance(s, dict)]
    return bool(stages) and all(_stage_complete(project_dir, task, s) for s in stages)


def _normalize_task_body(body: str, status: str) -> str:
    """Keep task.md body's status line and remove the old requirement-only template."""
    new = re.sub(r"(?m)^Status: .*$", f"Status: {status}.", body, count=1)
    new = new.replace(
        "Fill `requirement.md`, then `impact.md`/`diff.patch`/`code-notes.md`/`verify.md`/\n"
        "`review.md`/`summary.md` as the playbook advances.",
        "Follow the active playbook stages; see `packet.md` for expected outputs "
        "and the next stage.",
    )
    if not re.search(r"(?m)^Status: ", new):
        new = f"Status: {status}.\n\n" + new
    return new


def _update_task_md_status(project_dir: Path, task: str, status: str) -> Path | None:
    """Keep task.md frontmatter and body in sync with the latest stage status."""
    path = project_dir / "handoffs" / task / "task.md"
    if not path.is_file():
        return None
    try:
        fm, body = _frontmatter(path.read_text(encoding="utf-8"))
    except OSError:
        return None
    if not fm:
        return None
    new_body = _normalize_task_body(body, status)
    if fm.get("status") == status and new_body == body:
        return path
    fm["status"] = status
    _write_handoff(path, fm, new_body)
    return path


def _sync_stale_task_status(project_dir: Path, task: str, pb: dict) -> Path | None:
    """Repair a pre-fix task.md (draft status and/or stale body) on resume."""
    path = project_dir / "handoffs" / task / "task.md"
    if not path.is_file():
        return None
    try:
        fm, _body = _frontmatter(path.read_text(encoding="utf-8"))
    except OSError:
        return None
    status = str(fm.get("status") or "draft")
    stages = [s for s in pb.get("stages") or [] if isinstance(s, dict)]
    completed = [s for s in stages if _stage_complete(project_dir, task, s)]
    all_done = bool(stages) and len(completed) == len(stages)
    if status in {"ready_for_review", "verified", "approved"} and not all_done:
        # Task-level status should be draft while stages remain.
        status = "draft"
    elif status == "draft" and all_done:
        status = "done"
    return _update_task_md_status(project_dir, task, status)


def _read_report_text(report: str) -> tuple[str | None, str | None]:
    """读角色报告：`-` 读 stdin，否则按路径读；返回 (text, error)。"""
    if report == "-":
        try:
            text = sys.stdin.read()
        except OSError as e:
            return None, f"cannot read report from stdin: {e}"
    else:
        p = Path(report).expanduser()
        if not p.is_absolute():
            p = (Path.cwd() / p).resolve()
        try:
            text = p.read_text(encoding="utf-8")
        except OSError as e:
            return None, f"cannot read report {p}: {e}"
    if not text.strip():
        return None, "report is empty"
    return text, None


def _resolve_report_arg(report: str, project_dir: Path, task_id: str) -> str:
    """相对 report 路径先按 cwd，再按项目根/当前 handoff 目录解析。"""
    if report == "-":
        return report
    p = Path(report).expanduser()
    if p.is_absolute() or p.exists():
        return report
    for base in (project_dir, project_dir / "handoffs" / task_id):
        candidate = base / p
        if candidate.is_file():
            return str(candidate)
    return report


def _frontmatter(text: str) -> tuple[dict, str]:
    text = normalize_newlines(text)
    if not text.startswith("---\n"):
        return {}, text
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        return {}, text
    try:
        fm = yaml.safe_load(normalize_frontmatter_text(parts[1])) or {}
    except yaml.YAMLError:
        fm = {}
    return (fm if isinstance(fm, dict) else {}), parts[2]


def _prior_tool_calls(
    project_dir: Path, task_id: str, role: str, stage_id: str
) -> int:
    """同一 task + role 其他 stage 已上报的 tool_calls 之和（重跑本 stage 不计旧值）。"""
    total = 0
    try:
        lines = (project_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get("event") != "stage_end":
            continue
        if row.get("task_id") != task_id or row.get("role") != role:
            continue
        if row.get("stage") == stage_id:
            continue
        total += int(row.get("tool_calls") or 0)
    return total


def _prior_tokens(
    project_dir: Path, task_id: str, role: str, stage_id: str
) -> int:
    """同一 task + role 其他 stage 已上报的 tokens 之和（重跑本 stage 不计旧值）。"""
    total = 0
    try:
        lines = (project_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get("event") != "stage_end":
            continue
        if row.get("task_id") != task_id or row.get("role") != role:
            continue
        if row.get("stage") == stage_id:
            continue
        total += int(row.get("tokens") or 0)
    return total


def _prior_budget_accepted(
    project_dir: Path, task_id: str, role: str, stage_id: str
) -> bool:
    """同一 task + role 的其他 stage 是否已显式接受过超预算。

    首次超限仍要求 `--allow-budget`；接受后同一 task+role 的后续 stage
    继承该决定，避免每个后续 stage 都重复传 flag。
    """
    try:
        lines = (project_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get("event") != "stage_end":
            continue
        if row.get("task_id") != task_id or row.get("role") != role:
            continue
        if row.get("stage") == stage_id:
            continue
        if row.get("budget_accepted") is True:
            return True
    return False


def _prior_review_loops(
    project_dir: Path, task_id: str, stage_id: str
) -> int:
    """同一 task + stage 已记录的 changes_requested 次数（复审回退环）。"""
    total = 0
    try:
        lines = (project_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get("event") != "stage_end":
            continue
        if row.get("task_id") != task_id or row.get("stage") != stage_id:
            continue
        if row.get("status") == "changes_requested":
            total += 1
    return total


def _write_handoff(path: Path, fm: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text_lf(
        path,
        "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + "---\n" + body,
    )


_STAGE_GATES: dict[str, set[str]] = {
    "requirement_clarification": {"requirement"},
    "irreversible_action": {"git", "scaffold", "docs_git", "deploy", "flash"},
    "environment_facts": {"brief_doctor", "profile", "inventory"},
}


def _gate_stage_applies(gate_id: str, stage: dict) -> bool:
    ids = _STAGE_GATES.get(gate_id) or set()
    return (
        str(stage.get("id") or "") in ids
        or str(stage.get("role") or "") in ids
    )


def _gate_approved(project_dir: Path, task: str, gate_id: str) -> dict | None:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if (
            isinstance(row, dict)
            and row.get("event") == "gate_approved"
            and str(row.get("task_id") or "") == task
            and str(row.get("gate") or "") == gate_id
        ):
            return row
    return None


def _pending_blocking_gates(
    pb: dict, project_dir: Path, task: str, stage: dict,
) -> list[dict]:
    pending: list[dict] = []
    for raw in pb.get("user_gates") or []:
        if not isinstance(raw, dict) or not raw.get("blocking"):
            continue
        gate_id = str(raw.get("id") or "")
        if not gate_id or not _gate_stage_applies(gate_id, stage):
            continue
        if _gate_approved(project_dir, task, gate_id):
            continue
        pending.append({"id": gate_id, "when": str(raw.get("when") or "")})
    return pending


def conductor_stage_start(
    *,
    project: str,
    stage_id: str,
    task: str | None = None,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """创建当前 stage 的 handoff 骨架，更新 state.role，追加 stage_start。"""
    vault = _vault_root(vault_root)
    seed_result = ensure_vault_seeded(vault, dry_run=dry_run)
    if not seed_result.get("ok"):
        return _failure(
            str(seed_result.get("error") or "vault seed failed"),
            actions=["run `aiflow setup --seed-vault --vault-root <vault>`"],
        )
    state, err = _load_state_or_fail(project, vault)
    if err:
        return err
    assert state is not None
    pb, pb_name, err = _playbook_for_state(state, vault)
    if err:
        return err
    assert pb is not None and pb_name is not None
    stage = _find_stage(pb, stage_id)
    if stage is None:
        ids = [s.get("id") for s in pb.get("stages") or [] if isinstance(s, dict)]
        return _failure(f"stage {stage_id!r} not found in {pb_name}", actions=[f"choose from {ids}"])

    task_id = (task or str((state.get("project") or {}).get("active_task") or "")).strip()
    if not task_id:
        return _failure("active_task is empty", actions=["run `aiflow conductor start` first"])

    project_dir = _project_dir(vault, project)
    pending_gates = _pending_blocking_gates(pb, project_dir, task_id, stage)
    if pending_gates and not dry_run:
        ids = [g["id"] for g in pending_gates]
        return _failure(
            f"blocking user gate(s) pending for stage {stage_id!r}: {ids}",
            actions=[
                f"aiflow conductor gate approve --project {project} --gate {gid} "
                f"--reason '<user decision>'"
                for gid in ids
            ],
            data={"stage": stage_id, "gates": pending_gates},
        )

    from aiflow.core import session_lock

    lock = None
    if not dry_run:
        lock, conflict, lock_err = session_lock.acquire(
            vault, project, stage=stage_id, task=task_id,
        )
        if lock_err:
            return _failure(lock_err, data={"lock": conflict})

    files = _stage_output_paths(project_dir, task_id, stage)
    role = str(stage.get("role") or "conductor")
    now = _now()
    created: list[str] = []
    for path in files:
        if path.is_file():
            continue
        if dry_run:
            created.append(str(path))
            continue
        fm = {
            "task_id": task_id,
            "author_role": role if role in ROLES else "conductor",
            "created_at": now,
            "status": "draft",
            "evidence_refs": ["stage-start"],
            "confidence": "unknown",
        }
        if path.suffix.lower() == ".json":
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {**fm, "note": f"created by aiflow conductor stage start: {stage_id}"}
            write_text_lf(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        elif path.suffix.lower() in {".diff", ".patch"}:
            # 原始 patch 不能带 YAML frontmatter（会破坏 git apply）；建空文件即可。
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")
        else:
            body = f"# {stage_id}\n\nCreated by `aiflow conductor stage start`.\n"
            _write_handoff(path, fm, body)
        created.append(str(path))

    role_arg = role if role in ROLES else None
    current_roles = list((state.get("project") or {}).get("roles_used") or [])
    if role_arg and role_arg not in current_roles:
        current_roles.append(role_arg)
    sr = set_state(
        project,
        role=role_arg,
        active_stage=stage_id,
        roles_used=current_roles if role_arg else None,
        vault_root=vault,
        dry_run=dry_run,
    )
    if not sr.ok:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": sr.errors[0].message if sr.errors else "state update failed"}],
            next_actions=sr.next_actions,
        )
    update_project_md(
        project,
        state,
        vault_root=vault,
        role=role_arg or state.get("role"),
        dry_run=dry_run,
    )
    state.setdefault("project", {})["active_stage"] = stage_id
    state["project"]["playbook"] = pb_name
    if role_arg:
        state["role"] = role_arg
    if not dry_run:
        _refresh_packet(
            project_dir=project_dir,
            project_name=project,
            task=task_id,
            playbook_name=pb_name,
            playbook=pb,
            state=state,
            vault=vault,
        )

    budget = effective_budget(
        vault, role=role,
        mode=str(state.get("mode") or ""), industry=str(state.get("industry") or ""),
    )
    if not dry_run:
        _append_event(project_dir, {
            "ts": now,
            "task_id": task_id,
            "stage": stage_id,
            "role": role,
            "event": "stage_start",
            "playbook": pb_name,
            "outputs": [str(p) for p in files],
        })

    lines = [
        f"# Stage `{stage_id}` started",
        "",
        f"- project: `{project}`",
        f"- task: `{task_id}`",
        f"- playbook: `{pb_name}`",
        f"- role: `{role}`",
        f"- entry: {stage.get('entry')}",
        f"- budget: {budget or '(none)'}",
        f"- lock: {'held' if lock else '(dry-run)'}",
        "",
        "## 产物",
        "",
    ]
    lines += [f"- `{p}`" for p in files]
    lines += [
        "",
        "## 下一步",
        "",
        f"- 角色契约：`aiflow role show {role} --vault-root \"{vault}\"`",
        f"- 定向定位：`aiflow conductor context \"<query>\" --profile <profile>`",
        f"- 完成后：`aiflow conductor stage finish --project {project} --stage {stage_id} "
        f"--status ready_for_review --tool-calls <n> --tokens <n> --report <file> "
        f"--vault-root \"{vault}\"`",
        "- 必须上报本 stage 工具调用数（`--tool-calls`）；不给则角色预算无法累计校验。",
        "- Token 由 CC 上报：本 stage 的模型 token 总数用 `--tokens` 传入；aiflow 只存储/展示，不读取模型用量。",
        "- 多产物 stage：`--report` 只写第一个 Markdown；其余产物必须保留 stage start 的 frontmatter，丢失时用 `--repair-frontmatter`。",
    ]
    text = "\n".join(lines) + "\n"
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "task": task_id,
            "stage": stage_id,
            "role": role,
            "created": created,
            "files": [str(p) for p in files],
            "budget": budget,
            "lock": lock,
            "markdown": text,
            "dry_run": dry_run,
        },
    )


def _handoff_schema() -> dict | None:
    path = TOOL_ROOT / "docs" / "schema" / "handoff.schema.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def _release_stage_lock(vault: str | Path, project: str, stage_id: str) -> bool:
    """释放只属于当前 stage 的锁；不误删其他 stage/task 的锁。"""
    from aiflow.core import session_lock

    if not project or not stage_id:
        return False
    path = session_lock.lock_path(vault, project)
    lock = session_lock.read_lock(path)
    if not lock or str(lock.get("stage") or "") != str(stage_id):
        return False
    return session_lock.release(vault, project)


def _release_lock_on_exit(fn):
    """stage finish 是锁的释放点；失败/异常也必须释放，便于立即重试。

    只释放 stage id 匹配的锁；dry-run 不碰锁；成功路径已在 impl 内释放，
    这里是幂等的兜底。
    """
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        finally:
            if not kwargs.get("dry_run"):
                try:
                    _release_stage_lock(
                        _vault_root(kwargs.get("vault_root")),
                        str(kwargs.get("project") or ""),
                        str(kwargs.get("stage_id") or ""),
                    )
                except Exception:  # noqa: BLE001 - 释放失败不能掩盖原始错误
                    pass
    return wrapper


@_release_lock_on_exit
def conductor_stage_finish(
    *,
    project: str,
    stage_id: str,
    task: str | None = None,
    status: str = "ready_for_review",
    evidence: list[str] | None = None,
    tool_calls: int | None = None,
    tokens: int | None = None,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
    allow_placeholder: bool = False,
    allow_budget: bool = False,
    allow_loop: bool = False,
    report: str | None = None,
    repair_frontmatter: bool = False,
    lean_escape: bool = False,
    lean_reason: str | None = None,
    allow_skip_role: bool = False,
    usage_transcript: str | None = None,
    usage_latest: bool = False,
    usage_cc_project_root: str | None = None,
    usage_force: bool = False,
):
    """校验 stage 产物 frontmatter，更新状态，追加 stage_end。

    report：角色报告文件路径（`-` 读 stdin）。给出时把报告正文写入该 stage
    第一个 Markdown 产物（保留 frontmatter/status/evidence），避免主 CC 手抄。
    repair_frontmatter：Markdown 产物缺 frontmatter 时补默认 frontmatter 并继续，
    写 warning/event（用于 agent 整文件覆盖、丢失元数据时）。
    """
    allowed = {"draft", "needs_user_answers", "ready_for_review", "verified", "approved",
               "changes_requested", "done", "blocked"}
    if status not in allowed:
        return _failure(f"invalid status: {status!r}", actions=[f"choose from {sorted(allowed)}"])
    if tokens is not None and int(tokens) < 0:
        return _failure("tokens must be >= 0")
    tokens_value = int(tokens) if tokens is not None else None
    vault = _vault_root(vault_root)
    seed_result = ensure_vault_seeded(vault, dry_run=dry_run)
    if not seed_result.get("ok"):
        return _failure(
            str(seed_result.get("error") or "vault seed failed"),
            actions=["run `aiflow setup --seed-vault --vault-root <vault>`"],
        )
    state, err = _load_state_or_fail(project, vault)
    if err:
        return err
    assert state is not None
    pb, pb_name, err = _playbook_for_state(state, vault)
    if err:
        return err
    assert pb is not None and pb_name is not None
    stage = _find_stage(pb, stage_id)
    if stage is None:
        ids = [s.get("id") for s in pb.get("stages") or [] if isinstance(s, dict)]
        return _failure(f"stage {stage_id!r} not found in {pb_name}", actions=[f"choose from {ids}"])

    task_id = (task or str((state.get("project") or {}).get("active_task") or "")).strip()
    if not task_id:
        return _failure("active_task is empty", actions=["run `aiflow conductor start` first"])
    project_dir = _project_dir(vault, project)

    # ADR-102 adherence: predecessor completeness + current role lifecycle.
    role = str(stage.get("role") or "conductor")
    ladder = str(pb.get("ladder") or "")
    if lean_escape:
        if not (lean_reason or "").strip():
            return _failure("--lean-escape requires --lean-reason '...'")
        if ladder not in {"L0", "L1"} and not allow_skip_role:
            return _failure(
                "lean_escape is only allowed for L0/L1 or with --allow-skip-role "
                f"(ladder={ladder!r})",
            )
    # ADR-118: 所有 worker stage 都强制 role lifecycle（不再依赖 execution 字段）；
    # conductor stage 由主 CC 执行，不要求 role start/end。
    strict_adherence = role != "conductor"
    predecessor_errors = _predecessor_errors(pb, project_dir, task_id, stage_id)
    pre_warnings: list[str] = []
    missing_roles: list[str] = []
    role_start_row = None
    role_end_row = None
    require_lifecycle = strict_adherence and role != "conductor"
    if role != "conductor":
        role_start_row = _last_role_start(project_dir, task_id, stage_id, role)
        role_end_row = _last_role_end(project_dir, task_id, stage_id, role)
        if require_lifecycle and not (role_start_row and role_end_row):
            missing_roles.append(role)
    if not lean_escape:
        if predecessor_errors and strict_adherence:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "contract", "message": e} for e in predecessor_errors],
                next_actions=[
                    "finish the predecessor stage(s), or pass --lean-escape "
                    "--lean-reason '...' with explicit approval",
                ],
                data={"stage": stage_id, "predecessors": predecessor_errors},
            )
        if predecessor_errors and not strict_adherence:
            pre_warnings.append(
                "predecessor issues (legacy stage without execution metadata; "
                "not enforced): " + "; ".join(predecessor_errors)
            )
        if missing_roles:
            return make_failure(
                TOOL_NAME,
                errors=[{
                    "type": "contract",
                    "message": (
                        f"role lifecycle missing for {missing_roles!r}; "
                        "run conductor role start/end first"
                    ),
                }],
                next_actions=[
                    f"aiflow conductor role start --project {project} --stage {stage_id} --role {role}",
                    f"aiflow conductor role end --project {project} --stage {stage_id} --role {role} --status done",
                    "or pass --lean-escape --lean-reason '...' for an explicit L0/L1 escape",
                ],
                data={"stage": stage_id, "missing_roles": missing_roles},
            )
    if role_start_row:
        planned_execution = str(
            stage.get("execution") or role_start_row.get("planned_execution") or ""
        )
        actual_execution = str(role_start_row.get("execution") or "")
        if planned_execution and actual_execution and planned_execution != actual_execution:
            return make_failure(
                TOOL_NAME,
                errors=[{
                    "type": "contract",
                    "message": (
                        f"execution {actual_execution!r} does not match planned "
                        f"{planned_execution!r} for stage {stage_id!r}"
                    ),
                }],
                data={
                    "stage": stage_id,
                    "planned_execution": planned_execution,
                    "execution": actual_execution,
                },
            )
    if role == "reviewer":
        reviewer_execution = str((role_start_row or {}).get("execution") or "")
        if reviewer_execution == "hat":
            return _failure(
                "reviewer must run as agent; a reviewer hat would review its own work"
            )
    adherence = {
        "ok": not missing_roles and (not predecessor_errors or not strict_adherence),
        "strict": strict_adherence,
        "missing_roles": missing_roles,
        "predecessor_errors": predecessor_errors,
        "lean_escape": bool(lean_escape),
        "lean_reason": lean_reason or "",
    }

    files = _stage_output_paths(project_dir, task_id, stage)
    missing = [str(p) for p in files if not p.is_file()]
    if missing:
        return _failure(
            "stage outputs missing",
            actions=[f"run `aiflow conductor stage start --project {project} --stage {stage_id}` first"],
            data={"missing": missing},
        )

    report_text: str | None = None
    report_target: Path | None = None
    if report is not None:
        report_text, rerr = _read_report_text(
            _resolve_report_arg(report, project_dir, task_id)
        )
        if rerr:
            return _failure(
                rerr,
                actions=["pass a readable report file, or `-` to read stdin"],
            )
        md_outputs = [p for p in files if p.suffix.lower() == ".md"]
        if not md_outputs:
            return _failure(
                "--report needs a markdown stage output; this stage has none",
                actions=["write the JSON output directly instead"],
                data={"files": [str(p) for p in files]},
            )
        report_target = md_outputs[0]

    role = str(stage.get("role") or "conductor")
    schema = _handoff_schema()
    errors: list[str] = []
    updated: list[str] = []
    pending_writes: list[tuple[Path, dict, str | None]] = []
    notes: list[str] = []
    placeholder_accepted = False
    frontmatter_repaired = False
    for path in files:
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            try:
                data = json.loads(text)
            except (ValueError, TypeError) as e:
                errors.append(f"{path}: invalid JSON: {e}")
                continue
            if not isinstance(data, dict):
                errors.append(f"{path}: JSON root must be an object")
                continue
            is_ph = status in _REVIEW_STATUSES and _is_placeholder(
                str(data.get("note") or "")
            )
            if is_ph and not allow_placeholder:
                errors.append(
                    f"{path}: still placeholder content from stage start; "
                    "write real content or pass --allow-placeholder"
                )
                continue
            if is_ph:
                placeholder_accepted = True
                notes.append(f"{path.name}: placeholder accepted via --allow-placeholder")
            data["status"] = status
            existing = data.get("evidence_refs") or []
            if evidence:
                data["evidence_refs"] = list(dict.fromkeys([*existing, *evidence]))
            pending_writes.append((path, data, None))
            updated.append(str(path))
            continue

        if path.suffix.lower() in {".diff", ".patch"}:
            # 原始 patch 不加/不校验 frontmatter；内容保持原样。
            updated.append(str(path))
            continue

        fm, body = _frontmatter(text)
        if not fm:
            if not repair_frontmatter:
                errors.append(
                    f"{path}: missing frontmatter; keep the stage-start frontmatter "
                    "or pass --repair-frontmatter"
                )
                continue
            fm = {
                "task_id": task_id,
                "author_role": role if role in ROLES else "conductor",
                "created_at": _now(),
                "status": status,
                "evidence_refs": ["frontmatter-repaired"],
                "confidence": "unknown",
            }
            body = text
            frontmatter_repaired = True
            notes.append(f"{path.name}: frontmatter missing; repaired with defaults")
        if path == report_target and report_text is not None:
            # 角色报告本身可能带 frontmatter；只取其正文，避免与 stage-start
            # 的 frontmatter 叠加成两份（验收测试发现）。
            report_fm, report_body = _frontmatter(report_text)
            body = report_body if report_fm else report_text
        is_ph = status in _REVIEW_STATUSES and _is_placeholder(body)
        if is_ph and not allow_placeholder:
            errors.append(
                f"{path}: still placeholder content from stage start; "
                "write real content or pass --allow-placeholder"
            )
            continue
        if is_ph:
            placeholder_accepted = True
            notes.append(f"{path.name}: placeholder accepted via --allow-placeholder")
        fm["status"] = status
        existing = fm.get("evidence_refs") or []
        if evidence:
            fm["evidence_refs"] = list(dict.fromkeys([*existing, *evidence]))
        raw_conf = str(fm.get("confidence") or "").strip().lower()
        mapped = _normalize_confidence(raw_conf)
        if mapped and mapped != raw_conf:
            fm["confidence"] = mapped
            notes.append(f"{path.name}: confidence {raw_conf} -> {mapped}")
        if schema is not None:
            errors.extend(f"{path}: {e}" for e in validate_schema(fm, schema))
        pending_writes.append((path, fm, body))
        updated.append(str(path))
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
            data={"stage": stage_id, "files": updated},
        )

    budget = effective_budget(
        vault, role=role,
        mode=str(state.get("mode") or ""), industry=str(state.get("industry") or ""),
    )
    max_calls = budget.get("max_tool_calls")
    max_tokens = budget.get("max_tokens")
    prior_calls = _prior_tool_calls(project_dir, task_id, role, stage_id)
    cumulative_calls = (
        prior_calls + tool_calls if tool_calls is not None else None
    )
    over_budget = (
        cumulative_calls is not None
        and isinstance(max_calls, int)
        and cumulative_calls > max_calls
    )
    prior_tokens = _prior_tokens(project_dir, task_id, role, stage_id)
    cumulative_tokens = (
        prior_tokens + tokens_value if tokens_value is not None else None
    )
    over_token_budget = (
        cumulative_tokens is not None
        and isinstance(max_tokens, int)
        and cumulative_tokens > max_tokens
    )
    prior_budget_accepted = _prior_budget_accepted(
        project_dir, task_id, role, stage_id
    )
    budget_over = over_budget or over_token_budget
    budget_accepted = budget_over and (allow_budget or prior_budget_accepted)
    budget_inherited = budget_over and prior_budget_accepted and not allow_budget
    if budget_over and not budget_accepted:
        messages: list[str] = []
        if over_budget:
            messages.append(
                f"cumulative tool_calls {cumulative_calls} "
                f"(prior {prior_calls} + this {tool_calls}) "
                f"> budget {max_calls} for role {role}"
            )
        if over_token_budget:
            messages.append(
                f"cumulative tokens {cumulative_tokens} "
                f"(prior {prior_tokens} + this {tokens_value}) "
                f"> budget {max_tokens} for role {role}"
            )
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": "; ".join(messages)}],
            next_actions=[
                "rerun with --allow-budget to accept the overrun, or split the stage work",
            ],
            data={
                "stage": stage_id,
                "role": role,
                "tool_calls": tool_calls,
                "prior_tool_calls": prior_calls,
                "cumulative_tool_calls": cumulative_calls,
                "max_tool_calls": max_calls,
                "tokens": tokens_value,
                "prior_tokens": prior_tokens,
                "cumulative_tokens": cumulative_tokens,
                "max_tokens": max_tokens,
                "files": updated,
            },
        )

    max_loops_raw = (pb.get("budgets") or {}).get("max_review_loops")
    max_loops = (
        max_loops_raw
        if isinstance(max_loops_raw, int) and not isinstance(max_loops_raw, bool)
        else None
    )
    prior_loops = _prior_review_loops(project_dir, task_id, stage_id)
    review_loops = prior_loops + (1 if status == "changes_requested" else 0)
    loop_over = (
        status == "changes_requested"
        and max_loops is not None
        and review_loops > max_loops
    )
    if loop_over and not allow_loop:
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "contract",
                "message": (
                    f"review loop {review_loops} > max_review_loops {max_loops} "
                    f"for stage {stage_id}"
                ),
            }],
            next_actions=[
                "set --status blocked and escalate to the user, or rerun with --allow-loop",
            ],
            data={
                "stage": stage_id,
                "status": status,
                "review_loops": review_loops,
                "prior_review_loops": prior_loops,
                "max_review_loops": max_loops,
                "files": updated,
            },
        )

    if not dry_run:
        for path, payload, body in pending_writes:
            if body is None:
                write_text_lf(
                    path,
                    json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                )
            else:
                _write_handoff(path, payload, body)

    warnings: list[str] = list(notes) + pre_warnings
    if lean_escape:
        warnings.append(
            f"lean_escape recorded: {lean_reason or '(no reason)'}; "
            "predecessor/role lifecycle checks skipped"
        )
    accept_how = (
        "inherited from an earlier stage for this task+role"
        if budget_inherited
        else "accepted via --allow-budget"
    )
    if over_budget:
        warnings.append(
            f"cumulative tool_calls {cumulative_calls} (prior {prior_calls} + "
            f"this {tool_calls}) > budget {max_calls} ({accept_how})"
        )
    elif tool_calls is None and isinstance(max_calls, int):
        warnings.append(
            f"tool_calls not provided; budget {max_calls} not enforced"
        )
    if over_token_budget:
        warnings.append(
            f"cumulative tokens {cumulative_tokens} (prior {prior_tokens} + "
            f"this {tokens_value}) > budget {max_tokens} ({accept_how})"
        )
    if loop_over:
        warnings.append(
            f"review loop {review_loops} > max_review_loops {max_loops} "
            "(accepted via --allow-loop)"
        )
    artifacts: list[str] = []
    for p in files:
        try:
            artifacts.append(p.relative_to(project_dir).as_posix())
        except ValueError:
            artifacts.append(str(p))
    candidate_info: dict | None = None
    if not dry_run:
        try:
            from aiflow.tools.memory_candidates import build_stage_candidates

            cr = build_stage_candidates(
                project, task_id, stage_id, status, artifacts, vault_root=vault,
            )
            if cr.ok:
                candidate_info = cr.data
            else:
                warnings.append(
                    f"memory candidates skipped: {cr.errors[0].message if cr.errors else 'unknown error'}"
                )
        except Exception as e:  # noqa: BLE001 - candidate generation must not break a stage
            warnings.append(f"memory candidates skipped: {e}")
    if not dry_run and lean_escape:
        _append_event(project_dir, {
            "ts": _now(),
            "task_id": task_id,
            "stage": stage_id,
            "role": role,
            "event": "lean_escape",
            "reason": lean_reason or "",
            "approved_by": "policy" if allow_skip_role else "user",
            "missing_roles": missing_roles,
            "predecessor_errors": predecessor_errors,
        })
    if not dry_run:
        _append_event(project_dir, {
            "ts": _now(),
            "task_id": task_id,
            "stage": stage_id,
            "role": role,
            "event": "stage_end",
            "playbook": pb_name,
            "status": status,
            "execution": str(
                stage.get("execution")
                or ("conductor" if role == "conductor" else "agent")
            ),
            "adherence": adherence,
            "planned_roles": _roles_from_playbook(pb)[1],
            "observed_roles": _roles_from_events(project_dir),
            "tokens_source": "manual" if tokens_value is not None else "unknown",
            "evidence_refs": list(evidence or []),
            "artifacts": artifacts,
            "tool_calls": tool_calls,
            "tool_calls_cumulative": cumulative_calls,
            "tokens": tokens_value,
            "tokens_cumulative": cumulative_tokens,
            "max_tokens": max_tokens,
            "review_loops": review_loops,
            "placeholder_accepted": placeholder_accepted,
            "frontmatter_repaired": frontmatter_repaired,
            "budget_accepted": budget_accepted,
            "budget_inherited": budget_inherited,
            "budget_warning": warnings[0] if warnings else None,
            "candidates": (candidate_info or {}).get("path"),
        })

    next_stage_obj = _next_stage(pb, project_dir, task_id)
    next_stage = str((next_stage_obj or {}).get("id") or "") or None
    if next_stage is None and status in _REVIEW_STATUSES:
        task_status = "done"
    elif status in {"blocked", "changes_requested", "needs_user_answers"}:
        task_status = status
    else:
        # Task-level status stays draft while the playbook is still in progress.
        task_status = "draft"
    if not dry_run:
        _update_task_md_status(project_dir, task_id, task_status)
        ssr = set_state(
            project,
            active_stage=next_stage or "",
            vault_root=vault,
            dry_run=False,
        )
        if not ssr.ok:
            warnings.append(
                f"could not update active_stage: {ssr.errors[0].message if ssr.errors else 'unknown error'}"
            )
        state.setdefault("project", {})["active_stage"] = next_stage or ""
        state["project"]["playbook"] = pb_name
        if role in ROLES:
            state["role"] = role
        _refresh_packet(
            project_dir=project_dir,
            project_name=project,
            task=task_id,
            playbook_name=pb_name,
            playbook=pb,
            state=state,
            vault=vault,
        )
        # PROJECT.md 也是派生视图：stage finish 后 active_stage 已推进，需同步，
        # 否则会出现 PROJECT.md=scope / state=architecture 的不一致。
        update_project_md(project, state, vault_root=vault, dry_run=False)
        from aiflow.core import session_lock
        session_lock.release(vault, project)
    memory_info: dict | None = None
    memory_confirmation_pending = False
    memory_gate_declared = any(
        isinstance(g, dict) and g.get("id") == "memory_confirmation"
        for g in (pb.get("user_gates") or [])
    )
    if (
        memory_gate_declared
        and not _gate_approved(project_dir, task_id, "memory_confirmation")
    ):
        memory_confirmation_pending = True
    if not dry_run and status in {"ready_for_review", "verified", "approved", "done"}:
        if memory_confirmation_pending:
            warnings.append(
                "memory_confirmation gate pending; memory not written; "
                "review `aiflow project candidates list` and approve the gate"
            )
        else:
            try:
                from aiflow.tools.memory_store import append_memory, lead_summary

                text_for_memory = report_text or ""
                if not text_for_memory and report_target is not None and report_target.is_file():
                    text_for_memory = report_target.read_text(
                        encoding="utf-8", errors="replace"
                    )
                if not text_for_memory:
                    for candidate in updated:
                        candidate_path = Path(candidate)
                        if candidate_path.suffix.lower() == ".md" and candidate_path.is_file():
                            text_for_memory = candidate_path.read_text(
                                encoding="utf-8", errors="replace"
                            )
                            break
                fm_for_memory = (
                    _frontmatter(text_for_memory)[0] if text_for_memory else {}
                )
                type_by_stage = {
                    "adr": "decision", "decisions": "decision", "risks": "risk",
                }
                mem = append_memory(
                    project,
                    type=type_by_stage.get(stage_id, "summary"),
                    summary=lead_summary(text_for_memory)
                    or f"stage {stage_id} finished ({status})",
                    anchors=[
                        stage_id, *artifacts, *[str(x) for x in (evidence or [])]
                    ],
                    task=task_id,
                    stage=stage_id,
                    role=role,
                    evidence_refs=[str(x) for x in (evidence or [])],
                    confidence=str(fm_for_memory.get("confidence") or "inferred"),
                    vault_root=vault,
                    dedupe_summary=True,
                )
                memory_info = {"ok": mem.ok, **(mem.data or {})}
            except Exception as exc:  # noqa: BLE001 - memory must not break stage finish
                memory_info = {"ok": False, "error": str(exc)}
            if memory_info and not memory_info.get("ok"):
                warnings.append(
                    f"memory record skipped: {memory_info.get('error') or 'unknown'}"
                )

    usage_info: dict | None = None
    if not dry_run and (usage_transcript or usage_latest):
        try:
            from aiflow.tools.usage import usage_import

            cc_root = usage_cc_project_root or _state_profile_root(state, vault, project)
            since_ts = _last_stage_start_ts(project_dir, task_id, stage_id)
            ur = usage_import(
                transcript=usage_transcript,
                latest=usage_latest,
                cc_project_root=cc_root,
                project=project,
                task=task_id,
                stage=stage_id,
                role=role,
                since=since_ts,
                force=usage_force,
                vault_root=vault,
            )
            if ur.ok:
                usage_info = ur.data
                warnings.extend(str(w) for w in (ur.warnings or []))
            else:
                warnings.append(
                    "usage import failed: "
                    + (ur.errors[0].message if ur.errors else "unknown error")
                )
        except Exception as exc:  # noqa: BLE001 - usage must not break stage finish
            warnings.append(f"usage import skipped: {exc}")

    lines = [
        f"# Stage `{stage_id}` finished",
        "",
        f"- task: `{task_id}`",
        f"- status: `{status}`",
        f"- files: {len(files)}",
        f"- next stage: `{next_stage}`" if next_stage else "- next stage: (none)",
    ]
    if usage_info:
        event = usage_info.get("event") or {}
        if usage_info.get("skipped"):
            lines.append(f"- usage: skipped ({usage_info.get('skipped')})")
        else:
            lines.append(
                f"- usage: total={event.get('total_tokens', 0)} "
                f"tool_calls={event.get('tool_calls', 0)} "
                f"source={event.get('source', 'transcript')}"
            )
    if warnings:
        lines += ["", "## warnings", ""] + [f"- {w}" for w in warnings]
    text = "\n".join(lines) + "\n"
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "task": task_id,
            "stage": stage_id,
            "status": status,
            "execution": str(
                stage.get("execution")
                or ("conductor" if role == "conductor" else "agent")
            ),
            "adherence": adherence,
            "lean_escape": bool(lean_escape),
            "tokens_source": "manual" if tokens_value is not None else "unknown",
            "files": updated,
            "next_stage": next_stage,
            "artifacts": artifacts,
            "report_written": str(report_target) if report_target is not None else None,
            "tool_calls": tool_calls,
            "prior_tool_calls": prior_calls,
            "cumulative_tool_calls": cumulative_calls,
            "tokens": tokens_value,
            "prior_tokens": prior_tokens,
            "cumulative_tokens": cumulative_tokens,
            "max_tokens": max_tokens,
            "budget_accepted": budget_accepted,
            "budget_inherited": budget_inherited,
            "token_budget_enforced": tokens_value is not None and isinstance(max_tokens, int),
            "review_loops": review_loops,
            "max_review_loops": max_loops,
            "placeholder_accepted": placeholder_accepted,
            "frontmatter_repaired": frontmatter_repaired,
            "warnings": warnings,
            "candidates": candidate_info or {},
            "usage": usage_info,
            "memory": memory_info,
            "memory_confirmation_pending": memory_confirmation_pending,
            "markdown": text,
            "dry_run": dry_run,
        },
    )


def _role_max_tool_calls(vault: Path, role: str) -> int | None:
    """读取 vault/roles/<role>/role.yaml 的 stop_rules.max_tool_calls。"""
    from aiflow.core.budgets import budgets_enabled

    if not budgets_enabled(vault):
        return None
    path = vault / "roles" / role / "role.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    raw = (data.get("stop_rules") or {}).get("max_tool_calls")
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def _role_context(project: str, stage_id: str, role: str, task: str | None, vault_root):
    """Return (project_dir, task_id, playbook_name, stage, error)."""
    vault = _vault_root(vault_root)
    project_dir = vault / "projects" / project
    if not project_dir.is_dir():
        return None, None, None, None, f"vault project not found: {project_dir}"
    sr = load_state(project, vault_root=vault)
    if not sr.ok:
        return None, None, None, None, sr.errors[0].message if sr.errors else "state load failed"
    state = sr.data["state"]
    project_state = state.get("project") or {}
    task_id = task or str(project_state.get("active_task") or "")
    if not task_id:
        return None, None, None, None, "no active task; run `aiflow conductor start` first"
    if role not in ROLES:
        return None, None, None, None, f"unknown role: {role!r} (choose from {sorted(ROLES)})"
    pb_name = str(project_state.get("playbook") or "")
    pb, err = _load_playbook(pb_name, vault)
    if err:
        return None, None, None, None, err
    stage = _find_stage(pb, stage_id)
    if stage is None:
        return None, None, None, None, f"stage {stage_id!r} not found in playbook {pb_name!r}"
    return project_dir, task_id, pb_name, stage, None


def conductor_role_start(
    *,
    project: str,
    stage_id: str,
    role: str,
    task: str | None = None,
    tools: list[str] | None = None,
    allow_hat: bool = False,
    execution: str | None = None,
    reason: str | None = None,
    allow_execution_override: bool = False,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """Record `role_start` for the current stage (main CC calls this before a subagent).

    派发前硬校验（role guard 接入 conductor 派发）：
    - role.yaml 必须存在且可读；
    - 派发角色必须等于 stage 角色，跨角色帽子需显式 `allow_hat`；
    - 若声明了 `tools`，每个工具必须在 role.yaml 的 `tools` 白名单内。
    """
    project_dir, task_id, pb_name, stage, err = _role_context(
        project, stage_id, role, task, vault_root,
    )
    if err:
        return _failure(err)
    vault = _vault_root(vault_root)
    role_data, role_err = load_role(role, vault_root=vault)
    if role_err:
        return _failure(
            role_err,
            actions=[f"create vault/roles/{role}/role.yaml or choose from {sorted(ROLES)}"],
        )
    assert role_data is not None
    stage_role = str((stage or {}).get("role") or "")
    stage_execution = str((stage or {}).get("execution") or (
        "conductor" if stage_role == "conductor" else "agent"
    ))
    execution = str(execution or stage_execution)
    if execution not in {"hat", "agent"}:
        return _failure(
            f"invalid execution for role start: {execution!r} (choose hat or agent)",
            actions=["conductor stages are executed by the main CC; do not role start them"],
        )
    if role == "reviewer" and execution != "agent":
        return _failure(
            "reviewer must run as agent; a reviewer hat would review its own work",
        )
    if execution == "hat" and role not in HAT_ELIGIBLE:
        return _failure(
            f"role {role!r} is agent-only; hat is allowed only for {sorted(HAT_ELIGIBLE)}",
            actions=["rerun with --execution agent"],
        )
    if execution != stage_execution and not allow_execution_override:
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "contract",
                "message": (
                    f"execution {execution!r} does not match planned "
                    f"{stage_execution!r} for stage {stage_id!r}"
                ),
            }],
            next_actions=[
                "dispatch the planned execution, or rerun with "
                "--allow-execution-override --reason '...'",
            ],
            data={
                "stage": stage_id,
                "planned_execution": stage_execution,
                "execution": execution,
            },
        )
    if stage_role and stage_role != role and not allow_hat:
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "contract",
                "message": (
                    f"role {role!r} does not match stage {stage_id!r} role {stage_role!r}"
                ),
            }],
            next_actions=[
                f"dispatch {stage_role!r}, or rerun with --allow-hat to record an explicit hat",
            ],
            data={"stage": stage_id, "stage_role": stage_role, "role": role},
        )
    declared_tools = [str(t) for t in (tools or [])]
    denied = []
    for tool in declared_tools:
        allowed, reason = check_action(role_data, f"tool:{tool}")
        if not allowed:
            denied.append(reason)
    if denied:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": reason} for reason in denied],
            next_actions=[
                f"grant only tools listed in vault/roles/{role}/role.yaml, "
                "or update the role contract",
            ],
            data={
                "stage": stage_id,
                "role": role,
                "declared_tools": declared_tools,
                "allowed_tools": role_data.get("tools"),
            },
        )
    if not dry_run:
        from aiflow.core import session_lock
        session_lock.heartbeat(vault, project)
    warnings: list[str] = []
    if stage_role != role:
        warnings.append(
            f"role {role!r} differs from stage {stage_id!r} role "
            f"{stage_role!r}; recorded as an explicit hat"
        )
    from aiflow.tools.skills import resolve_skills

    company = industry = ""
    sr = load_state(project, vault_root=vault)
    if sr.ok:
        st = sr.data["state"]
        company = str((st.get("project") or {}).get("company") or "")
        industry = str(st.get("industry") or "")
    skill_r = resolve_skills(
        role=role, stage=stage_id, playbook=pb_name,
        company=company, industry=industry, vault_root=vault,
    )
    resolved_skills = skill_r.data.get("skills") or []
    skill_names = [s["name"] for s in resolved_skills]
    skill_paths = [s["skill_md"] for s in resolved_skills]
    # 角色自己的 SKILL.md 是一等输入：主 CC 必须把它传给子 agent，
    # 否则只能靠 role.yaml 的契约字段临时拼 prompt。
    role_skill_path = vault / "roles" / role / "SKILL.md"
    role_skill = None
    role_skill_content: str | None = None
    if role_skill_path.is_file():
        role_skill = {
            "name": f"role/{role}",
            "path": str(role_skill_path),
            "source": "role",
        }
        skill_names.append(role_skill["name"])
        skill_paths.append(role_skill["path"])
        if execution == "hat":
            role_skill_content = role_skill_path.read_text(
                encoding="utf-8", errors="replace"
            )
    warnings.extend(skill_r.warnings)
    read_only = bool(role_data.get("read_only"))
    tools_whitelist = role_data.get("tools")
    if execution == "hat":
        agent_type = "hat"
        warnings.append(f"role {role!r} runs as a main-CC hat; no sub-agent")
    elif read_only or (
        tools_whitelist is not None and set(tools_whitelist) <= {"read", "grep"}
    ):
        agent_type = "Explore"
    else:
        agent_type = "general-purpose"
    stage_mode = str((stage or {}).get("mode") or "")
    model_by_mode = role_data.get("model_by_mode")
    if not isinstance(model_by_mode, dict):
        model_by_mode = {}
    model_hint = model_by_mode.get(stage_mode) or role_data.get("model")
    role_contract = {
        "purpose": role_data.get("purpose"),
        "stages": role_data.get("stages") or [],
        "mode": stage_mode,
        "inputs": role_data.get("inputs") or [],
        "outputs": role_data.get("outputs") or [],
        "read_first": role_data.get("read_first") or [],
        "do_not_read": role_data.get("do_not_read") or [],
        "question_protocol": role_data.get("question_protocol") or {},
        "stop_rules": role_data.get("stop_rules") or {},
        "handoff": role_data.get("handoff") or {},
        "tools": tools_whitelist,
        "recommended_tools": role_data.get("recommended_tools") or [],
        "forbidden_actions": role_data.get("forbidden_actions") or [],
        "read_only": read_only,
        "model": role_data.get("model"),
        "model_hint": model_hint,
        "model_by_mode": model_by_mode,
        "agent_type": agent_type,
        "execution": execution,
        "planned_execution": stage_execution,
        "skill_paths": skill_paths,
        "role_skill": role_skill,
    }
    row = {
        "ts": _now(),
        "task_id": task_id,
        "stage": stage_id,
        "role": role,
        "event": "role_start",
        "playbook": pb_name,
        "skills": skill_names,
        "role_skill": role_skill,
        "agent_type": agent_type,
        "mode": stage_mode,
        "stage_role": stage_role,
        "execution": execution,
        "planned_execution": stage_execution,
        "reason": reason or "",
        "declared_tools": declared_tools,
        "allow_hat": bool(allow_hat),
    }
    if not dry_run:
        _append_event(project_dir, row)
    return make_success(
        TOOL_NAME,
        data={
            "event": "role_start",
            "project": project,
            "task": task_id,
            "stage": stage_id,
            "role": role,
            "stage_role": stage_role,
            "playbook": pb_name,
            "mode": stage_mode,
            "skills": skill_names,
            "skill_paths": skill_paths,
            "role_skill": role_skill,
            "agent_type": agent_type,
            "execution": execution,
            "planned_execution": stage_execution,
            "role_skill_content": role_skill_content,
            "reason": reason or "",
            "declared_tools": declared_tools,
            "role_contract": role_contract,
            "path": str(project_dir / "events.jsonl"),
            "dry_run": dry_run,
        },
        warnings=warnings,
    )


def conductor_role_end(
    *,
    project: str,
    stage_id: str,
    role: str,
    status: str = "done",
    tool_calls: int | None = None,
    artifacts: list[str] | None = None,
    report: str | None = None,
    task: str | None = None,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """Record `role_end` (+ tool calls/artifacts/report path) for the current stage."""
    allowed = {"done", "blocked", "changes_requested", "needs_user_answers"}
    if status not in allowed:
        return _failure(f"invalid role status: {status!r}", actions=[f"choose from {sorted(allowed)}"])
    if tool_calls is not None and int(tool_calls) < 0:
        return _failure("tool_calls must be >= 0")
    project_dir, task_id, pb_name, stage, err = _role_context(
        project, stage_id, role, task, vault_root,
    )
    if err:
        return _failure(err)
    vault = _vault_root(vault_root)
    stage_role = str((stage or {}).get("role") or "")
    start_row = _last_role_start(project_dir, task_id, stage_id, role)
    execution = str((start_row or {}).get("execution") or (
        (stage or {}).get("execution")
        or ("conductor" if stage_role == "conductor" else "agent")
    ))
    matches_stage_role = (not stage_role) or (stage_role == role)
    if not matches_stage_role and not (start_row and start_row.get("allow_hat")):
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "contract",
                "message": (
                    f"role {role!r} does not match stage {stage_id!r} "
                    f"role {stage_role!r}"
                ),
            }],
            next_actions=[
                "record role_end for the stage role, or use an explicit hat at role start",
            ],
            data={"stage": stage_id, "stage_role": stage_role, "role": role},
        )
    if role == "reviewer" and execution != "agent":
        return _failure(
            "reviewer must run as agent; a reviewer hat would review its own work",
        )
    if not dry_run:
        from aiflow.core import session_lock
        session_lock.heartbeat(vault, project)
    for raw in artifacts or []:
        ap = Path(str(raw))
        if not ap.is_absolute():
            ap = project_dir / ap
        if not ap.is_file():
            return _failure(
                f"role artifact not found: {raw}",
                actions=["pass an existing artifact path (relative to the vault project dir)"],
            )
    warnings: list[str] = []
    budget = _role_max_tool_calls(vault, role)
    budget_warning = None
    if tool_calls is not None and budget is not None and int(tool_calls) > budget:
        budget_warning = (
            f"role {role!r} used {int(tool_calls)} tool calls; budget {budget}"
        )
        warnings.append(budget_warning + " (recorded; stage finish is the hard gate)")
    row = {
        "ts": _now(),
        "task_id": task_id,
        "stage": stage_id,
        "role": role,
        "event": "role_end",
        "status": status,
        "execution": execution,
        "stage_role": stage_role,
        "matches_stage_role": matches_stage_role,
        "tool_calls": int(tool_calls) if tool_calls is not None else None,
        "artifacts": list(artifacts or []),
        "report": report,
        "playbook": pb_name,
    }
    if budget_warning:
        row["budget_warning"] = budget_warning
    if not dry_run:
        _append_event(project_dir, row)
    return make_success(
        TOOL_NAME,
        data={
            "event": "role_end",
            "project": project,
            "task": task_id,
            "stage": stage_id,
            "role": role,
            "status": status,
            "execution": execution,
            "stage_role": stage_role,
            "matches_stage_role": matches_stage_role,
            "tool_calls": row["tool_calls"],
            "artifacts": row["artifacts"],
            "report": report,
            "budget": budget,
            "path": str(project_dir / "events.jsonl"),
            "dry_run": dry_run,
        },
        warnings=warnings,
    )


def conductor_context(
    *,
    profile: str | None = None,
    query: str = "",
    top_k: int = 10,
    ensure_index: bool = True,
):
    """一次调用返回“模块 + 命中符号/文件行”的上下文摘要（只读/自动补索引）。"""
    query = (query or "").strip()
    if not query:
        return _failure("query is empty", actions=['pass a symbol/word, e.g. `aiflow conductor context "lcd_update"`'])
    if top_k < 1 or top_k > 50:
        return _failure("top_k must be 1..50")

    if profile:
        pp = Path(profile).expanduser()
        if not pp.is_absolute():
            pp = (Path.cwd() / pp).resolve()
    else:
        found = resolve_profile_path(Path.cwd())
        pp = Path(found) if found else None
    if pp is None or not pp.is_file():
        return _failure(
            f"profile not found: {pp or '(cwd has no profile)'}",
            actions=["run `aiflow init <project_dir>` first, or pass --profile"],
        )
    try:
        prof = load_profile(pp)
    except Exception as e:  # noqa: BLE001
        return _failure(f"cannot load profile {pp}: {e}")

    project_yaml = pp.parent / "project.yaml"
    if ensure_index and not project_yaml.exists():
        ar = analyze_project(str(pp), force=False)
        if not ar.ok:
            return _failure(
                "analyze failed; cannot build context",
                actions=["run `aiflow analyze <profile>` and retry"],
            )

    rr = retrieve_context(str(pp), query, top_k=top_k)
    if not rr.ok:
        msg = rr.errors[0].message if rr.errors else "retrieve failed"
        return _failure(
            msg,
            actions=[f"run `aiflow analyze {pp}` if the index is missing, or use a broader query"],
        )

    results = rr.data.get("results") or []
    knowledge = None
    if project_yaml.exists():
        try:
            knowledge = load_project(project_yaml)
        except Exception:
            knowledge = None

    modules = []
    if knowledge is not None:
        modules = [
            {
                "path": m.path,
                "files": m.files,
                "symbols": m.symbols_count,
            }
            for m in knowledge.modules
        ]

    lines: list[str] = [
        f"# Conductor context: `{query}`",
        "",
        f"- project: `{prof.name}` type=`{prof.type}`",
        f"- root: `{prof.root}`",
        f"- profile: `{pp}`",
        f"- hits: {len(results)} (top_k={top_k})",
        "",
        "## 模块",
        "",
    ]
    if modules:
        for m in modules:
            lines.append(f"- `{m['path']}` files={m['files']} symbols={m['symbols']}")
    else:
        lines.append("- (no project.yaml modules; run `aiflow analyze`)")
    lines += ["", "## 命中", ""]
    if results:
        for h in results:
            lines.append(
                f"- `{h.get('file')}:{h.get('line')}` "
                f"kind=`{h.get('kind')}` symbol=`{h.get('symbol')}` score={h.get('score')}"
            )
            snippet = str(h.get("snippet") or "").strip()
            if snippet:
                lines.append("  ```")
                for s in snippet.splitlines()[:6]:
                    lines.append(f"  {s}")
                lines.append("  ```")
    else:
        lines.append("- 无命中；换更宽的关键词，或先 `aiflow analyze <profile>`。")
    warnings = rr.data.get("warnings") or []
    if warnings:
        lines += ["", "## warnings", ""] + [f"- {w}" for w in warnings]
    lines += [
        "",
        "## 下一步",
        "",
        "- 直接读上面的 `file:line`；需要更多上下文再对单文件检索。",
        "- 角色/剧本仍按 conductor packet；不要重复跑 analyze/brief/doctor。",
    ]
    markdown = "\n".join(lines) + "\n"

    return make_success(
        TOOL_NAME,
        data={
            "profile": str(pp),
            "query": query,
            "top_k": top_k,
            "count": len(results),
            "results": results,
            "modules": modules,
            "warnings": warnings,
            "markdown": markdown,
        },
    )


def conductor_status(
    *,
    profile: str | None = None,
    project: str | None = None,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
):
    """只读状态：解析当前项目并返回 dashboard 摘要（阶段/角色/下一步）。

    与 `aiflow dashboard` 同源，但允许从 cwd/profile 自动解析项目名；
    不写 state/events，不推进 stage。
    """
    from aiflow.tools.dashboard import build_dashboard, render_text

    vault = _vault_root(vault_root)
    name = (project or "").strip()
    resolved_from = "project" if name else ""

    if not name:
        pp: Path | None = None
        if profile:
            pp = Path(profile).expanduser()
            if not pp.is_absolute():
                pp = (Path.cwd() / pp).resolve()
        else:
            found = resolve_profile_path(Path.cwd())
            pp = Path(found) if found else _profile_in_data_root(data_root, Path.cwd())

        if pp is not None and pp.is_file():
            try:
                prof = load_profile(pp)
            except Exception as e:  # noqa: BLE001 - 坏 profile 直接报给用户
                return _failure(f"cannot load profile {pp}: {e}")
            name = _project_for_root(vault, prof.root) or (prof.name or "").strip()
            resolved_from = "profile" if name else ""

        if not name:
            name = _project_for_root(vault, Path.cwd()) or ""
            resolved_from = "cwd" if name else ""

    if not name:
        return _failure(
            "cannot resolve a vault project (no --project and no attached profile for cwd)",
            actions=[
                "pass --project <name>",
                "run `aiflow conductor start ...` to attach/record a project first",
                "list projects with `aiflow dashboard`",
            ],
        )

    data, err = build_dashboard(name, vault_root=vault)
    if err:
        return _failure(
            err,
            actions=["check the project name with `aiflow dashboard` or pass --project"],
        )
    assert data is not None
    payload = dict(data)
    payload["resolved_from"] = resolved_from or "project"
    payload["text"] = render_text(data)
    return make_success(TOOL_NAME, data=payload)


def conductor_lock_status(*, project: str, vault_root: str | Path | None = None):
    """只读：当前项目的 stage 锁状态。"""
    from aiflow.core import session_lock

    vault = _vault_root(vault_root)
    name = str(project or "").strip()
    if not name:
        return _failure("project is required", actions=["pass --project <name>"])
    path = session_lock.lock_path(vault, name)
    lock = session_lock.read_lock(path)
    return make_success(
        TOOL_NAME,
        data={
            "project": name,
            "path": str(path),
            "present": lock is not None,
            "fresh": session_lock.is_fresh(lock) if lock else False,
            "stale_minutes": session_lock.DEFAULT_STALE_MINUTES,
            "lock": lock,
        },
    )


def conductor_lock_release(*, project: str, vault_root: str | Path | None = None):
    """显式释放 stage 锁；用于 finish 失败/进程中断后的恢复。"""
    from aiflow.core import session_lock

    vault = _vault_root(vault_root)
    name = str(project or "").strip()
    if not name:
        return _failure("project is required", actions=["pass --project <name>"])
    released = session_lock.release(vault, name)
    return make_success(
        TOOL_NAME,
        data={"project": name, "released": released},
    )


def conductor_gate_status(*, project: str, vault_root: str | Path | None = None):
    """List the playbook's user gates and whether they are approved."""
    vault = _vault_root(vault_root)
    state, err = _load_state_or_fail(project, vault)
    if err:
        return err
    assert state is not None
    pb, _pb_name, err = _playbook_for_state(state, vault)
    if err:
        return err
    assert pb is not None
    task = str((state.get("project") or {}).get("active_task") or "")
    project_dir = _project_dir(vault, project)
    gates: list[dict] = []
    for raw in pb.get("user_gates") or []:
        if not isinstance(raw, dict):
            continue
        gate_id = str(raw.get("id") or "")
        approved = _gate_approved(project_dir, task, gate_id) if gate_id else None
        gates.append({
            "id": gate_id,
            "when": str(raw.get("when") or ""),
            "blocking": bool(raw.get("blocking")),
            "approved": bool(approved),
            "approved_at": (approved or {}).get("ts"),
            "reason": (approved or {}).get("reason"),
        })
    return make_success(
        TOOL_NAME,
        data={"project": project, "task": task, "gates": gates},
    )


def conductor_gate_approve(
    *, project: str, gate: str, reason: str = "",
    vault_root: str | Path | None = None,
):
    """Record a user approval for one playbook user_gate."""
    vault = _vault_root(vault_root)
    state, err = _load_state_or_fail(project, vault)
    if err:
        return err
    assert state is not None
    pb, pb_name, err = _playbook_for_state(state, vault)
    if err:
        return err
    assert pb is not None
    gate_id = str(gate or "").strip()
    declared = {
        str(g.get("id") or "")
        for g in (pb.get("user_gates") or []) if isinstance(g, dict)
    }
    if gate_id not in declared:
        return _failure(
            f"gate {gate_id!r} is not declared by playbook {pb_name!r}",
            actions=[f"choose from {sorted(declared)}"],
        )
    task = str((state.get("project") or {}).get("active_task") or "")
    if not task:
        return _failure("active_task is empty", actions=["run `aiflow conductor start` first"])
    project_dir = _project_dir(vault, project)
    existing = _gate_approved(project_dir, task, gate_id)
    if existing:
        return make_success(
            TOOL_NAME,
            data={"project": project, "task": task, "gate": gate_id,
                  "approved": True, "duplicate": True, "event": existing},
        )
    row = {
        "ts": _now(),
        "task_id": task,
        "event": "gate_approved",
        "gate": gate_id,
        "approved_by": "user",
        "reason": reason or "",
    }
    _append_event(project_dir, row)
    return make_success(
        TOOL_NAME,
        data={"project": project, "task": task, "gate": gate_id,
              "approved": True, "reason": reason or "", "event": row},
    )


def _suggest_playbook(
    name: str,
    vault: Path,
) -> tuple[str, str]:
    """Return (first_role, error) for a playbook; role falls back to project-analyst."""
    pb, err = _load_playbook(name, vault)
    if err or pb is None:
        return "project-analyst", err or f"unknown playbook {name!r}"
    first, _roles = _roles_from_playbook(pb)
    return first, ""


def _playbook_description(name: str, vault: Path) -> str:
    pb, err = _load_playbook(name, vault)
    if err or pb is None:
        return ""
    return str(pb.get("description") or "")


def conductor_suggest(
    *,
    profile: str | None = None,
    project: str | None = None,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    analyze: bool = False,
):
    """Read-only route/role suggestion; always requires user confirmation."""
    if profile:
        pp = Path(profile).expanduser()
        if not pp.is_absolute():
            pp = (Path.cwd() / pp).resolve()
    else:
        found = resolve_profile_path(Path.cwd())
        pp = Path(found) if found else None
        if pp is None and project:
            # `--project` 已在 vault 里 attach 过时，从 state.execution.profile
            # 解析，避免要求用户再传 --profile（与 conductor status 的体验一致）。
            vault = _vault_root(vault_root)
            st = load_state(project, vault_root=vault)
            if st.ok:
                execution = ((st.data["state"].get("project") or {}).get("execution") or {})
                raw = str(execution.get("profile") or "").strip()
                if raw:
                    candidate = Path(raw).expanduser()
                    if not candidate.is_absolute():
                        candidate = (vault / "projects" / project / candidate).resolve()
                    if candidate.is_file():
                        pp = candidate
        if pp is None:
            pp = _profile_in_data_root(data_root, Path.cwd())
    if pp is None or not pp.is_file():
        return _failure(
            f"profile not found: {pp or '(cwd has no profile)'}",
            actions=["run `aiflow init <project_dir>` first, or pass --profile"],
        )
    try:
        prof = load_profile(pp)
    except Exception as e:  # noqa: BLE001
        return _failure(f"cannot load profile {pp}: {e}")

    vault = _vault_root(vault_root)
    brief_r = brief(profile_path=str(pp))
    brief_data = brief_r.data if brief_r.ok else {}
    proj = brief_data.get("project") or {}
    ptype = str(proj.get("type") or getattr(prof, "type", "unknown") or "unknown")
    top_dirs = [
        str(item.get("value"))
        for item in (brief_data.get("verified") or [])
        if isinstance(item, dict) and item.get("item") == "top_dir" and item.get("value")
    ]
    has_code = ptype not in {"unknown", "docs", "document"} and bool(top_dirs)
    has_docs = any(d.lower() in {"docs", "doc", "documentation"} for d in top_dirs)

    project_name = (
        project or _project_for_root(vault, prof.root) or prof.name or Path(prof.root).name
    ).strip()
    state_path = vault / "projects" / project_name / "state.yaml"
    state: dict | None = None
    if state_path.is_file():
        st = load_state(project_name, vault_root=vault)
        if not st.ok:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": st.errors[0].message if st.errors else "state load failed"}],
                next_actions=st.next_actions,
            )
        state = st.data["state"]
    project_state = (state or {}).get("project") or {}
    phase = str(project_state.get("phase") or "")
    playbook_name = str(project_state.get("playbook") or "")
    active_task = str(project_state.get("active_task") or "")
    active_stage = str(project_state.get("active_stage") or "")

    def _alt(intent: str, reason: str) -> dict:
        pb_name = _PLAYBOOK_BY_INTENT[intent]
        role, _err = _suggest_playbook(pb_name, vault)
        return {
            "action": "start",
            "intent": intent,
            "playbook": pb_name,
            "description": _playbook_description(pb_name, vault),
            "role": role,
            "reason": reason,
            "command": (
                f'aiflow conductor start --profile "{pp}" --intent {intent} '
                f'--vault-root "{vault}"'
            ),
        }

    alternatives = [
        _alt("change", "用户提出具体功能/改造需求"),
        _alt("architecture", "需要对现有系统做架构评审"),
        _alt("bug", "需要排错/定位崩溃或异常"),
        _alt("test", "需要执行一次真实测试并记录证据"),
    ]

    if state is not None and active_task and active_stage and playbook_name:
        role = str(state.get("role") or "")
        pb, _err = _load_playbook(playbook_name, vault)
        stage = _find_stage(pb, active_stage) if pb else None
        if stage is not None:
            role = str(stage.get("role") or role)
        recommended = {
            "action": "resume",
            "intent": None,
            "playbook": playbook_name,
            "description": _playbook_description(playbook_name, vault),
            "role": role,
            "reason": f"state 有未完成 stage {active_stage!r}；resume 会复用 active_task",
            "command": f'aiflow conductor start --profile "{pp}" --vault-root "{vault}"',
        }
    elif state is not None and playbook_name:
        recommended = {
            "action": "resume",
            "intent": None,
            "playbook": playbook_name,
            "description": _playbook_description(playbook_name, vault),
            "role": str(state.get("role") or ""),
            "reason": "当前 playbook 没有未完成 stage；可 resume 汇总，或选择新路线",
            "command": f'aiflow conductor start --profile "{pp}" --vault-root "{vault}"',
        }
    elif has_code:
        role, _err = _suggest_playbook("existing_code_onboarding", vault)
        recommended = {
            "action": "start",
            "intent": "onboard",
            "playbook": "existing_code_onboarding",
            "description": _playbook_description("existing_code_onboarding", vault),
            "role": role,
            "reason": "检测到代码与项目类型；先做代码接管/初分析",
            "command": (
                f'aiflow conductor start --profile "{pp}" --intent onboard '
                f'--vault-root "{vault}"'
            ),
        }
    else:
        role, _err = _suggest_playbook("project_onboarding_docs", vault)
        recommended = {
            "action": "start",
            "intent": "onboard",
            "playbook": "project_onboarding_docs",
            "description": _playbook_description("project_onboarding_docs", vault),
            "role": role,
            "reason": "未检测到可识别代码；先从文档/资料清点开始",
            "command": (
                f'aiflow conductor start --profile "{pp}" --playbook project_onboarding_docs '
                f'--intent onboard --vault-root "{vault}"'
            ),
        }

    detected = {
        "type": ptype,
        "profile_name": getattr(prof, "name", ""),
        "top_dirs": top_dirs,
        "has_code": has_code,
        "has_docs": has_docs,
        "phase": phase,
        "playbook": playbook_name,
        "active_task": active_task,
        "active_stage": active_stage,
    }
    lines = [
        "# Conductor suggestion",
        "",
        f"- project: `{project_name}`",
        f"- profile: `{pp}`",
        f"- type: `{ptype}`; top_dirs: {', '.join(top_dirs) or '(none)'}",
        f"- current: phase=`{phase}` playbook=`{playbook_name}` "
        f"active_stage=`{active_stage}`",
        "",
        "## 推荐",
        "",
        f"- action: `{recommended['action']}`",
        f"- playbook: `{recommended['playbook']}`",
        f"- description: {recommended.get('description') or '(none)'}",
        f"- role: `{recommended['role']}`",
        f"- reason: {recommended['reason']}",
        f"- command: `{recommended['command']}`",
        "",
        "## 备选",
        "",
    ]
    for alt in alternatives:
        lines.append(
            f"- `{alt['intent']}` → `{alt['playbook']}` / `{alt['role']}`：{alt['reason']}"
            f"（{alt.get('description') or 'no description'}）"
        )
    if getattr(prof, "name", "") and prof.name != project_name:
        lines.append(
            f"- note: project name `{project_name}` 与 profile.name `{prof.name}` 不一致；"
            "state/index 使用 project name。可运行 "
            f"`aiflow project sync-profile --project {project_name} --yes` 对齐。"
        )
    lines += [
        "",
        "## 注意",
        "",
        "- 这只是建议；运行 command 前先让用户确认。",
        "- 不自动切换 stage/playbook，也不写 state。",
    ]
    return make_success(
        TOOL_NAME,
        data={
            "project": project_name,
            "profile": str(pp),
            "vault": str(vault),
            "detected": detected,
            "recommended": recommended,
            "alternatives": alternatives,
            "needs_user_confirmation": True,
            "state_found": state is not None,
            "markdown": "\n".join(lines) + "\n",
        },
    )


def _auto_init_profile(project_dir: Path, data_root, dry_run: bool):
    """conductor start 未找到 profile 时，以 cwd 为项目根自动 init。

    dry-run 写到临时目录并立即删除，保证预览不落盘；真实运行写到
    data_root（或默认 workspaces）下的 profile 缓存。
    """
    from aiflow.tools.init import _scan, init_project

    # 不在任意目录（如 home）静默造 profile；只对能识别出项目类型的 cwd 自动 init。
    if _scan(project_dir).project_type == "unknown":
        return make_failure(
            "init",
            errors=[{
                "type": "env",
                "message": (
                    f"no project type detected under {project_dir}; "
                    "run `aiflow init <project_dir>` explicitly or pass --profile"
                ),
            }],
        )
    if dry_run:
        import shutil
        import tempfile

        tmp = Path(tempfile.mkdtemp(prefix="aiflow-dry-init-"))
        try:
            return init_project(str(project_dir), output_dir=str(tmp))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if data_root:
        from aiflow.core.paths import workspace_dir_for

        out_dir = str(workspace_dir_for(project_dir, data_root=Path(data_root)))
        return init_project(str(project_dir), output_dir=out_dir)
    return init_project(str(project_dir))


_REUSE_REQUIREMENT_STATUSES = {"approved", "verified", "done"}


def _reuse_requirement(
    project_dir: Path,
    source_task: str,
    target_task: str,
    *,
    dry_run: bool = False,
) -> tuple[list[str], list[str]]:
    """把已批准的 requirement.md/summary.md 复制到新 task；返回 (warnings, errors)。

    复制后的 requirement.frontmatter 改为新 task_id、status=approved，并追加
    ``reused-from:<source>`` 证据；源文件不改。
    """
    warnings: list[str] = []
    src = project_dir / "handoffs" / source_task / "requirement.md"
    if not src.is_file():
        return warnings, [f"reuse source requirement not found: {src}"]
    text = src.read_text(encoding="utf-8")
    fm, body = _frontmatter(text)
    status = str(fm.get("status") or "")
    if status not in _REUSE_REQUIREMENT_STATUSES:
        return warnings, [
            f"reuse source requirement is not approved: {source_task} "
            f"(status={status or 'unknown'})"
        ]
    dst = project_dir / "handoffs" / target_task / "requirement.md"
    if dst.is_file():
        warnings.append(f"reuse skipped: {dst} already exists")
        return warnings, []
    if dry_run:
        warnings.append(f"dry-run: would reuse requirement from {source_task}")
        return warnings, []

    fm = dict(fm)
    fm["task_id"] = target_task
    fm["status"] = "approved"
    refs = list(fm.get("evidence_refs") or [])
    ref = f"reused-from:{source_task}"
    if ref not in refs:
        refs.append(ref)
    fm["evidence_refs"] = refs
    _write_handoff(dst, fm, body)

    summary_src = project_dir / "handoffs" / source_task / "summary.md"
    summary_dst = project_dir / "handoffs" / target_task / "summary.md"
    if summary_src.is_file() and not summary_dst.exists():
        stext = summary_src.read_text(encoding="utf-8")
        sfm, sbody = _frontmatter(stext)
        if sfm:
            sfm = dict(sfm)
            sfm["task_id"] = target_task
            _write_handoff(summary_dst, sfm, sbody)
        else:
            write_text_lf(summary_dst, stext)
    warnings.append(f"reused requirement from {source_task}")
    return warnings, []


def _requirement_stage_ids(pb: dict) -> set[str]:
    """剧本里输出 requirement.md 的 stage id（用于 dry-run 预览复用后的 next stage）。"""
    ids: set[str] = set()
    for stage in pb.get("stages") or []:
        if not isinstance(stage, dict):
            continue
        for raw in stage.get("outputs") or []:
            if str(raw).replace("\\", "/").endswith("requirement.md"):
                sid = str(stage.get("id") or "")
                if sid:
                    ids.add(sid)
    return ids


def conductor_start(
    *,
    profile: str | None = None,
    project: str | None = None,
    intent: str = "onboard",
    task: str | None = None,
    playbook: str | None = None,
    quick: bool = False,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    company: str | None = None,
    industry: str | None = None,
    mode: str | None = None,
    analyze: bool = True,
    attach: bool = True,
    dry_run: bool = False,
    reuse_requirement_from: str | None = None,
    route_reason: str | None = None,
    route_candidates: list[str] | None = None,
    chosen_by: str | None = None,
):
    """一键进入 conductor 流程；返回 packet 与初始化结果。"""
    # 只有显式传参才覆盖已 attach 项目的 state；省略时保留原值。
    explicit_company, explicit_industry, explicit_mode = company, industry, mode
    company = company or "personal"
    industry = industry or "linux"
    mode = mode or "standard"
    if intent not in INTENTS:
        return _failure(f"unknown intent: {intent!r}", actions=[f"choose from {INTENTS}"])
    if industry not in INDUSTRIES:
        return _failure(f"unknown industry: {industry!r}", actions=[f"choose from {INDUSTRIES}"])
    if mode not in MODES:
        return _failure(f"unknown mode: {mode!r}", actions=[f"choose from {MODES}"])
    if quick:
        if intent == "onboard":
            intent = "change"
        if not playbook:
            playbook = QUICK_PLAYBOOK

    # 1) profile
    profile_auto_created = False
    cwd = Path.cwd()
    if profile:
        pp = Path(profile).expanduser()
        if not pp.is_absolute():
            pp = (cwd / pp).resolve()
        if not pp.is_file():
            return _failure(
                f"profile not found: {pp}",
                actions=["run `aiflow init <project_dir>` first, or pass --profile"],
            )
    else:
        # `--project` 已 attach 时，state.execution.profile 比 cwd 的 profile 更权威；
        # 子 CC 从 aiflow 仓库 cwd 启动时，cwd 可能解析到错误的 aiflow 项目 profile。
        pp = None
        if project:
            vault = _vault_root(vault_root)
            st = load_state(project, vault_root=vault)
            if st.ok:
                execution = ((st.data["state"].get("project") or {}).get("execution") or {})
                raw = str(execution.get("profile") or "").strip()
                if raw:
                    candidate = Path(raw).expanduser()
                    if not candidate.is_absolute():
                        candidate = (vault / "projects" / project / candidate).resolve()
                    if candidate.is_file():
                        pp = candidate
        if pp is None:
            found = resolve_profile_path(cwd)
            pp = Path(found) if found else None
        if pp is None:
            pp = _profile_in_data_root(data_root, cwd)
        if pp is None or not pp.is_file():
            init_r = _auto_init_profile(cwd, data_root, dry_run)
            if not init_r.ok:
                err = init_r.errors[0].message if init_r.errors else "auto-init failed"
                return _failure(
                    f"profile not found and auto-init failed: {err}",
                    actions=[
                        "run `aiflow init <project_dir>` manually, or pass --profile",
                    ],
                )
            if dry_run:
                info = init_r.data or {}
                return make_success(
                    TOOL_NAME,
                    data={
                        "dry_run": True,
                        "profile_missing": True,
                        "profile": None,
                        "project_dir": str(cwd),
                        "project_type": info.get("project_type"),
                        "build_system": info.get("build_system"),
                        "detected_files": info.get("detected_files") or [],
                        "gaps": info.get("gaps") or [],
                        "intent": intent,
                        "playbook": _PLAYBOOK_BY_INTENT[intent],
                        "role": _ROLE_BY_INTENT[intent],
                        "phase": _PHASE_BY_INTENT[intent],
                        "next_actions": [
                            f"aiflow init {cwd}",
                            f"aiflow conductor start --intent {intent}",
                        ],
                    },
                    warnings=[
                        "profile not found; dry-run preview only (nothing written). "
                        "Run `aiflow init` or rerun conductor start without --dry-run "
                        "to auto-create it."
                    ],
                )
            pp = Path(init_r.data["profile_yaml"])
            profile_auto_created = True
    try:
        prof = load_profile(pp)
    except Exception as e:  # noqa: BLE001 - load_profile raises ValueError
        return _failure(f"cannot load profile {pp}: {e}")

    # 2) brief / doctor / analyze
    # quick：小改动不跑侦察/分析，直接建轻量 task；需要时再显式 analyze。
    if quick:
        brief_data = None
        doctor_data = None
        analyze_data = None
    else:
        brief_r = brief(profile_path=str(pp))
        brief_data = brief_r.data if brief_r.ok else None
        doctor_r = run_doctor(str(pp))
        doctor_data = doctor_r.to_dict()
        analyze_data = None
        if analyze and not dry_run:
            an_r = analyze_project(str(pp), force=False)
            if an_r.ok:
                analyze_data = an_r.data

    # 3) project / vault
    vault = _vault_root(vault_root)
    seed_result = ensure_vault_seeded(vault, dry_run=dry_run)
    if not seed_result.get("ok"):
        return _failure(
            str(seed_result.get("error") or "vault seed failed"),
            actions=[
                "run `aiflow setup --seed-vault --vault-root <vault>`",
                "or copy your personal vault/roles, vault/playbooks and vault/skills into the target vault",
            ],
        )
    seed_warnings = [str(x) for x in (seed_result.get("warnings") or [])]
    attached = _project_for_root(vault, prof.root)
    project_name = (project or attached or prof.name or Path(prof.root).name or "").strip()
    if not project_name or not PROJECT_NAME_RE.fullmatch(project_name):
        return _failure(
            f"invalid project name: {project_name!r}",
            actions=["pass --project with letters/digits/._-"],
        )
    project_dir = vault / "projects" / project_name
    state_path = project_dir / "state.yaml"

    state: dict | None = None
    if state_path.is_file():
        st = load_state(project_name, vault_root=vault)
        if not st.ok:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": st.errors[0].message if st.errors else "state load failed"}],
                next_actions=st.next_actions,
            )
        state = st.data["state"]
    else:
        if not attach:
            return _failure(
                f"vault project not found: {project_dir}",
                actions=["remove --no-attach or run `aiflow project attach` first"],
            )
        ar = attach_project(
            prof.root,
            name=project_name,
            company=company,
            industry=industry,
            mode=mode,
            vault_root=vault,
            data_root=data_root,
            profile_path=pp,
            dry_run=dry_run,
        )
        if not ar.ok:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": ar.errors[0].message if ar.errors else "attach failed"}],
                next_actions=ar.next_actions,
            )
        if dry_run:
            state = {
                "version": 1,
                "project": {
                    "name": project_name,
                    "phase": "code_init",
                    "playbook": "",
                    "active_task": "",
                    "roles_used": [],
                },
                "role": "project-analyst",
            }
        else:
            st = load_state(project_name, vault_root=vault)
            if not st.ok:
                return _failure(f"state not created for {project_name}")
            state = st.data["state"]

    project_state = (state or {}).get("project") or {}
    old_phase = str(project_state.get("phase") or "")
    active_task_before = str(project_state.get("active_task") or "").strip()
    playbook_before = str(project_state.get("playbook") or "").strip()

    # 4) playbook：显式 > 显式 quick > 已有 playbook（仅 onboard）> 拒绝隐式路由。
    if playbook:
        playbook_name = playbook
    elif quick:
        playbook_name = _PLAYBOOK_BY_INTENT[intent]
    elif intent == "onboard":
        playbook_name = (
            str(project_state.get("playbook") or "").strip()
            or _PLAYBOOK_BY_INTENT["onboard"]
        )
    else:
        return _failure(
            f"explicit --playbook is required for intent {intent!r}; "
            "aiflow no longer auto-routes non-onboard tasks",
            actions=[
                f"aiflow playbook list --vault-root {vault}",
                f"aiflow conductor start --project {project_name} --intent {intent} "
                f"--playbook <name> --chosen-by user",
            ],
            data={
                "intent": intent,
                "suggested": _PLAYBOOK_BY_INTENT[intent],
            },
        )
    pb, err = _load_playbook(playbook_name, vault)
    if err:
        return _failure(err, actions=["run `aiflow playbook list --vault-root <vault>`"])
    assert pb is not None
    first_role, planned_roles = _roles_from_playbook(pb)

    # ADR-102: route choice audit. aiflow only records; the main CC/user chooses.
    candidates = [str(c).strip() for c in (route_candidates or []) if str(c).strip()]
    if playbook_name not in candidates:
        candidates.insert(0, playbook_name)
    if chosen_by not in {"user", "auto", "fallback"}:
        chosen_by = "user" if (playbook or quick) else "fallback"

    # 5) task / handoff
    task_id = (task or "").strip()
    if task_id:
        task_id = _normalize_task_id(task_id)
        if not task_id:
            return _failure(
                f"invalid task id: {task!r}",
                actions=[
                    "use letters/digits/hyphen; the T- prefix is added automatically",
                ],
            )
    if not task_id:
        active = str(project_state.get("active_task") or "").strip()
        same_playbook = str(project_state.get("playbook") or "").strip() == playbook_name
        active_done = bool(
            active and same_playbook and project_dir.is_dir()
            and _task_done(project_dir, active, pb)
        )
        task_id = (
            active if (active and same_playbook and not active_done)
            else _unique_task_id(intent, project_dir)
        )
    task_dir = project_dir / "handoffs" / task_id
    task_dir_existed = task_dir.is_dir()
    if not dry_run:
        hr = init_handoff(project_name, task_id, vault_root=vault)
        if not hr.ok:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": hr.errors[0].message if hr.errors else "handoff init failed"}],
                next_actions=hr.next_actions,
            )

    # 5a) 延续任务：复用上一轮已批准的 requirement，跳过 requirement stage。
    reuse_source_task: str | None = None
    reuse_warnings: list[str] = []
    reuse_assume_complete: set[str] = set()
    if reuse_requirement_from:
        reuse_source_task = _normalize_task_id(str(reuse_requirement_from))
        if not reuse_source_task:
            return _failure(
                f"invalid --reuse-requirement-from: {reuse_requirement_from!r}",
                actions=["use a task id like T-my-task (T- is added automatically)"],
            )
        if reuse_source_task == task_id:
            reuse_warnings.append("reuse source equals target task; nothing copied")
        elif not _requirement_stage_ids(pb):
            reuse_warnings.append(
                f"ignored --reuse-requirement-from: playbook {playbook_name!r} "
                "has no requirement stage"
            )
        else:
            rw, re = _reuse_requirement(
                project_dir, reuse_source_task, task_id, dry_run=dry_run,
            )
            reuse_warnings.extend(rw)
            if re:
                if not dry_run and not task_dir_existed:
                    # init_handoff created a task dir before the reuse source was
                    # validated; do not leave an empty half-task behind.
                    try:
                        for item in task_dir.iterdir():
                            if item.is_file() or item.is_symlink():
                                item.unlink()
                        task_dir.rmdir()
                    except OSError:
                        pass
                return _failure(
                    re[0],
                    actions=[
                        "check the source task id",
                        "finish/approve the source task's requirement stage first",
                    ],
                )
            if dry_run:
                reuse_assume_complete = _requirement_stage_ids(pb)

    # 5b) roles history: only roles that actually ran, not the whole playbook plan
    task_changed = task_id != active_task_before
    playbook_changed = playbook_name != playbook_before
    event_roles = _roles_from_events(project_dir)
    if event_roles:
        history_roles = event_roles
    elif task_changed:
        history_roles = [first_role]
    else:
        history_roles = list(project_state.get("roles_used") or [])
        if first_role not in history_roles:
            history_roles.append(first_role)

    # 6) state
    next_stage = _next_stage(
        pb, project_dir, task_id,
        assume_complete=reuse_assume_complete or None,
    )
    if not dry_run:
        _sync_stale_task_status(project_dir, task_id, pb)
    active_stage_id = str((next_stage or {}).get("id") or "")
    target_phase = _PHASE_BY_INTENT[intent]
    phase_arg: str | None = None
    warnings: list[str] = list(seed_warnings)
    warnings.extend(reuse_warnings)

    # ADR-102 Phase 3: implicit, bounded, phase-neutral project bootstrap.
    bootstrap_info: dict | None = None
    try:
        from aiflow.tools.bootstrap import bootstrap_project

        br = bootstrap_project(
            project_name,
            project_dir=project_dir,
            profile_path=pp,
            state=state or {},
            vault=vault,
            brief_data=brief_data,
            doctor_data=doctor_data,
            analyze_data=analyze_data,
            dry_run=dry_run,
        )
        if br.ok:
            bootstrap_info = br.data
            if not dry_run and state is not None:
                state.setdefault("project", {})["bootstrap"] = {
                    "status": br.data.get("status"),
                    "mode": br.data.get("mode"),
                    "at": br.data.get("at"),
                    "artifacts": br.data.get("artifacts") or [],
                    "open_questions": br.data.get("open_questions") or 0,
                }
        else:
            warnings.append(
                "bootstrap skipped: "
                + (br.errors[0].message if br.errors else "unknown error")
            )
    except Exception as e:  # noqa: BLE001 - bootstrap must not block the task
        warnings.append(f"bootstrap skipped: {e}")

    auto_align_name = (
        bool(project)
        and project_name != prof.name
        and prof.name == Path(prof.root).name
    )
    if profile_auto_created:
        warnings.append(
            f"profile not found; auto-created at {pp} (verify build/deploy fields)"
        )
    if project_name != prof.name and not auto_align_name:
        warnings.append(
            f"project name {project_name!r} differs from profile.name {prof.name!r}; "
            f"state/index use the project name. Run "
            f"`aiflow project sync-profile --project {project_name} --yes` to align the profile."
        )
    if target_phase and old_phase != target_phase:
        if old_phase == "code_init" and target_phase == "requirement":
            phase_arg = target_phase
        elif old_phase == target_phase:
            pass
        else:
            warnings.append(
                f"phase {old_phase!r} not auto-changed to {target_phase!r}; use `aiflow state set` explicitly"
            )
    docs_paths_for_state: list[str] | None = None
    if state is not None:
        workspace = state.setdefault("workspace", {})
        docs_paths_for_state = list(workspace.get("docs_paths") or [])
        vault_docs = str(project_dir / "docs")
        if vault_docs not in docs_paths_for_state:
            docs_paths_for_state.append(vault_docs)
            workspace["docs_paths"] = docs_paths_for_state
    if dry_run and not state_path.is_file():
        # 新项目的 dry-run：没有 state.yaml 可更新，只回显计划。
        changed = {
            "phase": {"from": old_phase, "to": phase_arg or old_phase},
            "role": {"from": None, "to": first_role},
            "playbook": {"from": None, "to": playbook_name},
            "active_task": {"from": None, "to": task_id},
            "active_stage": {"from": None, "to": active_stage_id},
            "roles_used": {"from": [], "to": history_roles},
        }
    else:
        sr = set_state(
            project_name,
            phase=phase_arg,
            role=first_role,
            mode=explicit_mode,
            company=explicit_company,
            industry=explicit_industry,
            playbook=playbook_name,
            active_task=task_id,
            active_stage=active_stage_id,
            roles_used=history_roles,
            docs_paths=docs_paths_for_state,
            vault_root=vault,
            dry_run=dry_run,
        )
        if not sr.ok:
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": sr.errors[0].message if sr.errors else "state update failed"}],
                next_actions=sr.next_actions,
            )
        changed = (sr.data or {}).get("changed", {})

    if auto_align_name and not dry_run:
        from aiflow.tools.project import sync_profile_name

        sy = sync_profile_name(project_name, vault_root=vault, yes=True)
        if sy.ok:
            warnings.append(
                f"profile.name auto-aligned from {prof.name!r} to {project_name!r}"
            )
        else:
            err = sy.errors[0].message if sy.errors else "unknown error"
            warnings.append(f"profile.name auto-align failed: {err}")

    # 7) events: only on a real start/switch; pure resume should not add noise
    emit_start = task_changed or playbook_changed or bool(phase_arg)
    if not dry_run and emit_start:
        effective_phase = phase_arg or old_phase
        _append_event(project_dir, {
            "ts": _now(),
            "task_id": task_id,
            "stage": effective_phase,
            "role": first_role,
            "event": "conductor_start",
            "intent": intent,
            "playbook": playbook_name,
        })
        _append_event(project_dir, {
            "ts": _now(),
            "task_id": task_id,
            "stage": effective_phase,
            "role": first_role,
            "event": "route",
            "from": old_phase,
            "to": effective_phase,
            "playbook": playbook_name,
        })
        _append_event(project_dir, {
            "ts": _now(),
            "task_id": task_id,
            "stage": effective_phase,
            "role": first_role,
            "event": "route_choice",
            "playbook": playbook_name,
            "family": pb.get("family"),
            "variant": pb.get("variant"),
            "ladder": pb.get("ladder"),
            "candidates": candidates,
            "recommended": candidates[0],
            "chosen_by": chosen_by,
            "reason": route_reason or "",
        })

    # 8) packet（先用更新后的 state 视图，避免显示旧 phase/active_task）
    if state is not None:
        p = state.setdefault("project", {})
        if phase_arg:
            p["phase"] = phase_arg
        p["playbook"] = playbook_name
        p["active_task"] = task_id
        p["active_stage"] = active_stage_id
        p["roles_used"] = history_roles
        state["role"] = first_role
        update_project_md(project_name, state, vault_root=vault, dry_run=dry_run)

    packet = _render_packet(
        prof=prof,
        profile_path=pp,
        project_name=project_name,
        task=task_id,
        playbook_name=playbook_name,
        playbook=pb,
        state=state,
        intent=intent,
        brief_data=brief_data,
        doctor_data=doctor_data,
        analyze_data=analyze_data,
        vault=vault,
        assume_complete=reuse_assume_complete or None,
    )
    packet_path = project_dir / "handoffs" / task_id / "packet.md"
    if not dry_run:
        packet_path.parent.mkdir(parents=True, exist_ok=True)
        write_text_lf(packet_path, packet)

    ui_info: dict | None = None
    if not dry_run and not quick:
        try:
            from aiflow.core.defaults import ui_settings
            from aiflow.tools.ui_daemon import ensure_ui

            ui = ui_settings()
            if ui.get("autostart"):
                ui_data, ui_err = ensure_ui(
                    vault_root=vault,
                    port=int(ui.get("port") or 8766),
                    open_browser=True,
                    project=project_name,
                )
                if ui_err:
                    warnings.append(f"UI autostart skipped: {ui_err}")
                else:
                    ui_info = ui_data
        except Exception as e:  # noqa: BLE001 - UI failure must not break conductor
            warnings.append(f"UI autostart skipped: {e}")

    return make_success(
        TOOL_NAME,
        data={
            "profile": str(pp),
            "project": project_name,
            "task": task_id,
            "playbook": playbook_name,
            "route_choice": {
                "playbook": playbook_name,
                "family": pb.get("family"),
                "variant": pb.get("variant"),
                "ladder": pb.get("ladder"),
                "candidates": candidates,
                "recommended": candidates[0],
                "chosen_by": chosen_by,
                "reason": route_reason or "",
            },
            "phase": phase_arg or old_phase,
            "role": first_role,
            "active_stage": active_stage_id,
            "next_stage": (next_stage or {}).get("id"),
            "roles_used": history_roles,
            "playbook_roles": planned_roles,
            "packet_path": str(packet_path),
            "packet": packet,
            "brief": brief_data or {},
            "doctor": doctor_data,
            "analyze": analyze_data or {},
            "changed": changed,
            "warnings": warnings,
            "bootstrap": bootstrap_info,
            "seed": seed_result,
            "ui": ui_info,
            "quick": quick,
            "dry_run": dry_run,
            "reuse_requirement_from": reuse_source_task,
        },
    )