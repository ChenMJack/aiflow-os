#!/usr/bin/env python3
"""aiflow write guard — Claude Code PreToolUse hook（Phase 4 P4-6）。

设计（严格子 agent 模式，2026-11-28 探测确认 CC 提供 agent_id/agent_type）：
- 主 CC（无 agent_id）：放行；写入已登记公司根只记审计日志。
- 子 agent（有 agent_id）：只允许写策略里的 allowed_roots / allowed_globs；
  公司源码、系统路径、其他项目一律拒绝，要求返回 patch/报告由主 CC 应用。
- Bash：子 agent 默认按写命令模式拒绝（best-effort，不是沙箱）。
- 嵌套 Agent：子 agent 默认不允许再派子 agent。

依赖：仅标准库。安装位置：~/.aiflow/hooks/write_guard.py
策略：$AIFLOW_WRITE_POLICY 或 ~/.aiflow/hooks/write-policy.json
日志：策略里的 log_path（默认 ~/.aiflow/logs/write-guard.jsonl）

失败语义：
- stdin 不是合法 JSON → 放行（不能让坏 hook 锁死编辑器）。
- 策略缺失/损坏 → 主 CC 放行，子 agent 的写/Bash/Agent 拒绝（fail-closed）。
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
PATH_KEYS = ("file_path", "notebook_path", "path")
AGENT_TOOLS = frozenset({"Agent", "Task"})

# Bash 写模式（best-effort；真正的沙箱不在本 hook 范围内）。
_BASH_WRITE_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:tee|cp|mv|rm|rmdir|mkdir|touch|chmod|chown|dd|truncate|install|patch)\b"
    r"|(?<![0-9])>{1,2}(?!&)(?!\s*/dev/null\b)"
    r"|\bsed\b[^\n]*\s-i"
    r"|\bperl\b[^\n]*\s-i"
    r"|\bgit\s+(?:apply|checkout|reset|clean|stash|commit|merge|rebase|pull|push|cherry-pick|revert)\b"
    r"|\b(?:python[0-9.]*|node)\s+(?:-c|-e)\b"
    r"|\b(?:bash|sh|zsh)\s+-c\b"
    r"|\b(?:curl|wget)\b[^\n]*(?:\s-o|\s-O)\b"
    # 解释器从 stdin / heredoc 执行脚本（例如 python3 - <<'PY'）
    r"|(?:^|[;&|]\s*)(?:python[0-9.]*|node)\s+(?:-|<<)"
    r"|(?:^|[;&|]\s*)(?:python[0-9.]*|node)\s+[^\n]*<<"
    # 构建/安装/远端写入
    r"|(?:^|[;&|]\s*)(?:scp|rsync|sftp|make|cmake|qmake|ninja|gcc|g\+\+|clang|cc)\b"
    r"|(?:^|[;&|]\s*)(?:pip|pip3|npm|yarn|pnpm)\s+(?:install|uninstall|add|remove)\b"
    # 系统/服务/进程操作
    r"|(?:^|[;&|]\s*)(?:systemctl|service|reboot|shutdown|poweroff|mount|umount|crontab|kill|pkill|killall)\b"
    # aiflow 自身的有副作用子命令（读命令仍放行）
    r"|(?:^|[;&|]\s*)aiflow\s+(?:build|run|deploy|clean|setup|edit|scaffold|import|company|runtime|rag|daemon|hooks|policy|state\s+set|handoff|knowledge\s+add|reference\s+add|case\s+(?:save|delete)|docs\s+(?:new|generate)|project\s+(?:remember|candidates\s+(?:confirm|discard)|migrate|rollback|sync-profile)|conductor\s+(?:start|stage|role))\b"
    # 解包/链接/属性/awk inplace
    r"|(?:^|[;&|]\s*)(?:tar|unzip|7z)\b[^\n]*(?:\s-x|\s-e|\sextract)"
    r"|(?:^|[;&|]\s*)(?:ln|mkfifo|mknod|setfacl|chattr)\b"
    r"|\bawk\b[^\n]*-i\s*inplace",
    re.IGNORECASE,
)


# conductor 子 agent 允许构建/本地 git，但仍拒绝系统/远端/破坏性操作。
_BASH_DANGEROUS_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:rm|rmdir|dd|shutdown|reboot|poweroff|mount|umount|systemctl|service|"
    r"kill|pkill|killall|chmod|chown|scp|rsync|ssh|curl|wget)\b"
    r"|(?:^|[;&|]\s*)(?:bash|sh|zsh)\s+-c\b"
    r"|(?:^|[;&|]\s*)(?:python[0-9.]*|node)\s+(?:-c|<<|-)\b"
    r"|\bgit\s+(?:push|clean|reset\s+--hard|checkout\s+--)\b"
    r"|(?:^|[;&|]\s*)aiflow\s+(?:deploy|hooks|policy|company|runtime|rag)\b"
    r"|(?<![0-9])>{1,2}(?!&)(?!\s*/dev/null\b)\s*(?:/|~)",
    re.IGNORECASE,
)


def normalize_path(value: str, *, cwd: str | None = None) -> str:
    path = Path(os.path.expanduser(value))
    if not path.is_absolute():
        path = Path(cwd or os.getcwd()) / path
    return os.path.realpath(str(path))


def is_under(path: str, root: str) -> bool:
    p = os.path.normcase(normalize_path(path))
    r = os.path.normcase(normalize_path(root)).rstrip(os.sep) or os.sep
    return p == r or p.startswith(r + os.sep)


_COMMAND_PATH_RE = re.compile(
    r"(?<![\w.-])(?:/[^\s\"'`;|&()<>]+"        # POSIX 绝对路径
    r"|[A-Za-z]:[\\/][^\s\"'`;|&()<>]*"        # Windows 盘符绝对路径
    r"|\\\\[^\s\"'`;|&()<>]+)"                 # Windows UNC 路径
)


def command_mentions_root(command: str, root: str) -> bool:
    """命令里的绝对路径 token 是否落在 root 下（路径段匹配，不是子串）。"""
    for token in _COMMAND_PATH_RE.findall(command):
        if is_under(token, root):
            return True
    return False


def matches_glob(path: str, pattern: str) -> bool:
    return fnmatch.fnmatch(normalize_path(path), pattern)


def payload_path(payload: dict[str, Any]) -> str | None:
    tool_input = payload.get("tool_input") or {}
    cwd = payload.get("cwd")
    for key in PATH_KEYS:
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return normalize_path(value, cwd=cwd)
    return None


_BYPASS_TTL_SECONDS = 600


def _state_file(payload: dict[str, Any]) -> Path | None:
    """Per session+agent denial state; None for main CC or unwritable env."""
    agent_id = payload.get("agent_id")
    if not agent_id:
        return None
    session_id = payload.get("session_id") or "session"
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{session_id}_{agent_id}")[:120]
    base = os.environ.get("AIFLOW_WRITE_GUARD_STATE")
    root = Path(base).expanduser() if base else Path.home() / ".aiflow" / "logs" / "write-guard-state"
    return root / f"{safe}.json"


def _load_denials(payload: dict[str, Any]) -> list[dict[str, Any]]:
    path = _state_file(payload)
    if path is None or not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("denials") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    cutoff = time.time() - _BYPASS_TTL_SECONDS
    return [
        row for row in rows
        if isinstance(row, dict) and isinstance(row.get("ts"), (int, float)) and row["ts"] >= cutoff
    ]


def _save_denials(payload: dict[str, Any], denials: list[dict[str, Any]]) -> None:
    path = _state_file(payload)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"denials": denials}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def _remember_denial(payload: dict[str, Any], *, tool: str, path: str | None, command: str) -> None:
    if not payload.get("agent_id"):
        return
    denials = _load_denials(payload)
    denials.append({
        "ts": time.time(),
        "tool": tool,
        "path": path,
        "command": command[:200],
    })
    _save_denials(payload, denials[-50:])


def _mark_bypass(
    payload: dict[str, Any],
    result: dict[str, Any],
    denials: list[dict[str, Any]],
) -> dict[str, Any]:
    """Flag (and for same-path retries, deny) write-capable calls after a denial."""
    if not denials:
        return result
    tool = str(payload.get("tool_name") or "")
    path = payload_path(payload)
    command = str((payload.get("tool_input") or {}).get("command") or "")
    if path and any(d.get("path") == path for d in denials):
        return _deny(
            "aiflow write guard: guard_bypass detected; same path was already denied "
            "for this subagent. Return a patch/report and let the main CC apply it.",
            path=path,
        ) | {"bypass": True, "prior_denials": len(denials)}
    if tool == "Bash":
        suspicious = bool(command) and (
            any(d.get("path") and d["path"] in command for d in denials)
            or bool(_BASH_WRITE_RE.search(command))
        )
        if suspicious:
            return {**result, "bypass": True, "prior_denials": len(denials)}
        return result
    if tool in WRITE_TOOLS or tool in AGENT_TOOLS:
        return {**result, "bypass": True, "prior_denials": len(denials)}
    return result


def load_policy(path: str | Path | None = None) -> tuple[dict[str, Any] | None, str | None]:
    """返回 (policy, error)。路径优先级：显式参数 > 环境变量 > ~/.aiflow。"""
    if path is None:
        env = os.environ.get("AIFLOW_WRITE_POLICY")
        path = env if env else str(Path.home() / ".aiflow" / "hooks" / "write-policy.json")
    policy_path = Path(path).expanduser()
    if not policy_path.is_file():
        return None, f"write policy not found: {policy_path}"
    try:
        data = json.loads(policy_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"cannot read write policy {policy_path}: {exc}"
    if not isinstance(data, dict):
        return None, f"invalid write policy (expected object): {policy_path}"
    return data, None


def _allow(reason: str, *, path: str | None = None, protected: bool = False) -> dict[str, Any]:
    return {"decision": "allow", "reason": reason, "path": path, "protected": protected}


def _deny(reason: str, *, path: str | None = None) -> dict[str, Any]:
    return {"decision": "deny", "reason": reason, "path": path, "protected": False}


def decide(
    payload: dict[str, Any],
    policy: dict[str, Any] | None,
    *,
    policy_error: str | None = None,
) -> dict[str, Any]:
    """纯决策函数（方便单测）；不写日志、不打印。"""
    tool = str(payload.get("tool_name") or "")
    agent_id = payload.get("agent_id")
    actor = "subagent" if agent_id else "main"
    path = payload_path(payload)

    if policy is None:
        if actor == "main":
            return _allow("policy unavailable; main agent allowed")
        if tool in WRITE_TOOLS or tool == "Bash" or tool in AGENT_TOOLS:
            reason = policy_error or "write policy unavailable"
            return _deny(f"aiflow write guard: {reason}; subagents are read-only until `aiflow hooks refresh-policy` runs.")
        return _allow("policy unavailable; non-write tool allowed")

    if policy.get("enabled") is False:
        return _allow("write guard disabled by policy")

    allowed_roots = [str(r) for r in (policy.get("allowed_roots") or [])]
    allowed_globs = [str(g) for g in (policy.get("allowed_globs") or [])]
    protected = [str(r) for r in (policy.get("protected_roots") or [])]
    scope = [str(r) for r in (policy.get("scope_roots") or protected)]
    conductor_roots = [str(r) for r in (policy.get("conductor_roots") or [])]
    conductor_types = {str(t) for t in (policy.get("conductor_agent_types") or [])}

    if actor == "main":
        is_protected = bool(path) and any(is_under(path, root) for root in protected)
        return _allow("main agent allowed", path=path, protected=is_protected)

    agent_type = payload.get("agent_type") or "subagent"
    tool_input = payload.get("tool_input") or {}
    command = str(tool_input.get("command") or "")
    cwd = payload.get("cwd")

    # 只在 aiflow 已登记公司项目内生效：cwd 在项目内，或目标/命令命中项目根。
    # 其他项目的子 agent 不受影响（全局 hook 的 blast radius 控制）。
    target_protected = bool(path) and any(is_under(path, root) for root in protected)
    cwd_in_scope = bool(cwd) and any(is_under(cwd, root) for root in scope)
    command_hits_protected = bool(command) and any(
        command_mentions_root(command, root) for root in protected
    )
    conductor_hit = bool(conductor_roots) and (
        (bool(path) and any(is_under(path, root) for root in conductor_roots))
        or (bool(cwd) and any(is_under(cwd, root) for root in conductor_roots))
        or (bool(command) and any(
            command_mentions_root(command, root) for root in conductor_roots
        ))
    )
    is_conductor = agent_type in conductor_types and conductor_hit
    if not (target_protected or cwd_in_scope or command_hits_protected or conductor_hit):
        return _allow("outside aiflow scope; no-op")

    if is_conductor:
        if tool in WRITE_TOOLS:
            if path is None:
                return _allow("conductor write without a recognized path field", path=None)
            if any(is_under(path, root) for root in conductor_roots) or any(
                is_under(path, root) for root in allowed_roots
            ) or any(matches_glob(path, pattern) for pattern in allowed_globs):
                return _allow("conductor write inside authorized root", path=path)
            return _deny(
                f"aiflow write guard: conductor may not write {path}; "
                f"conductor roots: {', '.join(conductor_roots)}",
                path=path,
            )
        if tool == "Bash":
            bash_policy = str(policy.get("bash_policy") or "deny_write_patterns")
            if bash_policy == "deny":
                return _deny(
                    "aiflow write guard: subagent Bash is disabled; use Read/Grep/Glob."
                )
            if _BASH_DANGEROUS_RE.search(command):
                return _deny(
                    "aiflow write guard: conductor shell command is system/destructive; "
                    "build and local git are allowed, deploy/systemctl are not."
                )
            return _allow("conductor Bash allowed (build/local git)")
        if tool in AGENT_TOOLS:
            if policy.get("allow_conductor_nested_agents") is True:
                return _allow("conductor may spawn read-only role agents")
            return _deny(
                "aiflow write guard: conductor nested agents disabled by policy."
            )

    if tool in WRITE_TOOLS:
        if path is None:
            return _allow("write tool without a recognized path field", path=None)
        if any(is_under(path, root) for root in allowed_roots) or any(
            matches_glob(path, pattern) for pattern in allowed_globs
        ):
            return _allow("inside allowed write roots", path=path)
        roots = ", ".join([*allowed_roots, *allowed_globs]) or "(none)"
        return _deny(
            f"aiflow write guard: subagent {agent_type!r} may not write {path}; "
            f"allowed roots: {roots}. Return a patch/report and let the main CC apply it.",
            path=path,
        )

    if tool == "Bash":
        bash_policy = str(policy.get("bash_policy") or "deny_write_patterns")
        if bash_policy not in {"deny", "deny_write_patterns", "audit"}:
            bash_policy = "deny"  # 未知配置 fail-closed
        if bash_policy == "deny":
            return _deny(
                "aiflow write guard: subagent Bash is disabled; use Read/Grep/Glob for analysis."
            )
        if bash_policy == "deny_write_patterns" and _BASH_WRITE_RE.search(command):
            return _deny(
                "aiflow write guard: subagent shell command looks write-capable; "
                "read-only subagents may use rg/grep/find/git status."
            )
        return _allow("subagent Bash allowed (no write pattern matched)")

    if tool in AGENT_TOOLS:
        if policy.get("allow_nested_agents") is not True:
            return _deny(
                "aiflow write guard: subagents may not spawn nested agents; report back to the main CC."
            )
        return _allow("nested agents allowed by policy")

    return _allow("tool not covered by the write guard")


def _log_path(policy: dict[str, Any] | None) -> Path:
    if policy and policy.get("log_path"):
        return Path(str(policy["log_path"])).expanduser()
    env = os.environ.get("AIFLOW_WRITE_GUARD_LOG")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".aiflow" / "logs" / "write-guard.jsonl"


def log_decision(
    payload: dict[str, Any],
    result: dict[str, Any],
    *,
    policy: dict[str, Any] | None,
) -> None:
    """只记必要字段，不记文件内容；日志失败不影响放行/拒绝。"""
    actor = "subagent" if payload.get("agent_id") else "main"
    tool = str(payload.get("tool_name") or "")
    # 拒绝必记；子 agent 的写/嵌套派工记审计；只读 Bash 不记，避免刷屏。
    should_log = (
        result["decision"] == "deny"
        or (actor == "subagent" and (tool in WRITE_TOOLS or tool in AGENT_TOOLS))
        or result.get("protected")
    )
    if not should_log:
        return
    tool_input = payload.get("tool_input") or {}
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session_id": payload.get("session_id"),
        "agent_id": payload.get("agent_id"),
        "agent_type": payload.get("agent_type"),
        "actor": actor,
        "tool": payload.get("tool_name"),
        "decision": result["decision"],
        "reason": result["reason"],
        "path": result.get("path"),
        "protected": bool(result.get("protected")),
        "bypass": bool(result.get("bypass")),
        "prior_denials": int(result.get("prior_denials") or 0),
        "cwd": payload.get("cwd"),
    }
    command = tool_input.get("command")
    if isinstance(command, str):
        record["command"] = command[:200]
    try:
        log_path = _log_path(policy)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _policy_arg(argv: list[str]) -> str | None:
    """支持 `--policy <path>`（安装时写入命令行，跨平台，不依赖环境变量）。"""
    for index, value in enumerate(argv):
        if value == "--policy" and index + 1 < len(argv):
            return argv[index + 1]
    return None


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0

    policy, policy_error = load_policy(_policy_arg(sys.argv[1:]))
    result = decide(payload, policy, policy_error=policy_error)
    denials = _load_denials(payload)
    result = _mark_bypass(payload, result, denials)
    log_decision(payload, result, policy=policy)
    if result["decision"] == "deny":
        tool_input = payload.get("tool_input") or {}
        _remember_denial(
            payload,
            tool=str(payload.get("tool_name") or ""),
            path=payload_path(payload),
            command=str(tool_input.get("command") or ""),
        )

    if result["decision"] == "deny":
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": result["reason"],
            }
        }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())