"""Stage → memory candidates（Phase B）。

`conductor stage finish` 生成 `knowledge/candidates/<task>-<stage>.yaml`：
- 每条候选带 type/title/summary/anchors/source/confidence/task/status=pending；
- 不自动写 decisions/sessions；用户用 `aiflow project candidates confirm` 确认；
- 默认 dry-run，`--yes` 才写入。
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

import yaml

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.textio import normalize_newlines, write_text_lf
from aiflow.core.vault_schema import PROJECT_NAME_RE
from aiflow.tools.memory import CONFIDENCE, TYPES, remember

TOOL_NAME = "memory_candidates"
_CONFIDENCE = set(CONFIDENCE)
_DETAILS_LIMIT = 2000


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _project_dir(project: str, vault_root: str | Path | None) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    path = _vault_root(vault_root) / "projects" / project
    if not path.is_dir():
        return None, f"vault project not found: {path}"
    return path, None


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        write_text_lf(tmp, text)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _strip_frontmatter(text: str) -> str:
    text = normalize_newlines(text)
    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 4)
    return text[end + 5:] if end != -1 else text


def _truncate_details(body: str, source: str, limit: int = _DETAILS_LIMIT) -> str:
    """按行截断 details，避免从句中切断；标注完整来源。"""
    if len(body) <= limit:
        return body
    cut = body.rfind("\n", 0, limit)
    if cut < limit // 2:
        cut = limit
    return body[:cut].rstrip() + f"\n\n[truncated at {limit} chars; full text: {source}]"


def _title_summary(text: str) -> tuple[str, str]:
    body = _strip_frontmatter(text)
    lines = body.splitlines()
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "Untitled")
    paragraph: list[str] = []
    started = False
    for line in lines:
        s = line.strip()
        if s.startswith("# "):
            continue
        if not started:
            if not s or s.startswith(("#", "-", "*", "|", "```", ">")):
                continue
            started = True
            paragraph.append(s)
        else:
            if not s or s.startswith(("#", "```")):
                break
            paragraph.append(s)
    summary = " ".join(paragraph).strip() or title
    return title, summary[:300]


def _candidate(
    *,
    cid: str,
    ctype: str,
    title: str,
    summary: str,
    details: str,
    source: str,
    anchors: list[str],
    confidence: str,
    task: str,
) -> dict:
    return {
        "id": cid,
        "type": ctype,
        "title": title,
        "summary": summary,
        "details": details,
        "source": source,
        "anchors": anchors,
        "confidence": confidence if confidence in _CONFIDENCE else "inferred",
        "task": task,
        "status": "pending",
    }


def build_stage_candidates(
    project: str,
    task: str,
    stage_id: str,
    status: str,
    artifacts: list[str],
    *,
    vault_root: str | Path | None = None,
):
    """Generate a pending candidate file for a finished stage (never auto-writes memory)."""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)

    paths: list[Path] = []
    for raw in artifacts:
        path = Path(raw)
        if not path.is_absolute():
            path = project_dir / raw
        if path.is_file() and path.suffix.lower() == ".md":
            paths.append(path)
    if not paths:
        return make_success(
            TOOL_NAME,
            data={"project": project, "stage": stage_id, "written": False, "candidates": []},
        )

    priority = {"adr.md": 0, "risks.md": 1, "architecture.md": 2, "architecture-scope.md": 3}
    primary = sorted(paths, key=lambda p: priority.get(p.name, 9))[0]
    text = primary.read_text(encoding="utf-8")
    title, summary = _title_summary(text)
    fm = read_frontmatter(primary) or {}
    refs = [str(x) for x in (fm.get("evidence_refs") or []) if x]
    rel = primary.relative_to(project_dir).as_posix()
    details = f"Source: {rel}\n\n{_truncate_details(_strip_frontmatter(text).strip(), rel)}"
    anchors = [stage_id, task, *refs]

    candidates = [
        _candidate(
            cid=f"CAND-{stage_id}-1",
            ctype="session",
            title=f"{stage_id}: {title}",
            summary=summary,
            details=details,
            source=rel,
            anchors=anchors,
            confidence=str(fm.get("confidence") or "inferred"),
            task=task,
        )
    ]
    if stage_id == "adr":
        candidates.append(
            _candidate(
                cid=f"CAND-{stage_id}-2",
                ctype="decision",
                title=f"Decision: {title}",
                summary=summary,
                details=details,
                source=rel,
                anchors=anchors,
                confidence=str(fm.get("confidence") or "inferred"),
                task=task,
            )
        )

    payload = {
        "version": 1,
        "project": project,
        "task": task,
        "stage": stage_id,
        "status": status,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "artifacts": [p.relative_to(project_dir).as_posix() for p in paths],
        "candidates": candidates,
    }
    path = project_dir / "knowledge" / "candidates" / f"{task}-{stage_id}.yaml"
    _atomic_write_text(path, yaml.safe_dump(payload, allow_unicode=True, sort_keys=False))
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "stage": stage_id,
            "path": str(path),
            "written": True,
            "candidates": candidates,
        },
    )


def list_candidates(project: str, *, vault_root: str | Path | None = None):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    base = project_dir / "knowledge" / "candidates"
    items = []
    if base.is_dir():
        for path in sorted(base.glob("*.yaml")):
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                continue
            candidates = data.get("candidates") or []
            pending = sum(1 for c in candidates if c.get("status") == "pending")
            items.append({
                "file": path.name,
                "path": path.relative_to(project_dir).as_posix(),
                "task": data.get("task"),
                "stage": data.get("stage"),
                "status": data.get("status"),
                "total": len(candidates),
                "pending": pending,
            })
    return make_success(TOOL_NAME, data={"project": project, "items": items})


def confirm_candidates(
    project: str,
    file_name: str,
    *,
    candidate_id: str | None = None,
    vault_root: str | Path | None = None,
    yes: bool = False,
):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    if not file_name or Path(file_name).name != file_name or not file_name.endswith(".yaml"):
        return _failure(f"invalid candidate file: {file_name!r}", actions=["pass a file name from `candidates list`"])
    path = project_dir / "knowledge" / "candidates" / file_name
    if not path.is_file():
        return _failure(f"candidate file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return _failure(f"cannot read {path}: {e}")

    candidates = [c for c in (data.get("candidates") or []) if isinstance(c, dict)]
    selected = [
        c for c in candidates
        if c.get("status", "pending") == "pending"
        and (candidate_id is None or c.get("id") == candidate_id)
    ]
    if not selected:
        return _failure(
            "no pending candidates found",
            actions=["run `aiflow project candidates list --project <p>`"],
        )

    results = []
    changed = False
    for c in selected:
        ctype = str(c.get("type") or "session")
        if ctype not in TYPES:
            results.append({"id": c.get("id"), "ok": False, "error": f"invalid type {ctype!r}"})
            continue
        r = remember(
            project,
            type=ctype,
            title=str(c.get("title") or ""),
            summary=str(c.get("summary") or ""),
            details=str(c.get("details") or ""),
            source=str(c.get("source") or ""),
            anchors=[str(a) for a in (c.get("anchors") or [])],
            confidence=str(c.get("confidence") or "inferred"),
            task=str(c.get("task") or ""),
            session_name=str(c.get("id") or ""),
            vault_root=vault_root,
            yes=yes,
        )
        results.append({
            "id": c.get("id"),
            "type": ctype,
            "ok": r.ok,
            "path": (r.data or {}).get("path"),
            "dry_run": not yes,
            "errors": [e.message for e in (r.errors or [])],
        })
        if yes and r.ok:
            c["status"] = "confirmed"
            changed = True

    if yes and changed:
        _atomic_write_text(path, yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "file": file_name,
            "candidate_id": candidate_id,
            "dry_run": not yes,
            "results": results,
        },
    )

def discard_candidates(
    project: str,
    file_name: str,
    *,
    candidate_id: str | None = None,
    reason: str = "",
    vault_root: str | Path | None = None,
    yes: bool = False,
):
    """Mark pending candidates discarded without writing memory (default dry-run)."""
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    if not file_name or Path(file_name).name != file_name or not file_name.endswith(".yaml"):
        return _failure(f"invalid candidate file: {file_name!r}", actions=["pass a file name from `candidates list`"])
    path = project_dir / "knowledge" / "candidates" / file_name
    if not path.is_file():
        return _failure(f"candidate file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return _failure(f"cannot read {path}: {e}")

    candidates = [c for c in (data.get("candidates") or []) if isinstance(c, dict)]
    selected = [
        c for c in candidates
        if c.get("status", "pending") == "pending"
        and (candidate_id is None or c.get("id") == candidate_id)
    ]
    if not selected:
        return _failure(
            "no pending candidates found",
            actions=["run `aiflow project candidates list --project <p>`"],
        )

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    for c in selected:
        c["status"] = "discarded"
        c["discarded_at"] = now
        if reason:
            c["discard_reason"] = reason

    if yes:
        _atomic_write_text(path, yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "file": file_name,
            "candidate_id": candidate_id,
            "dry_run": not yes,
            "discarded": [c.get("id") for c in selected],
            "reason": reason or None,
        },
    )
