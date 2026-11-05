"""retrieve_context：用 query 检索相关代码片段（符号优先 + 源码行兜底）。
位置：aiflow/cognition/retrieve.py —— 认知层检索入口，给 LLM 送"相关代码"而非全项目。
依赖：core/profile.py、core/project_knowledge.py、cognition/analyze.py 的源码遍历。
被依赖：cli.py 的 retrieve 子命令、mcp_server.py 的 retrieve_context 工具。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from aiflow.cognition.analyze import _iter_source_files
from aiflow.core.profile import load_profile
from aiflow.core.project_knowledge import load_project
from aiflow.core.result import ToolResult, make_failure, make_success

TOOL_NAME = "retrieve_context"

# 每个片段带多少行上下文（架构 §4.4：5 行 × top_k，token 可控）
_CONTEXT_LINES = 5
# query 拆词：字母数字下划线，长度 ≥2
_TOKEN_RE = re.compile(r"[A-Za-z_]\w{1,}")

# 常见关键字，作为 query token 无区分度（阶段 9 用停用词表替代 IDF）
_STOPWORDS = {
    "if", "else", "elif", "for", "while", "return", "break", "continue",
    "void", "int", "char", "float", "double", "long", "short",
    "unsigned", "signed", "const", "static", "struct", "class",
    "def", "include", "import", "from", "self", "this",
    "true", "false", "null", "nullptr",
}


def _tokenize(query: str) -> list[str]:
    """把 query 拆成检索词，保序去重，去掉停用词。"""
    seen: list[str] = []
    for t in _TOKEN_RE.findall(query):
        if t.lower() in _STOPWORDS:
            continue
        if t not in seen:
            seen.append(t)
    return seen


def _score_text(text: str, tokens: list[str]) -> int:
    """按命中 token 数打分（大小写不敏感）。"""
    low = text.lower()
    return sum(1 for t in tokens if t.lower() in low)


def _read_context(root: Path, rel: str, lineno: int) -> str:
    """读 rel 文件 lineno 附近 ±_CONTEXT_LINES 行，带 '# rel:lineno' 头。"""
    try:
        lines = (root / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    lo = max(0, lineno - 1 - _CONTEXT_LINES)
    hi = min(len(lines), lineno + _CONTEXT_LINES)
    body = "\n".join(lines[lo:hi])
    return f"# {rel}:{lineno}\n{body}"


def _load_symbols(index_file: Path) -> list[dict]:
    """读 symbols.jsonl，坏行跳过。"""
    out: list[dict] = []
    with open(index_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _symbol_hits(root: Path, symbols: list[dict], tokens: list[str], top_k: int) -> list[dict]:
    """符号名命中：命中越多分越高（×10 权重），并补上下文 snippet。"""
    hits: list[dict] = []
    for s in symbols:
        name = str(s.get("name", ""))
        score = _score_text(name, tokens)
        if score == 0:
            continue
        rel = str(s.get("file", ""))
        lineno = int(s.get("line", 0))
        hits.append({
            "file": rel,
            "line": lineno,
            "kind": s.get("kind", ""),
            "symbol": name,
            "score": score * 10,
            "snippet": _read_context(root, rel, lineno) if rel and lineno else "",
        })
    hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    return hits[:top_k]


def _line_hits(root: Path, tokens: list[str], top_k: int, taken: set[tuple[str, int]]) -> list[dict]:
    """源码行兜底：逐行匹配，带上下文；已作为符号命中的位置跳过。"""
    hits: list[dict] = []
    for p in _iter_source_files(root):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = str(p.relative_to(root))
        for i, line in enumerate(lines):
            score = _score_text(line, tokens)
            if score == 0:
                continue
            lineno = i + 1
            if (rel, lineno) in taken:
                continue
            hits.append({
                "file": rel,
                "line": lineno,
                "kind": "line",
                "symbol": "",
                "score": score,
                "snippet": _read_context(root, rel, lineno),
            })
    hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    return hits[:top_k]


def retrieve_context(
    profile_path: str,
    query: str,
    top_k: int = 10,
) -> ToolResult:
    """检索与 query 相关的代码片段，返回 top_k。"""
    t0 = time.monotonic()
    try:
        profile = load_profile(profile_path)
    except ValueError as e:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    tokens = _tokenize(query)
    if not tokens:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"query has no usable tokens (all stopwords or non-ascii): {query!r}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    out_dir = Path(profile_path).resolve().parent
    project_yaml = out_dir / "project.yaml"
    if not project_yaml.exists():
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "env",
                "message": f"project.yaml not found at {project_yaml}; run analyze_project first",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    knowledge = load_project(project_yaml)
    index_file = out_dir / knowledge.index_path if knowledge.index_path else None
    if index_file is None or not index_file.exists():
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "env",
                "message": "symbol index missing; run analyze_project first",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    symbols = _load_symbols(index_file)
    sym_hits = _symbol_hits(profile.root, symbols, tokens, top_k)

    taken = {(h["file"], h["line"]) for h in sym_hits}
    line_hits = _line_hits(profile.root, tokens, top_k, taken)

    combined = sym_hits + line_hits
    combined.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    result = combined[:top_k]

    return make_success(
        TOOL_NAME,
        data={
            "query": query,
            "tokens": tokens,
            "top_k": top_k,
            "count": len(result),
            "results": result,
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
