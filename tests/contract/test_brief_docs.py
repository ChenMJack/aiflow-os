"""brief 应把 README/docs 作为 onboarding 第一手材料登记（只读路径）。"""
from __future__ import annotations

from pathlib import Path

from aiflow.tools.brief import brief, render_brief


def test_brief_lists_pdf_datasheets(tmp_path):
    root = tmp_path / "proj"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "hc32l110.pdf").write_bytes(b"%PDF-1.4\n")

    r = brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    assert "docs/hc32l110.pdf" in r.data["datasheets"]
    rendered = render_brief(r.data)
    assert "## Datasheets (optional RAG)" in rendered
    assert "index: missing" in rendered


def test_brief_lists_readme_and_docs(tmp_path):
    root = tmp_path / "proj"
    (root / "docs").mkdir(parents=True)
    (root / "README.md").write_text("# demo\n", encoding="utf-8")
    (root / "docs" / "architecture.md").write_text("# arch\n", encoding="utf-8")

    r = brief(project_dir=str(root))
    assert r.ok, r.to_dict()
    docs = r.data["project_docs"]
    assert "README.md" in docs
    assert "docs/architecture.md" in docs
    rendered = render_brief(r.data)
    assert "## Project docs" in rendered
    assert "docs/architecture.md" in rendered
