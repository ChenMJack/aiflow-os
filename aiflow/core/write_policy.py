"""Write policy for the opt-in Claude Code write guard（Phase 4 P4-6）。

位置：aiflow/core/write_policy.py
依赖：标准库 + pyyaml（复用仓库已有依赖）。
被依赖：aiflow/tools/hooks.py、tests。

边界：
- 本模块只**计算**策略（允许根、受保护公司根、路径匹配）；
- 不写文件、不安装 hook、不改 ~/.claude/settings.json；
- 真正的拦截脚本是 cc_skills/conductor/hooks/write_guard.py（stdlib-only），
  安装后由 Claude Code PreToolUse 调用。
"""
from __future__ import annotations

import fnmatch
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

from aiflow.core.paths import DATA_DIR, TOOL_ROOT, default_vault_root

# 子 agent 只允许写这些工具的路径；其余工具不处理。
WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
# Claude Code 各写工具里的路径字段（Write/Edit 用 file_path，NotebookEdit 用 notebook_path）。
PATH_KEYS = ("file_path", "notebook_path", "path")

# 默认允许子 agent 写 /tmp 下的 aiflow 实验目录；真实公司根不在这里。
DEFAULT_ALLOWED_GLOBS = ("/tmp/aiflow-*",)


def normalize_path(value: str | Path, *, cwd: str | Path | None = None) -> str:
    """展开 ~、相对路径按 cwd 解析，并 realpath（含软链）。"""
    raw = str(value)
    path = Path(os.path.expanduser(raw))
    if not path.is_absolute():
        path = Path(cwd or os.getcwd()) / path
    return os.path.realpath(str(path))


def is_under(path: str | Path, root: str | Path) -> bool:
    """路径边界判断；`/opt/App2` 不算 `/opt/App` 下。

    Windows 文件系统大小写不敏感，用 normcase 统一后再比较。
    """
    p = os.path.normcase(normalize_path(path))
    r = os.path.normcase(normalize_path(root)).rstrip(os.sep) or os.sep
    return p == r or p.startswith(r + os.sep)


def matches_glob(path: str | Path, pattern: str) -> bool:
    return fnmatch.fnmatch(normalize_path(path), pattern)


def payload_path(payload: dict[str, Any], *, cwd: str | Path | None = None) -> str | None:
    """从 hook payload 取写工具目标路径；返回规范化绝对路径。"""
    tool_input = payload.get("tool_input") or {}
    for key in PATH_KEYS:
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return normalize_path(value, cwd=cwd or payload.get("cwd"))
    return None


def _dedupe(paths: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in paths:
        value = normalize_path(item)
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


def collect_protected_roots(
    *,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
) -> list[str]:
    """汇总已登记项目的 code_root（vault 注册表 + data 工作区索引）。

    读不到/格式坏时跳过并继续；本函数不抛异常。
    """
    roots: list[str] = []

    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    vault_index = vault / "projects" / "index.yaml"
    if vault_index.is_file():
        try:
            data = yaml.safe_load(vault_index.read_text(encoding="utf-8")) or {}
            entries = data.get("projects") if isinstance(data, dict) else None
            for entry in entries or []:
                if isinstance(entry, dict) and entry.get("code_root"):
                    roots.append(str(entry["code_root"]))
        except (OSError, yaml.YAMLError):
            pass

    data_base = Path(data_root).expanduser().resolve() if data_root else DATA_DIR
    data_index = data_base / "workspaces" / "index.json"
    if data_index.is_file():
        try:
            data = json.loads(data_index.read_text(encoding="utf-8"))
            projects = data.get("projects") if isinstance(data, dict) else None
            if isinstance(projects, dict):
                roots.extend(str(key) for key in projects)
            elif isinstance(projects, list):
                roots.extend(str(item) for item in projects if isinstance(item, str))
        except (OSError, ValueError):
            pass

    # aiflow 自己的 data 子树是执行配置/缓存，不是公司源码；排除以免污染审计。
    return [root for root in _dedupe(roots) if not is_under(root, data_base)]


def build_policy(
    *,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    home: str | Path | None = None,
    extra_allowed: Iterable[str] | None = None,
    extra_globs: Iterable[str] | None = None,
    conductor_roots: Iterable[str] | None = None,
    conductor_agent_types: Iterable[str] | None = None,
) -> dict[str, Any]:
    """生成 write-policy.json 内容（纯数据，不落盘）。

    conductor_roots：显式授权的项目根；只有 conductor_agent_types 中的
    子 agent 可以写这些根并跑构建/本地 git。角色 agent（Explore/Plan）仍只读。
    """
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    data = Path(data_root).expanduser().resolve() if data_root else DATA_DIR
    home_path = Path(home).expanduser() if home else Path.home()

    allowed = _dedupe([str(vault), str(data), *(extra_allowed or [])])
    globs = list(dict.fromkeys([*DEFAULT_ALLOWED_GLOBS, *(extra_globs or [])]))
    log_path = home_path / ".aiflow" / "logs" / "write-guard.jsonl"
    protected = collect_protected_roots(vault_root=vault, data_root=data)
    conductors = _dedupe([str(p) for p in (conductor_roots or []) if str(p).strip()])
    conductor_types = list(dict.fromkeys(
        [str(t) for t in (conductor_agent_types or ["general-purpose"]) if str(t).strip()]
    ))

    return {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "enabled": True,
        "mode": "strict_subagent",
        "allowed_roots": allowed,
        "allowed_globs": globs,
        "protected_roots": protected,
        # 只在注册项目内生效；其他项目的子 agent 不受全局 hook 影响。
        "scope_roots": list(protected),
        "conductor_roots": conductors,
        "conductor_agent_types": conductor_types,
        "allow_conductor_nested_agents": True,
        "bash_policy": "deny_write_patterns",
        "allow_nested_agents": False,
        "audit_main_writes_to_protected": True,
        "log_path": str(log_path),
    }