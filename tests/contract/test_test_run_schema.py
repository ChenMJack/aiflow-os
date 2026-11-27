"""P3-1 契约：test-run.json schema 与 failed==0 门。

位置：tests/contract/test_test_run_schema.py
契约：
  1) docs/schema/test-run.schema.yaml 是 test-run.json 的机器契约；
  2) 缺字段/非法 status/负计数拒绝；
  3) validate_test_run 要求文件存在且 summary.failed == 0。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from aiflow.core.handoff_gate import validate_test_run
from aiflow.core.schema_lite import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = yaml.safe_load(
    (ROOT / "docs" / "schema" / "test-run.schema.yaml").read_text(encoding="utf-8")
)


def _valid() -> dict:
    return {
        "version": 1,
        "task_id": "T-20261127-001",
        "plan": "test-plan.md",
        "cases": [{"id": "T1", "status": "pass", "evidence": ["cmd"]}],
        "summary": {"total": 1, "passed": 1, "failed": 0, "skipped": 0},
    }


def test_schema_required():
    assert SCHEMA["additionalProperties"] is False
    assert set(SCHEMA["required"]) == {"version", "task_id", "plan", "cases", "summary"}


def test_valid_passes():
    assert validate(_valid(), SCHEMA) == []


def test_missing_summary_field_rejected():
    data = _valid()
    del data["summary"]["failed"]
    assert validate(data, SCHEMA) != []


def test_bad_case_status_rejected():
    data = _valid()
    data["cases"][0]["status"] = "ok"
    assert validate(data, SCHEMA) != []


def test_negative_counts_rejected():
    data = _valid()
    data["summary"]["failed"] = -1
    assert validate(data, SCHEMA) != []


def test_validate_test_run_missing_file(tmp_path):
    assert validate_test_run(tmp_path / "test-run.json") != []


def test_validate_test_run_requires_zero_failed(tmp_path):
    path = tmp_path / "test-run.json"
    data = _valid()
    data["summary"] = {"total": 1, "passed": 0, "failed": 1, "skipped": 0}
    path.write_text(json.dumps(data), encoding="utf-8")
    errors = validate_test_run(path)
    assert any("summary.failed must be 0" in e for e in errors)

    data["summary"] = {"total": 1, "passed": 1, "failed": 0, "skipped": 0}
    path.write_text(json.dumps(data), encoding="utf-8")
    assert validate_test_run(path) == []