"""Claude Code hooks 安装/卸载（Phase 4 P4-6）。

位置：aiflow/tools/hooks.py
依赖：aiflow.core.write_policy、aiflow.tools.cc_skills、标准库。
被依赖：cli.py、tests。

边界（红线）：
- 只写 `~/.aiflow/` 与用户显式指定的 settings 文件；
- 默认 dry-run；只有显式要求才落盘（CLI 用 `--yes`）；
- 不改公司项目、不写项目 `.claude/`、不动其他 hook；
- 合并前备份 settings，原子写入；卸载只移除带 aiflow 标记的条目。

安装产物：
- `~/.aiflow/hooks/write_guard.py`（来自 cc_skills/conductor/hooks/write_guard.py）
- `~/.aiflow/hooks/write-policy.json`
- settings 里一条 PreToolUse 条目：
  `python3 -I <script> --policy <policy>`
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.core.write_policy import build_policy
from aiflow.tools.cc_skills import default_source_dir

TOOL_NAME = "hooks"
_MATCHER = "Write|Edit|MultiEdit|NotebookEdit|Bash|Agent|Task"
_MARKER = ".aiflow/hooks/write_guard.py"


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def source_script() -> Path:
    return default_source_dir() / "conductor" / "hooks" / "write_guard.py"


def _paths(
    *,
    home: str | Path | None = None,
    settings_path: str | Path | None = None,
) -> dict[str, Path]:
    home_path = Path(home).expanduser() if home else Path.home()
    hooks_dir = home_path / ".aiflow" / "hooks"
    settings = Path(settings_path).expanduser() if settings_path else home_path / ".claude" / "settings.json"
    if settings.is_symlink():
        settings = settings.resolve()
    return {
        "home": home_path,
        "hooks_dir": hooks_dir,
        "script": hooks_dir / "write_guard.py",
        "policy": hooks_dir / "write-policy.json",
        "settings": settings,
        "backups": home_path / ".aiflow" / "backups",
    }


def _command(
    script: Path,
    policy: Path,
    *,
    os_name: str | None = None,
    python_exe: str | None = None,
) -> str:
    """生成 hook 命令。

    POSIX 继续用 PATH 上的 `python3`（可移动、无需写死 runtime 路径）；
    Windows 没有 `python3`（绿色 runtime 只有 `python.exe`），必须用当前
    解释器的绝对路径，否则 write guard 会静默失效。
    """
    name = os_name or os.name
    if name == "nt":
        exe = python_exe or sys.executable
        # list2cmdline 按 cmd.exe 规则给含空格的路径加引号。
        return subprocess.list2cmdline([
            exe, "-I", str(script), "--policy", str(policy),
        ])
    return (
        f"python3 -I {shlex.quote(str(script))} "
        f"--policy {shlex.quote(str(policy))}"
    )


def _is_ours(command: str) -> bool:
    normalized = command.replace("\\", "/")
    return _MARKER in normalized


def _read_settings(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.exists():
        return {}, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"cannot read settings {path}: {exc}"
    if not isinstance(data, dict):
        return None, f"invalid settings (expected object): {path}"
    return data, None


def _pre_tool_use(settings: dict[str, Any]) -> tuple[list[Any] | None, str | None]:
    hooks = settings.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        return None, "settings.hooks must be an object"
    entries = hooks.setdefault("PreToolUse", [])
    if not isinstance(entries, list):
        return None, "settings.hooks.PreToolUse must be a list"
    return entries, None


def _strip_ours(entries: list[Any]) -> tuple[list[Any], int]:
    kept_entries: list[Any] = []
    removed = 0
    for entry in entries:
        if not isinstance(entry, dict):
            kept_entries.append(entry)
            continue
        hook_list = entry.get("hooks")
        if not isinstance(hook_list, list):
            kept_entries.append(entry)
            continue
        kept_hooks = [
            hook for hook in hook_list
            if not (isinstance(hook, dict) and _is_ours(str(hook.get("command") or "")))
        ]
        removed += len(hook_list) - len(kept_hooks)
        if kept_hooks:
            entry["hooks"] = kept_hooks
            kept_entries.append(entry)
    return kept_entries, removed


def _atomic_write_bytes(path: Path, data: bytes, *, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".aiflow-tmp")
    temp.write_bytes(data)
    if mode is not None:
        try:
            temp.chmod(mode)
        except OSError:
            pass
    os.replace(temp, path)


def _write_json(path: Path, data: dict[str, Any]) -> None:
    _atomic_write_bytes(
        path,
        (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )


def _backup(settings_path: Path, backups_dir: Path) -> Path | None:
    if not settings_path.exists():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = backups_dir / f"settings-{stamp}.json"
    shutil.copy2(settings_path, target)
    return target


def _existing_conductor_roots(path: Path) -> list[str]:
    """保留已有 policy 的 conductor_roots（重装/刷新未显式传时）。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    roots = data.get("conductor_roots") if isinstance(data, dict) else None
    return [str(r) for r in roots] if isinstance(roots, list) else []


