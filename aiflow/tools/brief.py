"""brief 工具（W4-4）：只读项目侦察。

位置：aiflow/tools/brief.py
依赖：aiflow.core.profile、aiflow.core.registry、aiflow.tools.init、aiflow.tools.adapters。
被依赖：cli.py。

输出三栏：verified / inferred / unknown；无 profile 或无 adapter 时仍返回 ok
（fallback=True），供 CC 用原语 + 自己分析继续，不硬编命令。

只读约束：不写项目目录、不建 .aiflow、不执行构建/烧写。
"""
from __future__ import annotations

import os
import platform
from pathlib import Path
from typing import Any

from aiflow.core import registry
from aiflow.core.datasheets import datasheet_index_status, find_datasheets
from aiflow.core.paths import default_vault_root
from aiflow.core.profile import load_profile, validate_profile
from aiflow.core.rag_env import rag_environment
from aiflow.core.result import make_failure, make_success
from aiflow.core.workflow_engine import select_workflow
from aiflow.tools.adapters import load_adapters
from aiflow.tools.init import (
    ScanResult,
    _SKIP_DIRS,
    build_adapter_for_type,
    scan_project,
)

_SOURCE_EXTS = {
    ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh",
    ".py", ".js", ".ts", ".rs", ".go", ".java", ".kt",
}
_ENTRY_NAMES = (
    "main.c", "main.cpp", "main.cc", "main.py", "app.py",
    "index.js", "main.js", "main.rs", "main.go", "Main.java",
)
_MAX_MODULES = 50
_MAX_FILES_PER_MODULE = 2000
_MAX_ENTRIES = 20


