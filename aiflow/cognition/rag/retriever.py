"""RAG 检索。
位置：aiflow/cognition/rag/retriever.py —— 向量检索；datasheet 额外做确定性关键词重排。
依赖：lancedb、embedder.py。
被依赖：aiflow/cli.py。
"""
from __future__ import annotations
import json
import re
import time
from pathlib import Path

from aiflow.core.result import Status, ToolResult, make_success, make_failure
from aiflow.cognition.rag.embedder import model_signature
from aiflow.cognition.rag.indexer import table_vector_dim

_TABLE_NAME = "code_chunks"
_DATASHEET_TABLE_NAME = "datasheet_chunks"
_DATASHEET_META_NAME = "datasheet_meta.json"
_SNIPPET_CHARS = 800
# C6：register/引脚名是强精确匹配信号；向量 top-k 常把 RF_CH / P00 排到后面。
# 候选先按向量召回，再用确定性关键词命中重排（无 LLM、无新依赖）。
_DATASHEET_CANDIDATE_FACTOR = 6
_DATASHEET_CANDIDATE_MIN = 20
_KEYWORD_WEIGHT = 0.20


def _query_terms(query: str) -> list[str]:
    """抽取检索词：ASCII 标识符/数字 + 中文整词与二元组。"""
    terms = [m.lower() for m in re.findall(r"[A-Za-z0-9_]{2,}", query)]
    for run in re.findall(r"[一-鿿]{2,}", query):
        terms.append(run)
        terms.extend(run[i:i + 2] for i in range(len(run) - 1))
    # 去重并保持顺序
    return list(dict.fromkeys(terms))


def _keyword_score(content: str, terms: list[str]) -> float:
    if not terms:
        return 0.0
    text = content.lower()
    score = 0.0
    for term in terms:
        count = text.count(term)
        if count:
            score += 1.0 + min(count, 5) * 0.2
    return score


def _rerank_datasheet(rows: list[dict], query: str) -> list[dict]:
    """按 hybrid = 向量距离 - 0.20 * 关键词命中分 重排（越小越相关）。"""
    terms = _query_terms(query)
    for row in rows:
        keyword = _keyword_score(row.get("content", ""), terms)
        row["_keyword_score"] = keyword
        row["_hybrid_score"] = row.get("_distance", 0.0) - _KEYWORD_WEIGHT * keyword
    rows.sort(key=lambda r: r["_hybrid_score"])
    return rows


