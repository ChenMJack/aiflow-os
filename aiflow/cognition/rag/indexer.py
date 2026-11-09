"""RAG 索引构建。
位置：aiflow/cognition/rag/indexer.py —— 解析代码/PDF，生成向量，写入 LanceDB。
依赖：lancedb、embedder.py、pymupdf、pdfplumber、tree-sitter。
被依赖：aiflow/cli.py。
"""
from __future__ import annotations
import time
from pathlib import Path
from aiflow.core.result import ToolResult, make_success, make_failure

_DB_DIR = ".aiflow/rag_db"


def build_index(profile_path: str, force: bool = False) -> ToolResult:
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_index", errors=[{"type": "env", "message": str(e)}])

    root = prof.root
    db_path = root / _DB_DIR
    db_path.mkdir(parents=True, exist_ok=True)

    # TODO: 阶段 13 第一步仅搭骨架，实际解析逻辑在后续补丁中实现
    return make_success(
        "rag_index",
        data={
            "db_path": str(db_path),
            "status": "skeleton_ready",
            "note": "RAG 索引构建骨架已就绪，解析与嵌入逻辑待接入",
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
