"""Vault 共享词表与命名规则（Phase 1）。

单一来源：CLI choices、state 工具、project attach 都从这里取枚举，
避免与 docs/schema/*.yaml 漂移（契约测试会对比 schema 枚举）。
"""
from __future__ import annotations

import re

MODES: tuple[str, ...] = (
    "lite", "standard", "field", "architecture",
    "compliance", "consulting", "personal",
)
INDUSTRIES: tuple[str, ...] = (
    "linux", "mcu", "automotive", "manufacturing", "consumer", "industrial",
)
ROLES: tuple[str, ...] = (
    "project-analyst", "requirement", "developer", "debugger", "reviewer",
    "architect", "tech_lead", "mentor", "manager", "tester", "product",
    "user", "git",
)
PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")