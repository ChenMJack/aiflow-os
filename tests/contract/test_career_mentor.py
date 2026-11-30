"""P5-1：Career due / mentor 会话闭环 / 季度复评 / 问题与学习项更新。

位置：tests/contract/test_career_mentor.py
契约：
  1) due 只读，按 as_of 正确区分到期问题/学习项；
  2) mentor open/close：dry-run、重复、feedback 范围、计划陈旧 warning；
  3) review：季度文件 + manifest、重复/force、地图陈旧 warning；
  4) question/learning 更新 + schema；
  5) status 暴露 due/mentor/review 状态；
  6) CLI 路由；只写 vault。
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import yaml

from aiflow.core.schema_lite import validate
from aiflow.tools.career import (
    due, learning_update, mentor_close, mentor_open, question_update, review, status,
)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = yaml.safe_load(
    (ROOT / "docs" / "schema" / "career.schema.yaml").read_text(encoding="utf-8")
)


def _manifest() -> dict:
    return {
        "version": 1,
        "target_role": "tech_lead",
        "competency": [
            {"id": "C1", "area": "linux", "level": 1, "evidence": ["x"]},
        ],
        "learning": [
            {"id": "L1", "topic": "kernel debug", "status": "todo", "review_at": "2026-12-01"},
            {"id": "L2", "topic": "qt", "status": "done", "review_at": "2026-12-01"},
            {"id": "L3", "topic": "arch", "status": "in_progress", "review_at": "2026-12-31"},
        ],
        "reflections": [
            {"id": "R1", "date": "2026-11-27", "task": "T1",
             "path": "reflections/x.md", "summary": "x"},
        ],
        "questions": [
            {"id": "Q1", "question": "why?", "status": "open", "review_at": "2026-12-01"},
            {"id": "Q2", "question": "later?", "status": "open", "review_at": "2026-12-31"},
            {"id": "Q3", "question": "done?", "status": "answered", "review_at": "2026-12-01"},
        ],
        "reviews": [],
        "mentor_sessions": [],
    }


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    career = vault / "personal" / "career"
    career.mkdir(parents=True)
    (career / "career.yaml").write_text(
        yaml.safe_dump(_manifest(), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    (career / "competency-map.md").write_text("# map\n", encoding="utf-8")
    (career / "learning-plan.md").write_text("# plan\n", encoding="utf-8")
    return vault


def _career(vault: Path) -> Path:
    return vault / "personal" / "career"


def _load(vault: Path) -> dict:
    return yaml.safe_load((_career(vault) / "career.yaml").read_text(encoding="utf-8"))


def test_due_is_read_only_and_filters_by_as_of(tmp_path):
    vault = _vault(tmp_path)
    before = (_career(vault) / "career.yaml").read_text(encoding="utf-8")
    r = due(as_of="2026-12-15", vault_root=vault)
    assert r.ok, r.to_dict()
    assert [q["id"] for q in r.data["due_questions"]] == ["Q1"]
    assert [x["id"] for x in r.data["due_learning"]] == ["L1"]
    assert r.data["quarter"] == "2026-Q4"
    assert r.data["quarter_review_due"] is True
    assert (_career(vault) / "career.yaml").read_text(encoding="utf-8") == before


def test_mentor_open_dry_run_then_write_and_duplicate(tmp_path):
    vault = _vault(tmp_path)
    dry = mentor_open(date_str="2026-12-15", vault_root=vault)
    assert dry.ok and dry.data["dry_run"] is True
    assert not (_career(vault) / "mentor" / "2026-12-15" / "packet.md").exists()

    written = mentor_open(date_str="2026-12-15", vault_root=vault, yes=True)
    assert written.ok, written.to_dict()
    packet = _career(vault) / "mentor" / "2026-12-15" / "packet.md"
    assert packet.is_file()
    text = packet.read_text(encoding="utf-8")
    assert "Q1" in text and "L1" in text and "T1" in text
    manifest = _load(vault)
    assert validate(manifest, SCHEMA) == []
    assert manifest["mentor_sessions"][0]["status"] == "open"

    dup = mentor_open(date_str="2026-12-15", vault_root=vault, yes=True)
    assert not dup.ok
    forced = mentor_open(date_str="2026-12-15", vault_root=vault, force=True, yes=True)
    assert forced.ok


def test_mentor_close_requires_feedback_in_session_and_warns_stale_plan(tmp_path):
    vault = _vault(tmp_path)
    career = _career(vault)
    assert mentor_open(date_str="2026-12-15", vault_root=vault, yes=True).ok
    session_dir = career / "mentor" / "2026-12-15"
    feedback = session_dir / "feedback.md"
    feedback.write_text("# feedback\n", encoding="utf-8")
    # 计划 mtime 早于会话日期 → warning
    old = 1_700_000_000
    os.utime(career / "learning-plan.md", (old, old))

    outside = tmp_path / "outside.md"
    outside.write_text("x", encoding="utf-8")
    denied = mentor_close(
        date_str="2026-12-15", feedback=str(outside), vault_root=vault, yes=True,
    )
    assert not denied.ok

    missing = mentor_close(
        date_str="2026-12-15", feedback=str(session_dir / "nope.md"),
        vault_root=vault, yes=True,
    )
    assert not missing.ok

    closed = mentor_close(
        date_str="2026-12-15", feedback=str(feedback), summary="done",
        vault_root=vault, yes=True,
    )
    assert closed.ok, closed.to_dict()
    assert any("learning-plan" in w for w in closed.warnings)
    manifest = _load(vault)
    assert validate(manifest, SCHEMA) == []
    assert manifest["mentor_sessions"][0]["status"] == "closed"
    assert manifest["mentor_sessions"][0]["feedback"].endswith("feedback.md")


def test_review_writes_quarter_and_manifest(tmp_path):
    vault = _vault(tmp_path)
    career = _career(vault)
    old = 1_700_000_000
    os.utime(career / "competency-map.md", (old, old))
    os.utime(career / "learning-plan.md", (old, old))

    dry = review(quarter="2026-Q4", vault_root=vault)
    assert dry.ok and dry.data["dry_run"] is True
    assert not (career / "reviews" / "2026-Q4.md").exists()
    assert any("competency-map" in w for w in dry.warnings)

    written = review(quarter="2026-Q4", summary="Q4", vault_root=vault, yes=True)
    assert written.ok, written.to_dict()
    path = career / "reviews" / "2026-Q4.md"
    assert path.is_file()
    assert "2026-Q4" in path.read_text(encoding="utf-8")
    manifest = _load(vault)
    assert validate(manifest, SCHEMA) == []
    assert manifest["reviews"][0]["quarter"] == "2026-Q4"

    dup = review(quarter="2026-Q4", vault_root=vault, yes=True)
    assert not dup.ok
    forced = review(quarter="2026-Q4", summary="Q4b", force=True, vault_root=vault, yes=True)
    assert forced.ok


def test_question_and_learning_updates(tmp_path):
    vault = _vault(tmp_path)
    q = question_update("Q1", "answered", note="because", vault_root=vault, yes=True)
    assert q.ok, q.to_dict()
    assert (_career(vault) / "questions" / "Q1.md").is_file()
    manifest = _load(vault)
    assert next(x for x in manifest["questions"] if x["id"] == "Q1")["status"] == "answered"
    assert validate(manifest, SCHEMA) == []

    assert not question_update("Q404", "answered", vault_root=vault, yes=True).ok
    assert not question_update("Q2", "bad", vault_root=vault, yes=True).ok

    l = learning_update("L1", "done", vault_root=vault, yes=True)
    assert l.ok, l.to_dict()
    assert next(x for x in _load(vault)["learning"] if x["id"] == "L1")["status"] == "done"

    new = learning_update(
        "L9", "todo", topic="new topic", review_at="2026-12-20",
        vault_root=vault, yes=True,
    )
    assert new.ok, new.to_dict()
    assert validate(_load(vault), SCHEMA) == []
    assert not learning_update("L10", "bad", topic="x", vault_root=vault, yes=True).ok
    assert not learning_update("L11", "todo", vault_root=vault, yes=True).ok


def test_status_exposes_due_and_mentor_counts(tmp_path):
    vault = _vault(tmp_path)
    assert mentor_open(date_str="2026-12-15", vault_root=vault, yes=True).ok
    r = status(vault_root=vault)
    assert r.ok
    assert r.data["mentor_sessions"] == 1
    assert r.data["mentor_open"] == 1
    assert "due_questions" in r.data
    assert "quarter_review_due" in r.data


def test_cli_routes_career_due_and_mentor(tmp_path, capsys):
    from aiflow.cli import main
    vault = _vault(tmp_path)

    rc = main(["career", "due", "--as-of", "2026-12-15", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["quarter"] == "2026-Q4"

    rc = main([
        "career", "mentor", "open", "--date", "2026-12-15",
        "--vault-root", str(vault), "--yes",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["written"] is True