def _load_datasheet_meta(db_path: Path) -> dict | None:
    """读取 datasheet 索引元数据；缺失/损坏返回 None（旧索引兼容）。"""
    try:
        with open(db_path / _DATASHEET_META_NAME, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _ocr_required_failure(db_path: Path, meta: dict | None) -> ToolResult:
    return make_failure(
        "rag_search_datasheet",
        status=Status.NOT_IMPLEMENTED,
        exit_code=3,
        errors=[{
            "type": "env",
            "message": (
                "Datasheet index has no extracted text (scanned/image-only PDF). "
                "OCR is not implemented; export a text-based PDF and re-index."
            ),
        }],
        data={
            "db_path": str(db_path),
            "ocr_required": True,
            "status": (meta or {}).get("status", "ocr_required"),
            "files": (meta or {}).get("files", []),
        },
        next_actions=[
            "OCR the PDF and export a text-based PDF, then rerun "
            "'aiflow rag index-datasheet'",
            "Or provide a text-based datasheet/reference",
        ],
    )


def _dimension_failure(
    tool_name: str,
    db_path: Path,
    index_dim: int,
    model_dim: int,
    *,
    datasheet: bool,
) -> ToolResult:
    rebuild = (
        "aiflow rag index-datasheet <profile> --path <pdf-or-dir>"
        if datasheet
        else "aiflow rag index <profile>"
    )
    return make_failure(
        tool_name,
        errors=[{
            "type": "env",
            "message": (
                f"RAG index vector dim {index_dim} != current model dim {model_dim}; "
                "the index was built with an older embedding model."
            ),
        }],
        data={
            "db_path": str(db_path),
            "index_dim": index_dim,
            "model_dim": model_dim,
            "stale": True,
        },
        next_actions=[f"Rebuild with '{rebuild}'"],
    )


def search_code(profile_path: str, query: str, top_k: int = 5) -> ToolResult:
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_search", errors=[{"type": "env", "message": str(e)}])

    # 全局无痕：从 ~/.aiflow/rag_db/<项目名> 读取
    from aiflow.core.paths import DATA_DIR
    db_path = DATA_DIR / "rag_db" / prof.name
    if not db_path.exists():
        return make_failure(
            "rag_search",
            errors=[{"type": "env", "message": "RAG index not found. Run 'aiflow rag index' first."}],
            next_actions=["Run 'aiflow rag index <profile>' to build the code index"],
        )

    print(f"🔍 正在检索: '{query}' ...")
    try:
        import lancedb
        from aiflow.cognition.rag.embedder import embed_query

        db = lancedb.connect(str(db_path))
        if _TABLE_NAME not in db.table_names():
            return make_failure(
                "rag_search",
                errors=[{"type": "env", "message": "Table not found in DB."}],
                next_actions=["Rebuild with 'aiflow rag index <profile>'"],
            )
        table = db.open_table(_TABLE_NAME)
        index_dim = table_vector_dim(table)
        model_dim = model_signature()["dim"]
        if index_dim is not None and index_dim != model_dim:
            return _dimension_failure(
                "rag_search", db_path, index_dim, model_dim, datasheet=False,
            )
        query_vec = embed_query(query)
        results = table.search(query_vec).limit(top_k).to_list()
    except Exception as e:
        return make_failure(
            "rag_search",
            errors=[{"type": "env", "message": f"RAG search failed: {e}"}],
            next_actions=[
                "If the embedding model changed, rebuild with 'aiflow rag index <profile>'",
            ],
        )

    formatted_results = []
    for r in results:
        content = r.get("content", "")
        formatted_results.append({
            "file": r.get("file", ""),
            "score": r.get("_distance", 0.0),
            "snippet": content[:_SNIPPET_CHARS] + "..." if len(content) > _SNIPPET_CHARS else content,
        })

    print(f"✅ 检索完成，命中 {len(formatted_results)} 条结果。")
    return make_success(
        "rag_search",
        data={"query": query, "results": formatted_results},
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


def search_datasheet(profile_path: str, query: str, top_k: int = 5) -> ToolResult:
    """在芯片手册 RAG 索引中检索。"""
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_search_datasheet", errors=[{"type": "env", "message": str(e)}])

    from aiflow.core.paths import DATA_DIR
    db_path = DATA_DIR / "rag_db" / f"{prof.name}_datasheet"

    if not db_path.exists():
        return make_failure(
            "rag_search_datasheet",
            errors=[{"type": "env", "message": "Datasheet RAG index not found. Run 'aiflow rag index-datasheet' first."}],
            next_actions=["Run 'aiflow rag index-datasheet <profile> --path <pdf-or-dir>'"],
        )

    meta = _load_datasheet_meta(db_path)
    if meta and (meta.get("ocr_required") or meta.get("status") == "ocr_required"):
        return _ocr_required_failure(db_path, meta)

    print(f"🔍 正在检索手册: '{query}' ...")
    try:
        import lancedb
        from aiflow.cognition.rag.embedder import embed_query

        db = lancedb.connect(str(db_path))
        if _DATASHEET_TABLE_NAME not in db.table_names():
            return make_failure(
                "rag_search_datasheet",
                errors=[{
                    "type": "env",
                    "message": "Datasheet table not found. Rebuild with 'aiflow rag index-datasheet'.",
                }],
                data={"db_path": str(db_path)},
                next_actions=["Rebuild with 'aiflow rag index-datasheet <profile> --path <pdf-or-dir>'"],
            )
        table = db.open_table(_DATASHEET_TABLE_NAME)
        index_dim = table_vector_dim(table)
        model_dim = model_signature()["dim"]
        if index_dim is not None and index_dim != model_dim:
            return _dimension_failure(
                "rag_search_datasheet", db_path, index_dim, model_dim,
                datasheet=True,
            )
        query_vec = embed_query(query)
        candidate_k = max(
            top_k * _DATASHEET_CANDIDATE_FACTOR,
            _DATASHEET_CANDIDATE_MIN,
        )
        candidates = table.search(query_vec).limit(candidate_k).to_list()
        results = _rerank_datasheet(candidates, query)[:top_k]
    except Exception as e:
        return make_failure(
            "rag_search_datasheet",
            errors=[{"type": "env", "message": f"Datasheet search failed: {e}"}],
            data={"db_path": str(db_path)},
            next_actions=[
                "If the embedding model changed, rebuild with "
                "'aiflow rag index-datasheet <profile> --path <pdf-or-dir>'",
            ],
        )

    formatted_results = []
    for r in results:
        content = r.get("content", "")
        formatted_results.append({
            "file": r.get("file", ""),
            "page": r.get("page", 0),
            "score": round(r.get("_hybrid_score", 0.0), 6),
            "vector_distance": round(r.get("_distance", 0.0), 6),
            "keyword_score": round(r.get("_keyword_score", 0.0), 3),
            "snippet": (
                content[:_SNIPPET_CHARS] + "..."
                if len(content) > _SNIPPET_CHARS
                else content
            ),
        })

    data = {
        "query": query,
        "results": formatted_results,
        "db_path": str(db_path),
        "retrieval": "vector+keyword",
    }
    if meta:
        data.update({
            "status": meta.get("status", "ready"),
            "ocr_required": bool(meta.get("ocr_required")),
            "files": meta.get("files", []),
            "pages_total": meta.get("pages_total", 0),
            "pages_with_text": meta.get("pages_with_text", 0),
            "pages_without_text": meta.get("pages_without_text", 0),
        })

    return make_success(
        "rag_search_datasheet",
        data=data,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


def rag_status(profile_path: str) -> ToolResult:
    """报告代码/datasheet 索引的维度与是否 stale（只读）。

    C6 迁移辅助：旧 512 维索引在当前 1024 维 bge-m3 下会检索失败。
    本命令让 CC/用户在 Windows/Linux 上先看清哪些索引需要重建。
    """
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_status", errors=[{"type": "env", "message": str(e)}])

    from aiflow.core.paths import DATA_DIR
    expected = model_signature()
    specs = [
        (
            "code",
            DATA_DIR / "rag_db" / prof.name,
            _TABLE_NAME,
            f"aiflow rag index {profile_path}",
        ),
        (
            "datasheet",
            DATA_DIR / "rag_db" / f"{prof.name}_datasheet",
            _DATASHEET_TABLE_NAME,
            f"aiflow rag index-datasheet {profile_path} --path <pdf-or-dir>",
        ),
    ]

    indexes: list[dict] = []
    for kind, db_path, table_name, rebuild in specs:
        entry: dict = {
            "kind": kind,
            "db_path": str(db_path),
            "exists": db_path.exists(),
            "stale": False,
        }
        if kind == "datasheet":
            meta = _load_datasheet_meta(db_path) if db_path.exists() else None
            if meta:
                entry["status"] = meta.get("status")
                entry["ocr_required"] = bool(meta.get("ocr_required"))
                if entry["ocr_required"]:
                    entry["stale"] = False
                    entry["reason"] = "ocr_required (no text table)"
                    entry["next_action"] = (
                        "OCR the PDF and export a text-based PDF, then re-index"
                    )
                    indexes.append(entry)
                    continue
        if not db_path.exists():
            entry["status"] = entry.get("status", "missing")
            indexes.append(entry)
            continue
        try:
            import lancedb
            db = lancedb.connect(str(db_path))
            names = list(db.table_names())
            entry["tables"] = names
            if table_name not in names:
                entry["stale"] = True
                entry["reason"] = "table missing"
            else:
                table = db.open_table(table_name)
                entry["rows"] = table.count_rows()
                dim = table_vector_dim(table)
                entry["vector_dim"] = dim
                if dim is not None and dim != expected["dim"]:
                    entry["stale"] = True
                    entry["reason"] = (
                        f"vector dim {dim} != model dim {expected['dim']}"
                    )
        except Exception as e:
            entry["stale"] = True
            entry["reason"] = f"cannot read index: {e}"
        if entry["stale"]:
            entry["next_action"] = rebuild
        indexes.append(entry)

    return make_success(
        "rag_status",
        data={
            "profile": prof.name,
            "model": expected,
            "indexes": indexes,
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )