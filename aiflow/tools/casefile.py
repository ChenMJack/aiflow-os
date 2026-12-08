"""case file 工具（W6-4）：工具侧病例保存与检索。

位置：aiflow/tools/casefile.py
依赖：aiflow.core.profile、aiflow.core.redact、aiflow.core.result。
被依赖：cli.py。

只写 <workspace_dir>/cases/，不写项目目录；模板外置在
`skills/case_file/template.md`（代码只加载/填充，不硬编码章节）。
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.profile import load_profile
from aiflow.core.redact import redact
from aiflow.core.result import make_failure, make_success
from aiflow.core.textio import normalize_newlines

TEMPLATE_PATH = Path(__file__).resolve().parents[2] / "skills" / "case_file" / "template.md"
_PLACEHOLDER_RE = re.compile(r"\{\{[a-zA-Z0-9_]+\}\}")


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def _redact(text: Any) -> tuple[str, int]:
    value = "" if text is None else str(text)
    result = redact(value)
    return result.text, len(result.hits)


def _q(value: str) -> str:
    """JSON 字符串是合法的 YAML 双引号标量。"""
    return json.dumps(value, ensure_ascii=False)


def _list_block(name: str, values: list[str]) -> str:
    if not values:
        return f"{name}: []"
    lines = [f"{name}:"]
    lines.extend(f"  - {_q(v)}" for v in values)
    return "\n".join(lines)


def save_case(
    profile_path: str,
    *,
    title: str,
    symptom: str,
    board: str = "",
    evidence: Any = None,
    hypothesis: str = "",
    experiment: str = "",
    conclusion: str = "",
    fix: str = "",
    verification: str = "",
    regression: str = "",
    unknown: str = "",
    tags: Any = None,
) -> Any:
    """把一条真实问题沉淀为工具侧 case 文件；返回 case_id / path。"""
    t0 = time.monotonic()
    title = (title or "").strip()
    symptom = (symptom or "").strip()
    if not title or not symptom:
        return make_failure(
            "case_save",
            errors=[{"type": "env", "message": "title and symptom are required"}],
            next_actions=["pass --title and --symptom (the user's original words)"],
            duration_ms=_ms(t0),
        )

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "case_save",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    try:
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
    except OSError:
        return make_failure(
            "case_save",
            errors=[{
                "type": "env",
                "message": f"case template not found: {TEMPLATE_PATH}",
            }],
            next_actions=["restore skills/case_file/template.md"],
            duration_ms=_ms(t0),
        )

    raw_evidence = [str(x).strip() for x in (evidence or []) if str(x).strip()]
    raw_tags = [str(x).strip() for x in (tags or []) if str(x).strip()]

    fields = {
        "title": title,
        "symptom": symptom,
        "board": board,
        "hypothesis": hypothesis,
        "experiment": experiment,
        "conclusion": conclusion,
        "fix": fix,
        "verification": verification,
        "regression": regression,
        "unknown": unknown,
    }
    redacted: dict[str, str] = {}
    hits = 0
    for key, value in fields.items():
        redacted[key], n = _redact(value)
        hits += n

    project, n = _redact(prof.name)
    hits += n
    evidence_items: list[str] = []
    for item in raw_evidence:
        text, n = _redact(item)
        evidence_items.append(text)
        hits += n
    tag_items: list[str] = []
    for item in raw_tags:
        text, n = _redact(item)
        tag_items.append(text)
        hits += n

    now = datetime.now(timezone.utc)
    case_id = "case-" + now.strftime("%Y%m%dT%H%M%S%fZ")
    cases_dir = prof.workspace_dir / "cases"
    try:
        cases_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return make_failure(
            "case_save",
            errors=[{"type": "env", "message": f"cannot create cases dir: {e}"}],
            duration_ms=_ms(t0),
        )

    path = cases_dir / f"{case_id}.md"
    if path.exists():
        return make_failure(
            "case_save",
            errors=[{"type": "env", "message": f"case already exists: {path}"}],
            duration_ms=_ms(t0),
        )

    values = {
        "title": redacted["title"],
        "project": project,
        "board": redacted["board"] or "(未填写)",
        "symptom": redacted["symptom"],
        "evidence": "；".join(evidence_items) or "(未填写)",
        "hypothesis": redacted["hypothesis"] or "(未填写)",
        "experiment": redacted["experiment"] or "(未填写)",
        "conclusion": redacted["conclusion"] or "(未填写)",
        "fix": redacted["fix"] or "(未填写)",
        "verification": redacted["verification"] or "(未填写)",
        "regression": redacted["regression"] or "(未填写)",
        "unknown": redacted["unknown"] or "(未填写)",
    }
    body = template
    for key, value in values.items():
        body = body.replace("{{" + key + "}}", value)
    unresolved = _PLACEHOLDER_RE.findall(body)
    if unresolved:
        return make_failure(
            "case_save",
            errors=[{
                "type": "env",
                "message": f"unresolved template placeholders: {sorted(set(unresolved))}",
            }],
            next_actions=["add the missing fields to skills/case_file/template.md"],
            duration_ms=_ms(t0),
        )

    frontmatter = "\n".join([
        "---",
        f"id: {_q(case_id)}",
        f"title: {_q(redacted['title'])}",
        f"created_at: {_q(now.isoformat(timespec='seconds'))}",
        f"project: {_q(project)}",
        f"board: {_q(redacted['board'])}",
        f"symptom: {_q(redacted['symptom'])}",
        _list_block("evidence", evidence_items),
        _list_block("tags", tag_items),
        "---",
        "",
    ])
    content = frontmatter + body
    if not content.endswith("\n"):
        content += "\n"

    fd, tmp_name = tempfile.mkstemp(prefix="case-", suffix=".tmp", dir=str(cases_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_name, path)
    except Exception as e:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        return make_failure(
            "case_save",
            errors=[{"type": "env", "message": f"write failed: {e}"}],
            duration_ms=_ms(t0),
        )

    return make_success(
        "case_save",
        data={
            "case_id": case_id,
            "path": str(path),
            "project": prof.name,
            "board": redacted["board"],
            "bytes": path.stat().st_size,
            "redacted_hits": hits,
            "workspace_dir": str(prof.workspace_dir),
        },
        raw_tail=f"case saved: {path}",
        duration_ms=_ms(t0),
    )


def _load_meta(path: Path) -> tuple[dict[str, Any], str]:
    text = normalize_newlines(path.read_text(encoding="utf-8"))
    if not text.startswith("---\n"):
        raise ValueError("missing frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("unterminated frontmatter")
    meta = yaml.safe_load(text[4:end])
    if not isinstance(meta, dict):
        raise ValueError("frontmatter is not a mapping")
    return meta, text


def list_cases(profile_path: str, limit: int = 50) -> Any:
    """只读列出 workspace 下的 case，按 created_at 倒序。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "case_list",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    cases_dir = prof.workspace_dir / "cases"
    entries: list[dict[str, Any]] = []
    warnings: list[str] = []
    if cases_dir.is_dir():
        for path in sorted(cases_dir.glob("*.md")):
            try:
                meta, _text = _load_meta(path)
            except Exception as e:
                warnings.append(f"{path.name}: {e}")
                continue
            entries.append({
                "id": str(meta.get("id") or path.stem),
                "title": str(meta.get("title") or ""),
                "created_at": str(meta.get("created_at") or ""),
                "board": str(meta.get("board") or ""),
                "tags": list(meta.get("tags") or []),
                "path": str(path),
            })

    entries.sort(key=lambda c: (c["created_at"], c["id"]), reverse=True)
    total = len(entries)
    try:
        keep = max(0, int(limit))
    except (TypeError, ValueError):
        keep = 50
    shown = entries[:keep]

    return make_success(
        "case_list",
        data={
            "cases": shown,
            "count": len(shown),
            "total": total,
            "cases_dir": str(cases_dir),
            "warnings": warnings,
        },
        raw_tail=f"cases: {len(shown)}/{total} in {cases_dir}",
        duration_ms=_ms(t0),
    )


