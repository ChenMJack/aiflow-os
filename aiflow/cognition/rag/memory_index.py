"""记忆向量索引：把 `knowledge/memory.jsonl` 写入 LanceDB，供 recall 混合检索。

可选能力：没有 lancedb / embedder 时返回明确失败；recall 只记 warning。
索引路径：`data/rag_db/<project>_memory`，表名 `memory`。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from aiflow.core.paths import DATA_DIR
from aiflow.core.result import make_failure, make_success
from aiflow.tools.memory_store import load_memory

_TABLE = "memory"
TOOL_NAME = "memory_index"

EmbedFn = Callable[[list[str]], list[list[float]]]


def memory_db_path(project: str) -> Path:
    return DATA_DIR / "rag_db" / f"{project}_memory"


def _record_text(record: dict) -> str:
    parts = [
        str(record.get("summary") or ""),
        " ".join(str(a) for a in (record.get("anchors") or [])),
        " ".join(str(e) for e in (record.get("evidence_refs") or [])),
        str(record.get("task") or ""),
        str(record.get("stage") or ""),
        str(record.get("role") or ""),
    ]
    return " ".join(p for p in parts if p)


def build_memory_index(
    project: str,
    *,
    vault_root: str | Path | None = None,
    embed_fn: EmbedFn | None = None,
):
    source = load_memory(project, vault_root=vault_root)
    if not source.ok:
        return source
    records = [
        r for r in (source.data.get("records") or [])
        if str(r.get("status") or "active") != "superseded"
    ]
    path = memory_db_path(project)
    if not records:
        return make_success(
            TOOL_NAME,
            data={"path": str(path), "count": 0, "status": "no_records"},
        )

    try:
        import lancedb
    except ModuleNotFoundError:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "lancedb is not installed (RAG addon missing)"}],
            next_actions=["install the RAG addon or use lexical recall"],
        )
    if embed_fn is None:
        from aiflow.cognition.rag.embedder import embed_texts

        embed_fn = embed_texts

    texts = [_record_text(record) for record in records]
    try:
        vectors = embed_fn(texts)
    except Exception as exc:  # noqa: BLE001 - memory guard / model errors
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": str(exc)}],
            next_actions=[
                "close heavy apps or use lexical recall",
                "set AIFLOW_RAG_MIN_FREE_MB=0 only if you accept the memory risk",
            ],
        )
    if len(vectors) != len(records):
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "embedding count mismatch"}],
        )

    rows: list[dict[str, Any]] = []
    for record, vector in zip(records, vectors):
        rows.append({
            "id": str(record.get("id") or ""),
            "type": str(record.get("type") or ""),
            "summary": str(record.get("summary") or ""),
            "anchors": " ".join(str(a) for a in (record.get("anchors") or [])),
            "evidence_refs": " ".join(str(e) for e in (record.get("evidence_refs") or [])),
            "task": str(record.get("task") or ""),
            "stage": str(record.get("stage") or ""),
            "role": str(record.get("role") or ""),
            "created_at": str(record.get("created_at") or ""),
            "confidence": str(record.get("confidence") or ""),
            "vector": vector,
        })

    try:
        db = lancedb.connect(str(path))
        if _TABLE in db.table_names():
            db.drop_table(_TABLE)
        db.create_table(_TABLE, data=rows)
    except Exception as exc:  # noqa: BLE001 - surface LanceDB errors
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"memory index build failed: {exc}"}],
        )
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "count": len(rows), "status": "built"},
    )


def search_memory_index(
    project: str,
    query: str,
    *,
    top_k: int = 5,
    embed_fn: EmbedFn | None = None,
):
    path = memory_db_path(project)
    try:
        import lancedb
    except ModuleNotFoundError:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "lancedb is not installed (RAG addon missing)"}],
        )
    if not path.exists():
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"memory index not found: {path}"}],
            next_actions=[f"run `aiflow project memory index --project {project}`"],
        )
    try:
        db = lancedb.connect(str(path))
        if _TABLE not in db.table_names():
            return make_failure(
                TOOL_NAME,
                errors=[{"type": "env", "message": f"table {_TABLE!r} not found: {path}"}],
                next_actions=[f"run `aiflow project memory index --project {project}`"],
            )
        if embed_fn is None:
            from aiflow.cognition.rag.embedder import embed_query

            vector = embed_query(query)
        else:
            vector = embed_fn([query])[0]
        rows = db.open_table(_TABLE).search(vector).limit(max(1, int(top_k))).to_list()
    except Exception as exc:  # noqa: BLE001
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"memory search failed: {exc}"}],
            next_actions=["use lexical recall or close heavy apps"],
        )

    results = []
    for row in rows:
        distance = row.pop("_distance", None)
        score = 0.0
        if isinstance(distance, (int, float)):
            score = max(0.0, 1.0 - float(distance) / 2.0)
        results.append({
            "memory_id": row.get("id"),
            "type": row.get("type"),
            "summary": row.get("summary"),
            "anchors": str(row.get("anchors") or "").split(),
            "evidence_refs": str(row.get("evidence_refs") or "").split(),
            "task": row.get("task"),
            "stage": row.get("stage"),
            "role": row.get("role"),
            "created_at": row.get("created_at"),
            "confidence": row.get("confidence"),
            "vector_score": round(score, 4),
            "distance": distance,
        })
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "query": query, "results": results, "count": len(results)},
    )