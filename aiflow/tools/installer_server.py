"""本地安装/卸载向导（Experience Layer，MVP）。

只绑定 127.0.0.1；GET 只读；POST 必须带 token，且 action 白名单。
第一版覆盖：MCP 注册/卸载、CC skills 安装/卸载、vault seed、UI autostart。
RAG addon 仍提示用 `aiflow runtime add-rag`；不在这里下载大包。
"""
from __future__ import annotations

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from aiflow.core.defaults import set_ui_autostart
from aiflow.core.paths import default_vault_root
from aiflow.core.vault_seed import seed_vault
from aiflow.tools import cc_skills

TOOL_NAME = "installer"
_MAX_BODY = 64 * 1024
_ACTIONS = {
    "register-mcp",
    "uninstall-mcp",
    "install-skills",
    "uninstall-skills",
    "seed-vault",
    "ui-autostart",
    "ui-autostart-off",
}


def _esc(value: object) -> str:
    import html

    return html.escape(str(value), quote=True)


def _status(home: Path) -> dict:
    result = cc_skills.setup_status(home=home)
    return result.data if result.ok else {"error": result.errors[0].message if result.errors else "status failed"}


def _run_action(action: str, home: Path) -> tuple[bool, dict]:
    if action == "register-mcp":
        r = cc_skills.register_mcp(home=home, dry_run=False)
    elif action == "uninstall-mcp":
        r = cc_skills.unregister_mcp(home=home, dry_run=False)
    elif action == "install-skills":
        r = cc_skills.install_cc_skills(home=home, dry_run=False)
    elif action == "uninstall-skills":
        r = cc_skills.uninstall_cc_skills(home=home, dry_run=False)
    elif action == "seed-vault":
        data = seed_vault(default_vault_root(), dry_run=False)
        return bool(data.get("ok")), data
    elif action == "ui-autostart":
        return True, set_ui_autostart(True)
    elif action == "ui-autostart-off":
        return True, set_ui_autostart(False)
    else:
        return False, {"error": f"unknown action: {action}"}
    return r.ok, {"tool": r.tool_name, "data": r.data, "errors": [e.message for e in r.errors]}


def _page(status: dict, token: str, result: dict | None = None, refresh: bool = False) -> str:
    if refresh:
        return "<!doctype html><meta charset='utf-8'><meta http-equiv='refresh' content='1'><a href='/'>返回</a>"
    rows = "".join(
        f"<tr><td>{_esc(k)}</td><td><code>{_esc(v)}</code></td></tr>"
        for k, v in status.items()
    )
    result_html = f"<pre>{_esc(json.dumps(result, ensure_ascii=False, indent=2))}</pre>" if result else ""
    buttons = "".join(
        f"<form method='post' action='/action' style='display:inline-block;margin:4px'>"
        f"<input type='hidden' name='token' value='{_esc(token)}'>"
        f"<input type='hidden' name='action' value='{_esc(action)}'>"
        f"<button type='submit'>{_esc(label)}</button></form>"
        for action, label in (
            ("register-mcp", "注册 MCP"),
            ("install-skills", "安装 CC skills"),
            ("seed-vault", "补齐 vault"),
            ("ui-autostart", "开启 UI 自动启动"),
            ("ui-autostart-off", "关闭 UI 自动启动"),
            ("uninstall-mcp", "卸载 MCP"),
            ("uninstall-skills", "卸载 CC skills"),
        )
    )
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>aiflow 安装向导</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#f5f7fb;color:#1f2937;margin:0;padding:32px}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:20px;max-width:900px;margin:0 auto 16px}}
h1{{font-size:24px;margin:0 0 8px}} code{{font-size:12px}} table{{width:100%;border-collapse:collapse}}
td{{border-top:1px solid #eee;padding:6px;vertical-align:top}}
button{{padding:8px 12px;border-radius:8px;border:1px solid #d1d5db;background:#fff;cursor:pointer}}
button:hover{{background:#f3f4f6}} pre{{white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;overflow:auto}}
.small{{color:#6b7280;font-size:13px}}
</style></head><body>
<div class="card"><h1>aiflow 安装向导（MVP）</h1>
<p class="small">只绑 127.0.0.1；POST 需要 token。RAG addon 暂不在此下载，请用 <code>aiflow runtime add-rag</code>。</p>
{buttons}</div>
<div class="card"><h2>当前状态</h2><table>{rows}</table></div>
<div class="card"><h2>结果</h2>{result_html or '<p class="small">（尚未执行动作）</p>'}</div>
</body></html>"""


def create_installer_server(
    *,
    home: str | Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8768,
    token: str | None = None,
):
    if host not in {"127.0.0.1", "localhost"}:
        return None, None, "installer must bind loopback only"
    home_path = Path(home) if home else Path.home()
    token = token or secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        server_version = "aiflow-installer/0.1"

        def log_message(self, fmt, *args):
            pass

        def _send(self, status: int, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path == "/healthz":
                self._send(200, '{"ok": true}')
                return
            if path in ("/", "/index.html"):
                self._send(200, _page(_status(home_path), token))
                return
            self._send(404, _page({"error": "not found"}, token))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path != "/action":
                self._send(404, _page({"error": "not found"}, token))
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > _MAX_BODY:
                self._send(400, _page({"error": "invalid body"}, token))
                return
            parsed = parse_qs(self.rfile.read(length).decode("utf-8", "replace"), keep_blank_values=True)
            form = {k: v[-1] for k, v in parsed.items()}
            if not secrets.compare_digest(str(form.get("token") or ""), token):
                self._send(403, _page({"error": "invalid token"}, token))
                return
            action = str(form.get("action") or "")
            if action not in _ACTIONS:
                self._send(400, _page({"error": f"unknown action: {action}"}, token))
                return
            ok, result = _run_action(action, home_path)
            self._send(200, _page(_status(home_path), token, result=result))

    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except OSError as exc:
        return None, None, str(exc)
    return server, token, None


def serve_installer(*, home=None, host="127.0.0.1", port=8768, token=None, open_browser=False):
    server, token, err = create_installer_server(home=home, host=host, port=port, token=token)
    if err or server is None:
        return None, err
    url = f"http://{host}:{server.server_address[1]}/"
    if open_browser:
        try:
            import webbrowser

            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    print(json.dumps({"ok": True, "url": url, "token": token}, ensure_ascii=False))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return url, None
