"""按 mode/industry 的生效预算：默认值、配置覆盖、取最严格上限。"""
from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from aiflow.core.budgets import MODE_DEFAULTS, effective_budget

ROOT = Path(__file__).resolve().parents[2]


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    shutil.copytree(ROOT / "vault_seed" / "roles", vault / "roles")
    return vault


def test_mode_default_and_role_take_min(tmp_path):
    vault = _vault(tmp_path)
    budget = effective_budget(vault, role="architect", mode="lite")
    # architect role budget 25；lite 默认 15 → 取 15。
    assert budget["role_max_tool_calls"] == 25
    assert budget["max_tool_calls"] == 15
    assert budget["max_tokens"] == MODE_DEFAULTS["lite"]["max_tokens"]


def test_personal_budgets_override_and_industry_cap(tmp_path):
    vault = _vault(tmp_path)
    personal = vault / "personal"
    personal.mkdir()
    (personal / "budgets.yaml").write_text(
        yaml.safe_dump({
            "modes": {"lite": {"max_tool_calls": 5, "max_tokens": 5000}},
            "industries": {"mcu": {"max_tool_calls": 20, "max_tokens": 1000}},
        }),
        encoding="utf-8",
    )
    budget = effective_budget(vault, role="architect", mode="lite", industry="mcu")
    assert budget["max_tool_calls"] == 5   # min(role 25, mode 5, industry 20)
    assert budget["max_tokens"] == 1000    # min(mode 5000, industry 1000)


def test_unknown_mode_falls_back_to_role(tmp_path):
    vault = _vault(tmp_path)
    budget = effective_budget(vault, role="architect", mode="no-such-mode")
    assert budget["max_tool_calls"] == 25
    assert budget["max_tokens"] is None

def test_budgets_can_be_disabled(tmp_path):
    vault = _vault(tmp_path)
    personal = vault / "personal"
    personal.mkdir()
    (personal / "budgets.yaml").write_text(
        yaml.safe_dump({"enabled": False, "modes": {"lite": {"max_tool_calls": 5}}}),
        encoding="utf-8",
    )
    budget = effective_budget(vault, role="architect", mode="lite")
    assert budget["enabled"] is False
    assert budget["max_tool_calls"] is None
    assert budget["max_tokens"] is None
