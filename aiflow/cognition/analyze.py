"""analyze_project：扫描项目，生成 project.yaml 与符号索引。
位置：aiflow/cognition/analyze.py —— 认知层入口，把项目代码变成可检索的结构化数据。
依赖：tools/init.py 的探测函数、core/project_knowledge.py、标准库（ast/re/hashlib/json）。
被依赖：cli.py 的 analyze 子命令、mcp_server.py 的 analyze_project 工具。
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import time
from pathlib import Path

from aiflow.core.profile import load_profile
from aiflow.core.project_knowledge import (
    ModuleInfo,
    ProjectInfo,
    ProjectKnowledge,
    save_project,
)
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.tools.init import _SKIP_DIRS, _detect_project_type

TOOL_NAME = "analyze_project"

# 可索引的源码后缀（架构 §7.1：只送相关代码，先把范围定死）
_SOURCE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx", ".py"}
# 单文件上限：超过不读（架构 §7.1 大文件入口控制）
_MAX_FILE_BYTES = 1024 * 1024
# 构建指纹文件：变了才重扫
_FINGERPRINT_FILES = (
    "CMakeLists.txt", "Makefile", "platformio.ini",
    "pyproject.toml", "Cargo.toml", "package.json",
)

# C/C++ 函数与类型：正则近似（阶段 9 够用，精确解析留阶段 10 评估 ctags/tree-sitter）
_C_FUNC_RE = re.compile(
    r"^(?:[A-Za-z_][\w\s\*&:<>,]*?)\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*"
    r"(?:const\s*)?(?::[^{;]*)?\s*\{",
    re.M,
)
# 类内方法声明：有返回类型 + 函数名 + 分号（头文件重头）
_C_DECL_RE = re.compile(
    r"^[ \t]+(?:(?:virtual|static|inline|explicit|friend|constexpr)\s+)*"
    r"([A-Za-z_][\w:<>]*)[\s*&]+"
    r"([A-Za-z_]\w*)\s*\([^;{}]*\)\s*"
    r"(?:const\s*)?(?:override\s*)?(?:=\s*0\s*)?;",
    re.M,
)
# 枚举定义：enum [class|struct] Name [: type] { A, B, C }
_C_ENUM_RE = re.compile(
    r"\benum\s+(?:class\s+|struct\s+)?[A-Za-z_]\w*\s*"
    r"(?::\s*[A-Za-z_][\w:]*\s*)?\{([^}]*)\}",
    re.M,
)
_C_TYPE_RE = re.compile(r"^(?:class|struct)\s+([A-Za-z_]\w*)", re.M)
_C_KEYWORDS = {"if", "for", "while", "switch", "return", "catch"}


def _iter_source_files(root: Path):
    """遍历 root 下的源码文件，跳过 _SKIP_DIRS 与超大文件。"""
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in _SOURCE_EXTS:
            continue
        parts = set(p.relative_to(root).parts[:-1])
        if parts & _SKIP_DIRS:
            continue
        try:
            if p.stat().st_size > _MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        yield p


def _extract_python(text: str) -> list[tuple[str, int, str]]:
    """Python：用 ast 提 def/class，语法错就跳过该文件。"""
    out: list[tuple[str, int, str]] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((node.name, node.lineno, "function"))
        elif isinstance(node, ast.ClassDef):
            out.append((node.name, node.lineno, "class"))
    return out


def _extract_c(text: str) -> list[tuple[str, int, str]]:
    """C/C++：正则提类型与函数定义。"""
    out: list[tuple[str, int, str]] = []
    for m in _C_TYPE_RE.finditer(text):
        line = text[: m.start()].count("\n") + 1
        out.append((m.group(1), line, "class"))
    for m in _C_FUNC_RE.finditer(text):
        name = m.group(1)
        if name in _C_KEYWORDS or len(name) < 2:
            continue
        line = text[: m.start()].count("\n") + 1
        out.append((name, line, "function"))
    for m in _C_DECL_RE.finditer(text):
        ret, name = m.group(1), m.group(2)
        if name in _C_KEYWORDS or len(name) < 2:
            continue
        if ret.split(":")[-1] == name:  # 返回类型==名字（构造声明误判），跳过
            continue
        line = text[: m.start()].count("\n") + 1
        out.append((name, line, "function"))
    out.extend(_extract_enum_values(text))
    return out


def _extract_enum_values(text: str) -> list[tuple[str, int, str]]:
    """提枚举值：enum [class] X { A, B, C } 的每个值。"""
    out: list[tuple[str, int, str]] = []
    for m in _C_ENUM_RE.finditer(text):
        body = m.group(1)
        base = m.start(1)
        pos = 0
        for item in body.split(","):
            item_start = body.find(item, pos)
            if item_start < 0:
                item_start = pos
            clean = re.sub(r"//[^\n]*", "", item)
            clean = re.sub(r"/\*.*?\*/", "", clean, flags=re.S).strip()
            if clean:
                vm = re.match(r"([A-Za-z_]\w*)", clean)
                if vm:
                    name = vm.group(1)
                    if name not in _C_KEYWORDS and len(name) >= 2:
                        line = text[: base + item_start].count("\n") + 1
                        out.append((name, line, "enum_value"))
            pos = item_start + len(item) + 1
    return out


def _extract_symbols(p: Path, root: Path) -> list[dict]:
    """单文件提符号，返回 [{name,file,line,kind}]。"""
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rel = str(p.relative_to(root))
    raw = _extract_python(text) if p.suffix == ".py" else _extract_c(text)
    return [{"name": n, "file": rel, "line": ln, "kind": k} for n, ln, k in raw]


def _fingerprint(root: Path) -> str:
    """构建文件内容的短 hash，用于判断是否需要重扫。"""
    h = hashlib.sha256()
    files = [root / n for n in _FINGERPRINT_FILES if (root / n).exists()]
    files += sorted(root.glob("*.uvprojx"))
    files += sorted(root.glob("*.pro"))
    files += sorted(root.glob("toolchain*.cmake"))
    # qmake/Keil 工程常在子目录（如 FIRMWARE/D8007/D8007.pro）；有界深度覆盖。
    for pattern in ("*/*.pro", "*/*/*.pro", "*/*.uvprojx", "*/*/*.uvprojx"):
        files += sorted(root.glob(pattern))
    for f in files:
        h.update(f.name.encode("utf-8"))
        try:
            h.update(f.read_bytes()[:65536])
        except OSError:
            pass
    return h.hexdigest()[:16]


def analyze_project(profile_path: str, force: bool = False) -> ToolResult:
    """扫描项目，写工具侧 <profile_dir>/index/symbols.jsonl 与 <profile_dir>/project.yaml。"""
    t0 = time.monotonic()
    try:
        profile = load_profile(profile_path)
    except ValueError as e:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    root = profile.root
    out_dir = Path(profile_path).resolve().parent
    index_dir = out_dir / "index"
    project_yaml = out_dir / "project.yaml"
    index_path = index_dir / "symbols.jsonl"

    fp = _fingerprint(root)

    # 增量：指纹未变则跳过（force 强制重扫）
    if project_yaml.exists() and not force:
        try:
            import yaml
            old = yaml.safe_load(project_yaml.read_text(encoding="utf-8")) or {}
            if old.get("fingerprint") == fp:
                return make_success(
                    TOOL_NAME,
                    data={
                        "project_yaml": str(project_yaml),
                        "index_path": str(index_path),
                        "symbols_count": int(old.get("symbols_count", 0)),
                        "skipped": True,
                        "reason": "fingerprint unchanged",
                    },
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
        except Exception:
            pass

    detected_type, _hints, _files = _detect_project_type(root)
    ptype = profile.type if profile.type and profile.type != "unknown" else detected_type

    modules_raw = list(profile.raw.get("modules", []) or [])
    if not modules_raw:
        for d in sorted(root.iterdir()):
            if d.is_dir() and d.name not in _SKIP_DIRS:
                modules_raw.append({"path": d.name + "/", "source_available": True})

    files_by_top: dict[str, int] = {}
    all_symbols: list[dict] = []
    files_scanned = 0

    for p in _iter_source_files(root):
        files_scanned += 1
        rel = p.relative_to(root)
        top = rel.parts[0] + "/" if len(rel.parts) > 1 else "."
        files_by_top[top] = files_by_top.get(top, 0) + 1
        all_symbols.extend(_extract_symbols(p, root))

    module_infos: list[ModuleInfo] = []
    for m in modules_raw:
        if not isinstance(m, dict) or "path" not in m:
            continue
        path = str(m["path"])
        module_infos.append(ModuleInfo(
            path=path,
            files=files_by_top.get(path, 0),
            symbols_count=sum(1 for s in all_symbols if s["file"].startswith(path)),
            source_available=bool(m.get("source_available", True)),
        ))

    index_dir.mkdir(parents=True, exist_ok=True)
    with open(index_path, "w", encoding="utf-8") as f:
        for s in all_symbols:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    knowledge = ProjectKnowledge(
        version=1,
        scanned_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        fingerprint=fp,
        project=ProjectInfo(type=ptype, chip="", board=""),
        modules=module_infos,
        symbols_count=len(all_symbols),
        index_path=str(index_path.relative_to(out_dir)),
    )
    save_project(knowledge, project_yaml)

    gaps: list[str] = []
    if len(all_symbols) == 0:
        gaps.append("no symbols extracted (unsupported language or empty project)")

    return make_success(
        TOOL_NAME,
        data={
            "project_yaml": str(project_yaml),
            "index_path": str(index_path),
            "project_type": ptype,
            "files_scanned": files_scanned,
            "symbols_count": len(all_symbols),
            "modules": [
                {"path": m.path, "files": m.files, "symbols_count": m.symbols_count}
                for m in module_infos
            ],
            "gaps": gaps,
        },
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
