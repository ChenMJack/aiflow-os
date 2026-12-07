"""RAG 索引构建。
位置：aiflow/cognition/rag/indexer.py —— 解析代码/PDF，生成向量，写入 LanceDB。
依赖：lancedb、embedder.py、pymupdf、pdfplumber、tree-sitter。
被依赖：aiflow/cli.py。
"""
from __future__ import annotations
import hashlib
import json
import os
import re
import time
import pathlib
from datetime import datetime, timezone
from pathlib import Path
from aiflow.core.result import Status, ToolResult, make_success, make_failure

_TABLE_NAME = "code_chunks"
_MANIFEST_NAME = "index_manifest.json"
_DATASHEET_TABLE_NAME = "datasheet_chunks"
_DATASHEET_META_NAME = "datasheet_meta.json"
_DATASHEET_CHUNK_CHARS = 1000
_DATASHEET_OVERLAP_CHARS = 100
_DATASHEET_META_VERSION = 1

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

def _chunks_hash(chunks: list[str]) -> str:
    """文件内容指纹：用于判断是否需要重新向量化（P2-9）。"""
    h = hashlib.md5()
    for chunk in chunks:
        h.update(chunk.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _manifest_path(db_path: Path) -> Path:
    return db_path / _MANIFEST_NAME


def _load_manifest(db_path: Path) -> dict | None:
    """读取上次索引的 manifest（files + model）；缺失/损坏返回 None。

    v1 只有 files；v2 增加 model 签名。v1 视为 stale，触发一次全量重建
    （C6：旧 512 维索引迁移到当前 bge-m3 1024 维）。
    """
    try:
        with open(_manifest_path(db_path), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    files = data.get("files")
    if not isinstance(files, dict):
        return None
    model = data.get("model")
    return {
        "version": data.get("version"),
        "model": model if isinstance(model, dict) else None,
        "files": {
            str(key): str(value)
            for key, value in files.items()
            if isinstance(key, str) and isinstance(value, str)
        },
    }


def _write_manifest(db_path: Path, files: dict[str, str], model: dict) -> None:
    """原子写 manifest v2（files + embedding model 签名）；失败不影响索引结果。"""
    target = _manifest_path(db_path)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {"version": 2, "model": model, "files": files},
                f,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def table_vector_dim(table) -> int | None:
    """读取 LanceDB 表的 vector 维度；未知返回 None。

    真实 LanceDB schema 是 pyarrow FixedSizeListType；测试替身可直接提供
    `vector_dim` 属性。用于检测“旧 512 维索引 vs 当前 1024 维模型”。
    """
    dim = getattr(table, "vector_dim", None)
    if isinstance(dim, int) and dim > 0:
        return dim
    try:
        for field in table.schema:
            if field.name == "vector":
                size = getattr(field.type, "list_size", None)
                return int(size) if isinstance(size, int) else None
    except Exception:
        return None
    return None


def _delete_file_rows(table, names: set[str]) -> None:
    """按文件名删除旧行（变更文件替换 / 已删除文件清理）。"""
    if not names:
        return
    quoted = ", ".join(
        "'" + name.replace("'", "''") + "'" for name in sorted(names)
    )
    table.delete(f"file IN ({quoted})")


def build_index(
    profile_path: str,
    force: bool = False,
    max_files: int | None = None,
    max_chunks: int | None = None,
    batch_size: int = 32,
) -> ToolResult:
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
            
    # 去重 + 可选规模上限（大项目在 8-10GB 机器上分批索引）
    files = sorted(set(files))
    files_truncated = False
    if max_files is not None and max_files > 0 and len(files) > max_files:
        files = files[:max_files]
        files_truncated = True

    print(f"📄 找到 {len(files)} 个代码文件，开始分块...", flush=True)

    file_chunks: dict[str, list[str]] = {}
    for idx, f in enumerate(files):
        chunks = _chunk_code_file(f)
        if chunks:
            file_chunks[str(f.relative_to(root))] = chunks
        if (idx + 1) % 10 == 0:
            print(f"  已处理 {idx + 1}/{len(files)} 个文件", flush=True)

    chunks_truncated = False
    if max_chunks is not None and max_chunks > 0:
        remaining = max_chunks
        limited: dict[str, list[str]] = {}
        for rel, chunks in file_chunks.items():
            if remaining <= 0:
                break
            take = chunks[:remaining]
            if take:
                limited[rel] = take
                remaining -= len(take)
        if sum(len(c) for c in file_chunks.values()) > max_chunks:
            chunks_truncated = True
        file_chunks = limited

    if not file_chunks:
        return make_success("rag_index", data={"status": "no_code_found", "message": "未找到可索引的代码"})

    # P2-9：manifest 记录上次已索引文件的内容指纹；未变化文件跳过向量化。
    import lancedb
    from aiflow.cognition.rag.embedder import model_signature

    db = lancedb.connect(str(db_path))
    existing = _TABLE_NAME in db.table_names()
    table = db.open_table(_TABLE_NAME) if existing else None
    old_manifest = _load_manifest(db_path) if existing else None
    old_files = old_manifest["files"] if old_manifest else None
    expected_model = model_signature()
    index_dim = table_vector_dim(table) if table is not None else None

    # C6 迁移：v1 manifest、模型签名变化、或表向量维度与当前模型不一致，
    # 都视为 stale，必须整表重建；否则 merge_insert 会把 1024 维写进 512 维表。
    manifest_stale = (
        old_manifest is None
        or old_manifest.get("version") != 2
        or old_manifest.get("model") != expected_model
        or (index_dim is not None and index_dim != expected_model["dim"])
    )

    current_hashes = {
        rel: _chunks_hash(chunks) for rel, chunks in file_chunks.items()
    }
    if force or manifest_stale:
        changed = set(file_chunks)
    else:
        changed = {
            rel for rel in file_chunks
            if old_files.get(rel) != current_hashes[rel]
        }
    removed = set(old_files or {}) - set(file_chunks)

    all_chunks: list[dict] = []
    if changed:
        ordered = sorted(changed)
        contents = [c for rel in ordered for c in file_chunks[rel]]
        print(f"🧠 {len(changed)}/{len(file_chunks)} 个文件有变化，共 {len(contents)} 个代码块，正在生成向量...")
        if len(contents) > 5000:
            print(
                "⚠️ 代码块超过 5000；在 8-10GB 机器上可能占用数 GB 内存。"
                "建议用 --max-chunks 分批索引。",
                flush=True,
            )
        from aiflow.cognition.rag.embedder import embed_texts

        # 分批生成，防止内存溢出
        embeddings = []
        step = max(1, int(batch_size or 32))
        for i in range(0, len(contents), step):
            batch = contents[i:i+step]
            embeddings.extend(embed_texts(batch))
            print(
                f"  向量化进度: {min(i+step, len(contents))}/{len(contents)}",
                flush=True,
            )

        offset = 0
        for rel in ordered:
            for i, content in enumerate(file_chunks[rel]):
                all_chunks.append({
                    "id": f"{rel}#{i}",
                    "file": rel,
                    "content": content,
                    "vector": embeddings[offset],
                })
                offset += 1
    else:
        print("✅ 没有代码文件变化，跳过向量化")

    print("💾 正在写入 LanceDB...")
    if existing and (force or manifest_stale):
        # 显式重建、旧库无 manifest、或模型维度变化：一次性全量重建。
        db.drop_table(_TABLE_NAME)
        existing = False
        table = None
    if not existing:
        db.create_table(_TABLE_NAME, data=all_chunks)
    else:
        stale = set(changed) | removed
        if stale:
            _delete_file_rows(table, stale)
        if all_chunks:
            (
                table.merge_insert("id")
                .when_matched_update_all()
                .when_not_matched_insert_all()
                .execute(all_chunks)
            )

    _write_manifest(db_path, dict(current_hashes), expected_model)

    print("✅ 索引构建完成！")
    return make_success(
        "rag_index",
        data={
            "db_path": str(db_path),
            "files_indexed": len(file_chunks),
            "chunks_indexed": sum(len(c) for c in file_chunks.values()),
            "files_updated": len(changed),
            "chunks_updated": len(all_chunks),
            "files_removed": len(removed),
            "max_files": max_files,
            "max_chunks": max_chunks,
            "truncated": bool(files_truncated or chunks_truncated),
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _split_datasheet_text(
    text: str,
    chunk_chars: int = _DATASHEET_CHUNK_CHARS,
    overlap_chars: int = _DATASHEET_OVERLAP_CHARS,
) -> list[str]:
    """按字符窗口切分手册页文本，优先在段落/换行边界断开。

    C6：旧实现按 1000 字符硬切，寄存器名/表格行可能被从中间截断。
    这里在窗口后 40% 寻找换行/中文句号/空格；保留 overlap 让跨块查询
    仍能看到上一块尾部（例如参数表头 + 下一行数值）。
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= chunk_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_chars, n)
        if end < n:
            lower = start + int(chunk_chars * 0.6)
            cut = text.rfind("\n", lower, end)
            if cut <= start:
                cut = text.rfind("。", lower, end)
            if cut <= start:
                cut = text.rfind(" ", lower, end)
            if cut > start:
                end = cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        next_start = max(end - overlap_chars, start + 1)
        if next_start <= start:
            next_start = end
        start = next_start
    return chunks


def _collect_datasheet_pdfs(root: Path, pdf_path: str | None) -> tuple[list[Path], str | None]:
    """收集 PDF：显式路径优先；缺省扫描项目根目录（排除构建/虚拟环境目录）。"""
    if pdf_path:
        p = Path(pdf_path).expanduser()
        if not p.exists():
            return [], f"path not found: {p}"
        if p.is_file():
            if p.suffix.lower() != ".pdf":
                return [], f"not a PDF file: {p}"
            return [p], None
        if p.is_dir():
            return sorted(
                f for f in p.rglob("*") if f.is_file() and f.suffix.lower() == ".pdf"
            ), None
        return [], f"not a file or directory: {p}"

    excluded = {".venv", "build", ".git", "node_modules", "dist"}
    pdfs = sorted(
        f for f in root.rglob("*")
        if f.is_file()
        and f.suffix.lower() == ".pdf"
        and not any(part in excluded for part in f.parts)
    )
    return pdfs, None


def _extract_datasheet_pdf(pdf_file: Path) -> tuple[list[dict], dict]:
    """解析单个 PDF：返回文本块 + 页级统计（含扫描/混合判定）。"""
    import pymupdf

    doc = pymupdf.open(str(pdf_file))
    try:
        pages_total = len(doc)
        pages_with_text = 0
        empty_pages: list[int] = []
        chunks: list[dict] = []
        for page_num in range(pages_total):
            page = doc.load_page(page_num)
            text = page.get_text("text").strip()
            if not text:
                empty_pages.append(page_num + 1)
                continue
            pages_with_text += 1
            for chunk in _split_datasheet_text(text):
                chunks.append({
                    "file": pdf_file.name,
                    "page": page_num + 1,
                    "content": chunk,
                })
    finally:
        doc.close()

    if pages_with_text == 0:
        kind = "scanned"
    elif empty_pages:
        kind = "mixed"
    else:
        kind = "text"

    stats = {
        "name": pdf_file.name,
        "path": str(pdf_file.resolve()),
        "size": pdf_file.stat().st_size,
        "sha256": _sha256_file(pdf_file),
        "pages_total": pages_total,
        "pages_with_text": pages_with_text,
        "pages_without_text": len(empty_pages),
        "empty_pages": empty_pages,
        "kind": kind,
        "chunks": len(chunks),
    }
    return chunks, stats


def _write_datasheet_meta(db_path: Path, meta: dict) -> None:
    """原子写 datasheet_meta.json；写失败不影响本次索引结果。"""
    target = db_path / _DATASHEET_META_NAME
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        db_path.mkdir(parents=True, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def build_datasheet_index(profile_path: str, pdf_path: str | None = None, force: bool = False) -> ToolResult:
    """解析 PDF 芯片手册，建立寄存器/引脚等文本索引。

    C6 契约：
    - 输出每文件页数/有文本页/空页/kind/chunks，写入 datasheet_meta.json；
    - 纯扫描 PDF（零文本页）返回 status=not_implemented + ocr_required=true；
    - 混合 PDF 仍索引文本页，但在 warnings 中列出无文本页，明确 OCR 未实现。
    """
    t0 = time.monotonic()
    try:
        import pymupdf  # noqa: F401
    except ModuleNotFoundError:
        return make_failure(
            "rag_index_datasheet",
            errors=[{
                "type": "env",
                "message": "RAG 依赖未安装（pymupdf）。请用安装器安装 RAG addon，或运行 runtime add-rag。",
            }],
        )

    from aiflow.core.profile import load_profile
    from aiflow.core.paths import DATA_DIR

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure("rag_index_datasheet", errors=[{"type": "env", "message": str(e)}])

    pdfs, path_error = _collect_datasheet_pdfs(prof.root, pdf_path)
    if path_error:
        return make_failure(
            "rag_index_datasheet",
            errors=[{"type": "env", "message": path_error}],
            next_actions=["Pass an existing PDF file or directory via --path"],
        )
    if not pdfs:
        return make_success(
            "rag_index_datasheet",
            data={"status": "no_pdf_found", "message": "未找到 PDF 手册"},
        )

    all_chunks: list[dict] = []
    file_stats: list[dict] = []
    file_errors: list[dict] = []
    warnings: list[str] = []

    for pdf_file in pdfs:
        print(f"📖 正在解析 PDF: {pdf_file.name}")
        try:
            chunks, stats = _extract_datasheet_pdf(pdf_file)
        except Exception as e:
            file_errors.append({"file": pdf_file.name, "error": str(e)})
            warnings.append(f"{pdf_file.name}: 解析失败，已跳过（{e}）")
            continue

        file_stats.append(stats)
        all_chunks.extend(chunks)

        if stats["kind"] == "scanned":
            warnings.append(
                f"{pdf_file.name}: 未提取到文本（扫描/图片型），OCR 未实现"
            )
        elif stats["kind"] == "mixed":
            warnings.append(
                f"{pdf_file.name}: {stats['pages_without_text']} 页无文本"
                f"（页 {stats['empty_pages'][:20]}），已跳过；OCR 未实现"
            )

    if file_errors and not all_chunks:
        return make_failure(
            "rag_index_datasheet",
            errors=[{"type": "env", "message": "所有 PDF 解析失败"}],
            data={"file_errors": file_errors, "files": file_stats},
            warnings=warnings,
        )

    db_path = DATA_DIR / "rag_db" / f"{prof.name}_datasheet"
    db_path.mkdir(parents=True, exist_ok=True)

    pages_total = sum(s["pages_total"] for s in file_stats)
    pages_with_text = sum(s["pages_with_text"] for s in file_stats)
    pages_without_text = sum(s["pages_without_text"] for s in file_stats)
    ocr_required = not all_chunks
    status = (
        "ocr_required" if ocr_required
        else ("partial" if (pages_without_text or file_errors) else "ready")
    )

    meta = {
        "version": _DATASHEET_META_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "profile": {"name": prof.name, "root": str(prof.root)},
        "model": {"name": "bge-m3", "dim": 0},
        "table": _DATASHEET_TABLE_NAME,
        "status": status,
        "ocr_required": ocr_required,
        "chunks": len(all_chunks),
        "pages_total": pages_total,
        "pages_with_text": pages_with_text,
        "pages_without_text": pages_without_text,
        "files": file_stats,
        "file_errors": file_errors,
        "warnings": warnings,
    }

    common_data = {
        "db_path": str(db_path),
        "status": status,
        "ocr_required": ocr_required,
        "files_indexed": sum(1 for s in file_stats if s["chunks"] > 0),
        "chunks_indexed": len(all_chunks),
        "files": file_stats,
        "file_errors": file_errors,
        "pages_total": pages_total,
        "pages_with_text": pages_with_text,
        "pages_without_text": pages_without_text,
    }

    if ocr_required:
        _write_datasheet_meta(db_path, meta)
        return make_failure(
            "rag_index_datasheet",
            status=Status.NOT_IMPLEMENTED,
            exit_code=3,
            errors=[{
                "type": "env",
                "message": (
                    "PDF 中没有提取到任何文本（扫描/图片型）。OCR 未实现；"
                    "请提供文本型 PDF 或先外部 OCR 后再索引。"
                ),
            }],
            data=common_data,
            warnings=warnings,
            next_actions=[
                "用外部工具 OCR 后导出文本型 PDF，再运行 aiflow rag index-datasheet",
                "或提供该芯片的文本版数据手册",
            ],
        )

    print(f"🧠 共生成 {len(all_chunks)} 个手册文本块，正在向量化...")
    from aiflow.cognition.rag.embedder import embed_texts

    contents = [c["content"] for c in all_chunks]
    embeddings: list[list[float]] = []
    batch_size = 32
    try:
        for i in range(0, len(contents), batch_size):
            batch = contents[i:i + batch_size]
            embeddings.extend(embed_texts(batch))
            print(f"  向量化进度: {min(i + batch_size, len(contents))}/{len(contents)}")
    except Exception as e:
        return make_failure(
            "rag_index_datasheet",
            errors=[{"type": "env", "message": f"向量化失败: {e}"}],
            data=common_data,
            warnings=warnings,
        )

    for i, c in enumerate(all_chunks):
        c["vector"] = embeddings[i]
    meta["model"]["dim"] = len(embeddings[0]) if embeddings else 0

    print("💾 正在写入 LanceDB...")
    try:
        import lancedb
        db = lancedb.connect(str(db_path))
        if _DATASHEET_TABLE_NAME in db.table_names():
            db.drop_table(_DATASHEET_TABLE_NAME)
        db.create_table(_DATASHEET_TABLE_NAME, data=all_chunks)
    except Exception as e:
        return make_failure(
            "rag_index_datasheet",
            errors=[{"type": "env", "message": f"写入 LanceDB 失败: {e}"}],
            data=common_data,
            warnings=warnings,
        )

    _write_datasheet_meta(db_path, meta)

    print("✅ 手册索引构建完成！")
    return make_success(
        "rag_index_datasheet",
        data=common_data,
        warnings=warnings,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
