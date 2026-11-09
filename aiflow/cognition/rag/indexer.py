"""RAG 索引构建。
位置：aiflow/cognition/rag/indexer.py —— 解析代码/PDF，生成向量，写入 LanceDB。
依赖：lancedb、embedder.py、pymupdf、pdfplumber、tree-sitter。
被依赖：aiflow/cli.py。
"""
from __future__ import annotations
import time
import pathlib
from pathlib import Path
from aiflow.core.result import ToolResult, make_success, make_failure

_DB_DIR = ".aiflow/rag_db"
_TABLE_NAME = "code_chunks"

def _chunk_code_file(path: Path) -> list[str]:
    """极简代码分块：目前按 50 行切分，后续可替换为 Tree-sitter。"""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
        chunks = []
        chunk_size = 50
        for i in range(0, len(lines), chunk_size):
            chunk = "\n".join(lines[i:i+chunk_size])
            if chunk.strip():
                chunks.append(chunk)
        return chunks
    except Exception:
        return []

def build_index(profile_path: str, force: bool = False) -> ToolResult:
    t0 = time.monotonic()
    try:
        from aiflow.core.profile import load_profile
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_index", errors=[{"type": "env", "message": str(e)}])

    root = prof.root
    # 全局无痕：数据库放在 ~/.aiflow/rag_db/<项目名> 下，不污染源项目
    from aiflow.core.paths import DATA_DIR
    global_db_root = DATA_DIR / "rag_db"
    db_path = global_db_root / prof.name
    db_path.mkdir(parents=True, exist_ok=True)

    print("⏳ 正在扫描项目文件...")
    files = []
    write_paths = prof.workspace.write_paths or [str(root)]
    
    for wp in write_paths:
        p = root / wp
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend([f for f in p.rglob("*") if f.is_file() and f.suffix in ('.c', '.h', '.cpp', '.py', '.go', '.rs', '.java')])
            
    # 去重
    files = list(set(files))
    
    print(f"📄 找到 {len(files)} 个代码文件，开始分块...")
    
    all_chunks = []
    for idx, f in enumerate(files):
        chunks = _chunk_code_file(f)
        for c in chunks:
            all_chunks.append({"file": str(f.relative_to(root)), "content": c})
        if (idx + 1) % 10 == 0:
            print(f"  已处理 {idx + 1}/{len(files)} 个文件")

    if not all_chunks:
        return make_success("rag_index", data={"status": "no_code_found", "message": "未找到可索引的代码"})

    print(f"🧠 共生成 {len(all_chunks)} 个代码块，正在调用 bge-m3 生成向量（这可能需要几十秒）...")
    from aiflow.cognition.rag.embedder import embed_texts
    contents = [c["content"] for c in all_chunks]
    
    # 分批生成，防止内存溢出
    embeddings = []
    batch_size = 32
    for i in range(0, len(contents), batch_size):
        batch = contents[i:i+batch_size]
        embeddings.extend(embed_texts(batch))
        print(f"  向量化进度: {min(i+batch_size, len(contents))}/{len(contents)}")

    for i, c in enumerate(all_chunks):
        c["vector"] = embeddings[i]

    print("💾 正在写入 LanceDB...")
    import lancedb
    db = lancedb.connect(str(db_path))
    if _TABLE_NAME in db.table_names():
        db.drop_table(_TABLE_NAME)
    table = db.create_table(_TABLE_NAME, data=all_chunks)
    
    print("✅ 索引构建完成！")
    return make_success(
        "rag_index",
        data={
            "db_path": str(db_path),
            "files_indexed": len(files),
            "chunks_indexed": len(all_chunks),
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
