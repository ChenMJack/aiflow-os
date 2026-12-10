"""V-3 契约：live vault 角色契约不能落后于 seed。

背景：`ensure_vault_seeded` 只补缺失文件，不覆盖已有文件；live
`vault/roles/*/role.yaml` 曾缺失 `read_only: true`，导致 conductor 把只读角色
派成 `general-purpose`。本测试守住两条安全不变量：

1. seed 里声明为 `read_only: true` 的角色，live 对应角色也必须是 `true`；
2. live 的 `max_tool_calls` 不能低于 seed（防止预算回退到 30）。

如果确实要自定义 live 角色，请同步更新 seed，或在种子/测试里显式记录例外；
不要靠删掉 `read_only` 来“让角色能写”。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SEED_ROLES = ROOT / "vault_seed" / "roles"
LIVE_ROLES = ROOT / "vault" / "roles"


def _load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _role_files(base: Path) -> list[Path]:
    return sorted(base.glob("*/role.yaml"))


def _max_tool_calls(data: dict) -> int | None:
    stop = data.get("stop_rules")
    if not isinstance(stop, dict):
        return None
    value = stop.get("max_tool_calls")
    return value if isinstance(value, int) else None


def _require_dirs() -> None:
    if not SEED_ROLES.is_dir() or not LIVE_ROLES.is_dir():
        pytest.skip("vault_seed/roles or vault/roles not present")


def test_seed_read_only_roles_are_explicit():
    """seed 是契约基线：除 developer 外都必须是 read_only: true。"""
    if not SEED_ROLES.is_dir():
        pytest.skip("vault_seed/roles not present")
    for path in _role_files(SEED_ROLES):
        role = path.parent.name
        data = _load(path)
        if role == "developer":
            assert data.get("read_only") is not True, (
                f"{path}: developer must remain writable"
            )
        else:
            assert data.get("read_only") is True, (
                f"{path}: seed read-only role must declare read_only: true"
            )


def test_live_read_only_matches_seed():
    """live 角色不能漏掉 seed 的 read_only，否则会被派成 general-purpose。"""
    _require_dirs()
    mismatches: list[str] = []
    for seed_path in _role_files(SEED_ROLES):
        role = seed_path.parent.name
        live_path = LIVE_ROLES / role / "role.yaml"
        if not live_path.is_file():
            continue
        seed = _load(seed_path)
        live = _load(live_path)
        if live.get("read_only") != seed.get("read_only"):
            mismatches.append(
                f"{role}: seed={seed.get('read_only')!r} live={live.get('read_only')!r}"
            )
    assert not mismatches, (
        "live vault read_only drifted from seed:\n" + "\n".join(mismatches)
    )


def test_live_tool_budget_not_below_seed():
    """live 预算可以更宽松，但不能低于 seed（历史漂移是 developer 30 vs 120）。"""
    _require_dirs()
    regressions: list[str] = []
    for seed_path in _role_files(SEED_ROLES):
        role = seed_path.parent.name
        live_path = LIVE_ROLES / role / "role.yaml"
        if not live_path.is_file():
            continue
        seed_calls = _max_tool_calls(_load(seed_path))
        live_calls = _max_tool_calls(_load(live_path))
        if seed_calls is None or live_calls is None:
            continue
        if live_calls < seed_calls:
            regressions.append(f"{role}: seed={seed_calls} live={live_calls}")
    assert not regressions, (
        "live vault max_tool_calls regressed below seed:\n" + "\n".join(regressions)
    )


def test_declared_roles_have_seed_assets():
    """vault_schema 声明的角色必须都有 seed 资产，避免悬空枚举。"""
    from aiflow.core.vault_schema import ROLES

    if not SEED_ROLES.is_dir():
        pytest.skip("vault_seed/roles not present")
    assets = {p.parent.name for p in _role_files(SEED_ROLES)}
    assert set(ROLES) == assets, {
        "declared_without_asset": sorted(set(ROLES) - assets),
        "asset_without_declaration": sorted(assets - set(ROLES)),
    }