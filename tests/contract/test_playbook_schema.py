"""V-2 契约：vault/playbooks/<name>.yaml 的 schema 与引用完整性。

位置：tests/contract/test_playbook_schema.py
契约：
  1) docs/schema/playbook.schema.yaml 是 playbook 的唯一机器契约；
  2) stage id 必须唯一且符合命名；每个 stage 必须有 role/entry/outputs；
  3) stage.role 必须是已知角色或 "conductor"（主 CC 执行副作用）；
  4) budgets 有界（review 轮数、每角色提问数、提问轮数）；
  5) 若 vault/playbooks/ 已存在，name == 文件名，role 必须在 vault/roles/ 中存在。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "playbook.schema.yaml"
STATE_SCHEMA_PATH = ROOT / "docs" / "schema" / "state.schema.yaml"
PLAYBOOKS_DIR = ROOT / "vault" / "playbooks"
ROLES_DIR = ROOT / "vault" / "roles"


def _load_schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _known_roles() -> set[str]:
    """state.schema 的 role 枚举 + conductor（不是子 agent 角色）。"""
    state_schema = yaml.safe_load(STATE_SCHEMA_PATH.read_text(encoding="utf-8"))
    roles = set(state_schema["properties"]["role"]["enum"])
    return roles | {"conductor"}


def _valid_playbook() -> dict:
    return {
        "name": "feature_development",
        "version": 1,
        "description": "日常功能开发：需求→开发→编译运行→复审→git",
        "stages": [
            {
                "id": "requirement",
                "role": "requirement",
                "entry": 'phase == "requirement"',
                "outputs": [
                    "handoffs/<task>/requirement.md",
                    "handoffs/<task>/summary.md",
                ],
            },
            {
                "id": "development",
                "role": "developer",
                "entry": 'requirement.status == "approved"',
                "outputs": [
                    "handoffs/<task>/impact.md",
                    "handoffs/<task>/diff.patch",
                    "handoffs/<task>/code-notes.md",
                ],
            },
            {
                "id": "verify",
                "role": "conductor",
                "entry": 'development.status == "ready_for_review"',
                "outputs": ["handoffs/<task>/verify.md"],
            },
            {
                "id": "review",
                "role": "reviewer",
                "entry": "verify.build_ok == true",
                "outputs": ["handoffs/<task>/review.md"],
            },
            {
                "id": "git",
                "role": "conductor",
                "entry": 'review.status == "approved"',
                "outputs": ["handoffs/<task>/summary.md"],
            },
        ],
        "budgets": {
            "max_review_loops": 3,
            "max_questions_per_role": 8,
            "max_question_rounds": 3,
        },
    }


def _semantic_errors(pb: dict) -> list[str]:
    """Schema 之外、必须由契约测试兜住的引用约束。"""
    errors: list[str] = []
    stages = pb.get("stages") or []
    ids = [s.get("id") for s in stages if isinstance(s, dict)]
    if len(ids) != len(set(ids)):
        errors.append(f"duplicate stage id: {ids}")
    known = _known_roles()
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        role = stage.get("role")
        if role not in known:
            errors.append(f"unknown role {role!r} in stage {stage.get('id')!r}")
    return errors


def _check(pb: dict) -> list[str]:
    return validate(pb, _load_schema()) + _semantic_errors(pb)


def test_schema_declares_top_level_required():
    schema = _load_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"name", "version", "description", "stages", "budgets"}


def test_valid_playbook_passes():
    assert _check(_valid_playbook()) == []


@pytest.mark.parametrize("field", ["name", "stages", "budgets"])
def test_missing_required_field_is_rejected(field):
    pb = _valid_playbook()
    del pb[field]
    assert _check(pb) != []


def test_empty_stages_rejected():
    pb = _valid_playbook()
    pb["stages"] = []
    assert _check(pb) != []


@pytest.mark.parametrize("field", ["id", "role", "entry", "outputs"])
def test_stage_missing_field_rejected(field):
    pb = _valid_playbook()
    del pb["stages"][0][field]
    assert _check(pb) != []


def test_stage_id_pattern():
    pb = _valid_playbook()
    pb["stages"][0]["id"] = "Stage 1"
    assert _check(pb) != []


def test_duplicate_stage_id_rejected():
    pb = _valid_playbook()
    pb["stages"].append(dict(pb["stages"][0]))
    assert any("duplicate stage id" in e for e in _semantic_errors(pb))


def test_unknown_role_rejected():
    pb = _valid_playbook()
    pb["stages"][1]["role"] = "developer2"
    assert any("unknown role" in e for e in _semantic_errors(pb))


def test_conductor_role_allowed():
    pb = _valid_playbook()
    assert "conductor" in {s["role"] for s in pb["stages"]}
    assert _check(pb) == []


def test_seed_playbooks_do_not_share_stage_output_files():
    """同一输出文件不能属于两个 stage，否则前一 stage 会误判后一 stage 完成。"""
    seed = ROOT / "vault_seed" / "playbooks"
    assert seed.is_dir()
    for path in sorted(seed.glob("*.yaml")):
        pb = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        assert _check(pb) == [], f"{path.name}: {_check(pb)}"
        seen: dict[str, str] = {}
        for stage in pb.get("stages") or []:
            for raw in stage.get("outputs") or []:
                name = Path(str(raw)).name
                assert name not in seen, (
                    f"{path.name}: output {name!r} shared by "
                    f"{seen[name]!r} and {stage.get('id')!r}"
                )
                seen[name] = str(stage.get("id"))


def test_budgets_are_bounded():
    pb = _valid_playbook()
    pb["budgets"]["max_questions_per_role"] = 9
    assert _check(pb) != []
    pb = _valid_playbook()
    pb["budgets"]["max_review_loops"] = 0
    assert _check(pb) != []
    pb = _valid_playbook()
    pb["budgets"]["max_question_rounds"] = 4
    assert _check(pb) != []


def _playbook_with_next() -> dict:
    pb = _valid_playbook()
    pb["next"] = {
        "default": "stay in code_init; do not invent requirements",
        "routes": [
            {
                "intent": "change",
                "playbook": "feature_development",
                "phase": "requirement",
                "note": "write requirement.md first",
            }
        ],
    }
    return pb


def test_next_routes_accepted():
    assert _check(_playbook_with_next()) == []


@pytest.mark.parametrize("field", ["default", "routes"])
def test_next_missing_field_rejected(field):
    pb = _playbook_with_next()
    del pb["next"][field]
    assert _check(pb) != []


@pytest.mark.parametrize("field", ["intent", "playbook", "phase", "note"])
def test_next_route_missing_field_rejected(field):
    pb = _playbook_with_next()
    del pb["next"]["routes"][0][field]
    assert _check(pb) != []


def test_next_route_unknown_field_rejected():
    pb = _playbook_with_next()
    pb["next"]["routes"][0]["auto_run"] = True
    assert _check(pb) != []


def test_unknown_top_level_field_rejected():
    pb = _valid_playbook()
    pb["executor"] = "python"
    assert _check(pb) != []


def test_architecture_review_playbook_exists_if_vault():
    if not PLAYBOOKS_DIR.is_dir():
        pytest.skip("vault/playbooks 尚未创建（Phase 0 后续单元）")
    path = PLAYBOOKS_DIR / "architecture_review.yaml"
    assert path.is_file(), "P1-8 交付：architecture_review 纸面剧本"
    pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert _check(pb) == []


def test_vault_playbooks_validate_if_present():
    if not PLAYBOOKS_DIR.is_dir():
        pytest.skip("vault/playbooks 尚未创建（Phase 0 后续单元）")
    files = sorted(PLAYBOOKS_DIR.glob("*.yaml"))
    assert files, "vault/playbooks 存在但没有 *.yaml"
    role_dirs = {p.name for p in ROLES_DIR.glob("*") if p.is_dir()} if ROLES_DIR.is_dir() else set()
    for path in files:
        pb = yaml.safe_load(path.read_text(encoding="utf-8"))
        errs = _check(pb)
        assert errs == [], f"{path} 校验失败: {errs}"
        assert pb["name"] == path.stem, f"{path} name 与文件名不一致"
        for stage in pb["stages"]:
            if stage["role"] != "conductor":
                assert stage["role"] in role_dirs, f"{path} 引用不存在的角色 {stage['role']}"