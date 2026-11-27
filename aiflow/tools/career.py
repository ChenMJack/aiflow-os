"""Career loop（Phase 3 P3-4）：任务后复盘 + 问题 + 学习计划状态。

位置：aiflow/tools/career.py
依赖：aiflow.core.paths、aiflow.core.schema_lite、pyyaml。
被依赖：cli.py。

只写 vault/personal/career；默认 dry-run；不含公司机密。
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT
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


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else (TOOL_ROOT / "vault")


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
    for key in ("competency", "learning", "reflections", "questions"):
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


def status(*, vault_root=None):
    career_dir = _career_dir(vault_root)
    manifest, err = _load_manifest(career_dir)
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    open_questions = [q for q in manifest.get("questions", []) if q.get("status") == "open"]
    review_dates = sorted(
        q.get("review_at") for q in open_questions if q.get("review_at")
    )
    return make_success(TOOL_NAME, data={
        "path": str(career_dir / "career.yaml"),
        "target_role": manifest.get("target_role"),
        "competency": len(manifest.get("competency", [])),
        "learning": len(manifest.get("learning", [])),
        "reflections": len(manifest.get("reflections", [])),
        "questions": len(manifest.get("questions", [])),
        "open_questions": open_questions,
        "next_review_at": review_dates[0] if review_dates else None,
    })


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
    for i, question in enumerate(questions or [], start=1):
        manifest["questions"].append({
            "id": f"Q-{day}-{len(manifest['questions']) + 1}",
            "question": question,
            "status": "open",
            "review_at": review_at,
        })

    schema_path = TOOL_ROOT / "docs" / "schema" / "career.schema.yaml"
    if schema_path.is_file():
        schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
        errors = validate(manifest, schema)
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
    _atomic_write_text(
        career_dir / "career.yaml",
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
    )
    return make_success(TOOL_NAME, data={**data, "written": True})