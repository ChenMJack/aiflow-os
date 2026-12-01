"""Career loop（P3-4 + P5-1）：复盘、问题、mentor 会话与季度复评。

位置：aiflow/tools/career.py
依赖：aiflow.core.paths、aiflow.core.schema_lite、pyyaml。
被依赖：cli.py。

边界：
- 只写 vault/personal/career；默认 dry-run；不含公司机密；
- 不调用 LLM；mentor 的提问/反馈由主 CC 以 mentor 角色完成；
- 所有写入前过 schema；路径限制在 career 目录内。
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.schema_lite import validate
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "career"
REFLECTION_TEMPLATE = """---
type: reflection
task: {task}
date: "{date}"
summary: {summary}
confidence: inferred
---

# {date} {title}

## 1. 任务与结果
- {summary}

## 2. 我原来怎么想 / 现在怎么想
- 原假设：
- 新理解：

## 3. Teach-back
{teach_backs}

## 4. 架构视角
{architecture}

## 5. 跨行业对比
{cross_industry}

## 6. 未解问题
{questions}
"""

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_QUARTER_RE = re.compile(r"^\d{4}-Q[1-4]$")
_LEARNING_STATUSES = {"todo", "in_progress", "done", "deferred"}
_QUESTION_STATUSES = {"open", "answered", "dropped"}
_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_STALE_DAYS = 90


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _career_dir(vault_root) -> Path:
    return _vault_root(vault_root) / "personal" / "career"


def _default_manifest() -> dict:
    return {
        "version": 1,
        "target_role": "tech_lead",
        "competency": [],
        "learning": [],
        "reflections": [],
        "questions": [],
        "reviews": [],
        "mentor_sessions": [],
    }


def _load_manifest(career_dir: Path) -> tuple[dict, str | None]:
    path = career_dir / "career.yaml"
    if not path.is_file():
        return _default_manifest(), None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return {}, f"cannot read career.yaml: {e}"
    if not isinstance(data, dict):
        return {}, "career.yaml must be a mapping"
    for key in ("competency", "learning", "reflections", "questions", "reviews", "mentor_sessions"):
        data.setdefault(key, [])
    data.setdefault("version", 1)
    data.setdefault("target_role", "tech_lead")
    return data, None


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug or "entry")[:40]


def _parse_date(value: str, field: str = "date") -> date:
    text = str(value or "").strip()
    if not _DATE_RE.fullmatch(text):
        raise ValueError(f"{field} must be YYYY-MM-DD: {value!r}")
    return date.fromisoformat(text)


def _quarter(day: date) -> str:
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def _validate_manifest(manifest: dict) -> list[str]:
    schema_path = TOOL_ROOT / "docs" / "schema" / "career.schema.yaml"
    if not schema_path.is_file():
        return []
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    return validate(manifest, schema)


def _save_manifest(manifest: dict, career_dir: Path):
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    _atomic_write_text(
        career_dir / "career.yaml",
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
    )
    return None


def _age_days(path: Path) -> int | None:
    try:
        return (date.today() - datetime.fromtimestamp(path.stat().st_mtime).date()).days
    except OSError:
        return None


def _recent_reflections(manifest: dict, limit: int = 5) -> list[dict]:
    items = [r for r in manifest.get("reflections", []) if isinstance(r, dict)]
    items.sort(key=lambda r: (str(r.get("date", "")), str(r.get("path", ""))), reverse=True)
    return items[:limit]


def _due_data(manifest: dict, career_dir: Path, as_of: date) -> dict:
    due_questions = []
    for q in manifest.get("questions", []):
        if not isinstance(q, dict) or q.get("status") != "open":
            continue
        try:
            review_at = _parse_date(q.get("review_at", ""), "review_at")
        except ValueError:
            continue
        if review_at <= as_of:
            due_questions.append(q)

    due_learning = []
    for item in manifest.get("learning", []):
        if not isinstance(item, dict) or item.get("status") not in {"todo", "in_progress"}:
            continue
        try:
            review_at = _parse_date(item.get("review_at", ""), "review_at")
        except ValueError:
            continue
        if review_at <= as_of:
            due_learning.append(item)

    quarter = _quarter(as_of)
    quarter_reviewed = any(
        isinstance(r, dict) and r.get("quarter") == quarter
        for r in manifest.get("reviews", [])
    )
    return {
        "as_of": as_of.isoformat(),
        "quarter": quarter,
        "quarter_review_due": not quarter_reviewed,
        "due_questions": due_questions,
        "due_learning": due_learning,
        "recent_reflections": _recent_reflections(manifest),
        "competency_age_days": _age_days(career_dir / "competency-map.md"),
        "learning_plan_age_days": _age_days(career_dir / "learning-plan.md"),
        "stale": (
            _age_days(career_dir / "competency-map.md") is None
            or _age_days(career_dir / "competency-map.md") > _STALE_DAYS
            or _age_days(career_dir / "learning-plan.md") is None
            or _age_days(career_dir / "learning-plan.md") > _STALE_DAYS
        ),
    }


def status(*, vault_root=None):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    open_questions = [q for q in manifest.get("questions", []) if q.get("status") == "open"]
    review_dates = sorted(
        q.get("review_at") for q in open_questions if q.get("review_at")
    )
    reviews = [r for r in manifest.get("reviews", []) if isinstance(r, dict)]
    sessions = [s for s in manifest.get("mentor_sessions", []) if isinstance(s, dict)]
    due = _due_data(manifest, career_dir, date.today())
    return make_success(TOOL_NAME, data={
        "path": str(career_dir / "career.yaml"),
        "target_role": manifest.get("target_role"),
        "competency": len(manifest.get("competency", [])),
        "learning": len(manifest.get("learning", [])),
        "reflections": len(manifest.get("reflections", [])),
        "questions": len(manifest.get("questions", [])),
        "open_questions": open_questions,
        "next_review_at": review_dates[0] if review_dates else None,
        "reviews": len(reviews),
        "last_review": reviews[-1].get("quarter") if reviews else None,
        "mentor_sessions": len(sessions),
        "mentor_open": sum(1 for s in sessions if s.get("status") == "open"),
        "last_mentor": sessions[-1].get("date") if sessions else None,
        "due_questions": len(due["due_questions"]),
        "due_learning": len(due["due_learning"]),
        "quarter_review_due": due["quarter_review_due"],
        "stale": due["stale"],
    })


def due(*, as_of: str | None = None, vault_root=None):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    try:
        day = _parse_date(as_of, "as_of") if as_of else date.today()
    except ValueError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])
    data = _due_data(manifest, career_dir, day)
    return make_success(TOOL_NAME, data=data)


def _mentor_packet(career_dir: Path, manifest: dict, day: date) -> str:
    due = _due_data(manifest, career_dir, day)
    q_lines = "\n".join(
        f"- {q.get('id')}（review_at {q.get('review_at')}）：{q.get('question')}"
        for q in due["due_questions"]
    ) or "- （无）"
    l_lines = "\n".join(
        f"- {item.get('id')}（review_at {item.get('review_at')}，{item.get('status')}）：{item.get('topic')}"
        for item in due["due_learning"]
    ) or "- （无）"
    r_lines = "\n".join(
        f"- {r.get('date')} {r.get('task')}：{r.get('summary')}"
        for r in due["recent_reflections"]
    ) or "- （无）"
    return f"""# Mentor session {day.isoformat()}

