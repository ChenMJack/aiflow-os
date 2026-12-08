"""`aiflow budget show`：生效预算 = min(role, mode, industry) + 来源。"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from aiflow.tools.budget import budget_show

ROOT = Path(__file__).resolve().parents[2]


def _vault(tmp_path: Path, *, personal_budget: dict | None = None) -> Path:
    vault = tmp_path / "vault"
    shutil.copytree(ROOT / "vault_seed" / "roles", vault / "roles")
    dev = vault / "roles" / "developer" / "role.yaml"
    role = yaml.safe_load(dev.read_text(encoding="utf-8"))
    role["stop_rules"]["max_tool_calls"] = 60
    dev.write_text(yaml.safe_dump(role, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if personal_budget is not None:
        personal = vault / "personal"
        personal.mkdir(parents=True)
        (personal / "budgets.yaml").write_text(
            yaml.safe_dump(personal_budget, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    return vault


def test_budget_show_reports_min_and_personal_override(tmp_path):
    vault = _vault(
        tmp_path,
        personal_budget={"modes": {"standard": {"max_tool_calls": 90, "max_tokens": 300000}}},
    )
    r = budget_show(
        role="developer", mode="standard", industry="linux", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    data = r.data
    assert data["mode_budget_source"] == "personal override"
    dev = data["roles"]["developer"]
    assert dev["max_tool_calls"] == 60  # min(role 60, mode 90)
    assert dev["max_tokens"] == 300000
    assert dev["role_max_tool_calls"] == 60


def test_budget_show_builtin_mode_default(tmp_path):
    vault = _vault(tmp_path)
    r = budget_show(
        role="developer", mode="standard", industry="linux", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    data = r.data
    assert data["mode_budget_source"] == "built-in"
    dev = data["roles"]["developer"]
    assert dev["max_tool_calls"] == 30  # min(role 60, builtin standard 30)
    assert dev["max_tokens"] == 200000


def test_budget_show_json_envelope(tmp_path):
    vault = _vault(tmp_path)
    r = budget_show(role="developer", mode="standard", vault_root=vault)
    payload = json.loads(r.to_json())
    assert payload["ok"] is True
    assert payload["data"]["roles"]["developer"]["max_tool_calls"] == 30