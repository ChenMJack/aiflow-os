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

# Playbook role-plan vocabulary (ADR-102). The schema is the machine contract;
# these constants keep CLI/validation from drifting.
FAMILIES: tuple[str, ...] = (
    "onboard", "change", "debug", "architecture", "test", "deliver",
)
LADDERS: tuple[str, ...] = ("L0", "L1", "L2", "L3", "L4", "onboarding")
EXECUTIONS: tuple[str, ...] = ("hat", "agent", "chain", "conductor")
COMPLEXITIES: tuple[str, ...] = ("trivial", "small", "medium", "large", "ambiguous")
USER_GATE_IDS: tuple[str, ...] = (
    "route_choice", "requirement_clarification", "environment_facts",
    "irreversible_action", "memory_confirmation",
)
COST_TIERS: tuple[str, ...] = ("low", "medium", "high")

# Hard execution policy: only developer may run as a main-CC hat.
# Everything else is a bounded perspective that must live in a sub-agent.
HAT_ELIGIBLE: tuple[str, ...] = ("developer",)
AGENT_ONLY: tuple[str, ...] = tuple(r for r in ROLES if r not in HAT_ELIGIBLE)

PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")