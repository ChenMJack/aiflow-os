"""Anchor-aware recall（Phase 4 P4-7）。

位置：aiflow/tools/recall.py
依赖：aiflow.core.handoff_gate、aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py、tests。

范围（只读，不建 RAG）：
- vault/projects/<p>/knowledge|requirements|cases 下的记忆；
- data/workspaces/<p>/knowledge|cases 下的旧记忆；
- 两个 references/index.json 的元数据。
检索：关键词 + anchors（`anchor:uart` / `@uart`），按命中评分排序。
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.textio import read_text_fallback
from aiflow.core.paths import DATA_DIR, TOOL_ROOT, workspace_dir_for, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "recall"
_ANCHOR_RE = re.compile(r"anchors?\s*:\s*\[([^\]]*)\]", re.IGNORECASE)
_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)
_CJK_RE = re.compile(r"[一-鿿]{2,}")
_CJK_STOP = {
    "什么", "的是", "怎么", "哪些", "一个", "这个", "那个", "以及",
    "是否", "可以", "需要", "我们", "他们", "它们", "如何", "为什么",
    "多少", "一下", "现在", "之前", "上次", "上次",
}


def _cjk_bigrams(query: str) -> list[str]:
    """无依赖的中文 2-gram 扩展；提高自然语言问法的词法命中。"""
    out: list[str] = []
    for run in _CJK_RE.findall(query or ""):
        for index in range(len(run) - 1):
            bigram = run[index:index + 2]
            if bigram not in _CJK_STOP and bigram not in out:
                out.append(bigram)
    return out


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _data_root(data_root) -> Path:
    return Path(data_root).expanduser().resolve() if data_root else DATA_DIR


def _read_state(project_dir: Path) -> dict:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def _workspace(project_dir: Path, data: Path) -> Path | None:
    state = _read_state(project_dir)
    project = state.get("project") if isinstance(state.get("project"), dict) else {}
    workspace = state.get("workspace") if isinstance(state.get("workspace"), dict) else {}
    # 优先用 state 里已登记的 profile 目录；它可能不是按 code_root 重新哈希出来的路径。
    profile_display = (project.get("execution") or {}).get("profile")
    if profile_display:
        profile = Path(str(profile_display)).expanduser()
        if not profile.is_absolute():
            profile = project_dir / profile
        if profile.is_file():
            return profile.parent
    code_root = (
        workspace.get("code_root")
        or project.get("root")
        or (project.get("execution") or {}).get("code_root")
    )
    if not code_root:
        return None
    return workspace_dir_for(str(code_root), data_root=data)


def _as_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _anchors(text: str, fm: dict | None) -> list[str]:
    found: list[str] = []
    for key in ("anchors", "tags"):
        if fm and key in fm:
            found.extend(_as_list(fm.get(key)))
    for match in _ANCHOR_RE.finditer(text):
        found.extend(_as_list(match.group(1)))
    seen: set[str] = set()
    result: list[str] = []
    for value in found:
        normalized = value.strip().lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result


def _title(text: str, fm: dict | None, path: Path) -> str:
    if fm and str(fm.get("title") or "").strip():
        return str(fm["title"]).strip()
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    for line in text.splitlines():
        if line.startswith("## "):
            return line[3:].strip()
    return path.stem


def _sections(kind: str, text: str) -> list[tuple[str, str, int]]:
    """决策/code-map 按 ## 分节；其余文件整体一节。"""
    if kind not in {"decision", "code-map"}:
        return [("", text, 1)]
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        return [("", text, 1)]
    out: list[tuple[str, str, int]] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[start:end]
        line = text[:start].count("\n") + 1
        out.append((match.group(1).strip(), body, line))
    return out


def _kind_for(path: Path, root: Path) -> str:
    rel = path.relative_to(root).as_posix()
    name = path.name
    if "/requirements/" in f"/{rel}" or rel.startswith("requirements/"):
        return "requirement"
    if "/cases/" in f"/{rel}" or rel.startswith("cases/"):
        return "case"
    if name == "decisions.md":
        return "decision"
    if name == "code-map.md":
        return "code-map"
    if "/sessions/" in f"/{rel}" or rel.startswith("sessions/"):
        return "session"
    return "knowledge"


