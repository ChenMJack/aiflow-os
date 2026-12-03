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


_CSS = """
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#f5f7fb;color:#1f2937;margin:0;padding:32px}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:20px;max-width:980px;margin:0 auto 16px}
h1{font-size:24px;margin:0 0 8px} h2{font-size:18px;margin:0 0 10px}
code{font-size:12px} table{width:100%;border-collapse:collapse}
td,th{border-top:1px solid #eee;padding:6px;vertical-align:top;text-align:left}
button{padding:8px 12px;border-radius:8px;border:1px solid #d1d5db;background:#fff;cursor:pointer}
button:hover:enabled{background:#f3f4f6} button:disabled{opacity:.45;cursor:not-allowed}
pre{white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;overflow:auto}
.small{color:#6b7280;font-size:13px} .ok{color:#047857} .bad{color:#b91c1c}
.steps{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}
.step{padding:6px 10px;border-radius:999px;background:#eef2ff;color:#3730a3;font-size:12px}
.step.active{background:#2563eb;color:#fff}
a{color:#2563eb;text-decoration:none} a:hover{text-decoration:underline}
"""


def _esc(value: object) -> str:
    import html

    return html.escape(str(value), quote=True)


def _layout(title: str, body: str, *, step: str = "") -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)} · aiflow</title><style>{_CSS}</style></head><body>
<div class="card"><p class="small"><a href="/">aiflow 安装向导</a>　
<a href="/check">完整性检查</a>　<a href="/install/step1">安装</a>　<a href="/uninstall">卸载</a>
{('　<b>' + _esc(step) + '</b>') if step else ''}</p></div>
{body}</body></html>"""


def _status_rows(status: dict) -> str:
    return "".join(
        f"<tr><td>{_esc(k)}</td><td><code>{_esc(v)}</code></td></tr>"
        for k, v in status.items()
    )


def _check_rows(integrity: dict | None) -> str:
    return "".join(
        f"<tr><td>{'✅' if c.get('ok') else '❌'}</td><td>{_esc(c.get('name'))}</td>"
        f"<td><code>{_esc(c.get('detail'))}</code></td></tr>"
        for c in ((integrity or {}).get("checks") or [])
    ) or "<tr><td colspan='3'>（尚未检查）</td></tr>"


def _menu_page(status: dict, integrity: dict | None, root: Path) -> str:
    ok = bool(integrity and integrity.get("ok"))
    install_link = (
        '<a href="/install/step1">进入安装</a>' if ok
        else '<span class="bad">请先完成完整性检查</span> <a href="/check">去检查</a>'
    )
    body = f"""
<div class="card"><h1>aiflow 安装向导</h1>
<p class="small">root: <code>{_esc(root)}</code></p>
<div class="grid">
  <p><b>1. 完整性检查</b><br>校验本体/cc_skills/版本/git 状态。<br><a href="/check">开始检查</a></p>
  <p><b>2. 安装 / 配置</b><br>安装前必须先通过检查。<br>{install_link}</p>
  <p><b>3. 卸载</b><br>卸载已注册的 MCP/skills；可直接进入。<br><a href="/uninstall">进入卸载</a></p>
</div></div>
<div class="card"><h2>检查状态</h2><p>{'<b class="ok">✅ 已通过</b>' if ok else '<b class="bad">未检查/未通过</b>'}</p></div>
<div class="card"><h2>当前状态</h2><table>{_status_rows(status)}</table></div>
"""
    return _layout("主页", body)


def _check_page(integrity: dict | None, token: str, root: Path) -> str:
    ok = bool(integrity and integrity.get("ok"))
    next_link = (
        '<p><a href="/install/step1">下一步：安装 →</a></p>' if ok
        else f'<p class="small">{_esc((integrity or {}).get("next_actions") or "")}</p>'
    )
    body = f"""