def _module_summary(root: Path, top_dirs: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name in top_dirs[:_MAX_MODULES]:
        d = root / name
        if not d.is_dir():
            continue
        source = 0
        total = 0
        truncated = False
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = sorted(x for x in dirnames if x not in _SKIP_DIRS)
            rel = Path(dirpath).relative_to(d)
            if len(rel.parts) >= 3:
                dirnames[:] = []
            for fn in sorted(filenames):
                total += 1
                if Path(fn).suffix.lower() in _SOURCE_EXTS:
                    source += 1
                if total >= _MAX_FILES_PER_MODULE:
                    truncated = True
                    break
            if truncated:
                break
        out.append({
            "path": name,
            "source_files": source,
            "total_files": total,
            "truncated": truncated,
        })
    return out


def _find_entries(root: Path, max_depth: int = 3) -> list[str]:
    hits: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(x for x in dirnames if x not in _SKIP_DIRS)
        rel = Path(dirpath).relative_to(root)
        if len(rel.parts) >= max_depth:
            dirnames[:] = []
        for fn in sorted(filenames):
            if fn in _ENTRY_NAMES:
                hits.append((Path(dirpath) / fn).relative_to(root).as_posix())
                if len(hits) >= _MAX_ENTRIES:
                    return sorted(hits)
    return sorted(hits)


def _pro_mentions_entry(root: Path, entries: list[str], max_depth: int = 4) -> bool:
    """True when a .pro SOURCES list mentions one of the entry basenames."""
    names = {Path(e).name for e in entries}
    if not names:
        return False
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if len(rel.parts) >= max_depth:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith(".pro"):
                continue
            try:
                text = (Path(dirpath) / fn).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if any(name in text for name in names):
                return True
    return False


def _project_docs(root: Path, limit: int = 20) -> list[str]:
    """README/docs 是 onboarding 的第一手材料；brief 只登记路径，不读正文。"""
    docs: list[str] = []
    for name in ("README.md", "README", "README.txt"):
        if (root / name).is_file():
            docs.append(name)
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for path in sorted(docs_dir.rglob("*.md")):
            rel = path.relative_to(root).as_posix()
            if len(rel.split("/")) <= 3:
                docs.append(rel)
            if len(docs) >= limit:
                break
    return docs[:limit]


def _profile_has_build(prof: Any) -> bool:
    raw = getattr(prof, "raw", {}) or {}
    raw_build = raw.get("build") or {}
    return bool(
        getattr(prof, "build_host", None) is not None
        or getattr(prof, "build_target", None) is not None
        or raw_build.get("adapter")
        or raw_build.get("steps")
        or raw_build.get("command")
    )


def _commands(prof: Any, profile_path: str | None, root: Path) -> dict[str, str]:
    cmds: dict[str, str] = {}
    if prof is not None and profile_path:
        if prof.build_target is not None:
            cmds["build"] = f"aiflow build --profile {profile_path} --target"
        elif prof.build_host is not None:
            cmds["build"] = f"aiflow build --profile {profile_path} --host"
        else:
            cmds["build"] = f"aiflow build --profile {profile_path}"
        cmds["deploy"] = f"aiflow deploy --profile {profile_path}"
        cmds["doctor"] = f"aiflow doctor --profile {profile_path}"
        if prof.debug_target:
            cmds["debug"] = f"aiflow debug --profile {profile_path} --pid <pid>"
        if prof.telemetry:
            cmds["serial"] = f"aiflow serial --profile {profile_path} --port <port>"
        return cmds

    cmds["init"] = f"aiflow init {root}"
    cmds["doctor"] = "aiflow doctor --profile <generated-profile.yaml>"
    cmds["brief"] = f"aiflow brief {root} --json"
    return cmds


def _unknowns(
    prof: Any,
    validation: Any,
    scan: Any,
) -> list[str]:
    out: list[str] = []

    def add(value: str) -> None:
        value = str(value or "").strip()
        if value and value not in out:
            out.append(value)

    if prof is None:
        add("profile (no profile.yaml; run aiflow init)")
        for gap in scan.gaps:
            add(gap)
        return out

    if validation is not None:
        for issue in validation.issues:
            if issue.severity in ("error", "unknown"):
                add(f"{issue.field}: {issue.message}")

    for item in prof.unknowns:
        add(item)

    if prof.deploy.adapter == "ssh" and not str(prof.deploy.host or "").strip():
        add("deploy.host (board IP)")
    if prof.deploy.adapter == "jlink" and not str(prof.deploy.device or "").strip():
        add("deploy.device")

    for item in prof.telemetry or []:
        if isinstance(item, dict) and item.get("type") == "serial":
            port = str(item.get("port") or "").strip()
            if not port or port.upper().startswith("COMX") or port.startswith("<"):
                add("serial_port")

    # 有 profile 时，init 的通用 gaps（"deploy.host 待填"等）可能已被 profile
    # 满足；unknown 只列 profile 校验/能力声明的真实缺口。scan.gaps 仍在 data["gaps"]。
    return out


def _adapter_versions() -> dict[str, list[dict[str, Any]]]:
    try:
        load_adapters()
    except Exception:
        return {}
    caps = registry.capabilities()
    return {
        category: [
            {"name": item["name"], "actions": item["actions"]}
            for item in caps.get(category, [])
        ]
        for category in ("build", "deploy")
    }


def _vault_project_for_root(root: Path) -> Path | None:
    """按 code_root 在 vault/projects/index.yaml 找项目目录；找不到返回 None。"""
    index_path = default_vault_root() / "projects" / "index.yaml"
    if not index_path.is_file():
        return None
    try:
        import yaml

        data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError, ImportError):
        return None
    if not isinstance(data, dict):
        return None
    try:
        target = root.expanduser().resolve()
    except (OSError, ValueError):
        return None
    for item in data.get("projects") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        try:
            code_root = Path(str(item.get("code_root"))).expanduser().resolve()
        except (OSError, ValueError):
            continue
        if code_root != target:
            continue
        project_dir = default_vault_root() / "projects" / name
        if project_dir.is_dir():
            return project_dir
    return None


