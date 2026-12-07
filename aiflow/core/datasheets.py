"""Datasheet RAG discovery/status (read-only).

brief/doctor 共用：只找 PDF、读 datasheet_meta.json，不加载模型、不建索引。
"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.core.paths import DATA_DIR


def find_datasheets(
    root: str | Path,
    *,
    extra_dirs: list[str | Path] | None = None,
    limit: int = 20,
) -> list[str]:
    """在项目 docs/references 和给定目录中找 PDF；返回项目内相对路径优先。"""
    root_path = Path(root).expanduser().resolve()
    dirs: list[Path] = [root_path / "docs", root_path / "references"]
    for item in extra_dirs or []:
        p = Path(item).expanduser()
        dirs.append(p if p.is_absolute() else root_path / p)

    found: list[str] = []
    seen: set[Path] = set()
    for base in dirs:
        if not base.is_dir():
            continue
        try:
            pdfs = sorted(base.rglob("*.pdf"))
        except OSError:
            continue
        for pdf in pdfs:
            try:
                resolved = pdf.resolve()
            except OSError:
                continue
            if resolved in seen or not pdf.is_file():
                continue
            seen.add(resolved)
            try:
                rel = pdf.relative_to(root_path).as_posix()
            except ValueError:
                rel = str(resolved)
            if rel not in found:
                found.append(rel)
            if len(found) >= limit:
                return found
    return found


def datasheet_index_status(profile_name: str, *, data_dir: str | Path | None = None) -> dict:
    """读取 <data>/rag_db/<profile>_datasheet/datasheet_meta.json；不加载模型。"""
    data = Path(data_dir).expanduser() if data_dir else DATA_DIR
    db_path = data / "rag_db" / f"{profile_name}_datasheet"
    meta_path = db_path / "datasheet_meta.json"
    status: dict = {
        "present": meta_path.is_file(),
        "path": str(db_path),
        "files": 0,
        "pages": 0,
        "chunks": 0,
    }
    if not meta_path.is_file():
        return status
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return status
    if not isinstance(meta, dict):
        return status
    files = meta.get("files") if isinstance(meta.get("files"), list) else []
    status["files"] = len(files)
    status["pages"] = int(meta.get("pages_total") or 0)
    status["chunks"] = int(meta.get("chunks") or 0)
    status["state"] = str(meta.get("status") or "")
    status["ocr_required"] = bool(meta.get("ocr_required"))
    return status