_CASE_ID_RE = re.compile(r"[A-Za-z0-9._-]+")


def _case_path(cases_dir: Path, case_id: str) -> Path | None:
    if not case_id or not _CASE_ID_RE.fullmatch(case_id):
        return None
    stem = case_id[:-3] if case_id.endswith(".md") else case_id
    if stem in {"", ".", ".."}:
        return None
    path = (cases_dir / f"{stem}.md").resolve()
    if path.parent != cases_dir.resolve():
        return None
    return path


def _snippet(text: str, q: str, before: int = 80, after: int = 120) -> str:
    idx = text.lower().find(q)
    if idx < 0:
        return ""
    start = max(0, idx - before)
    end = min(len(text), idx + len(q) + after)
    frag = re.sub(r"\s+", " ", text[start:end]).strip()
    if start > 0:
        frag = "…" + frag
    if end < len(text):
        frag += "…"
    return frag


def search_cases(profile_path: str, query: str, limit: int = 20) -> Any:
    """只读关键词检索 case（标题/症状/正文/标签），按命中次数倒序。"""
    t0 = time.monotonic()
    query = (query or "").strip()
    if not query:
        return make_failure(
            "case_search",
            errors=[{"type": "env", "message": "query is required"}],
            next_actions=["pass a keyword, e.g. `aiflow case search --profile <p> uart`"],
            duration_ms=_ms(t0),
        )
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "case_search",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    cases_dir = prof.workspace_dir / "cases"
    q = query.lower()
    matches: list[dict[str, Any]] = []
    warnings: list[str] = []
    if cases_dir.is_dir():
        for path in sorted(cases_dir.glob("*.md")):
            try:
                meta, text = _load_meta(path)
            except Exception as e:
                warnings.append(f"{path.name}: {e}")
                continue
            score = text.lower().count(q)
            if score <= 0:
                continue
            matches.append({
                "id": str(meta.get("id") or path.stem),
                "title": str(meta.get("title") or ""),
                "created_at": str(meta.get("created_at") or ""),
                "board": str(meta.get("board") or ""),
                "score": score,
                "snippet": _snippet(text, q),
            })

    matches.sort(key=lambda m: (m["created_at"], m["id"]), reverse=True)
    matches.sort(key=lambda m: m["score"], reverse=True)
    total = len(matches)
    try:
        keep = max(0, int(limit))
    except (TypeError, ValueError):
        keep = 20
    shown = matches[:keep]

    return make_success(
        "case_search",
        data={
            "query": query,
            "matches": shown,
            "count": len(shown),
            "total_matched": total,
            "cases_dir": str(cases_dir),
            "warnings": warnings,
        },
        raw_tail=f"case matches: {len(shown)}/{total} for {query!r}",
        duration_ms=_ms(t0),
    )


