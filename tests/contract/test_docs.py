"""Document-system contract: purpose-first, small active set, no stale routes."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from aiflow.core.vault_schema import FAMILIES, ROLES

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

def _ops_section(title: str, next_title: str) -> str:
    text = (DOCS / "OPERATIONS.md").read_text(encoding="utf-8")
    start = text.index(title)
    end = text.index(next_title, start)
    return text[start:end]


def test_architecture_has_concept_model() -> None:
    text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "关系图" in text
    terms = (
        "role", "playbook", "stage", "conductor", "hat", "agent", "chain",
        "packet", "handoff", "artifact", "delta", "lean_escape",
        "user_gate", "evidence_id",
    )
    missing = [term for term in terms if f"**{term}**" not in text]
    assert not missing, f"ARCHITECTURE concept model missing terms: {missing}"


def test_enforcement_matrix_has_status_columns() -> None:
    text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    for header in ("不变量", "代码", "测试", "文档/自律", "状态", "证据"):
        assert header in text, f"enforcement matrix missing column {header}"
    for status in ("[Current]", "[Partial]", "[Target]"):
        assert status in text, f"enforcement matrix missing status {status}"


def test_operations_has_reasoning_sections() -> None:
    ops = (DOCS / "OPERATIONS.md").read_text(encoding="utf-8")
    assert "选路 rubric" in ops
    assert "接手自检" in ops
    assert "新增/修改角色" in ops
    assert "新增/修改剧本" in ops
    with open(DOCS / "PROFILES.md", encoding="utf-8") as f:
        profiles = f.read()
    assert "新增 adapter" in profiles


def test_claude_handoff_protocol() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "接手 6 问" in text
    for level in ("direction", "contract", "implementation", "experiment"):
        assert level in text, f"CLAUDE change classes missing {level}"
    assert "Current" in text and "Target" in text


def test_playbook_family_gap_is_explicit() -> None:
    playbooks = sorted((ROOT / "vault_seed" / "playbooks").glob("*.yaml"))
    families = {
        str((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("family") or "")
        for p in playbooks
    }
    backlog = (DOCS / "BACKLOG.md").read_text(encoding="utf-8")
    missing = [
        family for family in FAMILIES
        if family not in families and f"family: {family}" not in backlog
    ]
    assert not missing, f"families without playbook or BACKLOG trigger: {missing}"


def test_roles_documented_in_operations() -> None:
    section = _ops_section("### 3.3 角色目录", "### 3.4 剧本目录")
    missing = [role for role in ROLES if f"`{role}`" not in section]
    assert not missing, f"roles missing from OPERATIONS catalog: {missing}"


def test_playbooks_documented_in_operations() -> None:
    section = _ops_section("### 3.4 剧本目录", "### 3.5 user_gates")
    names = [
        p.stem for p in sorted((ROOT / "vault_seed" / "playbooks").glob("*.yaml"))
    ]
    missing = [name for name in names if f"`{name}`" not in section]
    assert not missing, f"playbooks missing from OPERATIONS catalog: {missing}"


def test_user_gates_are_labeled_partial() -> None:
    text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "user_gate" in text
    assert ("未消费" in text) or ("手动执行" in text) or ("`[Partial]`" in text)


def test_now_has_no_stale_phase7_snapshot() -> None:
    """NOW must not retain pre-Phase-7 claims after the code moved on."""
    now = (DOCS / "NOW.md").read_text(encoding="utf-8")
    stale = (
        "1923 passed",
        "未被运行时消费",
        "packet 不含 SKILL",
        "回 C2–C5",
        "bootstrap project-analyst hat 冲突",
    )
    found = [item for item in stale if item in now]
    assert not found, f"NOW.md has stale claims: {found}"


def test_architecture_chain_is_not_target() -> None:
    text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "chain（Target）" not in text
    assert "chain（`[Target]`）" not in text
    assert "已从 `EXECUTIONS` 删除" in text


def test_conductor_skill_matches_lifecycle_current() -> None:
    """cc_skills is not in ACTIVE, so guard its lifecycle/hat claims explicitly."""
    text = (ROOT / "cc_skills" / "conductor" / "SKILL.md").read_text(encoding="utf-8")
    assert "所有 worker stage" in text
    assert "后者是 `[Target]`" not in text
    assert "不直接改业务代码" not in text


def test_task_ownership_gate_is_documented() -> None:
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "任务归属门" in claude
    assert "不拿真实项目当合成测试" in claude
    ops = (DOCS / "OPERATIONS.md").read_text(encoding="utf-8")
    assert "A. 开发 aiflow" in ops and "B. 用户项目工作" in ops
    arch = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "项目工作冒充 aiflow 验证" in arch
    skill = (ROOT / "cc_skills" / "conductor" / "SKILL.md").read_text(encoding="utf-8")
    assert "任务归属门" in skill