> 由 aiflow career mentor open 生成；不调用 LLM。
> mentor 角色先提问，再给证据化反馈；最后更新 learning-plan.md。

## 1. 到期问题
{q_lines}

## 2. 到期学习项
{l_lines}

## 3. 最近复盘
{r_lines}

## 4. 建议流程
1. 让用户用自己的话解释一个最近决策（teach-back）。
2. 对照代码/日志/复盘证据，指出一个概念/边界/权衡盲点。
3. 出 1-3 个可验证的小练习。
4. 更新 `learning-plan.md`，写 `feedback.md`。

## 5. 输出文件
- `mentor/{day.isoformat()}/feedback.md`
- `learning-plan.md`（更新后）
"""


def mentor_open(
    *,
    date_str: str | None = None,
    force: bool = False,
    vault_root=None,
    yes: bool = False,
):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    try:
        day = _parse_date(date_str, "date") if date_str else date.today()
    except ValueError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])

    rel_packet = f"mentor/{day.isoformat()}/packet.md"
    packet_path = career_dir / rel_packet
    session_id = f"M-{day.isoformat()}"
    existing = next(
        (s for s in manifest["mentor_sessions"]
         if isinstance(s, dict) and s.get("id") == session_id),
        None,
    )
    if (packet_path.exists() or existing is not None) and not force:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"mentor session already exists: {rel_packet}"}],
            next_actions=["re-run with --force to overwrite the packet/session"],
        )

    content = _mentor_packet(career_dir, manifest, day)
    session = {
        "id": session_id,
        "date": day.isoformat(),
        "status": "open",
        "packet": rel_packet,
    }
    if existing is not None:
        manifest["mentor_sessions"] = [
            session if s is existing else s for s in manifest["mentor_sessions"]
        ]
    else:
        manifest["mentor_sessions"].append(session)
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    data = {
        "date": day.isoformat(),
        "packet": str(packet_path),
        "session": session_id,
        "dry_run": not yes,
        "content_preview": content[:1200],
    }
    if not yes:
        return make_success(TOOL_NAME, data=data)
    _atomic_write_text(packet_path, content)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True})


def mentor_close(
    *,
    date_str: str,
    feedback: str,
    summary: str = "",
    vault_root=None,
    yes: bool = False,
):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    try:
        day = _parse_date(date_str, "date")
    except ValueError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])
    session_id = f"M-{day.isoformat()}"
    session = next(
        (s for s in manifest["mentor_sessions"]
         if isinstance(s, dict) and s.get("id") == session_id),
        None,
    )
    if session is None:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"mentor session not found: {session_id}"}],
            next_actions=["run `aiflow career mentor open --yes` first"],
        )
    if session.get("status") == "closed":
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"mentor session already closed: {session_id}"}],
        )

    session_dir = career_dir / "mentor" / day.isoformat()
    feedback_path = Path(feedback).expanduser()
    if not feedback_path.is_absolute():
        feedback_path = (career_dir / feedback_path)
    try:
        resolved = feedback_path.resolve()
        session_resolved = session_dir.resolve()
    except OSError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])
    if session_resolved not in resolved.parents and resolved != session_resolved:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "policy_denied", "message": f"feedback must be under {session_dir}"}],
        )
    if not resolved.is_file():
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"feedback not found: {resolved}"}],
        )

    warnings = []
    plan_path = career_dir / "learning-plan.md"
    plan_mtime = None
    try:
        plan_mtime = datetime.fromtimestamp(plan_path.stat().st_mtime).date()
    except OSError:
        pass
    if plan_mtime is None or plan_mtime < day:
        warnings.append("learning-plan.md 未在本会话日期之后更新；请确认计划已回写")

    rel_feedback = resolved.relative_to(career_dir.resolve()).as_posix()
    session["status"] = "closed"
    session["feedback"] = rel_feedback
    session["closed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    if summary:
        session["summary"] = summary
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    data = {
        "session": session_id,
        "feedback": rel_feedback,
        "closed_at": session["closed_at"],
        "dry_run": not yes,
    }
    if not yes:
        return make_success(TOOL_NAME, data=data, warnings=warnings)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True}, warnings=warnings)


def _review_content(career_dir: Path, manifest: dict, quarter: str, day: date) -> str:
    competency = manifest.get("competency", [])
    learning = manifest.get("learning", [])
    questions = manifest.get("questions", [])
    sessions = [
        s for s in manifest.get("mentor_sessions", [])
        if isinstance(s, dict) and str(s.get("date", "")).startswith(str(day.year))
    ]
    reflections = [
        r for r in manifest.get("reflections", [])
        if isinstance(r, dict) and str(r.get("date", "")).startswith(str(day.year))
    ]
    comp_lines = "\n".join(
        f"- {c.get('id')} {c.get('area')}: level {c.get('level')} (evidence {len(c.get('evidence') or [])})"
        for c in competency if isinstance(c, dict)
    ) or "- （无）"
    learning_lines = "\n".join(
        f"- {item.get('id')} {item.get('topic')}: {item.get('status')} (review_at {item.get('review_at')})"
        for item in learning if isinstance(item, dict)
    ) or "- （无）"
    open_q = [q for q in questions if isinstance(q, dict) and q.get("status") == "open"]
    answered_q = [q for q in questions if isinstance(q, dict) and q.get("status") == "answered"]
    mentor_lines = "\n".join(
        f"- {s.get('date')}: {s.get('status')} {s.get('packet')}"
        for s in sessions
    ) or "- （无）"
    return f"""# Career quarterly review — {quarter}