def install(
    *,
    home: str | Path | None = None,
    settings_path: str | Path | None = None,
    dry_run: bool = False,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    extra_allowed: Iterable[str] | None = None,
    extra_globs: Iterable[str] | None = None,
    conductor_roots: Iterable[str] | None = None,
) -> ToolResult:
    """安装 write guard（默认只计划；dry_run=False 才落盘）。"""
    paths = _paths(home=home, settings_path=settings_path)
    src = source_script()
    if not src.is_file():
        return _failure(f"write guard source not found: {src}")

    settings, err = _read_settings(paths["settings"])
    if err:
        return _failure(err, actions=["fix or move the malformed settings file; nothing was written"])
    assert settings is not None
    entries, err = _pre_tool_use(settings)
    if err:
        return _failure(err, actions=["fix settings.hooks; nothing was written"])
    assert entries is not None

    command = _command(paths["script"], paths["policy"])
    kept, removed = _strip_ours(entries)
    new_entries = kept + [{"matcher": _MATCHER, "hooks": [{"type": "command", "command": command}]}]
    settings["hooks"]["PreToolUse"] = new_entries

    if conductor_roots is None:
        conductor_roots = _existing_conductor_roots(paths["policy"])
    policy = build_policy(
        vault_root=vault_root,
        data_root=data_root,
        home=paths["home"],
        extra_allowed=extra_allowed,
        extra_globs=extra_globs,
        conductor_roots=conductor_roots,
    )

    actions = [
        {"action": "write", "path": str(paths["script"]), "source": str(src)},
        {"action": "write", "path": str(paths["policy"])},
        {"action": "update", "path": str(paths["settings"]), "replaced_entries": removed},
    ]
    if dry_run:
        return make_success(
            TOOL_NAME,
            data={
                "dry_run": True,
                "settings": str(paths["settings"]),
                "actions": actions,
                "policy": policy,
            },
        )

    backup_path: Path | None = None
    try:
        _atomic_write_bytes(paths["script"], src.read_bytes(), mode=0o755)
        _write_json(paths["policy"], policy)
        backup_path = _backup(paths["settings"], paths["backups"])
        _write_json(paths["settings"], settings)
    except OSError as exc:
        return _failure(
            f"install failed: {exc}",
            actions=[f"check permissions under {paths['home']}; a settings backup may exist"],
        )

    return make_success(
        TOOL_NAME,
        data={
            "dry_run": False,
            "settings": str(paths["settings"]),
            "script": str(paths["script"]),
            "policy": str(paths["policy"]),
            "backup": str(backup_path) if backup_path else None,
            "replaced_entries": removed,
            "protected_roots": policy.get("protected_roots", []),
            "allowed_roots": policy.get("allowed_roots", []),
        },
    )


