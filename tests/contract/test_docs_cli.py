"""P3-9 契约：aiflow docs new/lint。

位置：tests/contract/test_docs_cli.py
契约：
  1) new 默认 dry-run 不落盘；--yes 从模板生成 docs/<type>-<slug>.md；
  2) 未知类型/空标题拒绝；
  3) lint 检查标题/必需章节/本地链接；
  4) CLI new/lint 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.tools.docs import lint_docs, new_doc
from aiflow.tools.project import attach_project

_TEMPLATES = {
    "requirement.md": (
        "# Requirement — <title>\n\n## Goal\n\n## Scope\n\n"
        "## Acceptance criteria\n\n## Open questions\n"
    ),
    "design.md": (
        "# Design — <title>\n\n## Context\n\n## Boundaries\n\n"
        "## Options & tradeoffs\n\n## Decision\n\n## Risks & rollback\n"
    ),
    "decision.md": (
        "# Decision — <title>\n\n## Context\n\n## Decision\n\n"
        "## Alternatives\n\n## Consequences\n\n## Review\n"
    ),
}


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    templates = vault / "templates"
    templates.mkdir(parents=True, exist_ok=True)
    for filename, text in _TEMPLATES.items():
        (templates / filename).write_text(text, encoding="utf-8")
    return vault, vault / "projects" / name


def test_new_dry_run_writes_nothing(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = new_doc("proj", "requirement", "Add JSON", task="T-1", vault_root=vault, yes=False)
    assert r.ok and r.data["dry_run"] is True
    assert "content_preview" in r.data
    assert not list((project_dir / "docs").glob("requirement-*.md"))


def test_new_writes_doc_from_template(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = new_doc("proj", "design", "Parser design", task="T-1", vault_root=vault, yes=True)
    assert r.ok, r.to_dict()
    path = Path(r.data["path"])
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "# Design — Parser design" in text
    assert "task: T-1" in text
    assert "## Context" in text  # from design template


def test_new_rejects_invalid(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    assert not new_doc("proj", "bogus", "x", vault_root=vault).ok
    assert not new_doc("proj", "requirement", "  ", vault_root=vault).ok
    assert not new_doc("ghost", "requirement", "x", vault_root=vault).ok


def test_lint_passes_generated_docs(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    assert new_doc("proj", "requirement", "R1", vault_root=vault, yes=True).ok
    r = lint_docs("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["files"]


def test_lint_flags_missing_section_and_link(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert new_doc("proj", "requirement", "R1", vault_root=vault, yes=True).ok
    path = next((project_dir / "docs").glob("requirement-*.md"))
    text = path.read_text(encoding="utf-8")
    text = text.replace("## Acceptance criteria", "## Acceptance")
    text += "\n[bad](missing-file.md)\n"
    path.write_text(text, encoding="utf-8")
    r = lint_docs("proj", vault_root=vault)
    assert not r.ok
    assert any("Acceptance criteria" in i for i in r.data["issues"])
    assert any("broken local link" in i for i in r.data["issues"])


def test_cli_docs_new_and_lint(tmp_path, capsys):
    from aiflow.cli import main
    vault, project_dir = _setup(tmp_path)

    rc = main(["docs", "new", "--project", "proj", "--type", "decision",
               "--title", "D1", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["dry_run"] is True
    assert not list((project_dir / "docs").glob("decision-*.md"))

    rc = main(["docs", "new", "--project", "proj", "--type", "decision",
               "--title", "D1", "--vault-root", str(vault), "--yes"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["written"] is True

    rc = main(["docs", "lint", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True