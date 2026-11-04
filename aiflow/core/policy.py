"""安全闸门最小版（契约 §4.2 / §4.3 / N11 / D22）。

位置：aiflow/core/policy.py —— 所有工具函数入口处的安全检查。
依赖：aiflow.core.result.PolicyDecision。
被依赖：tools/ping.py、阶段 1 起的 tools/*。

阶段 0 范围：
  - 硬编码底线 deny（force push / 受保护分支 / rm -rf root / 危险 shell）
  - 动作级默认档（allow / ask / deny）
  - workspace 越界检查（write_paths / readonly_paths / allow_modify_outside）

阶段 0 不做（留给阶段 4）：
  - ask_once_then_allow 的"问过一次"状态
  - policy.yaml 全局/项目作用域
  - gate 交互（本模块只返回 PolicyDecision，工具层决定后续动作）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from aiflow.core.result import PolicyDecision


# ---------------------------------------------------------------------------
# 输入结构
# ---------------------------------------------------------------------------

@dataclass
class WorkspacePolicy:
    """profile.workspace 的最小投影，阶段 2 从 profile.yaml 填充。"""
    write_paths: list[str] = field(default_factory=list)
    readonly_paths: list[str] = field(default_factory=list)
    allow_modify_outside_write_paths: bool = False


@dataclass
class ActionContext:
    """一次工具调用需要 policy 知道的全部信息。"""
    action: str                                # ping / git_push / apply_patch / scp_put / ssh_run / ...
    command: str | None = None                 # 命令字符串（argv 模式则留 None）
    target_path: str | None = None             # 写/部署/拷贝目标
    source_path: str | None = None             # 拷贝源
    target_branch: str | None = None           # git push 目标分支
    workspace: WorkspacePolicy | None = None   # 有写操作时传入


# ---------------------------------------------------------------------------
# 硬编码底线（§4.2，只保留少量明确模式，不追求完备）
# ---------------------------------------------------------------------------

# 危险 shell 模式：命中即 deny，用户走 CLI 人工执行
_DANGEROUS_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("shell_pipe_exec",   re.compile(r"\b(curl|wget)\b[^|;]*\|\s*(bash|sh|zsh)\b")),
    ("rm_recursive_root", re.compile(r"\brm\s+-(rf|fr|r|f)[a-z]*\s+(/|~|\$HOME)(\s|$)")),
    ("dd_write_disk",     re.compile(r"\bdd\b[^;|]*\bif=[^;|]*\bof=/dev/(sd|nvme|mmcblk)")),
    ("mkfs",              re.compile(r"\bmkfs(\.[a-z0-9]+)?\b")),
    ("redirect_dev_sd",   re.compile(r">\s*/dev/(sd|nvme|mmcblk)")),
    ("chmod_777_root",    re.compile(r"\bchmod\s+777\s+/(\s|$)")),
]

_DEFAULT_PROTECTED_BRANCHES = ("main", "master")
_PROTECTED_BRANCH_PREFIXES = ("release/",)

# 动作级默认档（阶段 0 简化版，不是完整的 policy.yaml）
_DEFAULT_MODES: dict[str, str] = {
    "ping":             "allow",
    "git_status":       "allow",
    "build":            "allow",
    "service_logs":     "allow",
    "deploy":           "ask_once_then_allow",
    "restart_service":  "ask_once_then_allow",
    "git_push_feature": "always_ask",
    "attach_gdb":       "always_ask",
    "git_push_main":    "deny",
}
_UNKNOWN_MODE = "ask_once_then_allow"


def scan_dangerous_patterns(command: str) -> list[str]:
    """返回命中的危险 pattern 名，未命中返回空列表。"""
    if not command:
        return []
    return [name for name, rx in _DANGEROUS_PATTERNS if rx.search(command)]


def _is_force_push(command: str) -> bool:
    tokens = command.split()
    if "push" not in tokens:
        return False
    return any(t in tokens for t in ("--force", "--force-with-lease", "-f"))


def _is_protected_branch(branch: str) -> bool:
    if branch in _DEFAULT_PROTECTED_BRANCHES:
        return True
    return any(branch.startswith(p) for p in _PROTECTED_BRANCH_PREFIXES)


def _deny(reason: str) -> PolicyDecision:
    return PolicyDecision(action="deny", mode="deny", reason=reason)


def _ask(mode: str, reason: str) -> PolicyDecision:
    return PolicyDecision(action="ask", mode=mode, reason=reason)


def _allow(reason: str) -> PolicyDecision:
    return PolicyDecision(action="allow", mode="allow", reason=reason)


# ---------------------------------------------------------------------------
# workspace 越界
# ---------------------------------------------------------------------------

def _in_any_path(target: Path, paths: list[str]) -> bool:
    for p in paths:
        try:
            base = Path(p).resolve()
        except OSError:
            continue
        try:
            target.relative_to(base)
            return True
        except ValueError:
            continue
    return False


def check_workspace(target_path: str, workspace: WorkspacePolicy) -> PolicyDecision | None:
    """目标路径越界检查。返回 None 表示在写范围内。"""
    target = Path(target_path).resolve()

    if _in_any_path(target, workspace.readonly_paths):
        return _deny(f"path is read-only: {target}")

    if _in_any_path(target, workspace.write_paths):
        return None  # 允许

    if workspace.allow_modify_outside_write_paths:
        return _ask("always_ask", f"outside write_paths (override allowed): {target}")
    return _deny(f"outside write_paths: {target}")


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def check(ctx: ActionContext) -> PolicyDecision:
    # 1) 硬编码底线优先，policy.yaml 与默认档都不能覆盖
    if ctx.command:
        hits = scan_dangerous_patterns(ctx.command)
        if hits:
            return _deny(f"dangerous pattern: {','.join(hits)}")

        if ctx.action.startswith("git_push") and _is_force_push(ctx.command):
            return _deny("git push --force / -f is forbidden")

    if ctx.action.startswith("git_push"):
        branch = ctx.target_branch or ""
        if _is_protected_branch(branch):
            return _deny(f"push to protected branch: {branch}")

    # 2) workspace 越界
    if ctx.target_path and ctx.workspace is not None:
        w = check_workspace(ctx.target_path, ctx.workspace)
        if w is not None:
            return w

    # 3) 动作级默认
    mode = _DEFAULT_MODES.get(ctx.action, _UNKNOWN_MODE)
    if mode == "allow":
        return _allow(f"default: {ctx.action}")
    if mode == "deny":
        return _deny(f"deny-listed action: {ctx.action}")
    return _ask(mode, f"default: {ctx.action}")
