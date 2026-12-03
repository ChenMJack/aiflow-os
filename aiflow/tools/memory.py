"""Memory candidates / write flow（Phase 2 P2-7）。

位置：aiflow/tools/memory.py
依赖：aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py。

原则（VAULT §4）：
- 只写派生结论 + 锚点 + 来源，不存聊天全文；
- 默认 dry-run；用户确认后 --yes 落盘；
- 只写 vault/projects/<p>/knowledge|requirements。
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "project_remember"
TYPES = ("decision", "requirement", "session", "code-map")
CONFIDENCE = ("verified", "inferred", "unknown")


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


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
    return (slug or "memory")[:40]


def _now() -> datetime:
    return datetime.now().astimezone()


def _unique_id(base: str, existing: str) -> str:
    """同秒多条记忆时追加 -2/-3，避免 ID 重复（decision/code-map 共用文件）。"""
    if base not in existing:
        return base
    index = 2
    while f"{base}-{index}" in existing:
        index += 1
    return f"{base}-{index}"


def _project_dir(project: str, vault_root) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    path = _vault_root(vault_root) / "projects" / project
    if not path.is_dir():
        return None, f"vault project not found: {path}"
    return path, None


def _section(entry: dict, details: str) -> str:
    anchors = ", ".join(entry["anchors"]) if entry["anchors"] else ""
    lines = [
        f"## {entry['id']} {entry['title']}",
        "",
        f"- type: {entry['type']}",
        f"- summary: {entry['summary']}",
        f"- anchors: [{anchors}]",
        f"- source: {entry['source'] or '(none)'}",
        f"- confidence: {entry['confidence']}",
        f"- created_at: {entry['created_at']}",
    ]
    if entry.get("task"):
        lines.append(f"- task: {entry['task']}")
    if details:
        lines.extend(["", details.strip()])
    lines.append("")
    return "\n".join(lines)


def _frontmatter_entry(entry: dict, details: str) -> str:
    import yaml

    fm = {
        "id": entry["id"],
        "type": entry["type"],
        "title": entry["title"],
        "summary": entry["summary"],
        "anchors": entry["anchors"],
        "source": entry["source"],
        "confidence": entry["confidence"],
        "task": entry.get("task", ""),
        "created_at": entry["created_at"],
    }
    body = f"# {entry['title']}\n\n{entry['summary']}\n"
    if details:
        body += f"\n{details.strip()}\n"
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + "---\n" + body


def remember(
    project: str,
    *,
    type: str,
    title: str,
    summary: str,
    details: str = "",
    source: str = "",
    anchors: list[str] | None = None,
    confidence: str = "inferred",
    task: str = "",
    session_name: str = "",
    vault_root: str | Path | None = None,
    yes: bool = False,
):
    if type not in TYPES:
        return _failure(f"invalid memory type: {type!r}", actions=[f"choose from {TYPES}"])
    if not title.strip() or not summary.strip():
        return _failure("title and summary must be non-empty")
    if confidence not in CONFIDENCE:
        return _failure(f"invalid confidence: {confidence!r}", actions=[f"choose from {CONFIDENCE}"])

    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err, actions=["run `aiflow project attach <code_root>` first"])
    assert project_dir is not None

    now = _now()
    stamp = now.strftime("%Y%m%d-%H%M%S")
    prefix = {"decision": "DEC", "requirement": "REQ", "session": "SESSION", "code-map": "CM"}[type]
    base_id = f"{prefix}-{stamp}"
    entry = {
        "id": base_id,
        "type": type,
        "title": title.strip(),
        "summary": summary.strip(),
        "anchors": [a for a in (anchors or []) if a],
        "source": source.strip(),
        "confidence": confidence,
        "task": task.strip(),
        "created_at": now.isoformat(timespec="seconds"),
    }

    if type in ("decision", "code-map"):
        target = project_dir / "knowledge" / ("decisions.md" if type == "decision" else "code-map.md")
        existing = target.read_text(encoding="utf-8") if target.is_file() else ""
        entry["id"] = _unique_id(base_id, existing)
        block = _section(entry, details)
        content = block
    elif type == "requirement":
        slug = _slug(title)
        requirements = project_dir / "requirements"
        target = requirements / f"{base_id}-{slug}.md"
        if target.exists():
            index = 2
            while (requirements / f"{base_id}-{index}-{slug}.md").exists():
                index += 1
            entry["id"] = f"{base_id}-{index}"
            target = requirements / f"{entry['id']}-{slug}.md"
        content = _frontmatter_entry(entry, details)
    else:  # session
        name = f"{now.strftime('%Y-%m-%d')}-{_slug(session_name or task or title)}.md"
        target = project_dir / "knowledge" / "sessions" / name
        content = _frontmatter_entry(entry, details)

    if type in ("decision", "code-map"):
        new_text = (existing + ("\n" if existing and not existing.endswith("\n") else "") + content)
    else:
        new_text = content

    data = {
        "project": project,
        "type": type,
        "entry": entry,
        "path": str(target),
        "dry_run": not yes,
    }
    if not yes:
        data["content_preview"] = new_text[:1500]
        return make_success(TOOL_NAME, data=data)

    _atomic_write_text(target, new_text)
    return make_success(TOOL_NAME, data={**data, "written": True})


def list_memory(project: str, *, vault_root: str | Path | None = None):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    items = []
    for sub in ("knowledge", "requirements"):
        base = project_dir / sub
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            items.append({
                "kind": sub,
                "path": path.relative_to(project_dir).as_posix(),
                "size": path.stat().st_size,
            })
    return make_success(TOOL_NAME, data={"project": project, "items": items})