def render_brief(data: dict[str, Any]) -> str:
    project = data.get("project") or {}
    lines = [f"# Brief: {project.get('name', '?')}", ""]
    lines.append(f"Type: {project.get('type')}    Root: {project.get('root')}")
    if project.get("board") or project.get("chip"):
        lines.append(f"Board: {project.get('board') or '-'}    Chip: {project.get('chip') or '-'}")
    lines.append(f"Fallback: {data.get('fallback')}")

    lines.extend(["", "## Verified"])
    for item in data.get("verified") or []:
        lines.append(f"- {item['item']}: {item['value']}")
    lines.extend(["", "## Inferred"])
    for item in data.get("inferred") or []:
        lines.append(f"- {item['item']}: {item['value']}  ({item.get('why', '')})")
    lines.extend(["", "## Unknown"])
    unknown = data.get("unknown") or []
    lines.extend([f"- {u}" for u in unknown] or ["- (none)"])
    lines.extend(["", "## Commands"])
    for name, cmd in (data.get("commands") or {}).items():
        lines.append(f"- {name}: {cmd}")
    project_docs = data.get("project_docs") or []
    if project_docs:
        lines.extend(["", "## Project docs"])
        lines.extend([f"- {p}" for p in project_docs])
    datasheets = data.get("datasheets") or []
    if datasheets:
        lines.extend(["", "## Datasheets (optional RAG)"])
        lines.extend([f"- {p}" for p in datasheets])
        index = data.get("datasheet_index") or {}
        if index.get("present"):
            lines.append(
                f"- index: ready ({index.get('files', 0)} file(s), "
                f"{index.get('pages', 0)} pages, {index.get('chunks', 0)} chunks)"
            )
        else:
            lines.append(
                "- index: missing; run `aiflow rag index-datasheet <profile> --path <pdf-dir>` "
                "only if register/pin lookup is needed"
            )
    knowledge = data.get("knowledge")
    if knowledge:
        lines.extend(["", "## Read first"])
        read_first = knowledge.get("read_first") or []
        lines.extend([f"- {p}" for p in read_first] or ["- (none)"])
        lines.extend([
            "",
            "## Knowledge",
            f"- files: {len(knowledge.get('files') or [])}",
            f"- sessions: {knowledge.get('sessions', 0)}",
            f"- references: {knowledge.get('references', 0)}",
            f"- cases: {knowledge.get('cases', 0)}",
        ])
        if knowledge.get("error"):
            lines.append(f"- error: {knowledge['error']}")
        vault = knowledge.get("vault")
        if vault:
            lines.extend([
                "",
                "## Vault memory",
                f"- project: {vault.get('project_dir', '')}",
                f"- files: {len(vault.get('files') or [])}",
                f"- sessions: {vault.get('sessions', 0)}",
                f"- references: {vault.get('references', 0)}",
                f"- cases: {vault.get('cases', 0)}",
                f"- memory: {vault.get('memory_count', 0)} records",
            ])
            if vault.get("error"):
                lines.append(f"- error: {vault['error']}")
            records = vault.get("memory") or []
            if records:
                lines.extend(["", "## Recent memory"])
                for rec in records:
                    where = "/".join(
                        str(x) for x in (rec.get("task"), rec.get("stage")) if x
                    )
                    suffix = f" ({where})" if where else ""
                    lines.append(
                        f"- [{rec.get('type')}] {rec.get('summary')}{suffix}"
                    )
            known = vault.get("known_code") or []
            if known:
                lines.extend(["", "## Known code (from memory)"])
                for item in known:
                    anchors = [str(a) for a in (item.get("anchors") or [item.get("anchor")]) if a]
                    label = ", ".join(anchors)
                    try:
                        total = int(item.get("anchor_count") or len(anchors))
                    except (TypeError, ValueError):
                        total = len(anchors)
                    if total > len(anchors):
                        label += f" (+{total - len(anchors)} more)"
                    lines.append(f"- {label}: {item.get('summary')}")
    health = data.get("memory_health")
    if health:
        lines.extend(["", "## Memory health"])
        if health.get("ok"):
            issues = health.get("issues") or []
            lines.extend([f"- {issue}" for issue in issues] or ["- ok"])
            lines.append(
                f"- RAG: {'ready' if health.get('rag_model_present') else 'off'} | "
                f"reranker: {'ready' if health.get('rerank_available') else 'off'}"
            )
        else:
            lines.append(f"- unavailable: {health.get('error', '')}")
    rag = data.get("rag") or {}
    if rag:
        lines.extend(["", "## RAG (optional)", f"- {rag.get('message', '')}"])
    return "\n".join(lines)


