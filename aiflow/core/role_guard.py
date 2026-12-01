"""Role action/tool guard（Phase 3 P3-10 / V-6, V-10）。

位置：aiflow/core/role_guard.py
依赖：pyyaml。
被依赖：aiflow/tools/roles.py、cli.py、tests。

边界：本模块只对**显式调用它的入口**生效（conductor/CLI）；CC 原生 Write/Edit
仍需 hooks/权限硬化（见 cc_skills/conductor/hooks/README.md，未自动安装）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root


def load_role(role: str, vault_root=None) -> tuple[dict | None, str | None]:
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    path = vault / "roles" / role / "role.yaml"
    if not path.is_file():
        return None, f"role not found: {path}"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {path}: {e}"
    if not isinstance(data, dict):
        return None, f"invalid role mapping: {path}"
    return data, None


def check_action(role: dict, action: str, *, tool: str | None = None) -> tuple[bool, str]:
    """返回 (allowed, reason)。action 可为 forbidden_actions 项或 "tool:<name>"。"""
    forbidden = set(role.get("forbidden_actions") or [])
    if action in forbidden:
        return False, f"action {action!r} is forbidden for role {role.get('name')!r}"
    if action.startswith("tool:"):
        tool = tool or action.split(":", 1)[1]
        allowed_tools = role.get("tools")
        if allowed_tools is not None and tool not in allowed_tools:
            return False, f"tool {tool!r} is not in role {role.get('name')!r} tools whitelist"
        return True, "allowed"
    return True, "allowed"


def guard(role_name: str, action: str, *, tool: str | None = None, vault_root=None) -> tuple[bool, str]:
    role, err = load_role(role_name, vault_root=vault_root)
    if err:
        return False, err
    assert role is not None
    return check_action(role, action, tool=tool)