"""RAG 索引构建。
位置：aiflow/cognition/rag/indexer.py —— 解析代码/PDF，生成向量，写入 LanceDB。
依赖：lancedb、embedder.py、pymupdf、pdfplumber、tree-sitter。
被依赖：aiflow/cli.py。
"""
from __future__ import annotations
import re
import time
import pathlib
from pathlib import Path
from aiflow.core.result import ToolResult, make_success, make_failure

_TABLE_NAME = "code_chunks"

# P1-6：函数边界分块参数
_WINDOW_LINES = 50          # 无边界可用的文件仍按 50 行切（旧行为）
_MAX_CHUNK_LINES = 200      # 单个函数/代码块的软上限
_SPLIT_WINDOW_LINES = 100   # 超限后按 100 行再切
_BRACE_SUFFIXES = {
    ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx",
    ".m", ".mm", ".java", ".go", ".rs", ".js", ".jsx", ".ts", ".tsx", ".cs",
}
_PY_DEF_RE = re.compile(r"^(?:async\s+def|def|class)\s+\w+")


def _scan_braces(line: str, in_block_comment: bool) -> tuple[int, int, bool]:
    """统计一行里真实代码的 `{`/`}`，跳过注释与字符串字面量。

    返回 (opens, closes, new_in_block_comment)。
    """
    i, n = 0, len(line)
    opens = closes = 0
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if ch == "/" and nxt == "/":
            break
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            while i < n:
                c = line[i]
                if c == "\\":
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            opens += 1
        elif ch == "}":
            closes += 1
        i += 1
    return opens, closes, in_block_comment


def _trim_blanks(lines: list[str]) -> list[str]:
    start, end = 0, len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def _fixed_windows(lines: list[str], size: int) -> list[str]:
    """固定行窗口切分（旧行为；无边界文件与模块级 prolog 用）。"""
    out: list[str] = []
    for i in range(0, len(lines), size):
        chunk = "\n".join(lines[i:i + size])
        if chunk.strip():
            out.append(chunk)
    return out


def _emit_block(lines: list[str]) -> list[str]:
    """函数/代码块整块输出；超过软上限才按 100 行再切。"""
    lines = _trim_blanks(lines)
    if not lines:
        return []
    if len(lines) <= _MAX_CHUNK_LINES:
        return ["\n".join(lines)]
    return _fixed_windows(lines, _SPLIT_WINDOW_LINES)


def _is_wrapper_start(stripped: str) -> bool:
    """namespace / extern "C" 包装层：不计入函数嵌套，避免整文件并成一块。"""
    if "{" not in stripped:
        return False
    return stripped.startswith("namespace ") or stripped.startswith('extern "C"')


def _only_closers(lines: list[str]) -> bool:
    return all(line.strip() in ("", "}", "};") for line in lines)


def _brace_chunks(lines: list[str]) -> list[str]:
    """按大括号边界分块：函数签名（含多行）与函数体保持同一块。"""
    chunks: list[str] = []
    gap: list[str] = []      # 顶层未成块的行（include/typedef/签名前缀）
    buf: list[str] = []      # 当前块
    depth = 0                # 函数/代码块嵌套深度
    wrapper = 0              # namespace / extern "C" 层数
    in_comment = False

    for line in lines:
        stripped = line.strip()
        if depth == 0:
            if _is_wrapper_start(stripped):
                wrapper += 1
                gap.append(line)
                continue
            if wrapper > 0 and stripped in ("}", "};"):
                wrapper -= 1
                gap.append(line)
                continue
            if stripped.startswith("#"):
                gap.append(line)
                continue

        opens, closes, in_comment = _scan_braces(line, in_comment)

        if depth == 0 and opens == 0:
            gap.append(line)
            continue
        if depth == 0 and opens > 0:
            if len(gap) > _MAX_CHUNK_LINES:
                chunks.extend(_fixed_windows(gap, _WINDOW_LINES))
                gap = []
            buf = gap + [line]
            gap = []
            depth = opens - closes
            if depth <= 0:
                depth = 0
                chunks.extend(_emit_block(buf))
                buf = []
            continue

        # 块内部
        buf.append(line)
        depth += opens - closes
        if depth <= 0:
            depth = 0
            chunks.extend(_emit_block(buf))
            buf = []

    if buf:
        chunks.extend(_emit_block(buf))
    if gap and not _only_closers(gap):
        chunks.extend(_fixed_windows(gap, _WINDOW_LINES))
    return chunks


