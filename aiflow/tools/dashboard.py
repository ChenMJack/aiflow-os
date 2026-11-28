"""Read-only dashboard（Phase 2 P2-9；Phase 4 P4-1 本地 Web）。

位置：aiflow/tools/dashboard.py
依赖：aiflow.core.paths、aiflow.core.handoff_gate、aiflow.core.result。
被依赖：cli.py。

只读：读取 state.yaml / events.jsonl / handoffs；不控制 CC、不改项目。
- 默认打印文本；`--json` 输出 JSON；`--html` 写静态文件。
- `--serve` 启动 stdlib HTTP 只读看板：只绑 loopback、固定路由、无写接口。
"""
from __future__ import annotations

import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.paths import TOOL_ROOT
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "dashboard"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else (TOOL_ROOT / "vault")


def _read_state(project_dir: Path) -> tuple[dict | None, str | None]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return None, f"state.yaml not found: {path}"
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}, None
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read state.yaml: {e}"


def _read_events(project_dir: Path, limit: int = 20) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows[-limit:]


def _read_handoffs(project_dir: Path) -> list[dict]:
    base = project_dir / "handoffs"
    if not base.is_dir():
        return []
    out = []
    for task_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        files = sorted(p.name for p in task_dir.iterdir() if p.is_file())
        statuses = {}
        for name in files:
            if name.endswith(".md"):
                fm = read_frontmatter(task_dir / name)
                if fm and isinstance(fm.get("status"), str):
                    statuses[name] = fm["status"]
        out.append({"task": task_dir.name, "files": files, "statuses": statuses})
    return out


def build_dashboard(project: str, *, vault_root=None, event_limit: int = 20) -> tuple[dict | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    project_dir = _vault_root(vault_root) / "projects" / project
    if not project_dir.is_dir():
        return None, f"vault project not found: {project_dir}"
    state, err = _read_state(project_dir)
    if err:
        return None, err
    proj = (state or {}).get("project") or {}
    return {
        "project": project,
        "phase": proj.get("phase"),
        "role": (state or {}).get("role"),
        "mode": (state or {}).get("mode"),
        "industry": (state or {}).get("industry"),
        "playbook": proj.get("playbook"),
        "active_task": proj.get("active_task"),
        "updated_at": proj.get("updated_at"),
        "events": _read_events(project_dir, limit=event_limit),
        "handoffs": _read_handoffs(project_dir),
        "path": str(project_dir),
    }, None


def render_text(data: dict) -> str:
    lines = [
        f"Project: {data['project']}",
        f"Phase:   {data.get('phase') or '-'}    Role: {data.get('role') or '-'}"
        f"    Mode: {data.get('mode') or '-'}/{data.get('industry') or '-'}",
        f"Playbook:{data.get('playbook') or '-'}    Task: {data.get('active_task') or '-'}",
        f"Updated: {data.get('updated_at') or '-'}",
        "",
        "Recent events:",
    ]
    if data["events"]:
        for e in data["events"]:
            lines.append(
                f"  {e.get('ts', '-')}  {e.get('stage', '-'):<10} "
                f"{e.get('role', '-'):<12} {e.get('event', '-')} {e.get('status', '')}"
            )
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Handoffs:")
    if data["handoffs"]:
        for h in data["handoffs"]:
            lines.append(f"  {h['task']}: files={len(h['files'])} statuses={h['statuses']}")
    else:
        lines.append("  (none)")
    return "\n".join(lines)


def render_html(data: dict, *, refresh_seconds: int | None = None) -> str:
    def esc(value) -> str:
        return html.escape(str(value if value is not None else ""))

    refresh = ""
    if refresh_seconds is not None and refresh_seconds > 0:
        refresh = f'<meta http-equiv="refresh" content="{int(refresh_seconds)}">'

    rows = "\n".join(
        f"<tr><td>{esc(e.get('ts'))}</td><td>{esc(e.get('stage'))}</td>"
        f"<td>{esc(e.get('role'))}</td><td>{esc(e.get('event'))}</td>"
        f"<td>{esc(e.get('status'))}</td></tr>"
        for e in data["events"]
    ) or "<tr><td colspan='5'>(none)</td></tr>"
    handoffs = "\n".join(
        f"<tr><td>{esc(h['task'])}</td><td>{len(h['files'])}</td>"
        f"<td>{esc(h['statuses'])}</td></tr>"
        for h in data["handoffs"]
    ) or "<tr><td colspan='3'>(none)</td></tr>"
    return f"""<!doctype html>
<html><head><meta charset="utf-8">{refresh}<title>aiflow dashboard - {esc(data['project'])}</title>
<style>body{{font-family:sans-serif;margin:2em}}table{{border-collapse:collapse}}
td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}</style></head>
<body>
<h1>{esc(data['project'])}</h1>
<p>Phase: <b>{esc(data.get('phase'))}</b> | Role: {esc(data.get('role'))} |
Mode: {esc(data.get('mode'))}/{esc(data.get('industry'))} |
Playbook: {esc(data.get('playbook'))} | Task: {esc(data.get('active_task'))} |
Updated: {esc(data.get('updated_at'))}</p>
<h2>Recent events</h2>
<table><tr><th>ts</th><th>stage</th><th>role</th><th>event</th><th>status</th></tr>
{rows}</table>
<h2>Handoffs</h2>
<table><tr><th>task</th><th>files</th><th>statuses</th></tr>
{handoffs}</table>
<p><small>Read-only dashboard. It does not control Claude Code.</small></p>
</body></html>
"""


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def dashboard(
    project: str,
    *,
    vault_root=None,
    html_out: str | Path | None = None,
    as_json: bool = False,
    event_limit: int = 20,
):
    data, err = build_dashboard(project, vault_root=vault_root, event_limit=event_limit)
    if err:
        return _failure(err)
    assert data is not None
    if html_out:
        path = Path(html_out).expanduser()
        _atomic_write_text(path, render_html(data))
        return make_success(TOOL_NAME, data={"project": project, "html": str(path), "path": data["path"]})
    if as_json:
        return make_success(TOOL_NAME, data=data)
    return make_success(TOOL_NAME, data={"text": render_text(data), "path": data["path"]})


# ---------------------------------------------------------------------------
# P4-1：本地只读 Web 看板（stdlib HTTP，仅 loopback，固定路由）
# ---------------------------------------------------------------------------

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}


