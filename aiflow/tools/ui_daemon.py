"""Local edit UI daemon（UI 工作台 P1）。

`aiflow ui ensure/status/stop` 管理 `aiflow edit serve` 后台进程：
- 只绑 127.0.0.1；
- pid/token/log 在 AIFLOW_HOME（默认 ~/.aiflow）；
- 跨平台：POSIX 用 start_new_session，Windows 用 DETACHED_PROCESS；
- 探活用 core.process.pid_alive，不手写 os.kill(pid, 0)。
"""
from __future__ import annotations

import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from aiflow.core.defaults import aiflow_home, load_defaults
from aiflow.core.paths import default_vault_root
from aiflow.core.process import pid_alive
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "ui"


def _paths() -> tuple[Path, Path, Path]:
    home = aiflow_home()
    home.mkdir(parents=True, exist_ok=True)
    return home / "ui.pid", home / "ui.token", home / "ui.log"


def _read_int(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _healthz(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001 - any failure means not ready
        return False


def _write_pid(path: Path, pid: int) -> None:
    tmp = path.with_suffix(".pid.tmp")
    tmp.write_text(str(pid), encoding="utf-8")
    os.replace(tmp, path)


def status_ui(port: int | None = None) -> dict:
    pid_path, token_path, _log = _paths()
    pid = _read_int(pid_path)
    token = _read_text(token_path)
    port = int(port or os.environ.get("AIFLOW_UI_PORT", 8766))
    alive = bool(pid and pid_alive(pid))
    healthy = alive and _healthz(port)
    return {
        "pid": pid,
        "alive": alive,
        "healthy": healthy,
        "port": port,
        "url": f"http://127.0.0.1:{port}/" if healthy else None,
        "token": token or None,
        "token_file": str(token_path),
        "pid_file": str(pid_path),
    }


def _open_url(url: str, project: str | None) -> str:
    if project and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", project):
        url = url.rstrip("/") + f"/session/{project}"
    return url


def _maybe_open(url: str, project: str | None, open_browser: bool) -> str:
    target = _open_url(url, project)
    if open_browser:
        try:
            import webbrowser

            webbrowser.open(target)
        except Exception:  # noqa: BLE001 - opening a browser must not fail the daemon
            pass
    return target


def ensure_ui(
    *,
    vault_root=None,
    port: int = 8766,
    wait_seconds: float = 5.0,
    open_browser: bool = False,
    project: str | None = None,
) -> tuple[dict | None, str | None]:
    pid_path, token_path, log_path = _paths()
    current = status_ui(port=port)
    if current["healthy"] and current["port"] == port:
        target = _maybe_open(current["url"] or "", project, open_browser)
        return {**current, "open_url": target}, None
    if current["alive"] and not current["healthy"]:
        return None, (
            f"ui process {current['pid']} is alive but not healthy on port {current['port']}; "
            "run `aiflow ui stop` first"
        )
    token = _read_text(token_path) or secrets.token_urlsafe(24)
    token_path.write_text(token + "\n", encoding="utf-8")
    try:
        os.chmod(token_path, 0o600)
    except OSError:
        pass
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    code = "from aiflow.cli import main; raise SystemExit(main())"
    args = [
        sys.executable, "-c", code, "edit", "serve",
        "--host", "127.0.0.1", "--port", str(port),
        "--vault-root", str(vault), "--token", token,
    ]
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    log = log_path.open("ab")
    try:
        proc = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            close_fds=True, **kwargs,
        )
    finally:
        log.close()
    _write_pid(pid_path, proc.pid)
    deadline = time.time() + max(0.5, wait_seconds)
    while time.time() < deadline:
        if _healthz(port):
            url = f"http://127.0.0.1:{port}/"
            target = _maybe_open(url, project, open_browser)
            return {
                "pid": proc.pid, "alive": True, "healthy": True,
                "port": port, "url": url, "open_url": target,
                "token": token, "token_file": str(token_path),
                "pid_file": str(pid_path), "log": str(log_path),
            }, None
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    try:
        proc.terminate()
    except OSError:
        pass
    try:
        pid_path.unlink()
    except OSError:
        pass
    return None, f"ui did not become healthy on 127.0.0.1:{port}; see {log_path}"


def stop_ui() -> dict:
    pid_path, _token_path, _log = _paths()
    pid = _read_int(pid_path)
    if not pid or not pid_alive(pid):
        try:
            pid_path.unlink()
        except OSError:
            pass
        return {"stopped": False, "reason": "not running"}
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    for _ in range(20):
        if not pid_alive(pid):
            break
        time.sleep(0.1)
    try:
        pid_path.unlink()
    except OSError:
        pass
    return {"stopped": True, "pid": pid}


def autostart_enabled() -> bool:
    ui = load_defaults().get("ui") or {}
    return bool(ui.get("autostart")) if isinstance(ui, dict) else False


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])