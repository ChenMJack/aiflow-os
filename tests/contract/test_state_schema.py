"""V-3 契约：vault/projects/<p>/state.yaml 的 schema 与阶段机。

位置：tests/contract/test_state_schema.py
契约：
  1) docs/schema/state.schema.yaml 是 state.yaml 的唯一机器契约；
  2) phase 只允许 docs/VAULT.md §2.1 的枚举；未知阶段拒绝；
  3) mode/industry/role 枚举与 BLUEPRINT §1.6 / ADR-069 一致；
  4) 阶段转移按 CONDUCTOR §5 / §9：任意状态可 blocked；失败可回退；
  5) open_questions / route_overrides / execution 的子结构可校验。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from aiflow.core.state_machine import ALLOWED_TRANSITIONS as CORE_TRANSITIONS
from aiflow.core.state_machine import PHASES as CORE_PHASES
from aiflow.core.vault_schema import INDUSTRIES as CORE_INDUSTRIES
from aiflow.core.vault_schema import MODES as CORE_MODES
from aiflow.core.vault_schema import ROLES as CORE_ROLES
from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "state.schema.yaml"

PHASES = {
    "docs_only", "code_init", "requirement", "development",
    "review", "test", "done", "maintenance", "blocked",
}

# CONDUCTOR §5 状态机 + §9 失败回退 + VAULT §2.1 done/maintenance → requirement.
ALLOWED_TRANSITIONS = {
    "docs_only": {"code_init", "blocked"},
    "code_init": {"requirement", "blocked"},
    "requirement": {"development", "requirement", "blocked"},
    "development": {"review", "development", "blocked"},
    "review": {"test", "development", "blocked"},
    "test": {"done", "development", "requirement", "blocked"},
    "done": {"requirement", "blocked"},
    "maintenance": {"requirement", "blocked"},
    "blocked": PHASES - {"blocked"},
}


def _load_schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _valid_state() -> dict:
    return {
        "version": 1,
        "project": {
            "name": "phase1-lab",
            "company": "personal-lab",
            "root": "/tmp/aiflow-phase1-lab",
            "phase": "development",
            "goals": ["verify mechanisms"],
            "stack": ["cpp17", "make"],
            "constraints": ["no-trace"],
            "open_questions": [
                {"id": "Q1", "text": "target board?", "owner": "human", "status": "open"}
            ],
            "active_task": "T-20261127-001",
            "roles_used": ["requirement", "developer"],
            "playbook": "feature_development",
            "route_overrides": [
                {"stage": "git", "action": "skipped", "reason": "Phase -1"}
            ],
            "git_profile": "lab-default",
            "model_policy": "default",
            "execution": {"profile": "data/workspaces/phase1-lab/profile.yaml"},
            "updated_at": "2026-11-27",
        },
        "workspace": {
            "code_root": "/tmp/aiflow-phase1-lab",
            "docs_mode": "local",
            "docs_paths": ["/tmp/aiflow-phase1-drafts"],
            "copy_policy": "never_auto",
        },
        "mode": "standard",
        "industry": "linux",
        "role": "developer",
    }


def _errors(state: dict) -> list[str]:
    return validate(state, _load_schema())


def test_schema_declares_top_level_required():
    schema = _load_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"version", "project", "workspace", "mode", "industry", "role"}


def test_phase_enum_matches_documented_state_machine():
    schema = _load_schema()
    assert set(schema["properties"]["project"]["properties"]["phase"]["enum"]) == PHASES
    assert set(schema["properties"]["mode"]["enum"]) == {
        "lite", "standard", "field", "architecture", "compliance", "consulting", "personal"
    }
    assert set(schema["properties"]["industry"]["enum"]) == {
        "linux", "mcu", "automotive", "manufacturing", "consumer", "industrial"
    }
    assert set(schema["properties"]["role"]["enum"]) == {
        "project-analyst", "requirement", "developer", "debugger", "reviewer",
        "architect", "tech_lead", "mentor", "manager", "tester", "product", "user", "git",
    }


def test_core_state_machine_matches_contract():
    """CLI 与测试共用同一张转移表；独立表在此对比，防漂移。"""
    assert set(CORE_PHASES) == PHASES
    assert {k: set(v) for k, v in CORE_TRANSITIONS.items()} == {
        k: set(v) for k, v in ALLOWED_TRANSITIONS.items()
    }


def test_vault_schema_matches_state_schema():
    schema = _load_schema()
    assert set(CORE_MODES) == set(schema["properties"]["mode"]["enum"])
    assert set(CORE_INDUSTRIES) == set(schema["properties"]["industry"]["enum"])
    assert set(CORE_ROLES) == set(schema["properties"]["role"]["enum"])


def test_valid_state_passes():
    assert _errors(_valid_state()) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda s: s["project"].pop("name"),
        lambda s: s.pop("workspace"),
        lambda s: s.pop("mode"),
        lambda s: s.__setitem__("mode", "turbo"),
        lambda s: s.__setitem__("industry", "web"),
        lambda s: s.__setitem__("role", "conductor"),
    ],
)
def test_required_and_enum_violations_are_rejected(mutate):
    state = _valid_state()
    mutate(state)
    assert _errors(state) != []


def test_unknown_phase_is_rejected():
    state = _valid_state()
    state["project"]["phase"] = "delivered"
    assert any("phase" in e for e in _errors(state))


def test_open_question_requires_status():
    state = _valid_state()
    del state["project"]["open_questions"][0]["status"]
    assert any("status" in e for e in _errors(state))


def test_route_override_requires_action():
    state = _valid_state()
    del state["project"]["route_overrides"][0]["action"]
    assert any("action" in e for e in _errors(state))


def test_execution_requires_profile_pointer():
    state = _valid_state()
    del state["project"]["execution"]["profile"]
    assert any("profile" in e for e in _errors(state))


def test_workspace_docs_mode_enum():
    state = _valid_state()
    state["workspace"]["docs_mode"] = "copy-everything"
    assert any("docs_mode" in e for e in _errors(state))


def test_updated_at_is_date_only():
    state = _valid_state()
    state["project"]["updated_at"] = "27/11/2026"
    assert any("updated_at" in e for e in _errors(state))


def test_transition_table_is_complete():
    assert set(ALLOWED_TRANSITIONS) == PHASES
    for src, targets in ALLOWED_TRANSITIONS.items():
        unknown = targets - PHASES
        assert not unknown, f"{src} -> unknown targets {unknown}"


@pytest.mark.parametrize("src,dst", [
    ("docs_only", "code_init"),
    ("code_init", "requirement"),
    ("requirement", "development"),
    ("development", "review"),
    ("review", "test"),
    ("review", "development"),
    ("test", "done"),
    ("test", "requirement"),
    ("done", "requirement"),
    ("maintenance", "requirement"),
    ("development", "blocked"),
    ("blocked", "development"),
])
def test_documented_transitions_are_allowed(src, dst):
    assert dst in ALLOWED_TRANSITIONS[src]


@pytest.mark.parametrize("src,dst", [
    ("docs_only", "done"),
    ("requirement", "review"),
    ("review", "requirement"),
    ("done", "development"),
])
def test_undocumented_transitions_are_rejected(src, dst):
    assert dst not in ALLOWED_TRANSITIONS[src]