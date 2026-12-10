"""Document-system contract: purpose-first, small active set, no stale routes."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
HISTORY = DOCS / "HISTORY"
ACTIVE = [ROOT / "CLAUDE.md", ROOT / "ARCHITECTURE.md", *sorted(DOCS.glob("*.md"))]
EXPECTED_ACTIVE = {
    ROOT / "CLAUDE.md",
    ROOT / "ARCHITECTURE.md",
    DOCS / "PURPOSE.md",
    DOCS / "NOW.md",
    DOCS / "OPERATIONS.md",
    DOCS / "PROFILES.md",
    DOCS / "DECISIONS.md",
    DOCS / "BACKLOG.md",
}
_DOC_REF = re.compile(r"\bdocs/[A-Za-z0-9_./-]+\.md")

STALE = [
    "docs/THESIS.md",
    "docs/FOCUS.md",
    "docs/STATUS.md",
    "docs/READING_MAP.md",
    "docs/SESSION_CONTRACT.md",
    "docs/SCENARIOS.md",
    "docs/BLUEPRINT.md",
    "docs/WHAT_IT_IS.md",
    "docs/EVOLUTION.md",
    "docs/PERSONAL_USE_SPEC.md",
    "docs/FUTURE_BACKLOG.md",
    "CONVERSATION_RULES.md",
]


def test_default_entry_is_claude_purpose_now() -> None:
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert (DOCS / "PURPOSE.md").is_file()
    assert (DOCS / "NOW.md").is_file()
    assert "docs/PURPOSE.md" in claude
    assert "docs/NOW.md" in claude
    assert "SESSION_HANDOFF" not in claude
    assert "docs/analysis" not in claude
    for key in (
        "serves:", "goal:", "evidence:", "hypothesis:",
        "pass/fail:", "conflict:", "not doing:",
    ):
        assert key in claude, f"CLAUDE.md missing reasoning contract field {key!r}"


def test_active_doc_budget_and_history() -> None:
    # 3 default + 3 reference (ARCHITECTURE/OPERATIONS/PROFILES) + 2 ledgers.
    assert len(ACTIVE) <= 8, [p.name for p in ACTIVE]
    assert set(ACTIVE) == EXPECTED_ACTIVE, {
        "extra": sorted(str(p.relative_to(ROOT)) for p in set(ACTIVE) - EXPECTED_ACTIVE),
        "missing": sorted(str(p.relative_to(ROOT)) for p in EXPECTED_ACTIVE - set(ACTIVE)),
    }
    assert not (DOCS / "analysis").exists()
    assert not (DOCS / "archive").exists()
    assert HISTORY.is_dir()
    assert any(HISTORY.iterdir())


def test_testing_is_archived_not_active() -> None:
    assert not (ROOT / "TESTING.md").exists()
    assert (HISTORY / "TESTING_2026-11-30.md").is_file()


def test_schema_and_skill_doc_refs_exist() -> None:
    """schema 描述与 cc_skills 文档里的 docs/*.md 引用必须存在。"""
    missing: list[str] = []
    files = [
        *sorted((DOCS / "schema").glob("*.yaml")),
        *sorted((ROOT / "cc_skills").rglob("*.md")),
    ]
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for ref in _DOC_REF.findall(text):
            if not (ROOT / ref).is_file():
                missing.append(f"{path.relative_to(ROOT)} -> {ref}")
    assert not missing, "missing doc references:\n" + "\n".join(missing)


def test_no_stale_routes_in_active_docs() -> None:
    for path in ACTIVE:
        text = path.read_text(encoding="utf-8")
        for stale in STALE:
            assert stale not in text, f"{path.name} still references {stale}"


def test_build_path_is_tool_first() -> None:
    for name in ("CLAUDE.md", "ARCHITECTURE.md", "docs/OPERATIONS.md", "docs/PROFILES.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "aiflow build" in text, f"{name} must route build through aiflow build"
    for name in ("CLAUDE.md", "ARCHITECTURE.md", "docs/OPERATIONS.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "build-host.sh" not in text
        assert "state update --recipe" not in text


def test_baseline_is_labeled() -> None:
    now = (DOCS / "NOW.md").read_text(encoding="utf-8")
    assert "scripts/test.sh fast" in now
    for path in ACTIVE:
        text = path.read_text(encoding="utf-8")
        assert "2041 passed" not in text, f"{path.name} has an unlabeled stale baseline"


def test_claude_scopes_small_changes_to_authorized_roots() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "小改动直接做" in text
    assert "公司/未授权项目只返回 patch" in text