def _iter_docs(vault_project: Path, workspace: Path | None) -> tuple[list[dict], list[str]]:
    docs: list[dict] = []
    warnings: list[str] = []
    seen: set[str] = set()

    def add_file(path: Path, root: Path, kind: str | None = None) -> None:
        key = str(path.resolve())
        if key in seen:
            return
        seen.add(key)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            warnings.append(f"{path}: {exc}")
            return
        fm = read_frontmatter(path)
        doc_kind = kind or _kind_for(path, root)
        for heading, body, line in _sections(doc_kind, text):
            docs.append({
                "kind": doc_kind,
                "path": str(path),
                "line": line,
                "title": heading or _title(body, fm, path),
                "text": body,
                "anchors": _anchors(body, fm),
            })

    for sub in ("knowledge", "requirements", "cases"):
        base = vault_project / sub
        if base.is_dir():
            for path in sorted(base.rglob("*.md")):
                add_file(path, vault_project)

    if workspace is not None and workspace.is_dir():
        for sub in ("knowledge", "cases"):
            base = workspace / sub
            if base.is_dir():
                for path in sorted(base.rglob("*.md")):
                    add_file(path, workspace)

    for index_path in (
        vault_project / "references" / "index.json",
        (workspace / "references" / "index.json") if workspace else None,
    ):
        if index_path is None or not index_path.is_file():
            continue
        key = str(index_path.resolve())
        if key in seen:
            continue
        seen.add(key)
        try:
            data = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            warnings.append(f"{index_path}: {exc}")
            continue
        for entry in (data.get("references") if isinstance(data, dict) else None) or []:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or entry.get("source_path") or "reference")
            text = " ".join(str(entry.get(key, "")) for key in (
                "title", "type", "source_path", "stored_path",
            ))
            docs.append({
                "kind": "reference",
                "path": str(index_path),
                "line": 0,
                "title": title,
                "text": text,
                "anchors": [],
            })

    index_path = vault_project / "knowledge" / "index.json"
    if index_path.is_file():
        try:
            data = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            warnings.append(f"{index_path}: {exc}")
            data = {}
        tasks = data.get("tasks") if isinstance(data, dict) else None
        if isinstance(tasks, dict):
            for task, item in sorted(tasks.items()):
                if not isinstance(item, dict):
                    continue
                parts = [task]
                for key in ("stages", "roles", "artifacts", "evidence_refs"):
                    parts.extend(str(x) for x in (item.get(key) or []))
                docs.append({
                    "kind": "index-task",
                    "path": str(index_path),
                    "line": 0,
                    "title": task,
                    "text": " ".join(parts),
                    "anchors": [task.lower(), *(
                        str(x).lower() for x in (item.get("stages") or [])
                    )],
                })
        files = data.get("files") if isinstance(data, dict) else None
        if isinstance(files, dict):
            for file_ref, task_list in sorted(files.items()):
                docs.append({
                    "kind": "index-file",
                    "path": str(index_path),
                    "line": 0,
                    "title": str(file_ref),
                    "text": " ".join(str(x) for x in (task_list or [])),
                    "anchors": [str(file_ref).lower(), *(
                        str(x).lower() for x in (task_list or [])
                    )],
                })
    return docs, warnings


def _parse_query(query: str) -> tuple[list[str], list[str]]:
    words: list[str] = []
    anchors: list[str] = []
    for part in (query or "").split():
        value = part.strip().lower()
        if not value:
            continue
        if value.startswith("anchor:"):
            anchor = value.split(":", 1)[1].strip()
            if anchor:
                anchors.append(anchor)
        elif value.startswith("@"):
            anchor = value[1:].strip()
            if anchor:
                anchors.append(anchor)
        else:
            words.append(value)
    return words, anchors