> 生成日期：{day.isoformat()}；目标岗位：{manifest.get('target_role')}
> 本文件只做记录与提醒；能力等级/计划由用户与 mentor 判断后更新。

## 1. 能力地图
{comp_lines}

- 地图文件：`competency-map.md`（更新后保留证据）

## 2. 学习计划
{learning_lines}

- 计划文件：`learning-plan.md`

## 3. 问题
- open: {len(open_q)}
- answered: {len(answered_q)}

## 4. Mentor 会话（本年）
{mentor_lines}

## 5. 复盘（本年）
- {len(reflections)} 条

## 6. 下季度行动（用户/mentor 填写）
- 目标：
- 证据：
- 复评日期：
"""


def review(
    *,
    quarter: str | None = None,
    summary: str = "",
    force: bool = False,
    vault_root=None,
    yes: bool = False,
):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    day = date.today()
    quarter = quarter or _quarter(day)
    if not _QUARTER_RE.fullmatch(quarter):
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"quarter must be YYYY-Qn: {quarter!r}"}],
        )
    rel_path = f"reviews/{quarter}.md"
    path = career_dir / rel_path
    existing = next(
        (r for r in manifest["reviews"]
         if isinstance(r, dict) and r.get("quarter") == quarter),
        None,
    )
    if (path.exists() or existing is not None) and not force:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"review already exists: {rel_path}"}],
            next_actions=["re-run with --force to replace this quarter's review"],
        )
    warnings = []
    for name in ("competency-map.md", "learning-plan.md"):
        age = _age_days(career_dir / name)
        if age is None or age > _STALE_DAYS:
            warnings.append(f"{name} 可能陈旧（missing 或 >{_STALE_DAYS} 天）；请更新后再复评")
    content = _review_content(career_dir, manifest, quarter, day)
    entry = {
        "id": f"RV-{quarter}",
        "quarter": quarter,
        "date": day.isoformat(),
        "path": rel_path,
        "summary": summary or "quarterly review",
        "status": "done",
    }
    if existing is not None:
        manifest["reviews"] = [entry if r is existing else r for r in manifest["reviews"]]
    else:
        manifest["reviews"].append(entry)
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    data = {
        "quarter": quarter,
        "review": str(path),
        "dry_run": not yes,
        "content_preview": content[:1200],
    }
    if not yes:
        return make_success(TOOL_NAME, data=data, warnings=warnings)
    _atomic_write_text(path, content)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True}, warnings=warnings)


def question_update(
    question_id: str,
    status: str,
    *,
    note: str = "",
    vault_root=None,
    yes: bool = False,
):
    if status not in _QUESTION_STATUSES:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"status must be one of {sorted(_QUESTION_STATUSES)}"}],
        )
    if not _ID_RE.fullmatch(str(question_id)) or str(question_id).upper() == "README":
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"unsafe question id: {question_id!r}"}],
        )
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    question = next(
        (q for q in manifest["questions"]
         if isinstance(q, dict) and q.get("id") == question_id),
        None,
    )
    if question is None:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"question not found: {question_id}"}],
        )
    question["status"] = status
    rel_path = f"questions/{question_id}.md"
    content = f"""# {question_id}