def _python_chunks(lines: list[str]) -> list[str]:
    """Python：按顶层 def/class 边界；装饰器跟随下一个 def。"""
    chunks: list[str] = []
    gap: list[str] = []
    current: list[str] | None = None

    for line in lines:
        stripped = line.strip()
        top_level = bool(line) and not line[0].isspace()
        if top_level and stripped.startswith("@") and current is not None:
            chunks.extend(_emit_block(current))
            current = None
            gap.append(line)
            continue
        if top_level and _PY_DEF_RE.match(line):
            if current is not None:
                chunks.extend(_emit_block(current))
            current = gap + [line]
            gap = []
            continue
        if current is not None:
            current.append(line)
        else:
            gap.append(line)

    if current is not None:
        chunks.extend(_emit_block(current))
    if gap:
        chunks.extend(_fixed_windows(gap, _WINDOW_LINES))
    return chunks


def _chunk_code_file(path: Path) -> list[str]:
    """按语言选择分块策略（P1-6）。

    - C/C++ 等大括号语言：函数/块边界，签名与函数体不拆开；
    - Python：顶层 def/class 边界，装饰器跟随；
    - 其他文件：回退到固定 50 行窗口（旧行为）。
    """
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []
    lines = content.splitlines()
    suffix = path.suffix.lower()
    if suffix == ".py":
        return _python_chunks(lines)
    if suffix in _BRACE_SUFFIXES:
        return _brace_chunks(lines)
    return _fixed_windows(lines, _WINDOW_LINES)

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


def build_datasheet_index(profile_path: str, pdf_path: str | None = None, force: bool = False) -> ToolResult:
    """解析 PDF 芯片手册，建立寄存器/引脚等文本索引。"""
    import pymupdf
    from aiflow.core.paths import DATA_DIR
    from aiflow.cognition.rag.embedder import embed_texts
    import lancedb
    from aiflow.core.profile import load_profile

    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_index_datasheet", errors=[{"type": "env", "message": str(e)}])

    root = prof.root
    
    # 寻找 PDF 文件
    pdfs = []
    if pdf_path:
        p = Path(pdf_path)
        if p.is_file() and p.suffix.lower() == '.pdf':
            pdfs.append(p)
        elif p.is_dir():
            pdfs.extend(p.rglob("*.pdf"))
    else:
        # 默认扫描项目，排除干扰目录，且兼容大小写 .PDF
        pdfs = [f for f in root.rglob("*") if f.suffix.lower() == ".pdf" and not any(part in str(f) for part in ('.venv', 'build', '.git'))]
        
    if not pdfs:
        return make_success("rag_index_datasheet", data={"status": "no_pdf_found", "message": "未找到 PDF 手册"})

    all_chunks = []
    for pdf_file in pdfs:
        print(f"📖 正在解析 PDF: {pdf_file.name}")
        doc = pymupdf.open(str(pdf_file))
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("text").strip()
            if not text:
                continue
            # 按 1000 字符切分
            chunk_size = 1000
            for i in range(0, len(text), chunk_size):
                chunk = text[i:i+chunk_size]
                all_chunks.append({
                    "file": pdf_file.name,
                    "page": page_num + 1,
                    "content": chunk
                })
        doc.close()

    if not all_chunks:
        return make_success("rag_index_datasheet", data={"status": "no_text_found", "message": "PDF 中没有提取到文本"})

    print(f"🧠 共生成 {len(all_chunks)} 个手册文本块，正在向量化...")
    contents = [c["content"] for c in all_chunks]
    embeddings = []
    batch_size = 32
    for i in range(0, len(contents), batch_size):
        batch = contents[i:i+batch_size]
        embeddings.extend(embed_texts(batch))
        print(f"  向量化进度: {min(i+batch_size, len(contents))}/{len(contents)}")

    for i, c in enumerate(all_chunks):
        c["vector"] = embeddings[i]

    global_db_root = DATA_DIR / "rag_db"
    db_path = global_db_root / f"{prof.name}_datasheet"
    
    print("💾 正在写入 LanceDB...")
    db = lancedb.connect(str(db_path))
    table_name = "datasheet_chunks"
    if table_name in db.table_names():
        db.drop_table(table_name)
    db.create_table(table_name, data=all_chunks)

    print("✅ 手册索引构建完成！")
    return make_success(
        "rag_index_datasheet",
        data={"db_path": str(db_path), "files_indexed": len(pdfs), "chunks_indexed": len(all_chunks)},
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
