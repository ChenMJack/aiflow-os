"""P3-4 契约：career status/reflect（任务后复盘闭环）。

位置：tests/contract/test_career_cli.py
契约：
  1) status 在无 career.yaml 时返回默认空清单；
  2) reflect 默认 dry-run 不落盘；
  3) --yes 写 reflections/<date>-<task>.md 并更新 career.yaml（schema 通过）；
  4) question 追加 open + review_at；
  5) 空 task/title/summary 拒绝；
  6) CLI status/reflect 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core.schema_lite import validate
from aiflow.tools.career import reflect, status

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = yaml.safe_load(
    (ROOT / "docs" / "schema" / "career.schema.yaml").read_text(encoding="utf-8")
)


def _reflect(vault: Path, **kwargs):
    base = dict(
        task="T-20261127-004",
        title="--version",
        summary="added version probe",
        teach_backs=["argc strictness"],
        architecture="early return before Qt",
        cross_industry="CLI versioning",
        questions=["should usage list no-arg mode?"],
        vault_root=vault,
        yes=True,
    )
    base.update(kwargs)
    return reflect(**base)


def test_status_default_when_missing(tmp_path):
    r = status(vault_root=tmp_path / "vault")
    assert r.ok
    assert r.data["target_role"] == "tech_lead"
    assert r.data["reflections"] == 0
    assert r.data["open_questions"] == []


def test_reflect_dry_run_writes_nothing(tmp_path):
    vault = tmp_path / "vault"
    r = _reflect(vault, yes=False)
    assert r.ok and r.data["dry_run"] is True
    assert "content_preview" in r.data
    assert not (vault / "personal" / "career" / "career.yaml").exists()


def test_reflect_writes_reflection_and_manifest(tmp_path):
    vault = tmp_path / "vault"
    r = _reflect(vault)
    assert r.ok, r.to_dict()
    path = Path(r.data["reflection"])
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    for needle in ("T-20261127-004", "added version probe", "argc strictness",
                   "early return before Qt", "CLI versioning"):
        assert needle in text

    manifest = yaml.safe_load(
        (vault / "personal" / "career" / "career.yaml").read_text(encoding="utf-8")
    )
    assert validate(manifest, SCHEMA) == []
    assert manifest["reflections"][0]["task"] == "T-20261127-004"
    assert manifest["questions"][0]["status"] == "open"
    assert manifest["questions"][0]["review_at"]
    assert (vault / "personal" / "career" / manifest["reflections"][0]["path"]).is_file()


def test_reflect_appends_multiple(tmp_path):
    vault = tmp_path / "vault"
    assert _reflect(vault, task="T-1", title="one", questions=[]).ok
    assert _reflect(vault, task="T-2", title="two", questions=[]).ok
    manifest = yaml.safe_load(
        (vault / "personal" / "career" / "career.yaml").read_text(encoding="utf-8")
    )
    assert len(manifest["reflections"]) == 2


def test_reflect_rejects_empty_fields(tmp_path):
    assert not _reflect(tmp_path / "vault", summary="  ").ok
    assert not _reflect(tmp_path / "vault", title="").ok


def test_status_after_reflect(tmp_path):
    vault = tmp_path / "vault"
    assert _reflect(vault).ok
    r = status(vault_root=vault)
    assert r.ok
    assert r.data["reflections"] == 1
    assert len(r.data["open_questions"]) == 1
    assert r.data["next_review_at"]


def test_cli_career_status_and_reflect(tmp_path, capsys):
    from aiflow.cli import main
    vault = tmp_path / "vault"

    rc = main(["career", "status", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["reflections"] == 0

    rc = main([
        "career", "reflect", "--task", "T-9", "--title", "t", "--summary", "s",
        "--teach-back", "tb", "--question", "q?", "--vault-root", str(vault), "--yes",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["written"] is True
    assert (vault / "personal" / "career" / "career.yaml").is_file()