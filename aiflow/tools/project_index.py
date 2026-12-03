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