- question: {question.get('question', '')}
- status: {status}
- updated_at: {date.today().isoformat()}
- note: {note or '（无）'}
"""
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    data = {
        "question": question_id,
        "status": status,
        "note_file": str(career_dir / rel_path),
        "dry_run": not yes,
    }
    if not yes:
        return make_success(TOOL_NAME, data=data)
    _atomic_write_text(career_dir / rel_path, content)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True})


def _parse_markdown_table(path: Path) -> list[dict[str, str]]:
    """解析 Markdown 第一张表；只支持本仓库已知的简单表格格式。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    for raw in lines:
        line = raw.strip()
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", cell or "-") for cell in cells):
            continue
        if header is None:
            header = cells
            continue
        if len(cells) != len(header):
            continue
        rows.append({key: value for key, value in zip(header, cells)})
    return rows


def _clean_cell(value: str) -> str:
    text = str(value or "").strip().replace("**", "")
    if text in {"", "-", "—", "–", "N/A", "n/a", "（待补）", "(待补)"}:
        return ""
    return text


def _status_from_text(value: str) -> str | None:
    text = _clean_cell(value).lower().replace(" ", "_")
    mapping = {
        "todo": "todo", "待办": "todo", "未开始": "todo",
        "in_progress": "in_progress", "进行中": "in_progress", "在做": "in_progress",
        "done": "done", "完成": "done", "已完成": "done",
        "deferred": "deferred", "暂缓": "deferred", "延后": "deferred",
    }
    return mapping.get(text)


