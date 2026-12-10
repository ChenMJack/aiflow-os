"""Project phase state machine（Phase 1 P1-2）。

单一来源：CLI `state set` 与契约测试共用。规则见本文件与
`docs/schema/state.schema.yaml`（历史说明在 `docs/HISTORY/`）：

- 任意状态 -> blocked；
- 失败可回退：review -> development，test -> development/requirement；
- done/maintenance -> requirement（新需求/回归）。
"""
from __future__ import annotations

PHASES: tuple[str, ...] = (
    "docs_only", "code_init", "requirement", "development",
    "review", "test", "done", "maintenance", "blocked",
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "docs_only": {"code_init", "blocked"},
    "code_init": {"requirement", "blocked"},
    "requirement": {"development", "requirement", "blocked"},
    "development": {"review", "development", "blocked"},
    "review": {"test", "development", "blocked"},
    "test": {"done", "development", "requirement", "blocked"},
    "done": {"requirement", "blocked"},
    "maintenance": {"requirement", "blocked"},
    "blocked": set(PHASES) - {"blocked"},
}


def can_transition(src: str, dst: str) -> bool:
    """阶段转移是否允许；未知 src 一律拒绝。"""
    return dst in ALLOWED_TRANSITIONS.get(src, set())


def allowed_targets(src: str) -> tuple[str, ...]:
    return tuple(sorted(ALLOWED_TRANSITIONS.get(src, set())))