def uninstall(
    *,
    home: str | Path | None = None,
    settings_path: str | Path | None = None,
    dry_run: bool = False,
) -> ToolResult:
    """移除 aiflow 安装的 hook；保留用户其他配置/备份/日志。"""
    paths = _paths(home=home, settings_path=settings_path)
    settings, err = _read_settings(paths["settings"])
    if err:
        return _failure(err, actions=["fix or move the malformed settings file; nothing was written"])
    assert settings is not None

    entries: list[Any] = []
    hooks = settings.get("hooks")
    if isinstance(hooks, dict) and isinstance(hooks.get("PreToolUse"), list):
        entries = hooks["PreToolUse"]
    kept, removed = _strip_ours(entries)
    changed = removed > 0
    if changed:
        settings["hooks"]["PreToolUse"] = kept

    actions = [
        {"action": "remove", "path": str(paths["script"]), "exists": paths["script"].is_file()},
        {"action": "remove", "path": str(paths["policy"]), "exists": paths["policy"].is_file()},
        {"action": "update", "path": str(paths["settings"]), "removed_entries": removed},
    ]
    if dry_run:
        return make_success(TOOL_NAME, data={"dry_run": True, "actions": actions})

    backup_path: Path | None = None
    try:
        if changed:
            backup_path = _backup(paths["settings"], paths["backups"])
            _write_json(paths["settings"], settings)
        for key in ("script", "policy"):
            target = paths[key]
            if target.exists():
                target.unlink()
    except OSError as exc:
        return _failure(f"uninstall failed: {exc}")

    return make_success(
        TOOL_NAME,
        data={
            "dry_run": False,
            "removed_entries": removed,
            "settings_changed": changed,
            "backup": str(backup_path) if backup_path else None,
            "actions": actions,
        },
    )


def refresh_policy(
    *,
    home: str | Path | None = None,
    dry_run: bool = False,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
    extra_allowed: Iterable[str] | None = None,
    extra_globs: Iterable[str] | None = None,
    conductor_roots: Iterable[str] | None = None,
) -> ToolResult:
    """按当前 vault/data 注册表重算策略（不改 settings/脚本）。"""
    paths = _paths(home=home)
    if conductor_roots is None:
        conductor_roots = _existing_conductor_roots(paths["policy"])
    policy = build_policy(
        vault_root=vault_root,
        data_root=data_root,
        home=paths["home"],
        extra_allowed=extra_allowed,
        extra_globs=extra_globs,
        conductor_roots=conductor_roots,
    )
    if dry_run:
        return make_success(
            TOOL_NAME,
            data={"dry_run": True, "policy_path": str(paths["policy"]), "policy": policy},
        )
    try:
        _write_json(paths["policy"], policy)
    except OSError as exc:
        return _failure(f"cannot write policy: {exc}")
    return make_success(
        TOOL_NAME,
        data={
            "dry_run": False,
            "policy_path": str(paths["policy"]),
            "protected_roots": policy.get("protected_roots", []),
            "allowed_roots": policy.get("allowed_roots", []),
        },
    )


def status(
    *,
    home: str | Path | None = None,
    settings_path: str | Path | None = None,
) -> ToolResult:
    """只读报告安装状态；settings 坏掉也返回可诊断结果。"""
    paths = _paths(home=home, settings_path=settings_path)
    settings, err = _read_settings(paths["settings"])
    installed = False
    if settings is not None:
        hooks = settings.get("hooks")
        entries = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
        if isinstance(entries, list):
            installed = any(
                isinstance(entry, dict)
                and any(
                    isinstance(hook, dict) and _is_ours(str(hook.get("command") or ""))
                    for hook in (entry.get("hooks") or [])
                )
                for entry in entries
            )

    policy: dict[str, Any] | None = None
    policy_error: str | None = None
    if paths["policy"].is_file():
        try:
            policy = json.loads(paths["policy"].read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            policy_error = str(exc)

    return make_success(
        TOOL_NAME,
        data={
            "installed": installed,
            "settings": str(paths["settings"]),
            "settings_error": err,
            "script": str(paths["script"]),
            "script_exists": paths["script"].is_file(),
            "policy": str(paths["policy"]),
            "policy_exists": paths["policy"].is_file(),
            "policy_error": policy_error,
            "protected_roots": (policy or {}).get("protected_roots", []),
            "allowed_roots": (policy or {}).get("allowed_roots", []),
            "allowed_globs": (policy or {}).get("allowed_globs", []),
            "bash_policy": (policy or {}).get("bash_policy"),
            "log_path": (policy or {}).get("log_path"),
        },
    )