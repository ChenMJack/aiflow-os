"""retrieve_context：用 query 检索相关代码片段（符号优先 + 源码行兜底）。
位置：aiflow/cognition/retrieve.py —— 认知层检索入口，给 CC 送"相关代码"而非全项目。
依赖：core/profile.py、core/project_knowledge.py、cognition/analyze.py 的源码遍历。
被依赖：cli.py 的 retrieve 子命令、mcp_server.py 的 retrieve_context 工具。
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

from aiflow.cognition.analyze import _iter_source_files
from aiflow.core.profile import load_profile
from aiflow.core.project_knowledge import load_project
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.core.textio import read_text_fallback

TOOL_NAME = "retrieve_context"

# 每个片段带多少行上下文（架构 §4.4：5 行 × top_k，token 可控）
_CONTEXT_LINES = 5
# query 拆词：ASCII 标识符 / 连续数字 / 中文片段（≥2 字）；中文再拆二元组。
_TOKEN_RE = re.compile(r"\d+x\d+|[A-Za-z_]\w{1,}|\d{2,}|[\u4e00-\u9fff]{2,}")

# 常见关键字，作为 query token 无区分度（阶段 9 用停用词表替代 IDF）
_STOPWORDS = {
    "if", "else", "elif", "for", "while", "return", "break", "continue",
    "void", "int", "char", "float", "double", "long", "short",
    "unsigned", "signed", "const", "static", "struct", "class",
    "def", "include", "import", "from", "self", "this",
    "true", "false", "null", "nullptr",
}


def _tokenize(query: str) -> list[str]:
    """把 query 拆成检索词，保序去重，去掉停用词。

    - ASCII 标识符：`winMain` / `x480`
    - 连续数字：`800` / `480`
    - 中文片段：整段 + 二元组（`主窗口` → `主窗口`/`主窗`/`窗口`）
    """
    seen: list[str] = []
    seen_lower: set[str] = set()

    def add(value: str) -> None:
        key = value.lower()
        if key in _STOPWORDS or key in seen_lower:
            return
        seen_lower.add(key)
        seen.append(value)

    for token in _TOKEN_RE.findall(query):
        add(token)
        if re.fullmatch(r"\d+x\d+", token, flags=re.IGNORECASE):
            add(token.split("x", 1)[0])
            add(token.split("x", 1)[1])
        if re.fullmatch(r"[\u4e00-\u9fff]{2,}", token):
            for index in range(len(token) - 1):
                add(token[index:index + 2])
    return seen


_TOKEN_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}
_CAMEL_PATTERN_CACHE: dict[str, re.Pattern[str] | None] = {}


def _caps_match_allowed(text: str, match: re.Match[str], token: str) -> bool:
    """拒绝小写 token 命中大写缩写的内部（pro 不应命中 PROGBAR）。

    `serialPort` 里的 `serial` 仍命中（匹配到的小写，后接大写 P）；
    `SERIAL_PORT` 允许；`PROGBAR` 中的 `PRO` 前后都是大写，拒绝。
    """
    if token.isupper():
        return True
    matched = match.group(0)
    if not matched.isupper():
        return True
    before = text[match.start() - 1] if match.start() > 0 else ""
    after = text[match.end()] if match.end() < len(text) else ""
    return not (before.isupper() or after.isupper())


def _token_matches(text: str, token: str) -> bool:
    """ASCII token 用标识符/camelCase 边界匹配；中文/数字用子串。"""
    if not re.match(r"[A-Za-z_]", token):
        return token.lower() in text.lower()

    pat = _TOKEN_PATTERN_CACHE.get(token)
    if pat is None:
        pat = re.compile(
            r"(?<![A-Za-z0-9])(?i:" + re.escape(token) + r")(?![a-z0-9])"
        )
        _TOKEN_PATTERN_CACHE[token] = pat
    for match in pat.finditer(text):
        if _caps_match_allowed(text, match, token):
            return True

    # camelCase 后缀：winMain 的 Main 应命中 main，但 remain 不应命中。
    if len(token) < 2 or not token[0].isalpha():
        return False
    camel = _CAMEL_PATTERN_CACHE.get(token)
    if token not in _CAMEL_PATTERN_CACHE:
        camel = re.compile(
            r"(?<=[a-z])" + re.escape(token[0].upper())
            + r"(?i:" + re.escape(token[1:]) + r")(?![a-z0-9])"
        )
        _CAMEL_PATTERN_CACHE[token] = camel
    return bool(camel and camel.search(text) is not None)


def _score_text(text: str, tokens: list[str], weights: dict[str, float] | None = None) -> float:
    """按命中 token 加权打分；ASCII 走标识符边界，默认权重 1。"""
    w = weights or {}
    return sum(w.get(t, 1.0) for t in tokens if _token_matches(text, t))


def _token_weights(symbols: list[dict], tokens: list[str]) -> dict[str, float]:
    """IDF 近似：符号名中出现越多的 token 权重越低（main/if 等泛词降权）。"""
    if not tokens:
        return {}
    df = {t: 0 for t in tokens}
    for s in symbols:
        name = str(s.get("name", "")).lower()
        for t in tokens:
            if _token_matches(name, t):
                df[t] += 1
    return {t: 1.0 / math.log(2 + df[t]) for t in tokens}


# 第三方/生成代码目录：除非 query 明确命中路径，否则不参与召回，避免 JPEG/字体头噪声。
_VENDOR_MARKERS = (
    "/jpeg/", "/freetype/", "/libpng/", "/libz/", "/minizip/",
    "/third_party/", "/vendor/", "/external/", "/libraries/",
)


def _skip_vendor(rel: str, tokens: list[str]) -> bool:
    low = "/" + rel.lower()
    if not any(m in low for m in _VENDOR_MARKERS):
        return False
    return not any(t.lower() in rel.lower() for t in tokens)


def _read_context(
    root: Path,
    rel: str,
    lineno: int,
    *,
    before: int = _CONTEXT_LINES,
    after: int = _CONTEXT_LINES,
) -> str:
    """读 rel 文件 lineno 附近行，带 '# rel:lineno' 头。

    符号命中用 before=1/after=12：从签名往后读函数体，避免只看到
    上一段代码的闭合大括号。
    """
    try:
        lines = read_text_fallback(root / rel).splitlines()
    except OSError:
        return ""
    lo = max(0, lineno - 1 - before)
    hi = min(len(lines), lineno + after)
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


def _symbol_hits(
    root: Path,
    symbols: list[dict],
    tokens: list[str],
    top_k: int,
    weights: dict[str, float] | None = None,
) -> list[dict]:
    """符号名命中：按 token 权重（×10）+ 文件路径命中加分，并补上下文 snippet。"""
    # 纯数字/中文 token 不参与符号名匹配（800 不该命中 E8000L）。
    symbol_tokens = [t for t in tokens if re.match(r"[A-Za-z_]", t)]
    hits: list[dict] = []
    for s in symbols:
        name = str(s.get("name", ""))
        rel = Path(str(s.get("file", ""))).as_posix()
        if _skip_vendor(rel, tokens):
            continue
        score = _score_text(name, symbol_tokens, weights)
        if score == 0:
            continue
        # 路径命中：文件名/目录名比正文行更能说明归属（如 InPlcComm.c 的 plc）。
        path_score = sum(
            weights.get(t, 1.0) for t in symbol_tokens if _token_matches(rel, t)
        )
        score = round(score * 10 + path_score * 4, 3)
        lineno = int(s.get("line", 0))
        hits.append({
            "file": rel,
            "line": lineno,
            "kind": s.get("kind", ""),
            "symbol": name,
            "score": score,
            "snippet": (
                _read_context(root, rel, lineno, before=1, after=12)
                if rel and lineno else ""
            ),
        })
    hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    return hits[:top_k]


def _line_hits(
    root: Path,
    tokens: list[str],
    top_k: int,
    taken: set[tuple[str, int]],
    weights: dict[str, float] | None = None,
) -> list[dict]:
    """源码行兜底：逐行加权匹配 + 路径加分；已作为符号命中的位置跳过。"""
    hits: list[dict] = []
    for p in _iter_source_files(root):
        rel = p.relative_to(root).as_posix()
        if _skip_vendor(rel, tokens):
            continue
        try:
            lines = read_text_fallback(p).splitlines()
        except OSError:
            continue
        path_score = sum(w for t, w in (weights or {}).items() if _token_matches(rel, t))
        for i, line in enumerate(lines):
            text_score = _score_text(line, tokens, weights)
            if text_score == 0:
                continue
            score = round(text_score + path_score * 2, 3)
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
    # 文件多样性：同一文件最多 2 条，避免一个头文件占满 top_k。
    per_file: dict[str, int] = {}
    diverse: list[dict] = []
    for hit in hits:
        count = per_file.get(hit["file"], 0)
        if count >= 2:
            continue
        per_file[hit["file"]] = count + 1
        diverse.append(hit)
        if len(diverse) >= top_k:
            break
    return diverse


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
    
    # 1. 尝试常规符号与行匹配检索
    result = []
    out_dir = Path(profile_path).resolve().parent
    project_yaml = out_dir / "project.yaml"
    
    if tokens and project_yaml.exists():
        try:
            knowledge = load_project(project_yaml)
            index_file = out_dir / knowledge.index_path if knowledge.index_path else None
            if index_file and index_file.exists():
                symbols = _load_symbols(index_file)
                weights = _token_weights(symbols, tokens)
                sym_hits = _symbol_hits(profile.root, symbols, tokens, top_k, weights)

                taken = {(h["file"], h["line"]) for h in sym_hits}
                line_hits = _line_hits(profile.root, tokens, top_k, taken, weights)
                
                combined = sym_hits + line_hits
                combined.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
                # 最终结果也做文件多样性：同一文件最多 2 条，避免一个窗口文件占满。
                diverse: list[dict] = []
                per_file: dict[str, int] = {}
                for hit in combined:
                    if per_file.get(hit["file"], 0) >= 2:
                        continue
                    per_file[hit["file"]] = per_file.get(hit["file"], 0) + 1
                    diverse.append(hit)
                    if len(diverse) >= top_k:
                        break
                result = diverse
        except Exception:
            pass

    # 2. RAG 语义检索兜底：如果常规搜索没找到，或者 input 本身就是中文
    # P1-12：三种失败路径都追加 warnings（rag_unavailable / rag_failed / rag_empty），
    # 不再静默 pass 后返回空成功（"不承诺测不了的事"，WHAT_IT_IS §四.3）。
    warnings: list[str] = []
    if not result:
        try:
            from aiflow.cognition.rag.retriever import search_code
        except Exception as e:
            search_code = None
            warnings.append(f"rag_unavailable: {e}")

        if search_code is not None:
            rag_r = None
            try:
                rag_r = search_code(profile_path, query, top_k=top_k)
            except Exception as e:
                warnings.append(f"rag_failed: {e}")

            if rag_r is not None:
                if not rag_r.ok:
                    err_msgs = "; ".join(
                        (e.get("message", "") if isinstance(e, dict)
                         else getattr(e, "message", str(e)))
                        for e in (rag_r.errors or [])
                    ) or "unknown error"
                    warnings.append(f"rag_failed: {err_msgs}")
                else:
                    rag_results = rag_r.data.get("results", [])
                    if not rag_results:
                        warnings.append("rag_empty: RAG 返回 0 条结果")
                    for r in rag_results:
                        result.append({
                            "file": Path(str(r["file"])).as_posix(),
                            "line": 0,
                            "kind": "rag_semantic",
                            "symbol": "",
                            "score": r.get("score", 10.0),
                            "snippet": r["snippet"],
                        })

    # 3. 最终判定
    # 如果没结果，且 project.yaml 都不存在，报错提示去跑 analyze（兼容旧测试的严格前置校验）
    if not result and not project_yaml.exists():
        return make_failure(
            TOOL_NAME,
            errors=[{
                "type": "env",
                "message": f"project.yaml not found at {project_yaml}; run analyze_project first",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    # 如果 query 里连英文 token 都没有，且 RAG 也没找到
    if not tokens and not result:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"query has no usable tokens (all stopwords or non-ascii): {query!r} and RAG fallback returned nothing"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    return make_success(
        TOOL_NAME,
        data={
            "query": query,
            "tokens": tokens,
            "top_k": top_k,
            "count": len(result),
            "results": result,
            "warnings": warnings,
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
