"""项目记忆索引：从 handoffs/events/knowledge 生成可检索的 index.json。

只读项目源码；只写 vault/projects/<p>/knowledge/index.json。
定位：CC 的“之前分析过什么文件/文档/结论”索引；不做语义判断。
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "project_index"
INDEX_NAME = "index.json"
GLOBAL_INDEX_NAME = "index.json"  # vault/projects/index.json，与 index.yaml 并列
_PATH_RE = re.compile(
    r"(?:[A-Za-z]:)?[A-Za-z0-9_./~\\-]+\."
    r"(?:uvprojx|cxx|cpp|hpp|json|yaml|java|qrc|ewp|cfg|ini|pro|hex|elf|"
    r"cc|hh|yml|pdf|txt|bin|md|py|js|ts|rs|go|kt|ui|c|h)"
)


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _project_dir(project: str, vault_root) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    path = _vault_root(vault_root) / "projects" / project
    if not path.is_dir():
        return None, f"vault project not found: {path}"
    return path, None


def _events(project_dir: Path) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _path_refs(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        for match in _PATH_RE.findall(text):
            ref = match.rstrip(".,;:)")
            if ref and ref not in out:
                out.append(ref)
    return out


def build_index(project: str, *, vault_root: str | Path | None = None):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err, actions=["run `aiflow project attach <code_root> --name <p>` first"])
    assert project_dir is not None

    events = _events(project_dir)
    tasks: dict[str, dict] = {}
    files: dict[str, list[str]] = {}
    handoffs = project_dir / "handoffs"
    if handoffs.is_dir():
        for task_dir in sorted(p for p in handoffs.iterdir() if p.is_dir()):
            task = task_dir.name
            artifact_paths = sorted(p for p in task_dir.iterdir() if p.is_file())
            statuses: dict[str, str] = {}
            roles: list[str] = []
            evidence: list[str] = []
            for path in artifact_paths:
                fm = read_frontmatter(path) if path.suffix.lower() == ".md" else None
                if fm:
                    statuses[path.name] = str(fm.get("status") or "")
                    role = str(fm.get("author_role") or "")
                    if role and role not in roles:
                        roles.append(role)
                    for ref in (fm.get("evidence_refs") or []):
                        text = str(ref)
                        if text not in evidence:
                            evidence.append(text)
                else:
                    statuses[path.name] = ""
            artifacts = [p.relative_to(project_dir).as_posix() for p in artifact_paths]
            for ref in _path_refs([*evidence, *artifacts]):
                files.setdefault(ref, [])
                if task not in files[ref]:
                    files[ref].append(task)
            tasks[task] = {
                "task": task,
                "artifacts": artifacts,
                "statuses": statuses,
                "roles": roles,
                "evidence_refs": evidence,
            }

    for row in events:
        task = str(row.get("task_id") or "").strip()
        if not task:
            continue
        item = tasks.setdefault(task, {
            "task": task, "artifacts": [], "statuses": {}, "roles": [], "evidence_refs": [],
        })
        role = str(row.get("role") or "").strip()
        if role and role not in item["roles"]:
            item["roles"].append(role)
        stage = str(row.get("stage") or "").strip()
        if stage:
            item.setdefault("stages", [])
            if stage not in item["stages"]:
                item["stages"].append(stage)
        for ref in _path_refs([str(x) for x in (row.get("artifacts") or [])]):
            files.setdefault(ref, [])
            if task not in files[ref]:
                files[ref].append(task)

    references: list[str] = []
    ref_index = project_dir / "references" / "index.json"
    if ref_index.is_file():
        try:
            data = json.loads(ref_index.read_text(encoding="utf-8"))
            for item in data.get("references") or []:
                if isinstance(item, dict) and item.get("path"):
                    references.append(str(item["path"]))
        except (OSError, ValueError):
            pass

    payload = {
        "version": 1,
        "project": project,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "project_dir": str(project_dir),
        "tasks": tasks,
        "files": files,
        "references": references,
        "counts": {
            "tasks": len(tasks),
            "files": len(files),
            "references": len(references),
        },
    }
    path = project_dir / "knowledge" / INDEX_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return make_success(
        TOOL_NAME,
        data={"project": project, "path": str(path), "index": payload},
        raw_tail=f"indexed {payload['counts']['tasks']} tasks / {payload['counts']['files']} files",
    )


def _read_project_index(project_dir: Path) -> dict:
    path = project_dir / "knowledge" / INDEX_NAME
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _global_index_path(vault: Path) -> Path:
    return vault / "projects" / GLOBAL_INDEX_NAME


def build_global_index(*, vault_root: str | Path | None = None):
    """汇总所有 vault 项目的 knowledge/index.json 到 vault/projects/index.json。

    缺失的项目索引会先补建；只写 vault，不读/写项目源码。
    """
    vault = _vault_root(vault_root)
    projects_dir = vault / "projects"
    if not projects_dir.is_dir():
        return _failure(f"vault projects dir not found: {projects_dir}")
    projects: dict[str, dict] = {}
    tasks: dict[str, dict] = {}
    files: dict[str, list[dict]] = {}
    warnings: list[str] = []
    for pdir in sorted(p for p in projects_dir.iterdir() if p.is_dir()):
        name = pdir.name
        if not PROJECT_NAME_RE.fullmatch(name) or name in {".", ".."}:
            continue
        if not (pdir / "knowledge" / INDEX_NAME).is_file():
            built = build_index(name, vault_root=vault)
            if not built.ok:
                warnings.append(f"{name}: {built.errors[0].message if built.errors else 'index build failed'}")
                continue
        data = _read_project_index(pdir)
        p_tasks = data.get("tasks") if isinstance(data.get("tasks"), dict) else {}
        p_files = data.get("files") if isinstance(data.get("files"), dict) else {}
        roles: list[str] = []
        for item in p_tasks.values():
            if isinstance(item, dict):
                for role in item.get("roles") or []:
                    if str(role) and str(role) not in roles:
                        roles.append(str(role))
        projects[name] = {
            "project": name,
            "project_dir": str(pdir),
            "tasks": p_tasks,
            "files": p_files,
            "references": data.get("references") or [],
            "roles": roles,
            "counts": data.get("counts") or {},
        }
        for task, item in p_tasks.items():
            key = f"{name}/{task}"
            tasks[key] = {**item, "project": name, "task": task}
        for ref, task_list in p_files.items():
            files.setdefault(str(ref), []).append({
                "project": name,
                "tasks": [str(x) for x in (task_list or [])],
            })

    payload = {
        "version": 1,
        "kind": "global-project-index",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "vault_root": str(vault),
        "projects": projects,
        "tasks": tasks,
        "files": files,
        "counts": {
            "projects": len(projects),
            "tasks": len(tasks),
            "files": len(files),
        },
    }
    path = _global_index_path(vault)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "index": payload, "warnings": warnings},
        raw_tail=f"indexed {len(projects)} projects / {len(tasks)} tasks / {len(files)} files",
        warnings=warnings,
    )


def _graph_from_index(project: str, data: dict) -> dict:
    tasks = data.get("tasks") if isinstance(data.get("tasks"), dict) else {}
    files = data.get("files") if isinstance(data.get("files"), dict) else {}
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def add_node(node_id: str, kind: str, label: str) -> None:
        if node_id not in nodes:
            nodes[node_id] = {"id": node_id, "type": kind, "label": str(label)}

    def add_edge(source: str, target: str, kind: str) -> None:
        edge = {"source": source, "target": target, "type": kind}
        if edge not in edges:
            edges.append(edge)

    for task, item in sorted(tasks.items()):
        task_id = f"task:{task}"
        add_node(task_id, "task", task)
        if not isinstance(item, dict):
            continue
        for role in item.get("roles") or []:
            role_id = f"role:{role}"
            add_node(role_id, "role", role)
            add_edge(task_id, role_id, "role")
        for stage in item.get("stages") or []:
            stage_id = f"stage:{stage}"
            add_node(stage_id, "stage", stage)
            add_edge(task_id, stage_id, "stage")
    for ref, task_list in sorted(files.items()):
        file_id = f"file:{ref}"
        add_node(file_id, "file", ref)
        for task in task_list or []:
            task_id = f"task:{task}"
            add_node(task_id, "task", task)
            add_edge(task_id, file_id, "file")

    ordered_nodes = sorted(nodes.values(), key=lambda node: node["id"])
    return {
        "version": 1,
        "kind": "project-memory-graph",
        "project": project,
        "nodes": ordered_nodes,
        "edges": edges,
        "counts": {"nodes": len(ordered_nodes), "edges": len(edges)},
    }


def _mermaid_graph(graph: dict) -> str:
    ids = {node["id"]: f"n{index}" for index, node in enumerate(graph["nodes"])}
    lines = ["graph LR"]
    for node in graph["nodes"]:
        label = str(node["label"]).replace('"', "'").replace("\n", " ")
        lines.append(f'  {ids[node["id"]]}["{node["type"]} {label}"]')
    for edge in graph["edges"]:
        lines.append(
            f'  {ids[edge["source"]]} -->|{edge["type"]}| {ids[edge["target"]]}'
        )
    return "\n".join(lines) + "\n"


def build_graph(
    project: str,
    *,
    vault_root: str | Path | None = None,
    fmt: str = "json",
):
    """从项目索引生成 task↔file↔role↔stage 图（只读）。"""
    if fmt not in {"json", "mermaid"}:
        return _failure(f"unsupported format: {fmt!r}", actions=["choose json or mermaid"])
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    data = _read_project_index(project_dir)
    if not data:
        return _failure(
            f"index not found: {project_dir / 'knowledge' / INDEX_NAME}",
            actions=[f"run `aiflow project index build --project {project}` first"],
        )
    graph = _graph_from_index(project, data)
    if fmt == "mermaid":
        return make_success(
            TOOL_NAME,
            data={
                "project": project,
                "format": "mermaid",
                "mermaid": _mermaid_graph(graph),
                "graph": graph,
            },
        )
    return make_success(TOOL_NAME, data={"project": project, "format": "json", "graph": graph})


def show_global_index(*, vault_root: str | Path | None = None):
    vault = _vault_root(vault_root)
    path = _global_index_path(vault)
    if not path.is_file():
        return _failure(
            f"global index not found: {path}",
            actions=["run `aiflow project index build --all` first"],
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _failure(f"cannot read {path}: {exc}")
    return make_success(TOOL_NAME, data={"path": str(path), "index": data})


def show_index(project: str, *, vault_root: str | Path | None = None):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    path = project_dir / "knowledge" / INDEX_NAME
    if not path.is_file():
        return _failure(
            f"index not found: {path}",
            actions=[f"run `aiflow project index build --project {project}` first"],
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return _failure(f"cannot read {path}: {e}")
    return make_success(TOOL_NAME, data={"project": project, "path": str(path), "index": data})
