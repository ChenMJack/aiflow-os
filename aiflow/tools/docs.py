"""Document generation / lint（Phase 3 P3-9）。

位置：aiflow/tools/docs.py
依赖：aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py。

契约：
- 从 vault/templates/<type>.md 生成文档到 vault/projects/<p>/docs/；
- 默认 dry-run；不自动复制公司文档；
- lint：标题/必需章节/本地链接。
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "docs"
DOC_TYPES = ("requirement", "design", "interface", "test-plan", "decision")
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _project_dir(project: str, vault_root) -> tuple[Path | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or ""):
        return None, f"invalid project name: {project!r}"
    path = _vault_root(vault_root) / "projects" / project
    if not path.is_dir():
        return None, f"vault project not found: {path}"
    return path, None


def _template_path(doc_type: str, vault_root) -> Path | None:
    for base in (_vault_root(vault_root) / "templates", TOOL_ROOT / "vault" / "templates"):
        path = base / f"{doc_type}.md"
        if path.is_file():
            return path
    return None


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug or "doc")[:50]


def new_doc(
    project: str,
    doc_type: str,
    title: str,
    *,
    task: str = "",
    vault_root=None,
    yes: bool = False,
):
    if doc_type not in DOC_TYPES:
        return _failure(f"unknown doc type: {doc_type!r}", actions=[f"choose from {DOC_TYPES}"])
    if not title.strip():
        return _failure("title must be non-empty")
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    template = _template_path(doc_type, vault_root)
    if template is None:
        return _failure(f"template not found: {doc_type}.md")
    text = template.read_text(encoding="utf-8")
    text = text.replace("<title>", title.strip())
    header = (
        f"> task: {task or '-'} ｜ generated: {datetime.now().astimezone().isoformat(timespec='seconds')} ｜ source: vault/templates/{doc_type}.md\n\n"
    )
    rel = f"docs/{doc_type}-{_slug(title)}.md"
    path = project_dir / rel
    content = header + text
    data = {"project": project, "doc_type": doc_type, "path": str(path), "dry_run": not yes}
    if not yes:
        data["content_preview"] = content[:1200]
        return make_success(TOOL_NAME, data=data)
    _atomic_write_text(path, content)
    return make_success(TOOL_NAME, data={**data, "written": True})


def lint_docs(project: str, *, vault_root=None):
    project_dir, err = _project_dir(project, vault_root)
    if err:
        return _failure(err)
    assert project_dir is not None
    docs_dir = project_dir / "docs"
    if not docs_dir.is_dir():
        return make_success(TOOL_NAME, data={"project": project, "files": [], "issues": []})

    issues: list[str] = []
    checked = []
    for path in sorted(docs_dir.glob("*.md")):
        name = path.name
        doc_type = next((t for t in DOC_TYPES if name.startswith(t + "-")), None)
        if doc_type is None:
            continue
        checked.append(name)
        text = path.read_text(encoding="utf-8", errors="replace")
        if not re.search(r"^#\s+\S", text, re.MULTILINE):
            issues.append(f"{name}: missing title (#)")
        template = _template_path(doc_type, vault_root)
        if template is not None:
            required = re.findall(r"^##\s+.+$", template.read_text(encoding="utf-8"), re.MULTILINE)
            for heading in required:
                if heading.strip() not in text:
                    issues.append(f"{name}: missing section {heading.strip()!r}")
        for target in _LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                issues.append(f"{name}: broken local link {target!r}")
    if issues:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "contract", "message": i} for i in issues],
            data={"project": project, "files": checked, "issues": issues},
        )
    return make_success(TOOL_NAME, data={"project": project, "files": checked, "issues": []})