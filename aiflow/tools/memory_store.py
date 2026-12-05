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
import re
from datetime import datetime
from pathlib import Path

from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "memory_store"
MEMORY_TYPES: tuple[str, ...] = ("summary", "decision", "risk", "evidence", "followup")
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
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 4)
    return text[end + len("\n---\n"):] if end != -1 else text


def compact_summary(text: str, limit: int = 600) -> str:
    """去 frontmatter、折叠空白、截断；用于 resume/检索。"""
    body = _strip_frontmatter(text or "")
    body = re.sub(r"```.*?```", " ", body, flags=re.S)
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n{2,}", "\n", body).strip()
    return body[:limit].rstrip() + ("…" if len(body) > limit else "")


def _read_records(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    records: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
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
    vault_root: str | Path | None = None,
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
    }
    record["hash"] = _record_hash(record)

    existing = _read_records(path)
    hashes = {str(r.get("hash") or "") for r in existing}
    if record["hash"] in hashes:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "record": record, "skipped": True, "reason": "duplicate hash"},
        )
    ids = {str(r.get("id") or "") for r in existing}
    if record["id"] in ids:
        index = 2
        while f"{record['id']}-{index}" in ids:
            index += 1
        record["id"] = f"{record['id']}-{index}"

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "record": record, "skipped": False},
    )


def recent_memory(
    project: str,
    *,
    limit: int = 8,
    vault_root: str | Path | None = None,
):
    """最近 N 条记忆（新→旧）。"""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / "memory.jsonl"
    records = _read_records(path)
    limit = max(0, int(limit))
    selected = list(reversed(records[-limit:])) if limit else []
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "count": len(records), "records": selected},
    )