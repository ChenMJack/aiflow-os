"""RAG 检索。
位置：aiflow/cognition/rag/retriever.py —— 混合检索（向量 + FTS），返回结果。
依赖：lancedb、embedder.py。
被依赖：aiflow/cli.py、aiflow/core/llm.py。
"""
from __future__ import annotations
import time
import pathlib
from pathlib import Path
from aiflow.core.result import ToolResult, make_success, make_failure

_DB_DIR = ".aiflow/rag_db"
_TABLE_NAME = "code_chunks"

def search_code(profile_path: str, query: str, top_k: int = 5) -> ToolResult:
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_search", errors=[{"type": "env", "message": str(e)}])

    # 全局无痕：从 ~/.aiflow/rag_db/<项目名> 读取
    from aiflow.core.paths import DATA_DIR
    global_db_root = DATA_DIR / "rag_db"
    db_path = global_db_root / prof.name
    if not db_path.exists():
        return make_failure(
            "rag_search",
            errors=[{"type": "env", "message": "RAG index not found. Run 'aiflow rag index' first."}],
        )

    print(f"🔍 正在检索: '{query}' ...")
    from aiflow.cognition.rag.embedder import embed_query
    import lancedb
    
    query_vec = embed_query(query)
    db = lancedb.connect(str(db_path))
    
    if _TABLE_NAME not in db.table_names():
        return make_failure("rag_search", errors=[{"type": "env", "message": "Table not found in DB."}])

    table = db.open_table(_TABLE_NAME)
    results = table.search(query_vec).limit(top_k).to_list()

    formatted_results = []
    for r in results:
        formatted_results.append({
            "file": r["file"],
            "score": r.get("_distance", 0.0),
            "snippet": r["content"][:800] + "..." if len(r["content"]) > 800 else r["content"][:300] + ("..." if len(r["content"]) > 300 else "")
        })

    print(f"✅ 检索完成，命中 {len(formatted_results)} 条结果。")
    return make_success(
        "rag_search",
        data={"query": query, "results": formatted_results},
        duration_ms=int((time.monotonic() - t0) * 1000),
    )




def search_datasheet(profile_path: str, query: str, top_k: int = 5) -> ToolResult:
    """在芯片手册 RAG 索引中检索。"""
    import lancedb
    from aiflow.core.paths import DATA_DIR
    from aiflow.core.profile import load_profile
    from aiflow.cognition.rag.embedder import embed_query

    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_search_datasheet", errors=[{"type": "env", "message": str(e)}])

    global_db_root = DATA_DIR / "rag_db"
    db_path = global_db_root / f"{prof.name}_datasheet"
    
    if not db_path.exists():
        return make_failure("rag_search_datasheet", errors=[{"type": "env", "message": "Datasheet RAG index not found. Run 'aiflow rag index-datasheet' first."}])

    print(f"🔍 正在检索手册: '{query}' ...")
    query_vec = embed_query(query)
    db = lancedb.connect(str(db_path))
    table_name = "datasheet_chunks"
    
    table = db.open_table(table_name)
    results = table.search(query_vec).limit(top_k).to_list()

    formatted_results = []
    for r in results:
        formatted_results.append({
            "file": r["file"],
            "page": r["page"],
            "score": r.get("_distance", 0.0),
            "snippet": r["content"][:800] + "..." if len(r["content"]) > 800 else r["content"]
        })

    return make_success(
        "rag_search_datasheet",
        data={"query": query, "results": formatted_results},
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
