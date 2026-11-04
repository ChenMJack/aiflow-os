"""Adapter 注册表（契约 §9）。

位置：aiflow/core/registry.py —— 五类 adapter 的注册与查找。
依赖：标准库。
被依赖：阶段 1 起的 build / deploy / debug / telemetry / vcs adapter。

阶段 0 范围：
  - 五类目录 build / deploy / debug / telemetry / vcs 建立
  - register_adapter 装饰器可用
  - get_adapter / list_adapters 可用
  - 目前所有目录都为空（adapter 阶段 1+ 注册）
"""
from __future__ import annotations

from typing import Any, Callable, TypeVar

ADAPTER_CATEGORIES: tuple[str, ...] = (
    "build", "deploy", "debug", "telemetry", "vcs",
)

_registry: dict[str, dict[str, type]] = {c: {} for c in ADAPTER_CATEGORIES}

T = TypeVar("T", bound=type)


def register_adapter(category: str, name: str) -> Callable[[T], T]:
    if category not in _registry:
        raise ValueError(f"unknown adapter category: {category!r}")

    def deco(cls: T) -> T:
        _registry[category][name] = cls
        return cls

    return deco


def get_adapter(category: str, name: str) -> type | None:
    return _registry.get(category, {}).get(name)


def list_adapters(category: str) -> list[str]:
    return sorted(_registry.get(category, {}).keys())


def list_categories() -> list[str]:
    return list(ADAPTER_CATEGORIES)


def snapshot() -> dict[str, list[str]]:
    return {c: list_adapters(c) for c in ADAPTER_CATEGORIES}