def choose_strategy(query: str, *, with_rag: bool) -> tuple[str, str]:
    """`auto` 策略的确定性路由；不加载模型、不做语义分类。

    - anchor 语法 → lexical：精确过滤，不需要向量；
    - 未启用 RAG → lexical：不因一个普通问句触发 2GB 模型加载；
    - 显式启用 RAG → hybrid：词法为主，向量只补空位/做同分 tie-break。
    """
    _words, anchors = _parse_query(query)
    if anchors:
        return "lexical", "anchor filter"
    if not with_rag:
        return "lexical", "rag not enabled"
    return "hybrid", "rag enabled"


# 确定性同义扩展（只在 `--expand` 时启用）：中文自然语言 → 记忆里常用的英文/单字 token。
# 这些是“等价说法”，命中时给高于普通词的权重，避免只多 1 分仍进不了 top-5。
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "提交号": ("commit",),
    "提交": ("commit",),
    "版本号": ("commit",),
    "统一写法": ("宏", "helper"),
    "统一使用": ("宏", "helper"),
    "封装": ("宏", "helper"),
    "写法": ("宏",),
    "网络地址": ("ip",),
    "地址": ("ip",),
}
_CN_DIGITS = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
              "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
_ORDINAL_RE = re.compile(r"第([一二三四五六七八九十0-9]+)(轮|项|步|次)")


def _term_count(text: str, term: str) -> int:
    """ASCII 词按整词边界计数（避免 `ip` 命中 `script`）；中文按子串计数。"""
    if term.isascii() and re.fullmatch(r"[A-Za-z0-9_ .-]+", term):
        return len(re.findall(rf"\b{re.escape(term)}\b", text))
    return text.count(term)


def _synonym_terms(query: str, limit: int = 8) -> list[str]:
    """从查询生成确定性同义/序数 token；不做语义模型、不读项目数据。"""
    terms: list[str] = []
    text = query or ""
    for key, values in _SYNONYMS.items():
        if key in text:
            terms.extend(values)
    # 单字目标词（如“宏”）在空格分词里会丢；查询里已出现时补回来。
    for values in _SYNONYMS.values():
        for value in values:
            if value in text:
                terms.append(value)
    for match in _ORDINAL_RE.finditer(text):
        number, unit = match.group(1), match.group(2)
        digit = _CN_DIGITS.get(number, number)
        if unit == "轮":
            terms.append(f"round {digit}")
        elif unit == "项":
            terms.append(f"item {digit}")
        elif unit == "步":
            terms.append(f"step {digit}")
    out: list[str] = []
    for term in terms:
        term = term.strip().lower()
        if term and term not in out:
            out.append(term)
    return out[:limit]


_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_GENERIC_TOKENS = frozenset({
    "d8007", "handoffs", "knowledge", "architecture", "requirements",
    "firmware", "common", "gui", "src", "build", "include", "windows",
    "sys", "project", "stage", "summary", "review", "verify", "adr",
    "risk", "risks", "requirement", "task", "role", "roles", "playbook",
    "docs", "file", "files", "code", "main", "bin", "tmp", "handoff",
})


