"""Compact project memory stream (`knowledge/memory.jsonl`).

目的：每次 stage/handoff 产出后自动沉淀一条可检索的摘要记录，供
`aiflow resume` 与新会话快速恢复；详情仍在 handoffs/ 与 knowledge/。

边界：
- 只写 vault/projects/<p>/knowledge/memory.jsonl；
- 摘要+锚点+证据，不存聊天全文；
- 按 hash 去重；不覆盖已有记录。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from aiflow.core.textio import normalize_newlines, read_text_fallback
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "memory_store"
MEMORY_TYPES: tuple[str, ...] = (
    "summary", "decision", "risk", "evidence", "followup", "code-map",
)
GENERIC_ANCHORS: frozenset[str] = frozenset({
    "session", "stage-start", "summary", "summary.md", "requirement",
    "handoff-add", "decisions.md", "task", "next",
})
_MAX_SUMMARY = 1200


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _project_dir(project: str, vault_root: str | Path | None) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    project_dir = vault / "projects" / project
    if not project_dir.is_dir():
        return None, f"project not found: {project_dir}"
    return project_dir, None


def memory_path(project: str, *, vault_root: str | Path | None = None) -> Path:
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "projects" / project / "knowledge" / "memory.jsonl"


def _strip_frontmatter(text: str) -> str:
    text = normalize_newlines(text)
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 4)
    return text[end + len("\n---\n"):] if end != -1 else text


def _split_frontmatter(text: str) -> tuple[dict, str]:
    text = normalize_newlines(text)
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    try:
        import yaml

        fm = yaml.safe_load(text[4:end]) or {}
    except Exception:  # noqa: BLE001 - bad frontmatter falls back to raw body
        return {}, text
    if not isinstance(fm, dict):
        return {}, text
    return fm, text[end + len("\n---\n"):]


def compact_summary(text: str, limit: int = 600) -> str:
    """去 frontmatter、折叠空白、截断；用于 resume/检索。"""
    body = _strip_frontmatter(text or "")
    body = re.sub(r"```.*?```", " ", body, flags=re.S)
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n{2,}", "\n", body).strip()
    return body[:limit].rstrip() + ("…" if len(body) > limit else "")


_METADATA_PREFIXES = (
    "type:", "summary:", "confidence:", "created_at:", "task:",
    "anchors:", "source:",
)


def lead_summary(text: str, limit: int = 300) -> str:
    """确定性紧凑摘要：标题 + 第一条正文行。

    aiflow 不调 LLM，不能做语义摘要；这里只做确定性抽取，避免把整篇
    handoff/report 写进 memory。完整正文仍在 handoff；memory 只留
    可供新会话快速扫读的一行。
    """
    body = _strip_frontmatter(text or "")
    lines = body.splitlines()
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "")
    lead = ""
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith("```"):
            continue
        s = s.lstrip("-*|> ").strip()
        if not s or s.lower().startswith(_METADATA_PREFIXES):
            continue
        lead = s
        break
    if title and lead:
        summary = lead if title in lead else f"{title}: {lead}"
    else:
        summary = lead or title
    summary = re.sub(r"\s+", " ", summary).strip()
    return summary[:limit].rstrip() + ("…" if len(summary) > limit else "")


def _read_records(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    records: list[dict] = []
    for line in read_text_fallback(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            records.append(item)
    return records


def _default_review_at(memory_type: str, created: datetime) -> str:
    days = 90 if memory_type in {"decision", "risk"} else 180
    return (created + timedelta(days=days)).date().isoformat()


def _is_active(record: dict) -> bool:
    return str(record.get("status") or "active") != "superseded"


def _record_hash(record: dict) -> str:
    payload = "|".join(
        [
            str(record.get("type") or ""),
            str(record.get("task") or ""),
            str(record.get("stage") or ""),
            str(record.get("summary") or ""),
            ",".join(str(x) for x in record.get("evidence_refs") or []),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_memory(
    project: str,
    *,
    type: str,
    summary: str,
    anchors: list[str] | None = None,
    task: str = "",
    stage: str = "",
    role: str = "",
    evidence_refs: list[str] | None = None,
    confidence: str = "inferred",
    review_at: str | None = None,
    status: str = "active",
    vault_root: str | Path | None = None,
    dry_run: bool = False,
    dedupe_summary: bool = False,
):
    """追加一条紧凑记忆；同 hash 已存在时跳过。"""
    if type not in MEMORY_TYPES:
        return _failure(f"invalid memory type: {type!r}", actions=[f"choose from {MEMORY_TYPES}"])
    summary_clean = compact_summary(summary, _MAX_SUMMARY)
    if not summary_clean:
        return _failure("summary must be non-empty")

    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err, actions=["run `aiflow project attach <code_root>` first"])
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    now = datetime.now().astimezone()
    record = {
        "id": f"MEM-{now.strftime('%Y%m%d-%H%M%S')}-{type[:3]}",
        "type": type,
        "summary": summary_clean,
        "anchors": [str(a) for a in (anchors or []) if str(a).strip()],
        "task": task.strip(),
        "stage": stage.strip(),
        "role": role.strip(),
        "evidence_refs": [str(x) for x in (evidence_refs or []) if str(x).strip()],
        "created_at": now.isoformat(timespec="seconds"),
        "confidence": confidence,
        "status": status,
        "review_at": review_at or _default_review_at(type, now),
    }
    record["hash"] = _record_hash(record)

    existing = _read_records(path)
    # 只让 active 记录参与 hash 去重：superseded 是历史，不应阻塞重建/重新确认。
    active_existing = [r for r in existing if _is_active(r)]
    hashes = {str(r.get("hash") or "") for r in active_existing}
    if record["hash"] in hashes:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "record": record, "skipped": True, "reason": "duplicate hash"},
        )
    if dedupe_summary:
        summary_key = _norm_summary(record["summary"])
        task_key = record["task"]
        for old in active_existing:
            if str(old.get("task") or "").strip() != task_key:
                continue
            if _norm_summary(old.get("summary")) == summary_key:
                return make_success(
                    TOOL_NAME,
                    data={
                        "path": str(path),
                        "record": record,
                        "skipped": True,
                        "reason": "duplicate summary for task",
                    },
                )
    ids = {str(r.get("id") or "") for r in existing}
    if record["id"] in ids:
        index = 2
        while f"{record['id']}-{index}" in ids:
            index += 1
        record["id"] = f"{record['id']}-{index}"

    if dry_run:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "record": record, "skipped": False, "dry_run": True},
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "record": record, "skipped": False},
    )


def _available_mb() -> int | None:
    """Linux /proc/meminfo 的 MemAvailable（MB）；其他平台 None。"""
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _norm_summary(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


_CODE_EXTS = (
    ".c", ".h", ".cc", ".cpp", ".hpp", ".py", ".go", ".rs", ".java", ".js", ".ts",
)
_DOC_PREFIXES = ("handoffs/", "knowledge/", "docs/", "references/")
_DOC_EXTS = (".md", ".json", ".yaml", ".yml", ".txt", ".pdf")


def _looks_like_code(anchor: str) -> bool:
    text = str(anchor or "").strip()
    if not text or any(ch.isspace() for ch in text):
        return False
    lower = text.lower()
    if lower.startswith(_DOC_PREFIXES) or lower.endswith(_DOC_EXTS):
        return False
    if lower.endswith(_CODE_EXTS):
        return True
    return "/" in text or "\\" in text or ":" in text


def _is_symbol(anchor: str) -> bool:
    text = str(anchor or "").strip()
    return bool(text) and text.isascii() and text[0].isalpha() and all(
        ch.isalnum() or ch == "_" for ch in text
    ) and len(text) >= 3


_KNOWN_CODE_MAX_ANCHORS = 3
_KNOWN_CODE_SUMMARY_CHARS = 160


def known_code(project: str, *, vault_root: str | Path | None = None, limit: int = 8) -> list[dict]:
    """从记忆里汇总“看过哪些文件/函数+大致作用”，供新对话直接恢复。

    展示用 ``anchors`` 只保留前 ``_KNOWN_CODE_MAX_ANCHORS`` 个；``anchor_count``
    记录真实数量，供 resume/brief 显示 “(+N more)”。
    """
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return []
    assert project_dir is not None
    records = [r for r in _read_records(memory_path(project, vault_root=vault_root)) if _is_active(r)]
    ordered = sorted(
        records,
        key=lambda r: (
            1 if str(r.get("type") or "") == "code-map" else 0,
            str(r.get("created_at") or ""),
        ),
        reverse=True,
    )
    out: list[dict] = []
    seen_summaries: set[str] = set()
    for record in ordered:
        is_code_map = str(record.get("type") or "") == "code-map"
        anchors: list[str] = []
        for raw in record.get("anchors") or []:
            anchor = str(raw).strip()
            if not anchor or anchor in anchors:
                continue
            if _looks_like_code(anchor) or (is_code_map and _is_symbol(anchor)):
                anchors.append(anchor)
        if not anchors:
            continue
        summary = re.sub(
            r"\s+", " ",
            compact_summary(
                str(record.get("summary") or ""), _KNOWN_CODE_SUMMARY_CHARS,
            ),
        ).strip()
        key = _norm_summary(summary)
        if not key or key in seen_summaries:
            continue
        seen_summaries.add(key)
        out.append({
            "anchor": anchors[0],
            "anchors": anchors[:_KNOWN_CODE_MAX_ANCHORS],
            "anchor_count": len(anchors),
            "summary": summary,
            "type": record.get("type"),
            "task": record.get("task"),
            "stage": record.get("stage"),
        })
        if len(out) >= max(1, int(limit)):
            return out
    return out


def doctor_memory(project: str, *, vault_root: str | Path | None = None):
    """模型无关的记忆体检：数量/类型/到期/重复/RAG 可用性与内存护栏。"""
    from collections import Counter

    from aiflow.core.paths import DATA_DIR, MODELS_DIR

    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = memory_path(project, vault_root=vault_root)
    records = _read_records(path)
    active = [r for r in records if _is_active(r)]
    superseded = [r for r in records if not _is_active(r)]
    by_type = Counter(str(r.get("type") or "unknown") for r in active)

    due = due_memory(project, vault_root=vault_root)
    due_count = int((due.data or {}).get("count") or 0) if due.ok else 0

    by_summary: dict[str, list[str]] = {}
    for r in active:
        key = _norm_summary(r.get("summary"))
        if key:
            by_summary.setdefault(key, []).append(str(r.get("id") or ""))
    duplicates = [ids for ids in by_summary.values() if len(ids) > 1]

    by_anchor: dict[str, set[str]] = {}
    for r in active:
        for anchor in r.get("anchors") or []:
            text = str(anchor).strip()
            if text:
                by_anchor.setdefault(text, set()).add(str(r.get("id") or ""))
    shared_anchors: list[dict] = []
    seen_groups: set[tuple[str, ...]] = set()
    for anchor, ids in sorted(by_anchor.items()):
        if len(ids) <= 1 or len(anchor) <= 3:
            continue
        if anchor.lower() in GENERIC_ANCHORS:
            continue
        group = tuple(sorted(ids))
        if group in seen_groups:
            continue
        seen_groups.add(group)
        shared_anchors.append({"anchor": anchor, "ids": list(group)})

    model_dir = MODELS_DIR / "bge-m3"
    index_dir = DATA_DIR / "rag_db" / f"{project}_memory"
    try:
        min_free = max(0, int(os.environ.get("AIFLOW_RAG_MIN_FREE_MB", "4000")))
    except ValueError:
        min_free = 4000
    available = _available_mb()
    guard_ok = available is None or available >= min_free
    model_present = model_dir.is_dir() and any(model_dir.iterdir())
    index_present = index_dir.exists()
    try:
        from aiflow.cognition.rag import memory_index

        index_status = memory_index.memory_index_status(project, vault_root=vault_root)
    except Exception:  # noqa: BLE001 - doctor must stay read-only and best-effort
        index_status = None

    recommendations: list[str] = []
    if duplicates:
        recommendations.append(
            "duplicate summaries: review and supersede the older record "
            "(`aiflow project memory supersede --id ... --yes`)"
        )
    if shared_anchors:
        recommendations.append(
            "records share anchors; check whether one supersedes another"
        )
    if due_count:
        recommendations.append("review due memory records (`project memory due`)")
    if not model_present:
        recommendations.append(
            "RAG model missing: lexical recall/resume only; do not load a model "
            "unless you intentionally install bge-m3"
        )
    elif not guard_ok:
        recommendations.append(
            f"MemAvailable {available}MB < guard {min_free}MB: do not run "
            "`project memory index` / `recall --rag` now"
        )
    elif not index_present:
        recommendations.append(
            "model present but no vector index: run `project memory index` if needed"
        )
    elif (index_status or {}).get("stale") is True:
        recommendations.append(
            "vector index stale: rebuild with `project memory index`"
        )

    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "memory_path": str(path),
            "total": len(records),
            "active": len(active),
            "superseded": len(superseded),
            "by_type": dict(by_type),
            "due": due_count,
            "duplicate_summaries": duplicates,
            "shared_anchors": shared_anchors,
            "rag": {
                "model_present": model_present,
                "model_path": str(model_dir),
                "index_present": index_present,
                "index_path": str(index_dir),
                "index_stale": (index_status or {}).get("stale"),
                "index_reasons": (index_status or {}).get("reasons") or [],
                "index_meta": (index_status or {}).get("meta"),
                "min_free_mb": min_free,
                "available_mb": available,
                "guard_ok": guard_ok,
            },
            "recommendations": recommendations,
        },
    )


def _brief(record: dict) -> dict:
    return {
        "id": record.get("id"),
        "type": record.get("type"),
        "summary": compact_summary(str(record.get("summary") or ""), 160),
        "created_at": record.get("created_at"),
        "task": record.get("task"),
        "stage": record.get("stage"),
    }


def memory_conflicts(project: str, *, vault_root: str | Path | None = None):
    """只读冲突/合并建议：重复摘要 + 共享锚点但结论不同。不写任何文件。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    records = [r for r in _read_records(memory_path(project, vault_root=vault_root)) if _is_active(r)]
    by_id = {str(r.get("id") or ""): r for r in records}

    conflicts: list[dict] = []
    seen: set[tuple] = set()

    def _add(kind: str, anchor: str, older: dict, newer: dict) -> None:
        key = (kind, anchor, older.get("id"), newer.get("id"))
        if key in seen:
            return
        seen.add(key)
        conflicts.append({
            "kind": kind,
            "anchor": anchor or None,
            "older": _brief(older),
            "newer": _brief(newer),
            "suggested": (
                f"aiflow project memory supersede --project {project} "
                f"--id {older.get('id')} --by {newer.get('id')} "
                f"--reason '{kind}: {anchor or 'duplicate summary'}'"
                "   # review, then add --yes"
            ),
        })

    # 1) 完全重复的摘要
    groups: dict[str, list[dict]] = {}
    for record in records:
        key = _norm_summary(record.get("summary"))
        if key:
            groups.setdefault(key, []).append(record)
    for ids in groups.values():
        if len(ids) < 2:
            continue
        ordered = sorted(ids, key=lambda r: (str(r.get("created_at") or ""), str(r.get("id") or "")))
        for older, newer in zip(ordered, ordered[1:]):
            _add("duplicate_summary", "", older, newer)

    # 2) 共享具体锚点但摘要不同
    by_anchor: dict[str, list[dict]] = {}
    for record in records:
        for anchor in record.get("anchors") or []:
            text = str(anchor).strip()
            if not text or len(text) <= 3 or text.lower() in GENERIC_ANCHORS:
                continue
            # 只对路径/符号类锚点提冲突；带空格的句子/提交说明容易噪音。
            if any(ch.isspace() for ch in text):
                continue
            by_anchor.setdefault(text, []).append(record)
    for anchor, recs in sorted(by_anchor.items()):
        if len(recs) < 2:
            continue
        ordered = sorted(
            {str(r.get("id")): r for r in recs}.values(),
            key=lambda r: (str(r.get("created_at") or ""), str(r.get("id") or "")),
        )
        if len(ordered) < 2:
            continue
        older, newer = ordered[0], ordered[-1]
        if _norm_summary(older.get("summary")) == _norm_summary(newer.get("summary")):
            continue
        _add("shared_anchor", anchor, older, newer)

    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "count": len(conflicts),
            "conflicts": conflicts,
            "note": "read-only suggestions; review before running supersede",
        },
    )


