"""P3-11 契约：独立评估 label 隔离 + coverage 审计。

位置：tests/contract/test_role_eval_labels.py
契约：
  1) baseline 与 independent label 写不同文件，互不覆盖；
  2) summarize 按 label 读取；
  3) coverage 报告每角色 expected/scored/missing；
  4) 非法 label 拒绝；CLI coverage 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

from aiflow.tools.role_eval import coverage, record_score, summarize


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    evals = vault / "roles" / "test-role" / "evals"
    evals.mkdir(parents=True)
    (evals / "scenarios.md").write_text(
        "# Scenarios\n\n## R1 — one\n\n## R2 — two\n", encoding="utf-8",
    )
    return vault


def _scores(value: int = 2) -> dict:
    return {
        "reads_context": value,
        "evidence": value,
        "missed_risks": value,
        "overreach": value,
        "actionable": value,
        "questions": value,
    }


def test_labels_are_isolated(tmp_path):
    vault = _vault(tmp_path)
    baseline = record_score("test-role", "R1", _scores(1), vault_root=vault)
    independent = record_score(
        "test-role", "R1", _scores(2), vault_root=vault, label="independent-2026-11-28",
    )
    assert baseline.ok and independent.ok

    assert (vault / "roles" / "test-role" / "evals" / "scores.jsonl").is_file()
    assert (vault / "roles" / "test-role" / "evals" / "independent-2026-11-28" / "scores.jsonl").is_file()

    base_summary = summarize("test-role", vault_root=vault)
    indep_summary = summarize("test-role", vault_root=vault, label="independent-2026-11-28")
    assert base_summary.data["total_avg"] == 6.0
    assert indep_summary.data["total_avg"] == 12.0


def test_coverage_reports_missing(tmp_path):
    vault = _vault(tmp_path)
    record_score("test-role", "R1", _scores(), vault_root=vault)

    base = coverage(vault_root=vault)
    assert base.ok
    role = base.data["roles"][0]
    assert role["expected"] == 2
    assert role["scored"] == 1
    assert role["missing"] == ["R2"]
    assert base.data["totals"]["missing"] == 1

    record_score("test-role", "R2", _scores(), vault_root=vault,
                 label="independent-2026-11-28")
    indep = coverage(vault_root=vault, label="independent-2026-11-28")
    role = indep.data["roles"][0]
    assert role["missing"] == ["R1"]


def test_invalid_label_rejected(tmp_path):
    vault = _vault(tmp_path)
    result = record_score("test-role", "R1", _scores(), vault_root=vault, label="../evil")
    assert not result.ok
    assert "invalid label" in result.errors[0].message


def test_cli_coverage(tmp_path, capsys):
    from aiflow.cli import main

    vault = _vault(tmp_path)
    record_score("test-role", "R1", _scores(), vault_root=vault)
    rc = main(["role", "eval", "coverage", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["totals"]["expected"] == 2
    assert payload["data"]["totals"]["missing"] == 1