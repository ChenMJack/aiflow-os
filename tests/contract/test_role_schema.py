"""V-1 契约：vault/roles/<name>/role.yaml 的 schema 校验。

位置：tests/contract/test_role_schema.py
契约：
  1) docs/schema/role.schema.yaml 是 role.yaml 的唯一机器契约；
  2) 缺必需字段、未知字段、非法枚举/范围必须被拒绝；
  3) 若 vault/roles/ 已存在，每个 role.yaml 必须通过校验且 name == 目录名。
说明：校验器是测试内置的 JSON-Schema 子集实现（见 _schema_check.py），
  避免给运行时/测试引入未声明的 jsonschema 依赖。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "role.schema.yaml"
ROLES_DIR = ROOT / "vault" / "roles"


def _load_schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _valid_role() -> dict:
    """ROLES.md §1 的 requirement 角色示例（stop_rules 用对象形式）。"""
    return {
        "name": "requirement",
        "version": 1,
        "purpose": "把用户的口语需求变成可开发、可验收的需求",
        "stages": ["requirement"],
        "model": "strong",
        "inputs": ["state.yaml", "用户原话"],
        "outputs": ["handoffs/<task>/requirement.md", "handoffs/<task>/summary.md"],
        "read_first": ["state.yaml", "knowledge/decisions.md"],
        "do_not_read": [".git/", "build outputs"],
        "recommended_tools": ["brief", "knowledge", "reference", "retrieve"],
        "forbidden_actions": ["write_project", "deploy", "flash", "commit"],
        "question_protocol": {
            "batch": True,
            "max_rounds": 3,
            "max_questions_per_round": 8,
        },
        "stop_rules": {"max_tool_calls": 15, "max_wall_minutes": 20},
        "handoff": {"to": ["developer"], "files": ["requirement.md", "summary.md"]},
        "eval": {"scenarios": ["R1", "R2", "R3", "R4", "R5"]},
    }


def _errors(instance: dict) -> list[str]:
    return validate(instance, _load_schema())


def test_schema_file_parses_and_declares_required_fields():
    schema = _load_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "name",
        "version",
        "purpose",
        "stages",
        "inputs",
        "outputs",
        "read_first",
        "do_not_read",
        "recommended_tools",
        "forbidden_actions",
        "question_protocol",
        "stop_rules",
        "handoff",
    }


def test_valid_role_passes():
    assert _errors(_valid_role()) == []


@pytest.mark.parametrize("field", ["name", "version", "purpose", "question_protocol", "handoff"])
def test_missing_required_field_is_rejected(field):
    role = _valid_role()
    del role[field]
    assert any(field in e for e in _errors(role)), f"缺少 {field} 未被拒绝"


def test_unknown_top_level_field_is_rejected():
    role = _valid_role()
    role["prompt"] = "this is not a contract field"
    assert any("prompt" in e for e in _errors(role))


def test_bad_model_enum_is_rejected():
    role = _valid_role()
    role["model"] = "turbo"
    assert any("model" in e for e in _errors(role))


def test_question_rounds_are_bounded():
    role = _valid_role()
    role["question_protocol"]["max_rounds"] = 4
    assert any("max_rounds" in e for e in _errors(role))


def test_questions_per_round_are_bounded():
    role = _valid_role()
    role["question_protocol"]["max_questions_per_round"] = 9
    assert any("max_questions_per_round" in e for e in _errors(role))


def test_forbidden_actions_must_not_be_empty():
    role = _valid_role()
    role["forbidden_actions"] = []
    assert any("forbidden_actions" in e for e in _errors(role))


def test_version_must_be_integer():
    role = _valid_role()
    role["version"] = "1"
    assert any("version" in e for e in _errors(role))


def test_stop_rules_need_at_least_one_condition():
    role = _valid_role()
    role["stop_rules"] = {}
    assert any("stop_rules" in e for e in _errors(role))


def test_vault_roles_validate_if_present():
    if not ROLES_DIR.is_dir():
        pytest.skip("vault/roles 尚未创建（Phase 0 后续单元）")
    files = sorted(ROLES_DIR.glob("*/role.yaml"))
    assert files, "vault/roles 存在但没有 */role.yaml"
    for path in files:
        role = yaml.safe_load(path.read_text(encoding="utf-8"))
        errs = _errors(role)
        assert errs == [], f"{path} 校验失败: {errs}"
        assert role["name"] == path.parent.name, f"{path} name 与目录名不一致"