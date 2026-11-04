"""Adapter 注册表（契约 §9）。

位置：aiflow/core/registry.py —— 五类 adapter 的注册与查找。
依赖：标准库。
被依赖：tools/build.py（阶段 6 起通过 registry 找 adapter）
       core/host.py、tools/deploy.py、tools/debug.py 等。

设计原则（§9 扩展钩子）：
  新增 adapter 不改核心代码，只新增文件 + @register_adapter 装饰器。
  五类 category：build / deploy / debug / telemetry / vcs。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

ADAPTER_CATEGORIES: tuple[str, ...] = (
    "build", "deploy", "debug", "telemetry", "vcs",
)

T = TypeVar("T", bound=type)


@dataclass
class AdapterMeta:
    name: str
    category: str
    cls: type
    version: str = "0.1.0"
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "category": self.category,
            "version": self.version,
            "description": self.description,
            "cls": f"{self.cls.__module__}.{self.cls.__name__}",
        }


class AdapterNotFoundError(LookupError):
    """找不到指定 category+name 的 adapter。"""


class UnknownCategoryError(ValueError):
    """category 不在五类之内。"""


_registry: dict[str, dict[str, AdapterMeta]] = {c: {} for c in ADAPTER_CATEGORIES}


def register_adapter(
    category: str,
    name: str,
    *,
    version: str = "0.1.0",
    description: str = "",
) -> Callable[[T], T]:
    """装饰器：把一个类注册为某类别某名字的 adapter。

    用法：
        @register_adapter("build", "cmake", description="CMake build adapter")
        class CMakeAdapter: ...

    重复注册同一个 (category, name) 会抛 ValueError——避免多人同时加同名 adapter
    时的静默覆盖。如果需要替换，先 revoke_adapter()。
    """
    if category not in _registry:
        raise UnknownCategoryError(
            f"unknown adapter category: {category!r} "
            f"(allowed: {list(ADAPTER_CATEGORIES)})"
        )

    def deco(cls: T) -> T:
        if name in _registry[category]:
            existing = _registry[category][name]
            raise ValueError(
                f"adapter already registered: {category}/{name} "
                f"(existing: {existing.cls.__module__}.{existing.cls.__name__})"
            )
        _registry[category][name] = AdapterMeta(
            name=name, category=category, cls=cls,
            version=version, description=description,
        )
        return cls

    return deco


def get_adapter(category: str, name: str) -> type | None:
    """软查询：找不到返回 None。保留旧 API（阶段 0 起使用）。"""
    meta = _registry.get(category, {}).get(name)
    return meta.cls if meta else None


def resolve_adapter(category: str, name: str) -> type:
    """硬查询：找不到抛 AdapterNotFoundError。

    工具层推荐用这个，因为 None 会导致下游 "None.something" 才崩，
    报错位置离根因太远。resolve_adapter 让错误在调用点就暴露。
    """
    if category not in _registry:
        raise UnknownCategoryError(
            f"unknown adapter category: {category!r} (allowed: {list(ADAPTER_CATEGORIES)})"
        )
    meta = _registry[category].get(name)
    if meta is None:
        available = sorted(_registry[category].keys())
        raise AdapterNotFoundError(
            f"no adapter registered for {category}/{name} "
            f"(available: {available})"
        )
    return meta.cls


def get_meta(category: str, name: str) -> AdapterMeta | None:
    """拿到 adapter 的元数据（version / description）。"""
    return _registry.get(category, {}).get(name)


def list_adapters(category: str) -> list[str]:
    return sorted(_registry.get(category, {}).keys())


def list_categories() -> list[str]:
    return list(ADAPTER_CATEGORIES)


def snapshot() -> dict[str, list[str]]:
    """旧 API：{category: [name, ...]}。"""
    return {c: list_adapters(c) for c in ADAPTER_CATEGORIES}


def get_registry_snapshot() -> dict[str, list[dict[str, Any]]]:
    """新 API：{category: [{name, version, description, cls}, ...]}。"""
    return {
        c: [m.to_dict() for m in _registry[c].values()]
        for c in ADAPTER_CATEGORIES
    }


def revoke_adapter(category: str, name: str) -> bool:
    """注销一个 adapter。存在则删除并返回 True，不存在返回 False。"""
    if category in _registry and name in _registry[category]:
        del _registry[category][name]
        return True
    return False


def _reset_for_tests() -> None:
    """清空所有注册（仅单测用）。"""
    for c in ADAPTER_CATEGORIES:
        _registry[c].clear()
