"""policy（契约 §4.2 / §4.3 / D22 / N11）。

位置：aiflow/core/policy.py —— 安全闸门。三档 + 作用域 + 持久化。
依赖：aiflow.core.result.PolicyDecision、pyyaml。
被依赖：所有 tools/*、graphs/*。

优先级（高 → 低）：
  1. 硬编码底线（危险命令 / force push / 受保护分支）→ 永远 deny
  2. 项目 policy（工具侧 data/workspaces/<name>_<hash>/policy.yaml）
  3. 全局 policy（~/.aiflow/policy.global.yaml）
  4. 默认档 _DEFAULT_MODES

三档行为：
  allow                → 直接执行
  deny                 → 直接拒绝
  always_ask           → 每次都 ask
  ask_once_then_allow  → approved=True 时直接 allow，否则 ask

向后兼容：ActionContext.project_root 为 None 时不加载 policy 文件，
走默认档 + 硬编码底线。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from aiflow.core import paths
from aiflow.core.result import PolicyDecision


# ---------------------------------------------------------------------------
# 输入结构
# ---------------------------------------------------------------------------

@dataclass
class WorkspacePolicy:
    write_paths: list[str] = field(default_factory=list)
    readonly_paths: list[str] = field(default_factory=list)
    allow_modify_outside_write_paths: bool = False


@dataclass
class ActionContext:
    action: str
    command: str | None = None
    target_path: str | None = None
    source_path: str | None = None
    target_branch: str | None = None
    workspace: WorkspacePolicy | None = None
    # P0-9：source_path 的兜底根（空 workspace 时用它判断可读范围）
    source_root: Path | None = None
    # 阶段 4 新增：为 None 时不加载 policy 文件（向后兼容）
    project_root: Path | None = None


# ---------------------------------------------------------------------------
# 硬编码底线（§4.2）
# ---------------------------------------------------------------------------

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

# 动作级默认档
_DEFAULT_MODES: dict[str, str] = {
    "ping":                "allow",
    "git_status":          "allow",
    "git_diff":            "allow",
    "git_list_conflicts":  "allow",
    "build":               "allow",
    "run":                 "allow",  # W1-2：host 本地进程，argv 化且仍过危险命令底线
    "scp_put":             "allow",
    "service_logs":        "allow",
    "deploy":              "ask_once_then_allow",
    "restart_service":     "ask_once_then_allow",
    "git_commit":          "ask_once_then_allow",
    "git_push":            "always_ask",
    "git_push_feature":    "always_ask",
    "attach_gdb":          "always_ask",
    "git_push_main":       "deny",
}
_UNKNOWN_MODE = "ask_once_then_allow"


def scan_dangerous_patterns(command: str) -> list[str]:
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


def approval_hint(action: str, scope: str = "global") -> str:
    """可执行的确认提示。

    `policy approve` 只对已存在的规则生效；`always_ask` 不受 approve 影响。
    所以先给出直接放行，再给 ask_once_then_allow + approve 的组合。
    """
    profile = " --profile <profile>" if scope == "project" else ""
    return (
        f"approve with: aiflow policy set {action} allow --scope {scope}{profile} "
        f"(or `aiflow policy set {action} ask_once_then_allow --scope {scope}{profile}` "
        f"then `aiflow policy approve {action} --scope {scope}{profile}`)"
    )


# ---------------------------------------------------------------------------
# Workspace 越界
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
    target = Path(target_path).resolve()
    if _in_any_path(target, workspace.readonly_paths):
        return _deny(f"path is read-only: {target}")
    if _in_any_path(target, workspace.write_paths):
        return None
    if workspace.allow_modify_outside_write_paths:
        return _ask("always_ask", f"outside write_paths (override allowed): {target}")
    return _deny(f"outside write_paths: {target}")


def check_workspace_read(
    source_path: str,
    workspace: WorkspacePolicy,
    fallback_root: Path | None = None,
) -> PolicyDecision | None:
    """P0-9：source_path 读操作校验。

    在 write_paths ∪ readonly_paths 内 → 放行（读只读目录是允许的）。
    空 workspace（两个 paths 都空）且 fallback_root 非空 → 用 fallback_root 兜底，
    避免"用户没配 workspace 时 scp_put 全拦"的回归。
    都不在 → 按 allow_modify_outside_write_paths 决定 ask/deny。
    """
    src = Path(source_path).resolve()

    if not workspace.write_paths and not workspace.readonly_paths and fallback_root is not None:
        try:
            src.relative_to(fallback_root.resolve())
            return None
        except ValueError:
            return _deny(f"source outside profile.root: {src}")

    if _in_any_path(src, workspace.write_paths) or _in_any_path(src, workspace.readonly_paths):
        return None
    if workspace.allow_modify_outside_write_paths:
        return _ask("always_ask", f"source outside workspace (override allowed): {src}")
    return _deny(f"source outside workspace: {src}")


# ---------------------------------------------------------------------------
# PolicyStore（三档 + 作用域 + 持久化）
# ---------------------------------------------------------------------------

VALID_MODES = frozenset({"allow", "deny", "always_ask", "ask_once_then_allow"})
VALID_SCOPES = frozenset({"project", "global"})


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_global_policy_path() -> Path:
    return Path.home() / ".aiflow" / "policy.global.yaml"


def default_project_policy_path(project_root: Path) -> Path:
    """项目级 policy 路径在工具侧 data/workspaces/<name>_<hash>/policy.yaml。

    P0-12：不在 project_root 下建 .aiflow/，与无痕原则（README §6.2）一致。
    """
    return paths.default_workspace_dir(project_root) / "policy.yaml"


@dataclass
class PolicyRule:
    mode: str
    approved: bool = False
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"mode": self.mode, "approved": self.approved, "updated_at": self.updated_at}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PolicyRule":
        return cls(
            mode=d.get("mode", ""),
            approved=bool(d.get("approved", False)),
            updated_at=d.get("updated_at", ""),
        )


class PolicyStore:
    """policy 状态容器。global_path / project_path 均可为 None（不加载/不写入）。"""

    def __init__(self, global_path: Path | None, project_path: Path | None):
        self.global_path = global_path
        self.project_path = project_path
        self._global: dict[str, PolicyRule] = {}
        self._project: dict[str, PolicyRule] = {}
        self._load()

    def _load_file(self, path: Path | None) -> dict[str, PolicyRule]:
        if path is None or not path.exists():
            return {}
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            return {}
        rules_raw = data.get("rules", {}) if isinstance(data, dict) else {}
        result: dict[str, PolicyRule] = {}
        for action, rule_dict in rules_raw.items():
            if isinstance(rule_dict, dict):
                result[action] = PolicyRule.from_dict(rule_dict)
        return result

    def _save_file(self, path: Path, rules: dict[str, PolicyRule]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": 1,
            "rules": {k: v.to_dict() for k, v in rules.items()},
        }
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=True), encoding="utf-8")

    def _load(self) -> None:
        self._global = self._load_file(self.global_path)
        self._project = self._load_file(self.project_path)

    def save(self) -> None:
        if self.global_path is not None:
            self._save_file(self.global_path, self._global)
        if self.project_path is not None:
            self._save_file(self.project_path, self._project)

    # ---- 查询 ----

    def get_rule(self, action: str) -> tuple[PolicyRule | None, str]:
        """返回 (rule, source)。source ∈ {'project', 'global', 'none'}。"""
        if action in self._project:
            return self._project[action], "project"
        if action in self._global:
            return self._global[action], "global"
        return None, "none"

    def effective_mode(self, action: str) -> tuple[str, bool, str]:
        """返回 (mode, approved, source)。"""
        rule, source = self.get_rule(action)
        if rule is not None:
            return rule.mode, rule.approved, source
        return _DEFAULT_MODES.get(action, _UNKNOWN_MODE), False, "default"

    # ---- 写入 ----

    def set_rule(self, action: str, mode: str, scope: str) -> None:
        if mode not in VALID_MODES:
            raise ValueError(f"invalid mode: {mode} (allowed: {sorted(VALID_MODES)})")
        if scope not in VALID_SCOPES:
            raise ValueError(f"invalid scope: {scope} (allowed: {sorted(VALID_SCOPES)})")
        rule = PolicyRule(mode=mode, approved=False, updated_at=_now_iso())
        if scope == "project":
            self._project[action] = rule
        else:
            self._global[action] = rule
        self.save()

    def mark_approved(self, action: str, scope: str) -> bool:
        target = self._project if scope == "project" else self._global
        if action in target:
            target[action].approved = True
            target[action].updated_at = _now_iso()
            self.save()
            return True
        return False

    def revoke(self, action: str, scope: str) -> bool:
        target = self._project if scope == "project" else self._global
        if action in target:
            del target[action]
            self.save()
            return True
        return False

    # ---- 展示 ----

    def show(self) -> dict[str, Any]:
        def dump(d: dict[str, PolicyRule]) -> dict[str, Any]:
            return {k: v.to_dict() for k, v in sorted(d.items())}
        return {
            "global_path": str(self.global_path) if self.global_path else None,
            "project_path": str(self.project_path) if self.project_path else None,
            "global_rules": dump(self._global),
            "project_rules": dump(self._project),
        }


def make_policy_store(project_root: Path | None) -> PolicyStore:
    """按 project_root 构造 store。project_root=None 时只加载全局。"""
    gp = default_global_policy_path()
    pp = default_project_policy_path(project_root) if project_root else None
    return PolicyStore(gp, pp)


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def check(ctx: ActionContext) -> PolicyDecision:
    # 1) 硬编码底线：永远 deny，任何配置都不能覆盖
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

    # 2) workspace 越界（P0-9：target_path 和 source_path 分别校验）
    if ctx.workspace is not None:
        if ctx.target_path:
            w = check_workspace(ctx.target_path, ctx.workspace)
            if w is not None:
                return w
        if ctx.source_path:
            w = check_workspace_read(ctx.source_path, ctx.workspace, ctx.source_root)
            if w is not None:
                return w

    # 3) 三档：有 project_root 就走 store，否则走默认档
    if ctx.project_root is not None:
        store = make_policy_store(ctx.project_root)
        mode, approved, source = store.effective_mode(ctx.action)
    else:
        mode = _DEFAULT_MODES.get(ctx.action, _UNKNOWN_MODE)
        approved = False
        source = "default"

    # 4) mode → action
    if mode == "allow":
        return _allow(f"{ctx.action} allowed (source={source})")
    if mode == "deny":
        return _deny(f"{ctx.action} denied by policy (source={source})")
    if mode == "always_ask":
        return _ask("always_ask", f"{ctx.action} requires confirmation (source={source})")
    # ask_once_then_allow
    if approved:
        return _allow(f"{ctx.action} allowed (approved once, source={source})")
    return _ask("ask_once_then_allow", f"{ctx.action} requires first-time confirmation (source={source})")