def show_case(profile_path: str, case_id: str) -> Any:
    """只读返回一份 case 的原文与 frontmatter。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "case_show",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    cases_dir = prof.workspace_dir / "cases"
    path = _case_path(cases_dir, case_id or "")
    if path is None:
        return make_failure(
            "case_show",
            errors=[{"type": "env", "message": f"invalid case id: {case_id!r}"}],
            next_actions=["use an id from `aiflow case list`"],
            duration_ms=_ms(t0),
        )
    if not path.is_file():
        return make_failure(
            "case_show",
            errors=[{"type": "env", "message": f"case not found: {case_id}"}],
            next_actions=[
                f"run `aiflow case list --profile {profile_path}` to see available cases"
            ],
            duration_ms=_ms(t0),
        )

    try:
        meta, text = _load_meta(path)
    except Exception as e:
        return make_failure(
            "case_show",
            errors=[{"type": "env", "message": f"malformed case file: {e}"}],
            next_actions=["fix the frontmatter or remove the file"],
            duration_ms=_ms(t0),
        )

    return make_success(
        "case_show",
        data={
            "case_id": str(meta.get("id") or path.stem),
            "path": str(path),
            "metadata": meta,
            "content": text,
        },
        raw_tail=f"case: {path}",
        duration_ms=_ms(t0),
    )