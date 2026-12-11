"""ADR-102 playbook policy: L1, execution, min/max roles, role_plan.

Schema tests live in test_playbook_schema.py; this file checks the
conductor policy that cannot be expressed in JSON Schema alone:
- hat is only allowed for developer;
- reviewer must be agent;
- conductor stages use execution=conductor;
- min_roles/max_roles match the stage role set;
- role_plan is a derived projection, not a second YAML source.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from contract._schema_check import validate
from aiflow.tools.playbooks import _ref_errors, _role_plan

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "playbook.schema.yaml"
ROLES_DIR = ROOT / "vault" / "roles"


def _schema() -> dict:
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _valid_playbook() -> dict:
    return {
        "name": "feature_development",
        "version": 1,
        "description": "test playbook",
        "stages": [
            {
                "id": "requirement",
                "role": "requirement",
                "entry": "start",
                "outputs": ["handoffs/<task>/requirement.md"],
            },
            {
                "id": "development",
                "role": "developer",
                "entry": "approved",
                "outputs": ["handoffs/<task>/diff.patch"],
            },
            {
                "id": "verify",
                "role": "conductor",
                "entry": "ready",
                "outputs": ["handoffs/<task>/verify.md"],
            },
            {
                "id": "review",
                "role": "reviewer",
                "entry": "build ok",
                "outputs": ["handoffs/<task>/review.md"],
            },
            {
                "id": "git",
                "role": "conductor",
                "entry": "approved",
                "outputs": ["handoffs/<task>/summary.md"],
            },
        ],
        "budgets": {
            "max_review_loops": 3,
            "max_questions_per_role": 8,
            "max_question_rounds": 3,
        },
    }


def _with_metadata() -> dict:
    pb = _valid_playbook()
    pb.update({
        "family": "change",
        "variant": "feature",
        "ladder": "L3",
        "complexity": "medium",
        "when_to_use": "multi-file change",
        "not_for": "trivial one-liner",
        "min_roles": 3,
        "max_roles": 3,
        "cost_profile": {"tier": "high", "notes": "role chain"},
        "user_gates": [
            {"id": "requirement_clarification", "when": "scope unclear", "blocking": True}
        ],
    })
    return pb


def _schema_errors(pb: dict) -> list[str]:
    return validate(pb, _schema())


def _policy_errors(pb: dict, tmp_path: Path) -> list[str]:
    path = tmp_path / f"{pb['name']}.yaml"
    return _ref_errors(pb, path, ROLES_DIR)


def test_metadata_and_policy_pass(tmp_path):
    pb = _with_metadata()
    assert _schema_errors(pb) == []
    assert _policy_errors(pb, tmp_path) == []


def test_hat_developer_allowed(tmp_path):
    pb = _with_metadata()
    pb["stages"][1]["execution"] = "hat"
    assert _policy_errors(pb, tmp_path) == []


def test_hat_requirement_rejected(tmp_path):
    pb = _with_metadata()
    pb["stages"][0]["execution"] = "hat"
    errors = _policy_errors(pb, tmp_path)
    assert any("agent-only" in e for e in errors), errors


def test_reviewer_hat_rejected(tmp_path):
    pb = _with_metadata()
    pb["stages"][3]["execution"] = "hat"
    errors = _policy_errors(pb, tmp_path)
    assert any("reviewer must run as agent" in e for e in errors), errors


def test_conductor_stage_execution_must_be_conductor(tmp_path):
    pb = _with_metadata()
    pb["stages"][2]["execution"] = "agent"
    errors = _policy_errors(pb, tmp_path)
    assert any("conductor stage execution" in e for e in errors), errors


def test_min_roles_too_high_rejected(tmp_path):
    pb = _with_metadata()
    pb["min_roles"] = 4
    errors = _policy_errors(pb, tmp_path)
    assert any("min_roles" in e for e in errors), errors


def test_max_roles_too_low_rejected(tmp_path):
    pb = _with_metadata()
    pb["max_roles"] = 2
    errors = _policy_errors(pb, tmp_path)
    assert any("max_roles" in e for e in errors), errors


def test_replaced_by_missing_rejected(tmp_path):
    pb = _with_metadata()
    pb["deprecated"] = True
    pb["replaced_by"] = "missing_playbook"
    errors = _policy_errors(pb, tmp_path)
    assert any("replaced_by" in e for e in errors), errors


def test_unknown_cost_tier_rejected():
    pb = _with_metadata()
    pb["cost_profile"]["tier"] = "extreme"
    assert _schema_errors(pb) != []


def test_unknown_user_gate_rejected():
    pb = _with_metadata()
    pb["user_gates"][0]["id"] = "make_coffee"
    assert _schema_errors(pb) != []


def test_unknown_stage_execution_rejected():
    pb = _with_metadata()
    pb["stages"][1]["execution"] = "teleport"
    assert _schema_errors(pb) != []


def test_role_plan_projection():
    plan = _role_plan(_with_metadata())
    by_id = {item["id"]: item for item in plan}
    assert by_id["requirement"]["execution"] == "agent"
    assert by_id["development"]["execution"] == "agent"
    assert by_id["verify"]["execution"] == "conductor"
    assert by_id["review"]["role"] == "reviewer"
    assert by_id["git"]["worker"] is False


def test_single_change_seed_is_l1_hat():
    path = ROOT / "vault_seed" / "playbooks" / "single_change.yaml"
    assert path.is_file(), "single_change L1 playbook missing from seed"
    pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert _schema_errors(pb) == []
    assert _policy_errors(pb, path.parent) == []
    assert pb["family"] == "change"
    assert pb["variant"] == "single"
    assert pb["ladder"] == "L1"
    assert pb["min_roles"] == pb["max_roles"] == 1
    work = next(s for s in pb["stages"] if s["id"] == "work")
    assert work["role"] == "developer"
    assert work["execution"] == "hat"

def test_execution_vocabulary_excludes_chain():
    from aiflow.core.vault_schema import EXECUTIONS

    assert "chain" not in EXECUTIONS
    assert set(EXECUTIONS) == {"hat", "agent", "conductor"}


def test_debug_crash_hypothesis_uses_agent_only_debugger():
    from pathlib import Path
    import yaml
    from aiflow.core.vault_schema import HAT_ELIGIBLE

    root = Path(__file__).resolve().parents[2]
    pb = yaml.safe_load(
        (root / "vault_seed" / "playbooks" / "debug_crash.yaml").read_text(encoding="utf-8")
    )
    stages = {s["id"]: s for s in pb["stages"]}
    assert stages["hypothesis"]["role"] == "debugger"
    assert stages["fix"]["role"] == "developer"
    assert "debugger" not in HAT_ELIGIBLE