def recent_memory(
    project: str,
    *,
    limit: int = 8,
    vault_root: str | Path | None = None,
    include_superseded: bool = False,
    exclude_stages: set[str] | None = None,
):
    """最近 N 条记忆（新→旧）；默认跳过 superseded。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    all_records = _read_records(path)
    records = all_records if include_superseded else [r for r in all_records if _is_active(r)]
    if exclude_stages:
        records = [r for r in records if str(r.get("stage") or "") not in exclude_stages]
    limit = max(0, int(limit))
    selected = list(reversed(records[-limit:])) if limit else []
    return make_success(
        TOOL_NAME,
        data={
            "path": str(path),
            "count": len(records),
            "total": len(all_records),
            "records": selected,
        },
    )

_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def _sections(text: str) -> list[tuple[str, str]]:
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        return [("", text)]
    out: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        out.append((match.group(1).strip(), text[start:end]))
    return out


def _type_for(name: str) -> str:
    lowered = name.lower()
    if "risk" in lowered:
        return "risk"
    if lowered.startswith("adr") or "decision" in lowered:
        return "decision"
    return "summary"


_CODE_ANCHOR_RE = re.compile(
    r"[A-Za-z0-9_./\\-]+\.(?:c|h|cc|cpp|hpp|py|go|rs|java|js|ts)(?::\d+(?:-\d+)?)?"
)
_SYMBOL_ANCHOR_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\s*\(")
_SKIP_SYMBOLS = {"if", "for", "while", "switch", "return", "sizeof", "catch"}


def _code_anchors(text: str) -> list[str]:
    anchors: list[str] = []
    for match in _CODE_ANCHOR_RE.findall(text or ""):
        anchors.append(match)
    for match in _SYMBOL_ANCHOR_RE.finditer(text or ""):
        name = match.group(1)
        if name.lower() not in _SKIP_SYMBOLS:
            anchors.append(name)
    return list(dict.fromkeys(anchors))


def _parse_code_map_section(section: str, title: str) -> tuple[str, list[str]]:
    """code-map 段：优先取 summary 行；锚点取 anchors/source/正文里的文件与函数。"""
    summary = ""
    anchors: list[str] = []
    for raw in (section or "").splitlines():
        line = raw.strip()
        if line.startswith("- summary:"):
            summary = line.split(":", 1)[1].strip()
        elif line.startswith("- anchors:"):
            value = line.split(":", 1)[1].strip().strip("[]")
            anchors.extend(x.strip() for x in value.split(",") if x.strip())
        elif line.startswith("- source:"):
            anchors.extend(_code_anchors(line.split(":", 1)[1]))
    if not summary:
        summary = "\n".join(
            line for line in (section or "").splitlines()
            if line.strip() and not line.strip().startswith(
                ("- type:", "- confidence:", "- created_at:", "- task:", "- anchors:", "- source:")
            )
        )
    extra = list(dict.fromkeys([*anchors, *_code_anchors(summary)]))
    if _looks_like_code(title):
        extra = [title, *extra]
    return summary, extra


def backfill_memory(
    project: str,
    *,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
):
    """把已有 handoffs/requirements/knowledge 导入 memory.jsonl（可重复执行）。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None

    candidates: list[tuple[Path, str, str, str, str, list[str]]] = []
    handoffs = project_dir / "handoffs"
    if handoffs.is_dir():
        for task_dir in sorted(p for p in handoffs.iterdir() if p.is_dir()):
            for path in sorted(task_dir.glob("*.md")):
                if path.name in {"packet.md", "task.md"}:
                    continue
                candidates.append(
                    (path, _type_for(path.name), read_text_fallback(path),
                     task_dir.name, path.stem, [])
                )

    requirements = project_dir / "requirements"
    if requirements.is_dir():
        for path in sorted(requirements.glob("*.md")):
            candidates.append(
                (path, "summary", read_text_fallback(path),
                 "", "requirement", [])
            )

    for sub, stage in (
        ("knowledge/sessions", "session"),
        ("knowledge/audits", "audit"),
        ("cases", "case"),
    ):
        base = project_dir / sub
        if base.is_dir():
            for path in sorted(base.glob("*.md")):
                candidates.append(
                    (path, "summary", read_text_fallback(path),
                     "", stage, [])
                )

    decisions = project_dir / "knowledge" / "decisions.md"
    if decisions.is_file():
        text = read_text_fallback(decisions)
        _fm, body = _split_frontmatter(text)
        for title, section in _sections(body):
            candidates.append(
                (decisions, "decision", section, "", title or "decisions", [])
            )

    code_map = project_dir / "knowledge" / "code-map.md"
    if code_map.is_file():
        text = read_text_fallback(code_map)
        _fm, body = _split_frontmatter(text)
        sections = _sections(body) or [(code_map.stem, body)]
        for title, section in sections:
            summary, extra = _parse_code_map_section(section, title)
            candidates.append(
                (code_map, "code-map", summary or section, "", title or "code-map", extra)
            )

    written = 0
    skipped = 0
    errors: list[str] = []
    records: list[dict] = []
    for path, mem_type, text, task_hint, stage_hint, extra_anchors in candidates:
        fm, body = _split_frontmatter(text)
        summary = lead_summary(body)
        if not summary:
            continue
        if mem_type == "decision" and stage_hint and stage_hint not in summary:
            summary = f"{stage_hint}: {summary}"
        elif (
            mem_type == "code-map"
            and stage_hint
            and _looks_like_code(stage_hint)
            and stage_hint not in summary
        ):
            summary = f"{stage_hint}: {summary}"
        task = str(fm.get("task_id") or task_hint or "").strip()
        stage = str(fm.get("stage") or stage_hint or "").strip()
        role = str(fm.get("author_role") or ("conductor" if task else "")).strip()
        refs = fm.get("evidence_refs")
        evidence = [str(x) for x in refs] if isinstance(refs, list) else []
        result = append_memory(
            project,
            type=mem_type,
            summary=summary,
            anchors=[path.name, stage, *evidence, *extra_anchors],
            task=task,
            stage=stage,
            role=role,
            evidence_refs=evidence,
            confidence=str(fm.get("confidence") or "inferred"),
            vault_root=vault_root,
            dry_run=dry_run,
            dedupe_summary=True,
        )
        if not result.ok:
            errors.append(f"{path}: {(result.errors[0].message if result.errors else 'error')}")
            continue
        if (result.data or {}).get("skipped"):
            skipped += 1
        else:
            written += 1
            if len(records) < 20:
                records.append(result.data.get("record") or {})

    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "files_scanned": len(candidates),
            "written": written,
            "skipped": skipped,
            "dry_run": dry_run,
            "errors": errors,
            "records": records,
        },
    )