def _evidence_list(value: str) -> list[str]:
    text = _clean_cell(value)
    if not text:
        return []
    return [part.strip() for part in re.split(r"[；;、\n]", text) if part.strip()]


def _unique_id(prefix: str, text: str, used: set[str]) -> str:
    base = f"{prefix}-{_slug(text)}"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def import_markdown(
    *,
    competency_path: str | None = None,
    learning_path: str | None = None,
    review_at: str | None = None,
    vault_root=None,
    yes: bool = False,
):
    """把 competency-map.md / learning-plan.md 的表格同步到 manifest。

    只做确定性解析；不覆盖 Markdown；默认 dry-run；不删除 manifest 中已有项。
    """
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])

    comp_path = (
        Path(competency_path).expanduser()
        if competency_path
        else career_dir / "competency-map.md"
    )
    learn_path = (
        Path(learning_path).expanduser()
        if learning_path
        else career_dir / "learning-plan.md"
    )
    if not comp_path.is_file() and not learn_path.is_file():
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "no competency-map.md or learning-plan.md found"}],
            next_actions=["pass --competency/--learning, or create the Markdown files first"],
        )
    try:
        default_review = _parse_date(review_at, "review_at") if review_at else date.today() + timedelta(days=30)
    except ValueError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])

    warnings: list[str] = []
    added = updated = unchanged = skipped = 0

    # competency
    existing_by_area = {
        str(item.get("area", "")).strip().casefold(): item
        for item in manifest["competency"] if isinstance(item, dict)
    }
    if comp_path.is_file():
        for row in _parse_markdown_table(comp_path):
            area = _clean_cell(row.get("领域") or row.get("area") or row.get("Area") or "")
            level_text = _clean_cell(row.get("当前") or row.get("level") or "")
            if not area:
                warnings.append("competency row skipped: missing area")
                skipped += 1
                continue
            try:
                level = int(level_text)
                if not 0 <= level <= 4:
                    raise ValueError
            except ValueError:
                warnings.append(f"competency row skipped: invalid level {level_text!r} ({area})")
                skipped += 1
                continue
            evidence = _evidence_list(row.get("证据") or row.get("evidence") or "")
            item = existing_by_area.get(area.casefold())
            if item is None:
                used = {str(x.get("id")) for x in manifest["competency"] if isinstance(x, dict)}
                item = {
                    "id": _unique_id("C", area, used),
                    "area": area,
                    "level": level,
                    "evidence": evidence,
                }
                manifest["competency"].append(item)
                existing_by_area[area.casefold()] = item
                added += 1
            else:
                changed = item.get("level") != level
                item["level"] = level
                if evidence:
                    changed = changed or item.get("evidence") != evidence
                    item["evidence"] = evidence
                if changed:
                    updated += 1
                else:
                    unchanged += 1
    else:
        warnings.append(f"competency file not found: {comp_path}")

    # learning
    existing_by_topic = {
        str(item.get("topic", "")).strip().casefold(): item
        for item in manifest["learning"] if isinstance(item, dict)
    }
    if learn_path.is_file():
        for row in _parse_markdown_table(learn_path):
            topic = _clean_cell(row.get("项") or row.get("topic") or row.get("Topic") or "")
            status_text = row.get("状态") or row.get("status") or ""
            if not topic:
                warnings.append("learning row skipped: missing topic")
                skipped += 1
                continue
            status = _status_from_text(status_text)
            if status is None:
                warnings.append(f"learning row skipped: invalid status {status_text!r} ({topic})")
                skipped += 1
                continue
            item = existing_by_topic.get(topic.casefold())
            if item is None:
                used = {str(x.get("id")) for x in manifest["learning"] if isinstance(x, dict)}
                item = {
                    "id": _unique_id("L", topic, used),
                    "topic": topic,
                    "status": status,
                    "review_at": default_review.isoformat(),
                }
                manifest["learning"].append(item)
                existing_by_topic[topic.casefold()] = item
                added += 1
            else:
                changed = item.get("status") != status
                item["status"] = status
                if not item.get("review_at"):
                    item["review_at"] = default_review.isoformat()
                    changed = True
                if changed:
                    updated += 1
                else:
                    unchanged += 1
    else:
        warnings.append(f"learning file not found: {learn_path}")

    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
            warnings=warnings,
        )
    data = {
        "competency": str(comp_path),
        "learning": str(learn_path),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "skipped": skipped,
        "dry_run": not yes,
    }
    if not yes:
        return make_success(TOOL_NAME, data=data, warnings=warnings)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True}, warnings=warnings)