def brief(
    project_dir: str | None = None,
    profile_path: str | None = None,
) -> Any:
    """只读项目简报；有 profile 用 profile，否则扫描 project_dir（默认 cwd）。"""
    prof = None
    validation = None

    if profile_path:
        try:
            prof = load_profile(profile_path)
            validation = validate_profile(prof)
        except Exception as e:
            return make_failure(
                "brief",
                errors=[{"type": "env", "message": str(e)}],
                next_actions=["check the profile path and YAML syntax"],
            )
        root = Path(prof.root)
    else:
        root = Path(project_dir or os.getcwd()).resolve()

    if not root.exists() or not root.is_dir():
        if prof is None:
            return make_failure(
                "brief",
                errors=[{"type": "env", "message": f"project dir not found: {root}"}],
                next_actions=["pass an existing project dir or --profile"],
            )
        # 跨平台 profile（如 Linux 上读 Windows 路径）：不失败，明确标 unknown
        scan = ScanResult()
        scan.gaps.append(f"project.root not found on this host: {root}")
    else:
        scan_hints = (prof.raw.get("scan_hints") if prof is not None else None)
        scan = scan_project(root, scan_hints=scan_hints)
    project_type = prof.type if prof is not None else scan.project_type
    adapter = build_adapter_for_type(project_type)
    workflow = select_workflow(project_type, "debug_crash")
    entries = _find_entries(root)
    modules = _module_summary(root, scan.top_dirs)

    has_build = _profile_has_build(prof) if prof is not None else bool(adapter)
    fallback = not has_build or not adapter

    verified: list[dict[str, str]] = [{"item": "project.root", "value": str(root)}]
    if prof is not None and profile_path:
        verified.append({"item": "profile", "value": str(profile_path)})
        if validation is not None and validation.ok:
            verified.append({"item": "profile.validation", "value": "ok"})
    for name in scan.detected_files:
        verified.append({"item": "build_marker", "value": name})
    for name in scan.top_dirs[:10]:
        verified.append({"item": "top_dir", "value": name})
    adapter_versions = _adapter_versions()
    if adapter_versions.get("build"):
        verified.append({
            "item": "build_adapters",
            "value": ", ".join(
                f"{a['name']}[{','.join(a['actions'])}]"
                for a in adapter_versions["build"]
            ),
        })

    inferred: list[dict[str, str]] = [
        {
            "item": "project.type",
            "value": project_type,
            "why": "profile" if prof is not None else "detected by build markers",
        },
        {
            "item": "build.adapter",
            "value": adapter or "(none; fallback)",
            "why": "init project-type mapping",
        },
        {
            "item": "workflow.debug_crash",
            "value": workflow or "(none; fallback)",
            "why": "workflow selection",
        },
    ]
    if entries:
        why = "filename heuristic"
        if _pro_mentions_entry(root, entries):
            why += " + .pro SOURCES"
        inferred.append({
            "item": "entry",
            "value": ", ".join(entries[:5]),
            "why": why,
        })

    data: dict[str, Any] = {
        "project": {
            "name": prof.name if prof is not None else (root.name or "unnamed"),
            "type": project_type,
            "root": str(root),
            "board": prof.board if prof is not None else "",
            "chip": prof.chip if prof is not None else "",
        },
        "verified": verified,
        "inferred": inferred,
        "unknown": _unknowns(prof, validation, scan),
        "commands": _commands(prof, profile_path, root),
        "modules": modules,
        "entry": entries,
        "versions": {
            "python": platform.python_version(),
            "git": (root / ".git").is_dir(),
            "adapters": adapter_versions,
        },
        "fallback": fallback,
        "validation": validation.to_dict() if validation is not None else None,
        "gaps": list(scan.gaps),
        "project_docs": _project_docs(root),
        # 与 doctor 共用同一事实/措辞；RAG 可选，缺失不改变 brief 的 ok。
        "rag": rag_environment(),
    }
    if prof is not None:
        datasheets = find_datasheets(
            root,
            extra_dirs=[Path(prof.workspace_dir) / "references"],
        )
    else:
        datasheets = find_datasheets(root)
    data["datasheets"] = datasheets
    if prof is not None and datasheets:
        data["datasheet_index"] = datasheet_index_status(prof.name)
        if profile_path:
            data["commands"]["datasheet_index"] = (
                f"aiflow rag index-datasheet {profile_path} --path <pdf-dir>"
            )
            data["commands"]["datasheet_search"] = (
                f'aiflow rag search-datasheet {profile_path} "<query>"'
            )

    if prof is not None:
        try:
            from aiflow.tools.knowledge import summarize_workspace
        except Exception as e:  # 知识摘要失败不能拖垮 brief；保留错误供 CC 判断
            summarize_workspace = None
            workspace_knowledge: dict[str, Any] = {"error": str(e), "read_first": []}
        else:
            try:
                workspace_knowledge = summarize_workspace(prof.workspace_dir)
            except Exception as e:
                workspace_knowledge = {"error": str(e), "read_first": []}

        vault_knowledge: dict[str, Any] | None = None
        vault_project = _vault_project_for_root(root)
        if vault_project is not None and summarize_workspace is not None:
            try:
                vault_knowledge = {
                    **summarize_workspace(vault_project),
                    "project_dir": str(vault_project),
                }
            except Exception as e:
                vault_knowledge = {
                    "error": str(e),
                    "read_first": [],
                    "project_dir": str(vault_project),
                }
            else:
                from aiflow.tools.memory_store import recent_memory

                mem = recent_memory(
                    vault_project.name, limit=5, vault_root=default_vault_root(),
                    exclude_stages={"docs-import"},
                )
                vault_knowledge["memory"] = (
                    (mem.data.get("records") or []) if mem.ok else []
                )
                vault_knowledge["memory_count"] = (mem.data or {}).get("count", 0)
                from aiflow.tools.memory_store import known_code, memory_health

                vault_knowledge["known_code"] = known_code(
                    vault_project.name, vault_root=default_vault_root(),
                )
                vault_knowledge["health"] = memory_health(
                    vault_project.name, vault_root=default_vault_root(),
                )
                index_path = vault_project / "knowledge" / "index.json"
                memory_path = vault_project / "knowledge" / "memory.jsonl"
                prepend = []
                if index_path.is_file():
                    prepend.append(str(index_path))
                if memory_path.is_file():
                    prepend.append(str(memory_path))
                if prepend:
                    vault_knowledge["read_first"] = [
                        *prepend,
                        *(vault_knowledge.get("read_first") or []),
                    ]

        data["knowledge"] = workspace_knowledge
        if vault_knowledge is not None:
            data["knowledge"]["vault"] = vault_knowledge
            if vault_knowledge.get("health") is not None:
                data["memory_health"] = vault_knowledge["health"]

        read_first: list[str] = []
        for source in (vault_knowledge or {}, workspace_knowledge):
            for path in source.get("read_first") or []:
                if path not in read_first:
                    read_first.append(path)
        for doc in data["project_docs"]:
            if doc not in read_first:
                read_first.append(doc)
        thinking = default_vault_root() / "personal" / "thinking-profile.md"
        if thinking.is_file() and str(thinking) not in read_first:
            read_first.insert(0, str(thinking))
        data["knowledge"]["read_first"] = read_first

    if "memory_health" not in data:
        fallback_project = _vault_project_for_root(root)
        if fallback_project is not None:
            from aiflow.tools.memory_store import memory_health

            data["memory_health"] = memory_health(
                fallback_project.name, vault_root=default_vault_root(),
            )

    return make_success("brief", data=data, raw_tail=render_brief(data))