def load_memory(project: str, *, vault_root: str | Path | None = None):
    """读取全部记忆记录（按写入顺序）。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    records = _read_records(path)
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "count": len(records), "records": records},
    )


def _rewrite_records(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def supersede_memory(
    project: str,
    memory_id: str,
    *,
    by: str | None = None,
    reason: str = "",
    vault_root: str | Path | None = None,
    dry_run: bool = True,
):
    """把一条记忆标记为 superseded；默认 dry-run，--yes 才写。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    records = _read_records(path)
    ids = {str(r.get("id") or "") for r in records}
    if memory_id not in ids:
        return _failure(
            f"memory id not found: {memory_id}",
            actions=[f"check {path}"],
        )
    if by and by not in ids:
        return _failure(
            f"replacement memory id not found: {by}",
            actions=[f"check {path}"],
        )
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    updated: dict | None = None
    for record in records:
        if str(record.get("id") or "") == memory_id:
            record["status"] = "superseded"
            record["superseded_by"] = by or ""
            record["superseded_at"] = now
            record["supersede_reason"] = reason
            updated = record
            break
    assert updated is not None
    if dry_run:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "record": updated, "dry_run": True},
        )
    _rewrite_records(path, records)
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "record": updated, "dry_run": False},
    )


def merge_memory(
    project: str,
    older: str,
    newer: str,
    *,
    reason: str = "",
    vault_root: str | Path | None = None,
    dry_run: bool = True,
):
    """把旧记忆合并进新记忆：旧记录 superseded，新记录记录 merged_from。

    默认 dry-run；--yes 才写。用于解决 conflicts/doctor 提示的“旧结论与新结论同时命中”。
    """
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    records = _read_records(path)
    by_id = {str(r.get("id") or ""): r for r in records}
    if older not in by_id:
        return _failure(f"memory id not found: {older}", actions=[f"check {path}"])
    if newer not in by_id:
        return _failure(f"replacement memory id not found: {newer}", actions=[f"check {path}"])
    if older == newer:
        return _failure("cannot merge a memory record into itself")
    old_record = by_id[older]
    new_record = by_id[newer]
    if not _is_active(old_record):
        return _failure(f"memory already superseded: {older}")
    if not _is_active(new_record):
        return _failure(f"replacement memory is superseded: {newer}")

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    old_record["status"] = "superseded"
    old_record["superseded_by"] = newer
    old_record["superseded_at"] = now
    old_record["supersede_reason"] = reason or f"merged into {newer}"
    merged_from = [str(x) for x in (new_record.get("merged_from") or [])]
    if older not in merged_from:
        merged_from.append(older)
    new_record["merged_from"] = merged_from
    new_record["merged_at"] = now

    if not dry_run:
        _rewrite_records(path, records)
    return make_success(
        TOOL_NAME,
        data={
            "path": str(path),
            "dry_run": bool(dry_run),
            "merged": older,
            "into": newer,
            "reason": old_record["supersede_reason"],
            "source_record": _brief(old_record),
            "target_record": _brief(new_record),
        },
    )


