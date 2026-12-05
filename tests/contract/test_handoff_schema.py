"""V-4 契约：handoff frontmatter 与文件级质量门。

位置：tests/contract/test_handoff_schema.py
契约：
  1) docs/schema/handoff.schema.yaml 是 handoff frontmatter 的唯一机器契约；
  2) 没有 frontmatter 的文件不算交接；
  3) 缺字段/非法 status/confidence/created_at/未知字段必须拒绝；
  4) 文件级质量门（VAULT §3.3）：
     - 进入 development：requirement.md(status=approved) + summary.md；
     - 进入 review：impact.md + diff.patch + code-notes.md + verify.md(build_ok=true)；
     - 进入 git：review.md(status=approved) + summary.md；
     缺文件或状态不对 -> 拒绝进入下一 stage。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from aiflow.core.handoff_gate import check_gate as core_check_gate
from aiflow.core.handoff_gate import read_frontmatter
from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "handoff.schema.yaml"
STATE_SCHEMA_PATH = ROOT / "docs" / "schema" / "state.schema.yaml"


def _load_schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _known_roles() -> set[str]:
    state_schema = yaml.safe_load(STATE_SCHEMA_PATH.read_text(encoding="utf-8"))
    return set(state_schema["properties"]["role"]["enum"]) | {"conductor"}


def _valid_fm() -> dict:
    return {
        "task_id": "T-20261127-001",
        "author_role": "developer",
        "created_at": "2026-11-27T14:10:00+08:00",
        "status": "ready_for_review",
        "evidence_refs": ["diff.patch", "evidence/build.log"],
        "confidence": "verified",
    }


def _errors(fm: dict) -> list[str]:
    errors = validate(fm, _load_schema())
    if fm.get("author_role") not in _known_roles():
        errors.append(f"unknown author_role {fm.get('author_role')!r}")
    return errors


def _write(path: Path, fm: dict, body: str = "body\n") -> None:
    path.write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body,
        encoding="utf-8",
    )


def _read_fm(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end == -1:
        return None
    return yaml.safe_load(text[4:end])


def check_gate(handoff_dir: Path, next_stage: str) -> list[str]:
    """文件级质量门：返回错误列表，空表示允许进入 next_stage。"""
    errors: list[str] = []

    def need(name: str, frontmatter: bool = True) -> dict | None:
        path = handoff_dir / name
        if not path.is_file():
            errors.append(f"missing {name}")
            return None
        if not frontmatter:
            return {}
        fm = _read_fm(path)
        if fm is None:
            errors.append(f"{name}: missing frontmatter")
        return fm

    if next_stage == "development":
        fm = need("requirement.md")
        need("summary.md")
        if fm is not None and fm.get("status") != "approved":
            errors.append("requirement.md status must be approved")
        if fm is not None and not fm.get("evidence_refs"):
            errors.append("requirement.md evidence_refs must be non-empty")
    elif next_stage == "review":
        need("impact.md")
        need("diff.patch", frontmatter=False)
        need("code-notes.md")
        verify = need("verify.md")
        if verify is not None and verify.get("build_ok") is not True:
            errors.append("verify.md build_ok must be true")
    elif next_stage == "git":
        fm = need("review.md")
        need("summary.md")
        if fm is not None and fm.get("status") != "approved":
            errors.append("review.md status must be approved")
    else:
        errors.append(f"unknown next_stage {next_stage!r}")

    return errors


# --- schema -----------------------------------------------------------------

def test_schema_declares_required_fields():
    schema = _load_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "task_id", "author_role", "created_at", "status", "evidence_refs", "confidence"
    }


def test_valid_frontmatter_passes():
    assert _errors(_valid_fm()) == []


@pytest.mark.parametrize("field", ["task_id", "author_role", "created_at", "status", "confidence"])
def test_missing_field_rejected(field):
    fm = _valid_fm()
    del fm[field]
    assert _errors(fm) != []


def test_bad_status_rejected():
    fm = _valid_fm()
    fm["status"] = "almost_done"
    assert _errors(fm) != []


def test_bad_confidence_rejected():
    fm = _valid_fm()
    fm["confidence"] = "high"
    assert _errors(fm) != []


def test_bad_created_at_rejected():
    fm = _valid_fm()
    fm["created_at"] = "2026-11-27 14:10"
    assert _errors(fm) != []


def test_bad_task_id_rejected():
    fm = _valid_fm()
    fm["task_id"] = "task-1"
    assert _errors(fm) != []


def test_unknown_author_role_rejected():
    fm = _valid_fm()
    fm["author_role"] = "robot"
    assert any("author_role" in e for e in _errors(fm))


def test_unknown_field_rejected():
    fm = _valid_fm()
    fm["notes"] = "extra"
    assert _errors(fm) != []


def test_core_gate_accepts_yaml_parsed_datetime():
    from aiflow.core.handoff_gate import validate_frontmatter
    from datetime import datetime

    fm = _valid_fm()
    fm["created_at"] = datetime.fromisoformat("2026-11-27T14:10:00+08:00")
    assert validate_frontmatter(fm) == []


def test_core_gate_rejects_naive_datetime():
    from aiflow.core.handoff_gate import validate_frontmatter
    from datetime import datetime

    fm = _valid_fm()
    fm["created_at"] = datetime.fromisoformat("2026-11-27T14:10:00")
    assert validate_frontmatter(fm) != []


def test_file_without_frontmatter_is_not_a_handoff(tmp_path):
    path = tmp_path / "requirement.md"
    path.write_text("# no frontmatter\n", encoding="utf-8")
    assert _read_fm(path) is None


# --- quality gates ----------------------------------------------------------

def _requirement_ready(tmp_path: Path) -> Path:
    _write(tmp_path / "requirement.md", {
        **_valid_fm(), "author_role": "requirement", "status": "approved",
        "confidence": "verified",
    })
    _write(tmp_path / "summary.md", {
        **_valid_fm(), "author_role": "requirement", "status": "approved",
        "confidence": "verified",
    })
    return tmp_path


def _development_ready(tmp_path: Path) -> Path:
    _write(tmp_path / "impact.md", {
        **_valid_fm(), "author_role": "developer", "status": "ready_for_review",
    })
    (tmp_path / "diff.patch").write_text("--- a\n+++ b\n", encoding="utf-8")
    _write(tmp_path / "code-notes.md", {
        **_valid_fm(), "author_role": "developer", "status": "ready_for_review",
    })
    _write(tmp_path / "verify.md", {
        **_valid_fm(), "author_role": "conductor", "status": "verified",
        "confidence": "verified", "build_ok": True,
    })
    return tmp_path


def test_gate_to_development_passes(tmp_path):
    assert check_gate(_requirement_ready(tmp_path), "development") == []


def test_gate_to_development_requires_summary(tmp_path):
    d = _requirement_ready(tmp_path)
    (d / "summary.md").unlink()
    assert "missing summary.md" in check_gate(d, "development")


def test_gate_to_development_requires_approved_requirement(tmp_path):
    d = _requirement_ready(tmp_path)
    _write(d / "requirement.md", {
        **_valid_fm(), "author_role": "requirement", "status": "draft",
    })
    assert any("approved" in e for e in check_gate(d, "development"))


def test_core_gate_matches_contract_gate(tmp_path):
    """CLI 与测试共用质量门；独立实现对比，防漂移。"""
    d = _development_ready(tmp_path)
    assert bool(core_check_gate(d, "review")) == bool(check_gate(d, "review"))
    assert core_check_gate(d, "review") == []
    (d / "diff.patch").unlink()
    assert bool(core_check_gate(d, "review")) == bool(check_gate(d, "review"))
    assert core_check_gate(d, "review") != []


def test_core_gate_development_matches(tmp_path):
    d = _requirement_ready(tmp_path)
    assert bool(core_check_gate(d, "development")) == bool(check_gate(d, "development"))
    assert core_check_gate(d, "development") == []
    (d / "requirement.md").unlink()
    assert bool(core_check_gate(d, "development")) == bool(check_gate(d, "development"))
    assert core_check_gate(d, "development") != []


def test_gate_to_review_passes(tmp_path):
    assert check_gate(_development_ready(tmp_path), "review") == []


@pytest.mark.parametrize("name", ["impact.md", "diff.patch", "code-notes.md", "verify.md"])
def test_gate_to_review_requires_each_file(tmp_path, name):
    d = _development_ready(tmp_path)
    (d / name).unlink()
    assert f"missing {name}" in check_gate(d, "review")


def test_gate_to_review_requires_build_ok(tmp_path):
    d = _development_ready(tmp_path)
    _write(d / "verify.md", {
        **_valid_fm(), "author_role": "conductor", "status": "verified",
        "confidence": "verified", "build_ok": False,
    })
    assert any("build_ok" in e for e in check_gate(d, "review"))


def test_gate_to_git_passes(tmp_path):
    _write(tmp_path / "review.md", {
        **_valid_fm(), "author_role": "reviewer", "status": "approved",
        "confidence": "verified",
    })
    _write(tmp_path / "summary.md", {
        **_valid_fm(), "author_role": "conductor", "status": "done",
        "confidence": "verified",
    })
    assert check_gate(tmp_path, "git") == []


def test_gate_to_git_requires_approval(tmp_path):
    _write(tmp_path / "review.md", {
        **_valid_fm(), "author_role": "reviewer", "status": "changes_requested",
    })
    _write(tmp_path / "summary.md", {
        **_valid_fm(), "author_role": "conductor", "status": "done",
    })
    assert any("approved" in e for e in check_gate(tmp_path, "git"))


def test_gate_rejects_unknown_stage(tmp_path):
    assert any("unknown next_stage" in e for e in check_gate(tmp_path, "deliver"))


def test_read_frontmatter_keeps_unquoted_colon_values_as_strings(tmp_path):
    """frontmatter 里的普通值/列表项含 ': ' 时不能变成嵌套 dict。"""
    p = tmp_path / "rules.md"
    p.write_text(
        "---\n"
        "task_id: T-20261205-001\n"
        "author_role: project-analyst\n"
        "created_at: '2026-12-05T16:27:28+08:00'\n"
        "status: ready_for_review\n"
        "evidence_refs:\n"
        "- find/README scan: no README, no docs/\n"
        "- D8007.pro:1585-1615\n"
        "summary: 处理: 细节\n"
        "confidence: verified\n"
        "---\n"
        "body\n",
        encoding="utf-8",
    )
    fm = read_frontmatter(p)
    assert fm is not None
    assert fm["evidence_refs"] == [
        "find/README scan: no README, no docs/",
        "D8007.pro:1585-1615",
    ]
    assert fm["summary"] == "处理: 细节"