def _expansion_terms(
    project_dir: Path, words: list[str], bigrams: list[str], limit: int = 8
) -> list[str]:
    """从命中 query 的记忆锚点里提取额外英文/符号 token；模型无关、默认关闭。

    过滤项目/目录/playbook 等泛化 token，并跳过在命中记录中过于常见的 token，
    避免把检索拉向泛化路径。
    """
    from collections import Counter

    from aiflow.tools.memory_store import GENERIC_ANCHORS

    path = project_dir / "knowledge" / "memory.jsonl"
    if not path.is_file():
        return []
    query_terms = [*words, *bigrams]
    existing = {w.lower() for w in query_terms}
    project_name = project_dir.name.lower()
    counter: Counter[str] = Counter()
    doc_freq: Counter[str] = Counter()
    matched = 0
    try:
        lines = read_text_fallback(path).splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(record, dict):
            continue
        text = " ".join(
            [str(record.get("summary") or ""), *[str(a) for a in (record.get("anchors") or [])]]
        ).lower()
        if not any(term in text for term in query_terms):
            continue
        matched += 1
        seen: set[str] = set()
        for anchor in record.get("anchors") or []:
            if str(anchor).lower() in GENERIC_ANCHORS:
                continue
            for token in _TOKEN_RE.findall(str(anchor)):
                token = token.lower()
                if len(token) < 3 or token in existing:
                    continue
                if token in _GENERIC_TOKENS or token == project_name:
                    continue
                if token not in seen:
                    doc_freq[token] += 1
                    seen.add(token)
                counter[token] += 1
    # 出现在超过一半命中记录里的 token 视为泛化，丢弃。
    cutoff = max(1, matched // 2)
    ranked = [
        (token, count) for token, count in counter.items()
        if doc_freq[token] <= cutoff
    ]
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return [token for token, _count in ranked[:limit]]


def _snippet(text: str, needles: list[str], *, before: int = 80, after: int = 140) -> str:
    lower = text.lower()
    idx = -1
    for needle in needles:
        idx = lower.find(needle)
        if idx >= 0:
            break
    if idx < 0:
        return re.sub(r"\s+", " ", text[: before + after]).strip()
    start = max(0, idx - before)
    end = min(len(text), idx + max(len(needles[0]) if needles else 1, 1) + after)
    frag = re.sub(r"\s+", " ", text[start:end]).strip()
    if start > 0:
        frag = "…" + frag
    if end < len(text):
        frag += "…"
    return frag


def _global_docs(vault: Path) -> tuple[list[dict], list[str]]:
    """把 vault/projects/index.json 展开成 recall 文档（跨项目）。"""
    path = vault / "projects" / "index.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], [f"{path}: {exc}"]
    docs: list[dict] = []
    tasks = data.get("tasks") if isinstance(data.get("tasks"), dict) else {}
    for key, item in sorted(tasks.items()):
        if not isinstance(item, dict):
            continue
        project = str(item.get("project") or key.split("/", 1)[0])
        parts = [key, project]
        for field in ("stages", "roles", "artifacts", "evidence_refs"):
            parts.extend(str(x) for x in (item.get(field) or []))
        docs.append({
            "kind": "global-index-task",
            "project": project,
            "path": str(path),
            "line": 0,
            "title": key,
            "text": " ".join(parts),
            "anchors": [
                str(x).lower() for x in (
                    [key, project, *(item.get("stages") or []), *(item.get("roles") or [])]
                )
            ],
        })
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    for ref, entries in sorted(files.items()):
        parts = [str(ref)]
        projects: list[str] = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            project = str(entry.get("project") or "")
            if project and project not in projects:
                projects.append(project)
            parts.append(project)
            parts.extend(str(x) for x in (entry.get("tasks") or []))
        docs.append({
            "kind": "global-index-file",
            "project": ",".join(projects),
            "path": str(path),
            "line": 0,
            "title": str(ref),
            "text": " ".join(parts),
            "anchors": [str(ref).lower(), *[p.lower() for p in projects]],
        })
    return docs, []


def _rag_matches(
    workspace: Path | None,
    project: str,
    query: str,
    limit: int,
) -> tuple[list[dict], dict, list[str]]:
    """调用代码 RAG；失败只返回 warning，不影响词法 recall。"""
    if workspace is None:
        return [], {"ok": False, "reason": "no workspace"}, []
    profile = workspace / "profile.yaml"
    if not profile.is_file():
        return [], {"ok": False, "reason": "profile.yaml not found"}, []
    import contextlib
    import io

    try:
        from aiflow.cognition.rag.retriever import search_code

        with contextlib.redirect_stdout(io.StringIO()):
            result = search_code(str(profile), query, top_k=limit)
    except Exception as exc:  # noqa: BLE001 - RAG must not break recall
        return [], {"ok": False, "reason": str(exc)}, [f"RAG skipped: {exc}"]
    if not result.ok:
        message = result.errors[0].message if result.errors else "RAG search failed"
        return [], {"ok": False, "reason": message}, [f"RAG skipped: {message}"]
    matches: list[dict] = []
    for item in result.data.get("results") or []:
        file = str(item.get("file") or "")
        if not file:
            continue
        matches.append({
            "kind": "rag-code",
            "project": project,
            "title": file,
            "path": file,
            "line": 0,
            "score": 5,
            "lexical_score": 0,
            "vector_score": None,
            "rerank_score": None,
            "anchors": [],
            "snippet": str(item.get("snippet") or ""),
            "distance": item.get("score"),
            "sources": ["rag"],
        })
    return matches, {"ok": True, "count": len(matches)}, []


def _merge_rag(matches: list[dict], rag_matches: list[dict]) -> None:
    """同一文件同时被索引和 RAG 命中时合并，保留来源标记。"""
    by_title = {
        str(m.get("title")): m
        for m in matches
        if m.get("kind") in {"index-file", "global-index-file"}
    }
    for rag in rag_matches:
        title = str(rag.get("title") or "")
        existing = by_title.get(title)
        if existing is not None:
            sources = existing.setdefault("sources", ["index"])
            if "rag" not in sources:
                sources.append("rag")
            existing["rag_distance"] = rag.get("distance")
            existing["score"] = int(existing.get("score") or 0) + 1
            existing["lexical_score"] = existing["score"]
            continue
        matches.append(rag)
        by_title[title] = rag


def _memory_records(project_dir: Path) -> list[dict]:
    path = project_dir / "knowledge" / "memory.jsonl"
    if not path.is_file():
        return []
    records: list[dict] = []
    for line in read_text_fallback(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            records.append(item)
    return records


def _memory_matches(
    project_dirs: list[tuple[str, Path]],
    words: list[str],
    anchor_filters: list[str],
    bigrams: list[str] | None = None,
    synonyms: set[str] | None = None,
) -> list[dict]:
    matches: list[dict] = []
    now = datetime.now().astimezone()
    for project_name, project_dir in project_dirs:
        path = project_dir / "knowledge" / "memory.jsonl"
        records = _memory_records(project_dir)
        for index, record in enumerate(records):
            if str(record.get("status") or "active") == "superseded":
                continue
            anchors = [str(a).lower() for a in (record.get("anchors") or [])]
            evidence = [str(e).lower() for e in (record.get("evidence_refs") or [])]
            text = " ".join(
                [
                    str(record.get("summary") or ""),
                    " ".join(anchors),
                    " ".join(evidence),
                    str(record.get("task") or ""),
                    str(record.get("stage") or ""),
                    str(record.get("role") or ""),
                ]
            ).lower()
            score = 0
            for word in words:
                if synonyms and word in synonyms:
                    if _term_count(text, word):
                        score += 6
                    if word in anchors:
                        score += 5
                    continue
                count = text.count(word)
                if count:
                    score += min(count, 5)
                if word in anchors:
                    score += 5
            for bigram in bigrams or []:
                count = text.count(bigram)
                if count:
                    score += min(count, 2)
                if bigram in anchors:
                    score += 2
            for anchor in anchor_filters:
                if anchor in anchors or anchor in evidence:
                    score += 6
                elif anchor in text:
                    score += 1
                else:
                    score = -1
                    break
            if score <= 0:
                continue
            if str(record.get("type") or "") in {"decision", "risk"}:
                score += 2
            if index >= len(records) - 10:
                score += 1
            try:
                created = datetime.fromisoformat(str(record.get("created_at") or ""))
                age_days = (now - created).days
                if age_days <= 14:
                    score += 2
                elif age_days <= 30:
                    score += 1
            except (TypeError, ValueError):
                pass
            summary = str(record.get("summary") or "")
            matches.append({
                "kind": "memory",
                "project": project_name,
                "title": f"[{record.get('type') or 'memory'}] {summary[:60]}",
                "path": str(path),
                "line": 0,
                "score": score,
                "lexical_score": score,
                "vector_score": None,
                "rerank_score": None,
                "anchors": anchors,
                "snippet": summary[:240],
                "summary": summary,
                "evidence_refs": record.get("evidence_refs") or [],
                "memory_id": record.get("id"),
                "type": record.get("type"),
                "task": record.get("task"),
                "stage": record.get("stage"),
                "role": record.get("role"),
                "created_at": record.get("created_at"),
                "confidence": record.get("confidence"),
                "sources": ["memory"],
            })
    return matches


_MEMORY_VECTOR_MIN = 0.45


def _merge_memory_rag(
    matches: list[dict],
    rag_results: list[dict],
    *,
    memory_file: str,
) -> None:
    """融合记忆向量结果：词法序权威，向量只补空位/做同分 tie-break。

    旧实现把 `vector_score * 20` 直接加到词法分上，会让 0.45–0.57 的余弦噪声
    压过词语法证据（2026-12-08 20 题评测复现）。现在：
    - 已有词法命中：只附加 `vector_score` 与来源，不改 `score`；
    - 向量-only：分数取“所有词法命中最低分 - 1”，排在其后；
    - 超过 `_MEMORY_VECTOR_MIN` 才算候选。
    这样 `--rag` 在词法结果不足 limit 时补充语义候选，但永不挤掉词法命中。
    """
    by_id = {
        m.get("memory_id"): m
        for m in matches
        if m.get("kind") == "memory" and m.get("memory_id")
    }
    lexical_scores = [int(m.get("score") or 0) for m in matches]
    floor = (min(lexical_scores) - 1) if lexical_scores else 0
    additions: list[dict] = []
    for hit in rag_results:
        memory_id = hit.get("memory_id")
        vector_score = float(hit.get("vector_score") or 0.0)
        if not memory_id or vector_score < _MEMORY_VECTOR_MIN:
            continue
        existing = by_id.get(memory_id)
        if existing is not None:
            existing["vector_score"] = vector_score
            sources = list(existing.get("sources") or ["memory"])
            if "memory-rag" not in sources:
                sources.append("memory-rag")
            existing["sources"] = sources
            continue
        summary = str(hit.get("summary") or "")
        record = {
            "kind": "memory",
            "project": hit.get("project"),
            "title": f"[{hit.get('type') or 'memory'}] {summary[:60]}",
            "path": memory_file,
            "line": 0,
            "score": floor,
            "lexical_score": 0,
            "anchors": [str(a) for a in (hit.get("anchors") or [])],
            "snippet": summary[:240],
            "summary": summary,
            "evidence_refs": hit.get("evidence_refs") or [],
            "memory_id": memory_id,
            "type": hit.get("type"),
            "task": hit.get("task"),
            "stage": hit.get("stage"),
            "role": hit.get("role"),
            "created_at": hit.get("created_at"),
            "confidence": hit.get("confidence"),
            "vector_score": vector_score,
            "rerank_score": None,
            "sources": ["memory-rag"],
        }
        additions.append(record)
        by_id[memory_id] = record
    # 同为补位分时，向量相似度高的排前；再按标题保持稳定。
    additions.sort(key=lambda r: (-float(r.get("vector_score") or 0.0), str(r.get("title"))))
    matches.extend(additions)


def _dedupe_memory(matches: list[dict]) -> list[dict]:
    """去掉摘要完全相同的重复记忆（session 镜像等），保留证据更强的一条。

    只做精确重复，不做模糊合并，避免误删不同任务的相似结论。
    """
    kept: list[dict] = []
    seen: dict[str, tuple[int, dict]] = {}
    for match in matches:
        if match.get("kind") != "memory":
            kept.append(match)
            continue
        text = re.sub(r"\s+", " ", str(match.get("summary") or "").strip().casefold())
        if not text:
            kept.append(match)
            continue
        previous = seen.get(text)
        if previous is None:
            seen[text] = (len(kept), match)
            kept.append(match)
            continue
        index, previous_match = previous
        current_key = (int(match.get("score") or 0), float(match.get("vector_score") or 0.0))
        previous_key = (
            int(previous_match.get("score") or 0),
            float(previous_match.get("vector_score") or 0.0),
        )
        if current_key > previous_key:
            kept[index] = match
            seen[text] = (index, match)
    return kept


def recall(
    project: str,
    query: str,
    *,
    vault_root=None,
    data_root=None,
    limit: int = 10,
    all_projects: bool = False,
    with_rag: bool = False,
    expand: bool = False,
    anchor_expand: bool = False,
    strategy: str = "auto",
):
    """只读检索项目记忆；`all_projects=True` 时跨项目检索全局索引。

    `strategy`:
    - `auto`（默认）：`choose_strategy` 决定；未带 `with_rag` 时只走词法，
      不因普通问句触发模型加载；
    - `lexical`：强制词法；
    - `hybrid`：词法 + 记忆向量（显式指定即启用 RAG）；
    - `rerank`：预留；未安装 reranker 时回退 hybrid 并 warning。
    """
    vault = _vault_root(vault_root)
    workspace = None
    if all_projects:
        index_path = vault / "projects" / "index.json"
        if not index_path.is_file():
            return _failure(
                f"global index not found: {index_path}",
                actions=["run `aiflow project index build --all` first"],
            )
        project_dir = None
    else:
        if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
            return _failure(f"invalid project name: {project!r}")
        project_dir = vault / "projects" / project
        if not project_dir.is_dir():
            return _failure(
                f"vault project not found: {project_dir}",
                actions=["run `aiflow project attach <code_root>` first"],
            )
    words, anchor_filters = _parse_query(query)
    if not words and not anchor_filters:
        return _failure("query is required (keyword or anchor:xxx)")
    requested = (strategy or "auto").strip().lower()
    if requested not in {"auto", "lexical", "hybrid", "rerank"}:
        return _failure(
            f"invalid strategy: {strategy!r}",
            actions=["use one of: auto, lexical, hybrid, rerank"],
        )
    if requested == "auto":
        used, reason = choose_strategy(query, with_rag=bool(with_rag))
    else:
        used, reason = requested, "explicit"
    if all_projects and used != "lexical":
        used, reason = "lexical", "all-projects is lexical-only"
    strategy_warnings: list[str] = []
    if used == "rerank":
        from aiflow.cognition.rag.rerank import available as rerank_available

        if not rerank_available():
            used, reason = "hybrid", "reranker not installed; fallback to hybrid"
            strategy_warnings.append(reason)
    effective_rag = used in {"hybrid", "rerank"}
    bigrams = _cjk_bigrams(query)
    expansion_terms: list[str] = []
    synonym_terms: list[str] = []
    if expand:
        synonym_terms = _synonym_terms(query)
        if synonym_terms:
            words = list(dict.fromkeys([*words, *synonym_terms]))
    if anchor_expand and not all_projects and project_dir is not None:
        expansion_terms = _expansion_terms(project_dir, words, bigrams)
        if expansion_terms:
            words = list(dict.fromkeys([*words, *expansion_terms]))
    synonyms = set(synonym_terms)

    if all_projects:
        docs, warnings = _global_docs(vault)
    else:
        assert project_dir is not None
        workspace = _workspace(project_dir, _data_root(data_root))
        docs, warnings = _iter_docs(project_dir, workspace)
    warnings.extend(strategy_warnings)

    matches: list[dict] = []
    if all_projects:
        project_dirs = [
            (path.name, path)
            for path in sorted((vault / "projects").iterdir())
            if path.is_dir() and PROJECT_NAME_RE.fullmatch(path.name)
        ]
    else:
        project_dirs = [(project, project_dir)] if project_dir is not None else []
    memory_matches = _memory_matches(project_dirs, words, anchor_filters, bigrams, synonyms)
    matches.extend(memory_matches)

    for doc in docs:
        text = doc["text"]
        lower = text.lower()
        title = doc["title"].lower()
        anchors = doc["anchors"]
        score = 0
        for word in words:
            if synonyms and word in synonyms:
                if _term_count(lower, word):
                    score += 6
                if _term_count(title, word):
                    score += 3
                if word in anchors:
                    score += 5
                continue
            count = lower.count(word)
            if count:
                score += min(count, 5)
            if word in title:
                score += 3
            if word in anchors:
                score += 5
        for bigram in bigrams:
            count = lower.count(bigram)
            if count:
                score += min(count, 2)
            if bigram in title:
                score += 1
            if bigram in anchors:
                score += 2
        for anchor in anchor_filters:
            if anchor in anchors:
                score += 6
            elif anchor in lower:
                score += 1
            else:
                score = -1
                break
        if score <= 0:
            continue
        matches.append({
            "kind": doc["kind"],
            "project": doc.get("project") or (project if not all_projects else None),
            "title": doc["title"],
            "path": doc["path"],
            "line": doc["line"] + lower[: lower.find(words[0])].count("\n") if words and lower.find(words[0]) >= 0 else doc["line"],
            "score": score,
            "lexical_score": score,
            "vector_score": None,
            "rerank_score": None,
            "anchors": anchors,
            "snippet": _snippet(text, [*words, *anchor_filters]),
        })

    rag_info: dict = {"ok": False, "reason": "not requested"}
    memory_rag_info: dict = {"ok": False, "reason": "not requested"}
    if effective_rag:
        if all_projects:
            memory_rag_info = {"ok": False, "reason": "per-project memory index only"}
        else:
            from aiflow.cognition.rag.memory_index import search_memory_index
            from aiflow.tools.memory_store import memory_path

            mem_rag = search_memory_index(project, query, top_k=limit, vault_root=vault)
            if mem_rag.ok:
                _merge_memory_rag(
                    matches,
                    mem_rag.data.get("results") or [],
                    memory_file=str(memory_path(project, vault_root=vault)),
                )
                index_stale = mem_rag.data.get("stale")
                index_reasons = list(mem_rag.data.get("stale_reasons") or [])
                if index_stale is True:
                    warnings.append(
                        "memory vector index is stale ("
                        + "; ".join(index_reasons)
                        + "); run `aiflow project memory index --project <p>`"
                    )
                elif index_stale is None and mem_rag.data.get("meta") is None:
                    warnings.append(
                        "memory vector index has no metadata; rebuild it to enable staleness checks"
                    )
                memory_rag_info = {
                    "ok": True,
                    "count": mem_rag.data.get("count"),
                    "path": mem_rag.data.get("path"),
                    "index_stale": index_stale,
                    "index_reasons": index_reasons,
                }
            else:
                rag_reason = (
                    mem_rag.errors[0].message if mem_rag.errors else "memory vector search failed"
                )
                memory_rag_info = {"ok": False, "reason": rag_reason}
                warnings.append(f"memory vector search skipped: {rag_reason}")

        rag_matches, rag_info, rag_warnings = _rag_matches(workspace, project, query, limit)
        _merge_rag(matches, rag_matches)
        warnings.extend(rag_warnings)

    matches = _dedupe_memory(matches)
    matches.sort(
        key=lambda m: (
            m["score"],
            float(m.get("vector_score") or 0.0),
            m["path"],
            m["line"],
        ),
        reverse=True,
    )
    try:
        keep = max(0, int(limit))
    except (TypeError, ValueError):
        keep = 10
    shown = matches[:keep]
    rerank_info: dict = {"ok": False, "reason": "not requested"}
    if used == "rerank":
        from aiflow.cognition.rag import rerank as rerank_mod

        scores = rerank_mod.rerank(query, shown)
        if scores is not None and len(scores) == len(shown):
            for item, score in zip(shown, scores):
                item["rerank_score"] = float(score)
            shown = [
                item
                for item, _score in sorted(
                    zip(shown, scores),
                    key=lambda pair: (
                        -float(pair[1]),
                        -int(pair[0].get("score") or 0),
                        str(pair[0].get("path") or ""),
                    ),
                )
            ]
            rerank_info = {"ok": True, "count": len(shown)}
        else:
            # 只排序、不扩候选；失败时保持融合顺序，不让可选能力影响 recall。
            rerank_info = {"ok": False, "reason": "reranker unavailable at runtime"}
            warnings.append("rerank failed; keeping fused order")
            used, reason = "hybrid", "reranker failed; fallback to fused order"
    return make_success(
        TOOL_NAME,
        data={
            "project": project if not all_projects else None,
            "all_projects": all_projects,
            "rag": rag_info,
            "memory_rag": memory_rag_info,
            "rerank": rerank_info,
            "strategy": {"requested": requested, "used": used, "reason": reason},
            "query": query,
            "expansion": {
                "enabled": bool(expand or anchor_expand),
                "terms": expansion_terms,
                "synonyms": synonym_terms,
            },
            "results": shown,
            "count": len(shown),
            "total": len(matches),
            "workspace": str(workspace) if workspace else None,
            "sources": len(docs),
            "memory_records": len(memory_matches),
            "warnings": warnings,
        },
        warnings=warnings,
    )