_DOC_HEADING_RE = re.compile(
    r"^(?:#{1,4}\s+.+|\d+(?:\.\d+)*[.、]\s*\S.*)$", re.MULTILINE,
)
_DOC_CODE_RE = re.compile(r"`([^`\n]{2,80})`")
_DOC_FILE_RE = re.compile(
    r"[A-Za-z0-9_./-]+\.(?:h|hpp|c|cc|cpp|py|pro|md|json|ya?ml|sh|ps1)\b"
)
_DOC_IDENT_RE = re.compile(r"\b(?:[A-Z][A-Za-z0-9]{2,}|[A-Za-z_]+_[A-Za-z0-9_]+|GPIO\d+)\b")
_DOC_SKIP_DIRS = {".git", "build", "dist", "node_modules", "__pycache__", ".venv", "runtime"}


def _doc_sections(text: str) -> list[tuple[str, str, int]]:
    """按 Markdown 标题/编号标题切段；无标题则整篇一段。"""
    matches = list(_DOC_HEADING_RE.finditer(text))
    if not matches:
        return [("", text, 1)]
    out: list[tuple[str, str, int]] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        title = match.group(0).lstrip("#").strip()
        out.append((title, text[start:end], text[:start].count("\n") + 1))
    return out


def _doc_anchors(path: Path, title: str, body: str, limit: int = 10) -> list[str]:
    found: list[str] = [path.name, title]
    for match in _DOC_CODE_RE.finditer(body):
        found.append(match.group(1).strip())
    found.extend(_DOC_FILE_RE.findall(body))
    found.extend(_DOC_IDENT_RE.findall(body))
    out: list[str] = []
    for value in found:
        value = str(value).strip()
        if len(value) < 2 or value.lower() in GENERIC_ANCHORS or value in out:
            continue
        out.append(value)
        if len(out) >= limit:
            break
    return out