<div class="card"><h1>完整性检查</h1>
<p class="small">root: <code>{_esc(root)}</code></p>
<form method="post" action="/check"><input type="hidden" name="token" value="{_esc(token)}">
<button type="submit">开始检查</button></form>
<p>{'<b class="ok">✅ 通过</b>' if ok else '<b class="bad">未通过/未检查</b>'}</p>
<table><thead><tr><th></th><th>项</th><th>详情</th></tr></thead><tbody>{_check_rows(integrity)}</tbody></table>
{next_link}<p><a href="/">返回主页</a></p></div>
"""
    return _layout("完整性检查", body, step="检查")


def _install_page(step: int, integrity: dict | None, status: dict, token: str, root: Path, result: dict | None = None) -> str:
    if not (integrity and integrity.get("ok")):
        body = f"""<div class="card"><h1>安装前先检查</h1>
<p class="bad">请先通过完整性检查，才能安装/配置。</p>
<p><a href="/check">去检查</a>　<a href="/">返回主页</a></p></div>"""
        return _layout("安装", body, step="安装")
    steps = "".join(
        f'<span class="step{" active" if step == i else ""}">{i}. {label}</span>'
        for i, label in ((1, "选择目标"), (2, "可选配件"), (3, "确认安装"))
    )
    if step == 1:
        body = f"""
<div class="card"><h1>安装：目标</h1><div class="steps">{steps}</div>
<p>默认只配置 Claude Code；其他 harness 先灰置，后续适配。</p>
<table>
<tr><td><input type="checkbox" checked disabled> Claude Code</td><td>MCP + skills</td></tr>
<tr><td><input type="checkbox" disabled> DeepSeek harness</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Codex</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Cursor</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Workbuddy</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Codebuddy</td><td>后续适配</td></tr>
</table>
<form method="post" action="/install/step1"><input type="hidden" name="token" value="{_esc(token)}">
<button type="submit">下一步 →</button> <a href="/">取消</a></form></div>
"""
    elif step == 2:
        body = f"""
<div class="card"><h1>安装：可选配件</h1><div class="steps">{steps}</div>
<p>RAG/模型包暂未在本向导内下载；可以先跳过，之后用 <code>aiflow runtime add-rag</code> 安装。</p>
<table>
<tr><td><input type="radio" checked disabled> 跳过配件包</td><td>推荐先完成 core 配置</td></tr>
<tr><td><input type="radio" disabled> 离线 RAG 包</td><td>Phase 2：选择压缩包/模型路径</td></tr>
<tr><td><input type="radio" disabled> 在线下载 RAG</td><td>Phase 2：进度条/镜像</td></tr>
</table>
<form method="post" action="/install/step2"><input type="hidden" name="token" value="{_esc(token)}">
<button type="submit">下一步 →</button> <a href="/install/step1">← 上一步</a></form></div>
"""
    elif step == 3:
        body = f"""