def _handler_factory(project: str, vault_root, event_limit: int, refresh_seconds: int | None):
    class Handler(BaseHTTPRequestHandler):
        server_version = "aiflow-dashboard/1.0"
        sys_version = ""

        def log_message(self, fmt, *args):  # noqa: A003 - silence per-request logs
            pass

        def _send(self, status: int, body: str, content_type: str) -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):  # noqa: N802 - stdlib naming
            path = urlsplit(self.path).path
            if path == "/healthz":
                self._send(
                    200,
                    json.dumps({"ok": True, "project": project}),
                    "application/json; charset=utf-8",
                )
                return
            if path in ("/", "/index.html"):
                data, err = build_dashboard(
                    project, vault_root=vault_root, event_limit=event_limit
                )
                if err:
                    self._send(500, f"dashboard error: {err}", "text/plain; charset=utf-8")
                    return
                self._send(
                    200,
                    render_html(data, refresh_seconds=refresh_seconds),
                    "text/html; charset=utf-8",
                )
                return
            if path == "/data.json":
                data, err = build_dashboard(
                    project, vault_root=vault_root, event_limit=event_limit
                )
                if err:
                    self._send(500, f"dashboard error: {err}", "text/plain; charset=utf-8")
                    return
                self._send(
                    200,
                    json.dumps(data, ensure_ascii=False),
                    "application/json; charset=utf-8",
                )
                return
            self._send(404, "not found", "text/plain; charset=utf-8")

        def _read_only(self):
            self._send(405, "read-only", "text/plain; charset=utf-8")

        do_POST = _read_only  # noqa: N815
        do_PUT = _read_only  # noqa: N815
        do_PATCH = _read_only  # noqa: N815
        do_DELETE = _read_only  # noqa: N815

    return Handler


def create_dashboard_server(
    project: str,
    *,
    vault_root=None,
    event_limit: int = 20,
    host: str = "127.0.0.1",
    port: int = 8765,
    refresh_seconds: int = 10,
) -> tuple[ThreadingHTTPServer | None, str | None]:
    """创建只读 HTTP server（不启动）；测试与 CLI 共用。"""
    if host not in _LOOPBACK_HOSTS:
        return None, (
            f"refusing non-loopback host {host!r}; the dashboard is local-only "
            "(use 127.0.0.1 or localhost, or an SSH tunnel)"
        )
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return None, f"invalid port: {port!r}"
    if not 0 <= port_int <= 65535:
        return None, f"invalid port: {port_int} (expected 0-65535)"
    if refresh_seconds < 0:
        return None, f"invalid refresh interval: {refresh_seconds}"

    _data, err = build_dashboard(project, vault_root=vault_root, event_limit=event_limit)
    if err:
        return None, err

    handler = _handler_factory(project, vault_root, event_limit, refresh_seconds)
    try:
        server = ThreadingHTTPServer((host, port_int), handler)
    except OSError as exc:
        return None, f"cannot bind {host}:{port_int}: {exc}"
    server.daemon_threads = True
    return server, None


def serve_dashboard(
    project: str,
    *,
    vault_root=None,
    event_limit: int = 20,
    host: str = "127.0.0.1",
    port: int = 8765,
    refresh_seconds: int = 10,
):
    """阻塞运行本地只读看板；Ctrl-C 退出。"""
    server, err = create_dashboard_server(
        project,
        vault_root=vault_root,
        event_limit=event_limit,
        host=host,
        port=port,
        refresh_seconds=refresh_seconds,
    )
    if err:
        return _failure(
            err,
            actions=[
                "run with --host 127.0.0.1 --port <free-port>",
                "use an SSH tunnel if you need remote access",
            ],
        )
    assert server is not None
    actual_host, actual_port = server.server_address[:2]
    print(
        f"aiflow dashboard: http://{actual_host}:{actual_port}/ "
        "(read-only; Ctrl-C to stop)",
        file=sys.stderr,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return make_success(
        TOOL_NAME,
        data={
            "served": True,
            "project": project,
            "host": actual_host,
            "port": actual_port,
            "readonly": True,
        },
    )