"""Codex harness：注册 aiflow MCP 到 ~/.codex/config.toml（MVP）。

Codex 配置是 TOML（`[mcp_servers.<name>]`，command/args/env），只支持本地
stdio。这里不解析/重写整个 TOML：用带标记的 managed block 增删，保留用户
其他配置；遇到未标记的 `[mcp_servers.aiflow]` 则拒绝覆盖。

边界：只写 Codex 配置；不写公司项目、不装 CC skills（Codex 没有等价 skills）。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from aiflow.core.result import make_failure, make_success
from aiflow.tools import cc_skills

TOOL_NAME = "harness_codex"


def _failure(message: str, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=list(actions or []),
    )
_MARK_START = "# >>> aiflow managed >>>"
_MARK_END = "# <<< aiflow managed <<<"


def codex_home(home: str | Path | None = None) -> Path:
    env = os.environ.get("CODEX_HOME")
    if env:
        return Path(env).expanduser()
    return Path(home).expanduser() / ".codex" if home else Path.home() / ".codex"


def codex_config_path(home: str | Path | None = None) -> Path:
    return codex_home(home) / "config.toml"


def _codex_entry() -> dict:
    """生成 Codex MCP 条目：优先用 runtime 的 python，避免 Windows .cmd 直接 exec。"""
    launcher = cc_skills._runtime_launcher()
    dev_repo = os.environ.get("AIFLOW_DEV_REPO", "").strip()
    if launcher is not None:
        root = launcher.parent
        if not dev_repo:
            candidate = root.parent
            if (candidate / "pyproject.toml").is_file() and (candidate / "aiflow" / "cli.py").is_file():
                dev_repo = str(candidate)
        python = root / "python" / ("python.exe" if sys.platform == "win32" else "bin/python3")
        if python.is_file():
            command = str(python)
            args = ["-P", "-m", "aiflow.cli", "serve"]
        else:
            command = str(launcher)
            args = ["serve"]
        app = Path(dev_repo).expanduser().resolve() if dev_repo else root / "app"
        paths = [str(app), str(root / "pylib")]
        if sys.platform == "win32":
            paths += [str(root / "pylib" / "win32"), str(root / "pylib" / "win32" / "lib")]
        entry: dict = {
            "command": command,
            "args": args,
            "env": {"PYTHONPATH": os.pathsep.join(paths)},
        }
        if dev_repo:
            entry["env"]["AIFLOW_DEV_REPO"] = str(Path(dev_repo).expanduser().resolve())
        return entry

    exe = os.environ.get("AIFLOW_BIN") or sys.executable
    return {"command": exe, "args": ["-m", "aiflow.cli", "serve"], "env": {}}


def _toml_str(value: str) -> str:
    # JSON 字符串转义与 TOML basic string 兼容（路径/冒号/反斜杠）。
    import json

    return json.dumps(value, ensure_ascii=False)


def render_block(entry: dict) -> str:
    lines = [
        _MARK_START,
        "[mcp_servers.aiflow]",
        f"command = {_toml_str(str(entry['command']))}",
        "args = [" + ", ".join(_toml_str(str(a)) for a in entry.get("args") or []) + "]",
    ]
    env = entry.get("env") or {}
    if env:
        lines += ["", "[mcp_servers.aiflow.env]"]
        lines += [f"{key} = {_toml_str(str(value))}" for key, value in env.items()]
    lines.append(_MARK_END)
    return "\n".join(lines) + "\n"


def _managed_span(text: str) -> tuple[int, int] | None:
    start = text.find(_MARK_START)
    if start < 0:
        return None
    end = text.find(_MARK_END, start)
    if end < 0:
        return None
    return start, end + len(_MARK_END)


def _has_unmanaged_aiflow(text: str) -> bool:
    for line in text.splitlines():
        compact = line.strip().replace(" ", "")
        if compact == "[mcp_servers.aiflow]":
            return True
    return False


def register_codex_mcp(*, home: str | Path | None = None, dry_run: bool = False):
    path = codex_config_path(home)
    entry = _codex_entry()
    block = render_block(entry)
    text = ""
    if path.exists():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return _failure(f"cannot read {path}: {exc}")
    span = _managed_span(text)
    if span is not None:
        updated = text[: span[0]] + block + text[span[1] :]
        action = "replace"
    else:
        if _has_unmanaged_aiflow(text):
            return _failure(
                f"{path} already has an unmanaged [mcp_servers.aiflow]; left unchanged",
                ["remove that table manually, then re-run install"],
            )
        updated = (text.rstrip() + "\n\n" if text.strip() else "") + block
        action = "append"
    if dry_run:
        return make_success(
            TOOL_NAME,
            data={"dry_run": True, "config": str(path), "action": action, "entry": entry},
        )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(updated, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        return _failure(f"cannot write {path}: {exc}")
    return make_success(
        TOOL_NAME,
        data={"dry_run": False, "config": str(path), "action": action, "entry": entry},
    )


def unregister_codex_mcp(*, home: str | Path | None = None, dry_run: bool = False):
    path = codex_config_path(home)
    if not path.exists():
        return make_success(TOOL_NAME, data={"removed": False, "config": str(path)})
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return _failure(f"cannot read {path}: {exc}")
    span = _managed_span(text)
    if span is None:
        if _has_unmanaged_aiflow(text):
            return _failure(
                f"{path} has an unmanaged [mcp_servers.aiflow]; left unchanged",
                ["remove that table manually"],
            )
        return make_success(TOOL_NAME, data={"removed": False, "config": str(path)})
    before = text[: span[0]].rstrip()
    after = text[span[1] :].lstrip("\n")
    updated = before
    if updated and after:
        updated += "\n\n" + after
    elif after:
        updated = after
    if updated and not updated.endswith("\n"):
        updated += "\n"
    if dry_run:
        return make_success(TOOL_NAME, data={"dry_run": True, "config": str(path), "removed": True})
    try:
        if updated.strip():
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(updated, encoding="utf-8")
            os.replace(tmp, path)
        else:
            path.unlink()
    except OSError as exc:
        return _failure(f"cannot write {path}: {exc}")
    return make_success(TOOL_NAME, data={"dry_run": False, "config": str(path), "removed": True})


def status(*, home: str | Path | None = None) -> dict:
    path = codex_config_path(home)
    text = ""
    if path.exists():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            text = ""
    return {
        "config": str(path),
        "exists": path.exists(),
        "registered": _managed_span(text) is not None,
        "managed": _managed_span(text) is not None,
        "unmanaged": _managed_span(text) is None and _has_unmanaged_aiflow(text),
    }