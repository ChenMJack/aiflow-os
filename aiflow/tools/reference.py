"""外部资料索引（C4）：工具侧 reference add/list/index。

位置：aiflow/tools/reference.py
依赖：aiflow.core.profile、aiflow.core.redact、aiflow.core.result。
被依赖：cli.py。

默认只记录原路径，不复制公司文件；--copy 才复制到
<workspace_dir>/references/。index.json 原子写，项目目录零写入。
`index` 只刷新元数据（大小/哈希/是否存在），不建 RAG 索引（C6）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiflow.core.profile import load_profile
from aiflow.core.redact import redact
from aiflow.core.result import make_failure, make_success

REF_TYPES = ("datasheet", "doc", "log", "image", "other")
_SCHEMA = "aiflow-references/v1"
_NAME_RE = re.compile(r"[^0-9A-Za-z一-鿿._-]+")


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _redact(text: Any) -> tuple[str, int]:
    result = redact("" if text is None else str(text))
    return result.text, len(result.hits)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_name(name: str) -> str:
    cleaned = _NAME_RE.sub("-", name).strip("-._")
    return cleaned or "reference"


def _index_path(workspace: Path) -> Path:
    return workspace / "references" / "index.json"


def _load_index(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"schema": _SCHEMA, "updated_at": "", "references": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("references"), list):
        raise ValueError("reference index has invalid shape")
    return data


def _write_index(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _now()
    fd, tmp_name = tempfile.mkstemp(prefix=".references-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _copy_atomic(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".reference-", suffix=".tmp", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as out, src.open("rb") as inp:
            shutil.copyfileobj(inp, out)
        os.replace(tmp_name, dest)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _workspace(profile_path: str) -> Path:
    return load_profile(profile_path).workspace_dir


def add_reference(
    profile_path: str,
    *,
    path: str,
    title: str = "",
    ref_type: str = "other",
    copy: bool = False,
) -> Any:
    """登记一份外部资料；默认只记路径，--copy 复制到工具侧 references/。"""
    t0 = time.monotonic()
    ref_type = (ref_type or "other").strip()
    if ref_type not in REF_TYPES:
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": f"type must be one of {REF_TYPES}"}],
            next_actions=["pass --type datasheet|doc|log|image|other"],
            duration_ms=_ms(t0),
        )
    if not str(path or "").strip():
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": "path is required"}],
            next_actions=["pass --path <file>"],
            duration_ms=_ms(t0),
        )

    source = Path(path).expanduser()
    if not source.is_absolute():
        source = (Path.cwd() / source).resolve()
    else:
        source = source.resolve()
    if not source.is_file():
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": f"reference file not found: {source}"}],
            next_actions=["check --path; only files are supported"],
            duration_ms=_ms(t0),
        )

    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )

    title_text, n1 = _redact(title or source.name)
    digest = _sha256(source)
    index_path = _index_path(workspace)
    try:
        index = _load_index(index_path)
    except (OSError, ValueError) as e:
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": f"cannot read {index_path}: {e}"}],
            next_actions=["fix or remove the reference index"],
            duration_ms=_ms(t0),
        )

    entries: list[dict[str, Any]] = index["references"]
    for entry in entries:
        if entry.get("sha256") == digest and entry.get("source_path") == str(source):
            return make_success(
                "reference_add",
                data={
                    "reference": entry,
                    "duplicate": True,
                    "index_path": str(index_path),
                    "workspace_dir": str(workspace),
                    "redacted_hits": n1,
                },
                raw_tail=f"reference already indexed: {source}",
                duration_ms=_ms(t0),
            )

    stored_path = ""
    copied_new = False
    if copy:
        refs_dir = workspace / "references"
        dest = refs_dir / _safe_name(source.name)
        if dest.exists() and _sha256(dest) != digest:
            dest = refs_dir / f"{_safe_name(source.stem)}-{digest[:8]}{source.suffix}"
        if not dest.exists():
            try:
                _copy_atomic(source, dest)
                copied_new = True
            except OSError as e:
                return make_failure(
                    "reference_add",
                    errors=[{"type": "env", "message": f"copy failed: {e}"}],
                    duration_ms=_ms(t0),
                )
        stored_path = str(dest)

    entry = {
        "id": digest[:12],
        "title": title_text,
        "type": ref_type,
        "source_path": str(source),
        "stored_path": stored_path,
        "size": source.stat().st_size,
        "sha256": digest,
        "added_at": _now(),
        "rag_eligible": source.suffix.lower() == ".pdf",
        "indexed": False,
    }
    entries.append(entry)
    try:
        _write_index(index_path, index)
    except OSError as e:
        if copied_new and stored_path:
            try:
                Path(stored_path).unlink()
            except OSError:
                pass
        return make_failure(
            "reference_add",
            errors=[{"type": "env", "message": f"cannot write {index_path}: {e}"}],
            duration_ms=_ms(t0),
        )

    return make_success(
        "reference_add",
        data={
            "reference": entry,
            "duplicate": False,
            "index_path": str(index_path),
            "workspace_dir": str(workspace),
            "redacted_hits": n1,
        },
        raw_tail=f"reference added: {source}",
        duration_ms=_ms(t0),
    )


def list_references(profile_path: str) -> Any:
    """只读列出 reference 索引。"""
    t0 = time.monotonic()
    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "reference_list",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )
    index_path = _index_path(workspace)
    try:
        index = _load_index(index_path)
    except (OSError, ValueError) as e:
        return make_failure(
            "reference_list",
            errors=[{"type": "env", "message": f"cannot read {index_path}: {e}"}],
            duration_ms=_ms(t0),
        )
    entries = index["references"]
    return make_success(
        "reference_list",
        data={
            "references": entries,
            "count": len(entries),
            "index_path": str(index_path),
            "exists": index_path.is_file(),
            "workspace_dir": str(workspace),
        },
        raw_tail=f"references: {len(entries)}",
        duration_ms=_ms(t0),
    )


def index_references(profile_path: str) -> Any:
    """刷新 reference 元数据；不建 RAG 索引（C6）。"""
    t0 = time.monotonic()
    try:
        workspace = _workspace(profile_path)
    except Exception as e:
        return make_failure(
            "reference_index",
            errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
            duration_ms=_ms(t0),
        )
    index_path = _index_path(workspace)
    try:
        index = _load_index(index_path)
    except (OSError, ValueError) as e:
        return make_failure(
            "reference_index",
            errors=[{"type": "env", "message": f"cannot read {index_path}: {e}"}],
            duration_ms=_ms(t0),
        )

    refreshed = 0
    missing = 0
    eligible = 0
    for entry in index["references"]:
        candidates = [Path(entry.get("stored_path") or ""), Path(entry.get("source_path") or "")]
        target = next((p for p in candidates if str(p) and p.is_file()), None)
        if target is None:
            entry["missing"] = True
            missing += 1
            continue
        entry["missing"] = False
        entry["size"] = target.stat().st_size
        entry["sha256"] = _sha256(target)
        entry["rag_eligible"] = target.suffix.lower() == ".pdf"
        if entry["rag_eligible"]:
            eligible += 1
        refreshed += 1

    try:
        _write_index(index_path, index)
    except OSError as e:
        return make_failure(
            "reference_index",
            errors=[{"type": "env", "message": f"cannot write {index_path}: {e}"}],
            duration_ms=_ms(t0),
        )

    return make_success(
        "reference_index",
        data={
            "index_path": str(index_path),
            "count": len(index["references"]),
            "refreshed": refreshed,
            "missing": missing,
            "rag_eligible": eligible,
            "workspace_dir": str(workspace),
        },
        raw_tail=f"references indexed: {refreshed}/{len(index['references'])}",
        duration_ms=_ms(t0),
    )