def import_docs_memory(
    project: str,
    paths: list[str] | tuple[str, ...],
    *,
    vault_root: str | Path | None = None,
    dry_run: bool = False,
    max_files: int = 200,
):
    """把显式给出的 Markdown 文档按 section 导入 memory（确定性、可重复）。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    files: list[Path] = []
    errors: list[str] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if path.is_file() and path.suffix.lower() == ".md":
            files.append(path.resolve())
        elif path.is_dir():
            for candidate in sorted(path.rglob("*.md")):
                if any(part in _DOC_SKIP_DIRS for part in candidate.parts):
                    continue
                files.append(candidate.resolve())
        else:
            errors.append(f"not a markdown file or directory: {path}")
    files = list(dict.fromkeys(files))[: max(1, int(max_files))]
    if not files:
        return _failure(
            "no markdown files found",
            actions=["pass --path <file-or-dir> (repeatable)"],
        )

    planned: list[dict] = []
    written = 0
    skipped = 0
    for path in files:
        try:
            text = read_text_fallback(path)
        except OSError as exc:
            errors.append(f"{path}: {exc}")
            continue
        if len(text) > 1_000_000:
            errors.append(f"{path}: skipped (larger than 1MB)")
            continue
        for title, body, line in _doc_sections(text):
            content = compact_summary(
                "\n".join(
                    raw for raw in body.splitlines()
                    if raw.strip() and not raw.lstrip().startswith("#")
                ),
                560,
            )
            if not content:
                continue
            summary = compact_summary(
                f"{title}: {content}" if title and title not in content else content,
                600,
            )
            if not summary:
                continue
            item = {
                "summary": summary,
                "anchors": _doc_anchors(path, title, body),
                "evidence_refs": [f"{path}:{line}"],
            }
            planned.append(item)
            if dry_run:
                continue
            result = append_memory(
                project,
                type="summary",
                summary=summary,
                anchors=item["anchors"],
                stage="docs-import",
                evidence_refs=item["evidence_refs"],
                confidence="inferred",
                dedupe_summary=True,
                vault_root=vault_root,
            )
            if result.ok and not (result.data or {}).get("skipped"):
                written += 1
            else:
                skipped += 1
                if not result.ok:
                    errors.append(result.errors[0].message if result.errors else "append failed")

    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "dry_run": bool(dry_run),
            "files": len(files),
            "sections": len(planned),
            "written": written,
            "skipped": skipped,
            "errors": errors,
            "sample": planned[:5],
        },
    )


def memory_health(project: str, *, vault_root: str | Path | None = None) -> dict:
    """紧凑记忆健康状态（不加载模型）：索引/到期/重复/冲突/RAG/rerank。"""
    checked = doctor_memory(project, vault_root=vault_root)
    if not checked.ok:
        return {
            "ok": False,
            "error": checked.errors[0].message if checked.errors else "memory check failed",
        }
    data = checked.data
    rag = data.get("rag") or {}
    try:
        from aiflow.cognition.rag.rerank import available as rerank_available

        rerank_ready = bool(rerank_available())
    except Exception:  # noqa: BLE001 - optional capability
        rerank_ready = False
    health = {
        "ok": True,
        "index_present": bool(rag.get("index_present")),
        "index_stale": rag.get("index_stale"),
        "index_reasons": list(rag.get("index_reasons") or []),
        "due": int(data.get("due") or 0),
        "duplicate_summaries": len(data.get("duplicate_summaries") or []),
        "shared_anchors": len(data.get("shared_anchors") or []),
        "rag_model_present": bool(rag.get("model_present")),
        "rerank_available": rerank_ready,
    }
    issues: list[str] = []
    if health["index_stale"] is True:
        reason = "; ".join(health["index_reasons"]) or "memory changed"
        issues.append(f"vector index stale ({reason}); rebuild with project memory index")
    elif health["index_present"] and health["index_stale"] is None:
        issues.append("vector index metadata missing; rebuild with project memory index")
    if health["due"]:
        issues.append(f"{health['due']} memory record(s) due for review")
    if health["duplicate_summaries"]:
        issues.append(
            f"{health['duplicate_summaries']} duplicate summary group(s); "
            "review project memory conflicts"
        )
    if not health["rag_model_present"]:
        issues.append("RAG model missing; lexical recall only")
    health["issues"] = issues
    return health


def due_memory(
    project: str,
    *,
    today: str | None = None,
    vault_root: str | Path | None = None,
):
    """列出 review_at 已到期（<= today）的 active 记忆。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    if today:
        try:
            cutoff = date.fromisoformat(today)
        except ValueError:
            return _failure(f"invalid --today date: {today!r}; expected YYYY-MM-DD")
    else:
        cutoff = datetime.now().astimezone().date()

    due: list[dict] = []
    for record in _read_records(path):
        if not _is_active(record):
            continue
        review = str(record.get("review_at") or "").strip()
        if not review:
            try:
                created = datetime.fromisoformat(str(record.get("created_at") or ""))
                review = _default_review_at(str(record.get("type") or "summary"), created)
            except (TypeError, ValueError):
                continue
        try:
            if date.fromisoformat(review) <= cutoff:
                due.append(record)
        except ValueError:
            continue
    due.sort(key=lambda r: str(r.get("review_at") or ""))
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "today": cutoff.isoformat(), "count": len(due), "records": due},
    )
