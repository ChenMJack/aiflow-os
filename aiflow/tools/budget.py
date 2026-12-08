"""只读预算可见性：打印 role/mode/industry 的生效上限与来源。

位置：aiflow/tools/budget.py
依赖：aiflow.core.budgets（effective_budget/MODE_DEFAULTS）、roles.list_roles、state.load_state。
被依赖：cli.py（`aiflow budget show`）。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.budgets import MODE_DEFAULTS, effective_budget
from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "budget"


def _vault_root(vault_root) -> Path:
    return (
        Path(vault_root).expanduser().resolve()
        if vault_root
        else Path(default_vault_root()).expanduser().resolve()
    )


def budget_show(
    *,
    project: str | None = None,
    role: str | None = None,
    mode: str | None = None,
    industry: str | None = None,
    vault_root: str | Path | None = None,
):
    """返回每个 role 的 min(role, mode, industry) 上限与来源。只读。"""
    vault = _vault_root(vault_root)
    state: dict = {}
    if project:
        from aiflow.tools.state import load_state

        st = load_state(project, vault_root=vault)
        if not st.ok:
            return st
        state = st.data["state"]

    mode = mode or str(state.get("mode") or "")
    industry = industry or str(state.get("industry") or "")

    if role:
        roles = [role]
    else:
        from aiflow.tools.roles import list_roles

        lr = list_roles(vault_root=vault)
        roles = [r["name"] for r in (lr.data.get("roles") or [])] if lr.ok else []
    if not roles:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "no roles found"}],
            next_actions=["pass --role <name> or check --vault-root"],
        )

    budgets = {
        name: effective_budget(vault, role=name, mode=mode, industry=industry)
        for name in roles
    }
    sample = next(iter(budgets.values()))
    mode_default = MODE_DEFAULTS.get(mode) if mode else None
    mode_budget = sample.get("mode_budget")
    if not mode_budget:
        mode_source = "none"
    elif mode_default and mode_budget == mode_default:
        mode_source = "built-in"
    else:
        mode_source = "personal override"

    return make_success(
        TOOL_NAME,
        data={
            "vault": str(vault),
            "project": project,
            "mode": mode,
            "industry": industry,
            "mode_default": mode_default,
            "mode_budget": mode_budget,
            "mode_budget_source": mode_source,
            "industry_budget": sample.get("industry_budget"),
            "roles": budgets,
        },
    )