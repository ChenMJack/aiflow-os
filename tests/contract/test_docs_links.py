"""文档链接契约：活跃文档的相对 Markdown 链接必须指向存在的文件。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_docs_links.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_docs_links_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_active_docs_have_no_broken_links():
    checker = _load()
    broken = checker.broken_links(checker.iter_docs(ROOT))
    assert broken == [], "\n".join(
        f"{path}:{line}: {target}" for path, line, target in broken
    )


def test_detects_broken_relative_link(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "a.md").write_text("[missing](nope.md)\n", encoding="utf-8")
    checker = _load()
    broken = checker.broken_links(checker.iter_docs(tmp_path))
    assert len(broken) == 1
    assert broken[0][2] == "nope.md"


def test_skips_external_and_anchor_links(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "a.md").write_text(
        "[web](https://example.com) [anchor](#section)\n", encoding="utf-8"
    )
    checker = _load()
    assert checker.broken_links(checker.iter_docs(tmp_path)) == []