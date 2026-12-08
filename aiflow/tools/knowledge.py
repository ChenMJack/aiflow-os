"""项目知识库（C4）：工具侧知识写入/列举/检索。

位置：aiflow/tools/knowledge.py
依赖：aiflow.core.profile、aiflow.core.redact、aiflow.core.result、PyYAML。
被依赖：cli.py、aiflow/tools/brief.py。

布局：<workspace_dir>/knowledge/{architecture,decisions,glossary}.md +
sessions/<UTC>-<slug>.md。只写工具侧，项目目录零写入；自由文本先 redact；
文件写入用临时文件 + os.replace 原子替换。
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

KINDS = ("architecture", "decision", "glossary", "session")
_KIND_FILES = {
    "architecture": "architecture.md",
    "decision": "decisions.md",
    "glossary": "glossary.md",
}
_SLUG_RE = re.compile(r"[^0-9A-Za-z一-鿿._-]+")


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _redact(text: Any) -> tuple[str, int]:
    result = redact("" if text is None else str(text))
    return result.text, len(result.hits)


def _q(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _slug(title: str) -> str:
    slug = _SLUG_RE.sub("-", title.strip()).strip("-._")
    return (slug or "note")[:48]


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".knowledge-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _workspace(profile_path: str) -> Any:
    prof = load_profile(profile_path)
    return prof.workspace_dir


def add_knowledge(
    profile_path: str,
    *,
    kind: str,
    title: str,
    text: str,
    source: str = "",
) -> Any:
    """追加一条项目知识；session 写独立文件，其余按 kind 追加章节。"""
    t0 = time.monotonic()
    kind = (kind or "").strip()
    title = (title or "").strip()
    body = (text or "").strip()
    if kind not in KINDS:
        return make_failure(
            "knowledge_add",
            errors=[{"type": "env", "message": f"kind must be one of {KINDS}"}],
            next_actions=["pass --kind architecture|decision|glossary|session"],
            duration_ms=_ms(t0),
        )
    if not title or not body:
        return make_failure(
            "knowledge_add",
            errors=[{"type": "env", "message": "title and body are required"}],
            next_actions=["pass --title and --file/--text"],
            duration_ms=_ms(t0),
        )
    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "knowledge_add",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    title, n1 = _redact(title)
    body, n2 = _redact(body)
    source_text, n3 = _redact(source or "user")
    hits = n1 + n2 + n3
    now = _now()
    knowledge_dir = workspace / "knowledge"

    try:
        if kind == "session":
            session_dir = knowledge_dir / "sessions"
            name = f"{now.strftime('%Y%m%dT%H%M%S%fZ')}-{_slug(title)}.md"
            path = session_dir / name
            content = "\n".join([
                "---",
                f"kind: {_q(kind)}",
                f"title: {_q(title)}",
                f"created_at: {_q(now.isoformat(timespec='seconds'))}",
                f"source: {_q(source_text)}",
                "---",
                "",
                body,
                "",
            ])
            _atomic_write(path, content)
        else:
            path = knowledge_dir / _KIND_FILES[kind]
            existing = path.read_text(encoding="utf-8") if path.exists() else ""
            if existing and not existing.endswith("\n"):
                existing += "\n"
            if existing and not existing.endswith("\n\n"):
                existing += "\n"
            section = "\n".join([
                f"## {title}",
                "",
                f"- kind: {kind}",
                f"- added_at: {now.isoformat(timespec='seconds')}",
                f"- source: {source_text}",
                "",
                body,
                "",
            ])
            _atomic_write(path, existing + section)
    except OSError as e:
        return make_failure(
            "knowledge_add",
            errors=[{"type": "env", "message": f"write failed: {e}"}],
            duration_ms=_ms(t0),
        )

    return make_success(
        "knowledge_add",
        data={
            "kind": kind,
            "title": title,
            "path": str(path),
            "workspace_dir": str(workspace),
            "bytes": path.stat().st_size,
            "redacted_hits": hits,
        },
        raw_tail=f"knowledge saved: {path}",
        warnings=[
            "knowledge add writes the tool-side workspace, not vault/projects; "
            "for vault project memory use `aiflow project remember`",
        ],
        duration_ms=_ms(t0),
    )


def _parse_sections(text: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"^##\s+(.+)$", text, re.MULTILINE)]


def _parse_frontmatter(text: str) -> dict[str, Any]:
    text = normalize_newlines(text)
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    data = yaml.safe_load(text[4:end])
    return data if isinstance(data, dict) else {}


def list_knowledge(profile_path: str) -> Any:
    """只读列出知识文件、章节和 session。"""
    t0 = time.monotonic()
    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "knowledge_list",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    knowledge_dir = workspace / "knowledge"
    files: list[dict[str, Any]] = []
    warnings: list[str] = []
    for kind, name in _KIND_FILES.items():
        path = knowledge_dir / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            warnings.append(f"{name}: {e}")
            continue
        files.append({
            "kind": kind,
            "path": str(path),
            "sections": _parse_sections(text),
            "bytes": path.stat().st_size,
        })

    sessions: list[dict[str, Any]] = []
    session_dir = knowledge_dir / "sessions"
    if session_dir.is_dir():
        for path in sorted(session_dir.glob("*.md"), reverse=True):
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as e:
                warnings.append(f"{path.name}: {e}")
                continue
            meta = _parse_frontmatter(text)
            sessions.append({
                "title": str(meta.get("title") or path.stem),
                "created_at": str(meta.get("created_at") or ""),
                "path": str(path),
                "bytes": path.stat().st_size,
            })

    return make_success(
        "knowledge_list",
        data={
            "files": files,
            "sessions": sessions,
            "counts": {
                "files": len(files),
                "sections": sum(len(f["sections"]) for f in files),
                "sessions": len(sessions),
            },
            "workspace_dir": str(workspace),
            "warnings": warnings,
        },
        raw_tail=f"knowledge: {len(files)} files, {len(sessions)} sessions",
        duration_ms=_ms(t0),
    )


def _iter_files(workspace: Path) -> list[tuple[str, Path]]:
    knowledge_dir = workspace / "knowledge"
    out: list[tuple[str, Path]] = []
    for kind, name in _KIND_FILES.items():
        path = knowledge_dir / name
        if path.is_file():
            out.append((kind, path))
    session_dir = knowledge_dir / "sessions"
    if session_dir.is_dir():
        for path in sorted(session_dir.glob("*.md")):
            out.append(("session", path))
    return out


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


def search_knowledge(profile_path: str, query: str, limit: int = 20) -> Any:
    """只读关键词检索 knowledge；返回 kind/文件/行号/片段，按命中次数排序。"""
    t0 = time.monotonic()
    query = (query or "").strip()
    if not query:
        return make_failure(
            "knowledge_search",
            errors=[{"type": "env", "message": "query is required"}],
            next_actions=["pass a keyword, e.g. `aiflow knowledge search --profile <p> uart`"],
            duration_ms=_ms(t0),
        )
    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "knowledge_search",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    q = query.lower()
    matches: list[dict[str, Any]] = []
    warnings: list[str] = []
    for kind, path in _iter_files(workspace):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            warnings.append(f"{path.name}: {e}")
            continue
        score = text.lower().count(q)
        if score <= 0:
            continue
        idx = text.lower().find(q)
        matches.append({
            "kind": kind,
            "path": str(path),
            "line": text[:idx].count("\n") + 1,
            "score": score,
            "snippet": _snippet(text, q),
        })

    matches.sort(key=lambda m: (m["score"], m["path"]), reverse=True)
    try:
        keep = max(0, int(limit))
    except (TypeError, ValueError):
        keep = 20
    shown = matches[:keep]
    return make_success(
        "knowledge_search",
        data={
            "query": query,
            "matches": shown,
            "count": len(shown),
            "total_matched": len(matches),
            "workspace_dir": str(workspace),
            "warnings": warnings,
        },
        raw_tail=f"knowledge matches: {len(shown)}/{len(matches)} for {query!r}",
        duration_ms=_ms(t0),
    )


def summarize_workspace(workspace_dir: str | Path) -> dict[str, Any]:
    """brief 用：统计 knowledge/references/cases，并给出 read_first 列表。"""
    workspace = Path(workspace_dir)
    knowledge_dir = workspace / "knowledge"
    files = [p for kind, p in _iter_files(workspace) if kind != "session"]
    sessions = sorted((knowledge_dir / "sessions").glob("*.md"), reverse=True) if (knowledge_dir / "sessions").is_dir() else []
    cases_dir = workspace / "cases"
    cases = sorted(cases_dir.glob("*.md"), reverse=True) if cases_dir.is_dir() else []

    refs_count = 0
    ref_index = workspace / "references" / "index.json"
    if ref_index.is_file():
        try:
            data = json.loads(ref_index.read_text(encoding="utf-8"))
            refs_count = len(data.get("references") or [])
        except (OSError, ValueError):
            refs_count = 0

    read_first: list[str] = []
    for name in ("architecture.md", "decisions.md", "glossary.md"):
        path = knowledge_dir / name
        if path.is_file():
            read_first.append(str(path))
    if ref_index.is_file():
        read_first.append(str(ref_index))
    read_first.extend(str(p) for p in sessions[:3])
    read_first.extend(str(p) for p in cases[:3])

    return {
        "workspace_dir": str(workspace),
        "files": [str(p) for p in files],
        "sessions": len(sessions),
        "references": refs_count,
        "cases": len(cases),
        "read_first": read_first,
    }