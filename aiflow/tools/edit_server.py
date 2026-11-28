"""Local YAML edit UI（Phase 4 P4-2 UI）。

位置：aiflow/tools/edit_server.py
依赖：标准库 + aiflow.tools.asset_edit。
被依赖：cli.py、tests。

安全边界：
- 只绑 loopback；
- GET 只读；POST（preview/apply/rollback）必须带一次性 token；
- preview 默认 dry-run，apply/rollback 才写；
- 请求体上限 1MB；HTML 全转义；无 JS/CSP 宽松。
"""
from __future__ import annotations

import html
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from aiflow.core.result import make_failure, make_success
from aiflow.tools.asset_edit import KINDS, _asset_path, _vault_root, history, rollback

TOOL_NAME = "edit_serve"
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
_MAX_BODY = 1_000_000


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def _layout(title: str, body: str) -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{_esc(title)}</title>
<style>body{{font-family:sans-serif;margin:2em;max-width:1100px}}
textarea{{width:100%;height:28em;font-family:monospace}}
pre{{background:#f6f6f6;padding:8px;overflow:auto}}
.error{{color:#b00020}} table{{border-collapse:collapse}} td,th{{border:1px solid #ccc;padding:4px 8px}}
nav a{{margin-right:1em}}</style></head>
<body><nav><a href="/">aiflow edit</a></nav><h1>{_esc(title)}</h1>{body}
<p><small>Local edit UI. POST actions require the startup token.</small></p>
</body></html>"""


def _asset_list(vault: Path) -> dict:
    roles = sorted(p.parent.name for p in (vault / "roles").glob("*/role.yaml")) if (vault / "roles").is_dir() else []
    playbooks = sorted(p.stem for p in (vault / "playbooks").glob("*.yaml")) if (vault / "playbooks").is_dir() else []
    projects = sorted(
        p.name for p in (vault / "projects").iterdir()
        if p.is_dir() and (p / "state.yaml").is_file()
    ) if (vault / "projects").is_dir() else []
    return {"role": roles, "playbook": playbooks, "state": projects}


def _handler_factory(vault: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "aiflow-edit/1.0"
        sys_version = ""

        def log_message(self, fmt, *args):
            pass

        def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8") -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(payload)

        def _form(self) -> dict[str, str] | None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return None
            if length <= 0 or length > _MAX_BODY:
                return None
            raw = self.rfile.read(length).decode("utf-8", "replace")
            parsed = parse_qs(raw, keep_blank_values=True)
            return {key: values[-1] for key, values in parsed.items()}

        def _check_token(self, form: dict[str, str]) -> bool:
            return secrets.compare_digest(str(form.get("token") or ""), token)

        def _forbidden(self):
            self._send(403, _layout("Forbidden", "<p class='error'>Invalid token.</p>"))

        def _asset_page(self, kind: str, name: str):
            if kind not in KINDS:
                self._send(404, _layout("Not found", "<p>Unknown kind.</p>"))
                return
            path = _asset_path(kind, name, vault)
            if not path.is_file():
                self._send(404, _layout("Not found", "<p>Asset not found.</p>"))
                return
            text = path.read_text(encoding="utf-8")
            body = f"""
<form method="post">
<input type="hidden" name="token" value="{_esc(token)}">
<input type="hidden" name="kind" value="{_esc(kind)}">
<input type="hidden" name="name" value="{_esc(name)}">
<textarea name="text">{_esc(text)}</textarea>
<p><button type="submit" formaction="/preview">Preview (dry-run)</button>
<button type="submit" formaction="/apply">Apply</button></p>
</form>
<p><a href="/history/{_esc(kind)}/{_esc(name)}">history</a></p>
"""
            self._send(200, _layout(f"edit {kind}/{name}", body))

        def _history_page(self, kind: str, name: str):
            result = history(kind, name, vault_root=vault)
            if not result.ok:
                self._send(400, _layout("History error", f"<pre>{_esc(result.to_json())}</pre>"))
                return
            rows = "".join(
                f"<tr><td>{_esc(v['version'])}</td><td>{_esc(v['mtime'])}</td><td>{_esc(v['size'])}</td>"
                f"<td><form method='post' action='/rollback'>"
                f"<input type='hidden' name='token' value='{_esc(token)}'>"
                f"<input type='hidden' name='kind' value='{_esc(kind)}'>"
                f"<input type='hidden' name='name' value='{_esc(name)}'>"
                f"<input type='hidden' name='version' value='{_esc(v['version'])}'>"
                f"<button type='submit'>rollback</button></form></td></tr>"
                for v in result.data.get("versions", [])
            ) or "<tr><td colspan='4'>(none)</td></tr>"
            body = (
                f"<p><a href='/edit/{_esc(kind)}/{_esc(name)}'>back to edit</a></p>"
                f"<table><tr><th>version</th><th>mtime</th><th>size</th><th></th></tr>{rows}</table>"
            )
            self._send(200, _layout(f"history {kind}/{name}", body))

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path == "/healthz":
                self._send(200, '{"ok": true}', "application/json; charset=utf-8")
                return
            if path in ("/", "/index.html"):
                assets = _asset_list(vault)
                parts = ["<h2>Roles</h2><ul>"]
                parts += [f"<li><a href='/edit/role/{_esc(n)}'>{_esc(n)}</a></li>" for n in assets["role"]]
                parts.append("</ul><h2>Playbooks</h2><ul>")
                parts += [f"<li><a href='/edit/playbook/{_esc(n)}'>{_esc(n)}</a></li>" for n in assets["playbook"]]
                parts.append("</ul><h2>Projects</h2><ul>")
                parts += [f"<li><a href='/edit/state/{_esc(n)}'>{_esc(n)}</a></li>" for n in assets["state"]]
                parts.append("</ul>")
                self._send(200, _layout("aiflow edit", "".join(parts)))
                return
            if path.startswith("/edit/"):
                parts = path[len("/edit/"):].split("/")
                if len(parts) == 2:
                    self._asset_page(parts[0], parts[1])
                    return
            if path.startswith("/history/"):
                parts = path[len("/history/"):].split("/")
                if len(parts) == 2:
                    self._history_page(parts[0], parts[1])
                    return
            self._send(404, _layout("Not found", "<p>Not found.</p>"))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path not in ("/preview", "/apply", "/rollback"):
                self._send(404, _layout("Not found", "<p>Not found.</p>"))
                return
            form = self._form()
            if form is None:
                self._send(413, _layout("Bad request", "<p class='error'>Invalid or too-large body.</p>"))
                return
            if not self._check_token(form):
                self._forbidden()
                return
            kind = str(form.get("kind") or "")
            name = str(form.get("name") or "")
            if path == "/rollback":
                result = rollback(
                    kind, name, version=form.get("version") or None,
                    vault_root=vault, yes=True, force=True,
                )
            else:
                result = _edit_from_text(
                    kind, name, str(form.get("text") or ""),
                    vault_root=vault, yes=(path == "/apply"),
                )
            body = f"<p><a href='/edit/{_esc(kind)}/{_esc(name)}'>back</a> | <a href='/history/{_esc(kind)}/{_esc(name)}'>history</a></p>"
            if not result.ok:
                errors = "".join(f"<li class='error'>{_esc(e.get('message') if isinstance(e, dict) else e)}</li>"
                                 for e in (result.errors or []))
                body += f"<h2 class='error'>Failed</h2><ul>{errors}</ul>"
            else:
                action = "Applied" if path == "/apply" else "Preview (no write)"
                body += f"<h2>{action}</h2>"
                if result.data.get("backup"):
                    body += f"<p>backup: <code>{_esc(result.data['backup'])}</code></p>"
            if result.data.get("diff"):
                body += f"<h2>Diff</h2><pre>{_esc(result.data['diff'])}</pre>"
            if result.data.get("validation_errors"):
                body += "<h2>Validation</h2><ul>" + "".join(
                    f"<li class='error'>{_esc(e)}</li>" for e in result.data["validation_errors"]
                ) + "</ul>"
            self._send(200, _layout("edit result", body))

        def _read_only(self):
            self._send(405, _layout("Read-only", "<p>Only GET/POST.</p>"))

        do_PUT = _read_only  # noqa: N815
        do_PATCH = _read_only  # noqa: N815
        do_DELETE = _read_only  # noqa: N815

    return Handler


def _edit_from_text(kind: str, name: str, text: str, *, vault_root, yes: bool):
    """asset_edit.edit 只接受文件；UI 用临时文件复用同一校验/写路径。"""
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as handle:
        handle.write(text)
        tmp = Path(handle.name)
    try:
        from aiflow.tools.asset_edit import edit
        return edit(kind, name, from_file=tmp, vault_root=vault_root, yes=yes, force=False)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def create_edit_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    vault_root=None,
    token: str | None = None,
) -> tuple[ThreadingHTTPServer | None, str, str | None]:
    if host not in _LOOPBACK_HOSTS:
        return None, "", f"refusing non-loopback host {host!r}; local-only"
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return None, "", f"invalid port: {port!r}"
    if not 0 <= port_int <= 65535:
        return None, "", f"invalid port: {port_int}"
    vault = _vault_root(vault_root)
    if not vault.is_dir():
        return None, "", f"vault not found: {vault}"
    generated = token or secrets.token_urlsafe(24)
    handler = _handler_factory(vault, generated)
    try:
        server = ThreadingHTTPServer((host, port_int), handler)
    except OSError as exc:
        return None, "", f"cannot bind {host}:{port_int}: {exc}"
    server.daemon_threads = True
    return server, generated, None


def serve_edit(*, host: str = "127.0.0.1", port: int = 8766, vault_root=None, token: str | None = None):
    server, token_value, err = create_edit_server(
        host=host, port=port, vault_root=vault_root, token=token,
    )
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    assert server is not None
    actual_host, actual_port = server.server_address[:2]
    print(
        f"aiflow edit: http://{actual_host}:{actual_port}/  token={token_value}  "
        "(local-only; Ctrl-C to stop)",
        file=sys.stderr,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return make_success(TOOL_NAME, data={"served": True, "host": actual_host, "port": actual_port})