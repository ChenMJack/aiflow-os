"""V-13 契约：Career manifest 与布局（Phase 2 P2-4）。

位置：tests/contract/test_career_schema.py
契约：
  1) docs/schema/career.schema.yaml 是 vault/personal/career/career.yaml 的机器契约；
  2) competency level 0-4、learning status、日期格式、必需字段；
  3) reflections 的 path 必须存在；
  4) competency-map/learning-plan/architecture/management 布局存在。
vault 为 gitignored 本地资产；CI 无 vault 时跳过实例校验。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from aiflow.core.schema_lite import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "career.schema.yaml"
CAREER_DIR = ROOT / "vault" / "personal" / "career"


def _schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _valid() -> dict:
    return {
        "version": 1,
        "target_role": "tech_lead",
        "competency": [
            {"id": "C1", "area": "linux", "level": 2, "evidence": ["reflection"]}
        ],
        "learning": [
            {"id": "L1", "topic": "kernel debug", "status": "todo", "review_at": "2026-12-04"}
        ],
        "reflections": [
            {"id": "R1", "date": "2026-11-27", "task": "T1",
             "path": "reflections/x.md", "summary": "x"}
        ],
        "questions": [
            {"id": "Q1", "question": "x?", "status": "open", "review_at": "2026-12-04"}
        ],
    }


def _errors(data: dict) -> list[str]:
    return validate(data, _schema())


def test_schema_required_fields():
    schema = _schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "version", "target_role", "competency", "learning", "reflections", "questions"
    }


def test_valid_manifest_passes():
    assert _errors(_valid()) == []


def test_missing_version_rejected():
    data = _valid()
    del data["version"]
    assert _errors(data) != []


def test_competency_level_bounded():
    data = _valid()
    data["competency"][0]["level"] = 5
    assert _errors(data) != []


def test_learning_status_enum():
    data = _valid()
    data["learning"][0]["status"] = "almost"
    assert _errors(data) != []


def test_dates_are_date_only():
    data = _valid()
    data["learning"][0]["review_at"] = "04/12/2026"
    assert _errors(data) != []


def test_career_manifest_validates_if_present():
    path = CAREER_DIR / "career.yaml"
    if not path.is_file():
        pytest.skip("vault/personal/career 尚未创建")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert _errors(data) == []


def test_reflection_paths_exist_if_present():
    path = CAREER_DIR / "career.yaml"
    if not path.is_file():
        pytest.skip("vault/personal/career 尚未创建")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for item in data.get("reflections", []):
        assert (CAREER_DIR / item["path"]).is_file(), f"缺少复盘文件: {item['path']}"


def test_career_layout_if_present():
    if not CAREER_DIR.is_dir():
        pytest.skip("vault/personal/career 尚未创建")
    for rel in (
        "competency-map.md",
        "learning-plan.md",
        "architecture/README.md",
        "management/README.md",
        "reflections/README.md",
        "questions/README.md",
    ):
        assert (CAREER_DIR / rel).is_file(), f"缺少 {rel}"