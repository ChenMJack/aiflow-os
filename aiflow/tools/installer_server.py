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
from aiflow.tools.installer_integrity import check_integrity, tool_root

TOOL_NAME = "installer"
_MAX_BODY = 64 * 1024
_ACTIONS = {
    "check-integrity",
    "register-mcp",
    "uninstall-mcp",
    "install-skills",
    "uninstall-skills",
    "seed-vault",
    "ui-autostart",
    "ui-autostart-off",
}
_INSTALL_ACTIONS = {
    "register-mcp",
    "install-skills",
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


def _page(
    status: dict,
    token: str,
    *,
    root: Path,
    integrity: dict | None = None,
    result: dict | None = None,
) -> str:
    rows = "".join(
        f"<tr><td>{_esc(k)}</td><td><code>{_esc(v)}</code></td></tr>"
        for k, v in status.items()
    )
    result_html = f"<pre>{_esc(json.dumps(result, ensure_ascii=False, indent=2))}</pre>" if result else ""
    checks = "".join(
        f"<tr><td>{'✅' if c.get('ok') else '❌'}</td><td>{_esc(c.get('name'))}</td>"
        f"<td><code>{_esc(c.get('detail'))}</code></td></tr>"
        for c in ((integrity or {}).get("checks") or [])
    ) or "<tr><td colspan='3'>（尚未检查）</td></tr>"
    checked_ok = bool(integrity and integrity.get("ok"))
    disabled = "" if checked_ok else " disabled"
    buttons = "".join(
        f"<form method='post' action='/action' style='display:inline-block;margin:4px'>"
        f"<input type='hidden' name='token' value='{_esc(token)}'>"
        f"<input type='hidden' name='action' value='{_esc(action)}'>"
        f"<button type='submit'{disabled if action in _INSTALL_ACTIONS else ''}>{_esc(label)}</button></form>"
        for action, label in (
            ("check-integrity", "1. 检查完整性"),
            ("register-mcp", "2. 注册 MCP"),
            ("install-skills", "安装 CC skills"),
            ("seed-vault", "补齐 vault"),
            ("ui-autostart", "开启 UI 自动启动"),
            ("ui-autostart-off", "关闭 UI 自动启动"),
            ("uninstall-mcp", "卸载 MCP"),
            ("uninstall-skills", "卸载 CC skills"),
        )
    )
    harness_rows = """
<tr><td><input type="checkbox" checked disabled> Claude Code</td><td>已支持：MCP + skills</td></tr>
<tr><td><input type="checkbox" disabled> DeepSeek harness</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Codex</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Cursor</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Workbuddy</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Codebuddy</td><td>后续适配</td></tr>
"""
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>aiflow 安装向导</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#f5f7fb;color:#1f2937;margin:0;padding:32px}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:20px;max-width:980px;margin:0 auto 16px}}
h1{{font-size:24px;margin:0 0 8px}} code{{font-size:12px}} table{{width:100%;border-collapse:collapse}}
td,th{{border-top:1px solid #eee;padding:6px;vertical-align:top;text-align:left}}
button{{padding:8px 12px;border-radius:8px;border:1px solid #d1d5db;background:#fff;cursor:pointer}}
button:hover:enabled{{background:#f3f4f6}} button:disabled{{opacity:.45;cursor:not-allowed}}
pre{{white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;overflow:auto}}
.small{{color:#6b7280;font-size:13px}} .ok{{color:#047857}} .bad{{color:#b91c1c}}
</style></head><body>
<div class="card"><h1>aiflow 安装向导（Phase 1）</h1>
<p class="small">root: <code>{_esc(root)}</code>　只绑 127.0.0.1；POST 需要 token。先完整性检查，通过后才允许安装/配置。</p>
{buttons}</div>
<div class="card"><h2>完整性检查</h2>
<p>{'<b class="ok">✅ 通过</b>' if checked_ok else '<b class="bad">未通过/未检查</b>'}</p>
<table><thead><tr><th></th><th>项</th><th>详情</th></tr></thead><tbody>{checks}</tbody></table>
<p class="small">{_esc((integrity or {}).get('next_actions') or '')}</p></div>
<div class="card"><h2>目标 harness</h2><table>{harness_rows}</table></div>
<div class="card"><h2>当前状态</h2><table>{rows}</table></div>
<div class="card"><h2>结果</h2>{result_html or '<p class="small">（尚未执行动作）</p>'}</div>
</body></html>"""


def create_installer_server(
    *,
    home: str | Path | None = None,
    root: str | Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8768,
    token: str | None = None,
):
    if host not in {"127.0.0.1", "localhost"}:
        return None, None, "installer must bind loopback only"
    home_path = Path(home) if home else Path.home()
    root_path = Path(root).expanduser().resolve() if root else tool_root()
    token = token or secrets.token_urlsafe(24)
    state: dict = {"checked": None}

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
                self._send(200, _page(
                    _status(home_path), token, root=root_path, integrity=state["checked"],
                ))
                return
            self._send(404, _page(
                {"error": "not found"}, token, root=root_path, integrity=state["checked"],
            ))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path != "/action":
                self._send(404, _page(
                    {"error": "not found"}, token, root=root_path, integrity=state["checked"],
                ))
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > _MAX_BODY:
                self._send(400, _page(
                    {"error": "invalid body"}, token, root=root_path, integrity=state["checked"],
                ))
                return
            parsed = parse_qs(self.rfile.read(length).decode("utf-8", "replace"), keep_blank_values=True)
            form = {k: v[-1] for k, v in parsed.items()}
            if not secrets.compare_digest(str(form.get("token") or ""), token):
                self._send(403, _page(
                    {"error": "invalid token"}, token, root=root_path, integrity=state["checked"],
                ))
                return
            action = str(form.get("action") or "")
            if action not in _ACTIONS:
                self._send(400, _page(
                    {"error": f"unknown action: {action}"}, token,
                    root=root_path, integrity=state["checked"],
                ))
                return
            if action == "check-integrity":
                state["checked"] = check_integrity(root_path)
                self._send(200, _page(
                    _status(home_path), token, root=root_path, integrity=state["checked"],
                ))
                return
            if action in _INSTALL_ACTIONS and not (
                state["checked"] and state["checked"].get("ok")
            ):
                self._send(409, _page(
                    {"error": "先通过完整性检查，再安装/配置"}, token,
                    root=root_path, integrity=state["checked"],
                ))
                return
            ok, result = _run_action(action, home_path)
            self._send(200, _page(
                _status(home_path), token, root=root_path,
                integrity=state["checked"], result=result,
            ))

    try:
        server = ThreadingHTTPServer((host, port), Handler)
    except OSError as exc:
        return None, None, str(exc)
    return server, token, None


def serve_installer(*, home=None, root=None, host="127.0.0.1", port=8768, token=None, open_browser=False):
    server, token, err = create_installer_server(
        home=home, root=root, host=host, port=port, token=token,
    )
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
