"""RAG 检索。
位置：aiflow/cognition/rag/retriever.py —— 混合检索（向量 + FTS），返回结果。
依赖：lancedb、embedder.py。
被依赖：aiflow/cli.py、aiflow/core/llm.py。
"""
from __future__ import annotations
import time
from pathlib import Path
from aiflow.core.result import ToolResult, make_success, make_failure

_DB_DIR = ".aiflow/rag_db"


def search_datasheet(profile_path: str, query: str, top_k: int = 5) -> ToolResult:
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_search", errors=[{"type": "env", "message": str(e)}])

    db_path = prof.root / _DB_DIR
    if not db_path.exists():
        return make_failure(
            "rag_search",
            errors=[{"type": "env", "message": f"RAG index not found at {db_path}. Run 'aiflow rag index' first."}],
        )

    # TODO: 阶段 13 第一步仅搭骨架，实际检索逻辑在后续补丁中实现
    return make_success(
        "rag_search",
        data={
            "query": query,
            "results": [],
            "note": "RAG 检索骨架已就绪，混合检索逻辑待接入",
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
