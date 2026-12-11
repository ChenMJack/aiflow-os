"""按 mode/industry 的预算默认值（体验层收口）。

优先级/生效方式：
- 角色预算：`vault/roles/<role>/role.yaml` 的 `stop_rules.max_tool_calls`；
- 模式预算：内置默认 + `vault/personal/budgets.yaml` 的 `modes.<mode>`；
- 行业预算：`vault/personal/budgets.yaml` 的 `industries.<industry>`（可选）。

多个上限同时存在时取**最严格**（min），预算是天花板，不是配额分配。
只读 vault；不写配置。
"""
from __future__ import annotations

from pathlib import Path

import yaml

MODE_DEFAULTS: dict[str, dict[str, int]] = {
    "lite": {"max_tool_calls": 15, "max_tokens": 80_000},
    "standard": {"max_tool_calls": 30, "max_tokens": 200_000},
    "field": {"max_tool_calls": 40, "max_tokens": 250_000},
    "architecture": {"max_tool_calls": 60, "max_tokens": 400_000},
    "compliance": {"max_tool_calls": 50, "max_tokens": 350_000},
    "consulting": {"max_tool_calls": 40, "max_tokens": 300_000},
    "personal": {"max_tool_calls": 20, "max_tokens": 150_000},
}


def _as_int(value: object) -> int | None:
    try:
        return int(value) if value is not None and not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def _read_config(vault: Path) -> dict:
    path = vault / "personal" / "budgets.yaml"
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def budgets_enabled(vault: str | Path) -> bool:
    """Global switch: uncalibrated budgets may be disabled in personal config."""
    vault_path = Path(vault).expanduser().resolve()
    return bool(_read_config(vault_path).get("enabled", True))


def _role_tool_budget(vault: Path, role: str) -> int | None:
    path = vault / "roles" / role / "role.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    if not isinstance(data, dict):
        return None
    return _as_int((data.get("stop_rules") or {}).get("max_tool_calls"))


def effective_budget(
    vault: str | Path,
    *,
    role: str,
    mode: str = "",
    industry: str = "",
) -> dict:
    """返回生效的 max_tool_calls / max_tokens 及来源。"""
    vault_path = Path(vault).expanduser().resolve()
    config = _read_config(vault_path)
    enabled = bool(config.get("enabled", True))
    if not enabled:
        return {
            "enabled": False,
            "max_tool_calls": None,
            "max_tokens": None,
            "role_max_tool_calls": None,
            "mode": mode,
            "industry": industry,
            "mode_budget": None,
            "industry_budget": None,
        }
    modes = config.get("modes") if isinstance(config.get("modes"), dict) else {}
    industries = config.get("industries") if isinstance(config.get("industries"), dict) else {}
    mode_cfg = dict(MODE_DEFAULTS.get(mode, {}))
    if isinstance(modes.get(mode), dict):
        mode_cfg.update({k: v for k, v in modes[mode].items() if k in {"max_tool_calls", "max_tokens"}})
    ind_cfg = industries.get(industry) if isinstance(industries.get(industry), dict) else {}

    role_calls = _role_tool_budget(vault_path, role)
    candidates_calls = [
        value for value in (
            role_calls,
            _as_int(mode_cfg.get("max_tool_calls")),
            _as_int(ind_cfg.get("max_tool_calls")),
        ) if value is not None
    ]
    candidates_tokens = [
        value for value in (
            _as_int(mode_cfg.get("max_tokens")),
            _as_int(ind_cfg.get("max_tokens")),
        ) if value is not None
    ]
    return {
        "enabled": True,
        "max_tool_calls": min(candidates_calls) if candidates_calls else None,
        "max_tokens": min(candidates_tokens) if candidates_tokens else None,
        "role_max_tool_calls": role_calls,
        "mode": mode,
        "industry": industry,
        "mode_budget": mode_cfg or None,
        "industry_budget": ind_cfg or None,
    }