<div class="card"><h1>安装：确认</h1><div class="steps">{steps}</div>
<p>将执行：注册 aiflow MCP、安装 CC skills、补齐 vault seed。</p>
<form method="post" action="/install/step3"><input type="hidden" name="token" value="{_esc(token)}">
<label><input type="checkbox" name="ui_autostart" value="1"> 同时开启 UI 自动启动</label><br><br>
<button type="submit">开始安装</button> <a href="/install/step2">← 上一步</a></form>
{('<pre>' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}</div>
"""
    else:
        body = f"""
<div class="card"><h1>安装完成</h1>
<p>core 配置动作已执行。建议重启/重载 CC 让 MCP 与 skills 生效。</p>
{('<pre>' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}
<p><a href="/">返回主页</a>　<a href="/uninstall">去卸载</a></p></div>
"""
    return _layout("安装", body, step="安装")


def _uninstall_page(status: dict, token: str, root: Path, result: dict | None = None, done: bool = False) -> str:
    if done:
        body = f"""<div class="card"><h1>卸载完成</h1>
<p>已移除 aiflow 注册的 MCP 条目和 CC skills（其他用户 skills 保留）。</p>
{('<pre>' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}
<p class="bad">请手动删除 aiflow 本体文件夹：<code>{_esc(root)}</code></p>
<p><a href="/">返回主页</a></p></div>"""
        return _layout("卸载完成", body, step="卸载")
    body = f"""
<div class="card"><h1>卸载</h1>
<p>卸载会移除 aiflow 注册的 MCP 条目和 CC skills；不会删除项目或 vault。</p>
<h2>当前状态</h2><table>{_status_rows(status)}</table>
<form method="post" action="/uninstall"><input type="hidden" name="token" value="{_esc(token)}">
<button type="submit">开始卸载</button> <a href="/">返回主页</a></form>
{('<pre>' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}</div>
"""
    return _layout("卸载", body, step="卸载")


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

        def _redirect(self, path: str) -> None:
            self.send_response(303)
            self.send_header("Location", path)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _form(self) -> dict[str, str] | None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return None
            if length <= 0 or length > _MAX_BODY:
                return None
            parsed = parse_qs(
                self.rfile.read(length).decode("utf-8", "replace"),
                keep_blank_values=True,
            )
            return {k: v[-1] for k, v in parsed.items()}

        def _token_ok(self, form: dict[str, str]) -> bool:
            return secrets.compare_digest(str(form.get("token") or ""), token)

        def _forbidden(self) -> None:
            self._send(403, _layout("无权限", '<div class="card"><p class="bad">token 无效或缺失。</p></div>'))

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            if path == "/healthz":
                self._send(200, '{"ok": true}')
                return
            if path in ("/", "/index.html"):
                self._send(200, _menu_page(_status(home_path), state["checked"], root_path))
                return
            if path == "/check":
                self._send(200, _check_page(state["checked"], token, root_path))
                return
            if path == "/install/step1":
                self._send(200, _install_page(1, state["checked"], _status(home_path), token, root_path))
                return
            if path == "/install/step2":
                self._send(200, _install_page(2, state["checked"], _status(home_path), token, root_path))
                return
            if path == "/install/step3":
                self._send(200, _install_page(3, state["checked"], _status(home_path), token, root_path))
                return
            if path == "/install/done":
                self._send(200, _install_page(4, state["checked"], _status(home_path), token, root_path, result=state.get("install_result")))
                return
            if path == "/uninstall":
                self._send(200, _uninstall_page(_status(home_path), token, root_path))
                return
            if path == "/uninstall/done":
                self._send(200, _uninstall_page(_status(home_path), token, root_path, result=state.get("uninstall_result"), done=True))
                return
            self._send(404, _layout("未找到", '<div class="card"><p>页面不存在。</p><p><a href="/">返回主页</a></p></div>'))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            form = self._form()
            if form is None:
                self._send(400, _layout("请求错误", '<div class="card"><p class="bad">请求体无效或过大。</p></div>'))
                return
            if not self._token_ok(form):
                self._forbidden()
                return

            if path == "/check":
                state["checked"] = check_integrity(root_path)
                self._redirect("/check")
                return

            if path in {"/install/step1", "/install/step2", "/install/step3"}:
                if not (state["checked"] and state["checked"].get("ok")):
                    self._send(409, _install_page(1, state["checked"], _status(home_path), token, root_path))
                    return
                if path == "/install/step1":
                    self._redirect("/install/step2")
                    return
                if path == "/install/step2":
                    self._redirect("/install/step3")
                    return
                results = []
                for action in ("register-mcp", "install-skills", "seed-vault"):
                    ok, result = _run_action(action, home_path)
                    results.append({"action": action, "ok": ok, "result": result})
                if str(form.get("ui_autostart") or "") == "1":
                    ok, result = _run_action("ui-autostart", home_path)
                    results.append({"action": "ui-autostart", "ok": ok, "result": result})
                state["install_result"] = {"results": results}
                self._redirect("/install/done")
                return

            if path == "/uninstall":
                results = []
                for action in ("uninstall-mcp", "uninstall-skills"):
                    ok, result = _run_action(action, home_path)
                    results.append({"action": action, "ok": ok, "result": result})
                state["uninstall_result"] = {"results": results}
                self._redirect("/uninstall/done")
                return

            self._send(404, _layout("未找到", '<div class="card"><p>页面不存在。</p></div>'))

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