def learning_update(
    learning_id: str,
    status: str,
    *,
    topic: str = "",
    review_at: str | None = None,
    vault_root=None,
    yes: bool = False,
):
    if status not in _LEARNING_STATUSES:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"status must be one of {sorted(_LEARNING_STATUSES)}"}],
        )
    if not _ID_RE.fullmatch(str(learning_id)):
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"unsafe learning id: {learning_id!r}"}],
        )
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    item = next(
        (x for x in manifest["learning"]
         if isinstance(x, dict) and x.get("id") == learning_id),
        None,
    )
    try:
        if review_at:
            review_day = _parse_date(review_at, "review_at")
        elif item is not None and item.get("review_at"):
            review_day = _parse_date(str(item["review_at"]), "review_at")
        else:
            review_day = date.today() + timedelta(days=30)
    except ValueError as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": str(e)}])
    if item is None:
        if not topic.strip():
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": "topic is required for a new learning item"}],
            )
        item = {
            "id": learning_id,
            "topic": topic.strip(),
            "status": status,
            "review_at": review_day.isoformat(),
        }
        manifest["learning"].append(item)
    else:
        if topic.strip():
            item["topic"] = topic.strip()
        item["status"] = status
        item["review_at"] = review_day.isoformat()
    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )
    data = {
        "learning": learning_id,
        "status": status,
        "review_at": item["review_at"],
        "dry_run": not yes,
    }
    if not yes:
        return make_success(TOOL_NAME, data=data)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True})


def reflect(
    task: str,
    title: str,
    summary: str,
    *,
    teach_backs: list[str] | None = None,
    architecture: str = "",
    cross_industry: str = "",
    questions: list[str] | None = None,
    vault_root=None,
    yes: bool = False,
):
    if not task.strip() or not title.strip() or not summary.strip():
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "task/title/summary must be non-empty"}],
        )
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])

    now = datetime.now().astimezone()
    day = now.strftime("%Y-%m-%d")
    rel_path = f"reflections/{day}-{_slug(task)}.md"
    path = career_dir / rel_path
    review_at = (now.date() + timedelta(days=7)).isoformat()

    tb_lines = "\n".join(f"- {t}" for t in (teach_backs or [])) or "- （待补）"
    q_lines = "\n".join(f"- {q}" for q in (questions or [])) or "- （无）"
    content = REFLECTION_TEMPLATE.format(
        task=task, date=day, summary=summary, title=title,
        teach_backs=tb_lines, architecture=architecture or "（待补）",
        cross_industry=cross_industry or "（待补）", questions=q_lines,
    )

    manifest["reflections"].append({
        "id": f"R-{day}-{_slug(task)}",
        "date": day,
        "task": task,
        "path": rel_path,
        "summary": summary,
    })
    for question in questions or []:
        manifest["questions"].append({
            "id": f"Q-{day}-{len(manifest['questions']) + 1}",
            "question": question,
            "status": "open",
            "review_at": review_at,
        })

    errors = _validate_manifest(manifest)
    if errors:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": e} for e in errors],
        )

    data = {
        "task": task,
        "reflection": str(path),
        "review_at": review_at,
        "reflections": len(manifest["reflections"]),
        "questions": len(manifest["questions"]),
        "dry_run": not yes,
    }
    if not yes:
        data["content_preview"] = content[:1200]
        return make_success(TOOL_NAME, data=data)

    _atomic_write_text(path, content)
    failure = _save_manifest(manifest, career_dir)
    if failure is not None:
        return failure
    return make_success(TOOL_NAME, data={**data, "written": True})