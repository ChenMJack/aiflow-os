"""本地安装/卸载向导（Experience Layer，MVP）。

只绑定 127.0.0.1；GET 只读；POST 必须带 token，且 action 白名单。
第一版覆盖：MCP 注册/卸载、CC skills 安装/卸载、vault seed、UI autostart。
RAG addon 仍提示用 `aiflow runtime add-rag`；不在这里下载大包。
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from aiflow.core.defaults import (
    rag_fallback_urls,
    rag_url_settings,
    set_ui_autostart,
    ui_settings,
)
from aiflow.core.paths import DATA_DIR, default_vault_root
from aiflow.core.vault_seed import seed_vault
from aiflow.tools import cc_skills, harness_codex, mirrors
from aiflow.tools.installer_integrity import check_integrity, repair_integrity, tool_root

TOOL_NAME = "installer"
_MAX_BODY = 64 * 1024
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _host_name(host_header: str) -> str:
    host = (host_header or "").strip().lower()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end] if end != -1 else host
    return host.split(":", 1)[0]


def _host_allowed(host_header: str) -> bool:
    """防 DNS rebinding：只接受 loopback Host。"""
    return _host_name(host_header) in _LOOPBACK_HOSTS


def _origin_allowed(origin: str) -> bool:
    """有 Origin 时只接受 loopback 来源（无 Origin 的表单提交放行）。"""
    origin = (origin or "").strip().lower()
    if not origin:
        return True
    parts = urllib.parse.urlsplit(origin)
    return parts.scheme in {"http", "https"} and (parts.hostname or "") in _LOOPBACK_HOSTS

# 固定默认源：GitHub release v0.1.0（见 docs/HISTORY/PORTABLE_DISTRIBUTION_2026-12-09.md §12）。
RELEASE_TAG = "v0.1.0"
RELEASE_BASE_URL = f"https://github.com/ChenMJack/aiflow-os/releases/download/{RELEASE_TAG}"
RAG_ADDON_ASSET = "aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz"
RAG_ADDON_ASSET_WINDOWS = "aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz"
RAG_MODEL_ASSET = "aiflow-0.1.0-models-bge-m3.tar.gz"
RERANK_MODEL_ASSET = "aiflow-0.1.0-models-bge-reranker-base.tar.gz"
# 与 release v0.1.0 资产一致；重传 addon/model 时必须同步更新。
RAG_ADDON_SHA256 = "e7d843298c714a7dcbf507b4ef68e5094544310ad6f5e405f6603bb963d89d09"
RAG_ADDON_SHA256_WINDOWS = "c8adfe34d57927c4949a2d0d978e97d06e7a6debc02404b313efbcb664c93a04"
RAG_MODEL_SHA256 = "c8f2de08a6e8fd81d96c82ab028046f2f3a84d1b5a0a16e786a92182a3f06499"
RERANK_MODEL_SHA256 = "9b616a0306429b3e72703abc281745b67b2233f948f1d5234850230bffd32c15"


def _is_x86_64() -> bool:
    return platform.machine().lower() in {"x86_64", "amd64"}


def _release_addon_asset() -> tuple[str, str]:
    """当前平台的内置 addon (asset, sha256)；没有内置资产时返回空串。"""
    if not _is_x86_64():
        return "", ""
    if sys.platform.startswith("linux"):
        return RAG_ADDON_ASSET, RAG_ADDON_SHA256
    if sys.platform == "win32":
        return RAG_ADDON_ASSET_WINDOWS, RAG_ADDON_SHA256_WINDOWS
    return "", ""


def _release_rag_urls() -> dict[str, str]:
    """内置默认：addon 按平台（Linux/Windows x86_64），模型包跨平台。"""
    asset, _ = _release_addon_asset()
    addon = f"{RELEASE_BASE_URL}/{asset}" if asset else ""
    return {"addon_url": addon, "model_url": f"{RELEASE_BASE_URL}/{RAG_MODEL_ASSET}"}


def _addon_sha256() -> str:
    return _release_addon_asset()[1]


def _release_rerank_url() -> str:
    return f"{RELEASE_BASE_URL}/{RERANK_MODEL_ASSET}"


def resolve_rerank_url() -> str:
    """reranker 模型 URL：环境变量 > release 内置默认。"""
    return os.environ.get("AIFLOW_RERANK_MODEL_URL", "").strip() or _release_rerank_url()


def resolve_rag_urls() -> dict[str, str]:
    """RAG URL 优先级：环境变量 > ~/.aiflow/defaults.yaml rag.* > release 内置默认。"""
    urls = _release_rag_urls()
    configured = rag_url_settings()
    env_addon = os.environ.get("AIFLOW_RAG_ADDON_URL", "").strip()
    env_model = os.environ.get("AIFLOW_RAG_MODEL_URL", "").strip()
    urls["addon_url"] = env_addon or configured.get("addon_url", "") or urls["addon_url"]
    urls["model_url"] = env_model or configured.get("model_url", "") or urls["model_url"]
    return urls


def _effective_sha(url: str, provided: str, official_url: str, default_sha: str) -> str:
    """用户填了就用用户的；使用 release 官方 URL 时自动带内置 hash；其余不校验。"""
    provided = (provided or "").strip()
    if provided:
        return provided.lower()
    if official_url and (url or "").strip() == official_url:
        return default_sha
    return ""


def _download_candidates(primary: str, kind: str) -> list[str]:
    """主 URL + env/defaults 备用源 + release 官方源（最后兜底）。"""
    if kind == "rerank":
        extra = mirrors.normalize_urls(os.environ.get("AIFLOW_RERANK_FALLBACK_URLS", ""))
        official = _release_rerank_url()
    else:
        env_key = f"AIFLOW_RAG_{kind.upper()}_FALLBACK_URLS"
        extra = mirrors.normalize_urls(os.environ.get(env_key, ""))
        extra += rag_fallback_urls().get(f"{kind}_fallback_urls", [])
        official = _release_rag_urls().get(f"{kind}_url", "")
    return mirrors.normalize_urls([primary, *extra, official])


def _install_rag(root: Path, addon: str, model: str) -> tuple[bool, dict]:
    if not (root / "RUNTIME.json").is_file():
        return False, {"error": "green-pure runtime not found; RAG addon requires a runtime package"}
    addon_path = Path(addon).expanduser()
    if not addon_path.is_file():
        return False, {"error": f"addon archive not found: {addon_path}"}
    model_path = Path(model).expanduser() if model else None
    if model_path is not None and not model_path.is_file():
        return False, {"error": f"model archive not found: {model_path}"}
    try:
        from aiflow.tools.rag_addon import install_addon
    except Exception as exc:  # noqa: BLE001
        return False, {"error": f"rag addon module unavailable: {exc}"}
    r = install_addon(
        addon_path,
        runtime_dir=root,
        model_archive=model_path,
        dry_run=False,
        yes=True,
        use_pip=True,
        timeout=1800,
    )
    return r.ok, {
        "tool": r.tool_name,
        "data": r.data,
        "errors": [e.message for e in r.errors],
        "warnings": list(r.warnings or []),
    }


def _install_rerank(root: Path, archive: str) -> tuple[bool, dict]:
    if not (root / "RUNTIME.json").is_file():
        return False, {"error": "green-pure runtime not found; reranker requires a runtime package"}
    path = Path(archive).expanduser()
    if not path.is_file():
        return False, {"error": f"reranker model archive not found: {path}"}
    try:
        from aiflow.tools.rag_addon import install_rerank_model
    except Exception as exc:  # noqa: BLE001
        return False, {"error": f"rerank model module unavailable: {exc}"}
    r = install_rerank_model(path, runtime_dir=root, force=False)
    return r.ok, {
        "tool": r.tool_name,
        "data": r.data,
        "errors": [e.message for e in r.errors],
        "warnings": list(r.warnings or []),
    }


def _download_file(url: str, sha256: str, dest_dir: Path, progress) -> tuple[Path | None, str | None]:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        return None, f"unsupported URL scheme: {parts.scheme or '(none)'}"
    name = Path(parts.path).name or "download.bin"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    if dest.exists():
        dest = dest_dir / f"{dest.stem}-{secrets.token_hex(3)}{dest.suffix}"
    tmp = dest.with_name(dest.name + ".part")
    digest = hashlib.sha256()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "aiflow-installer"})
        with urllib.request.urlopen(request, timeout=60) as response:
            total = int(response.headers.get("Content-Length") or 0)
            received = 0
            with tmp.open("wb") as handle:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    progress(received, total)
    except Exception as exc:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        return None, str(exc)
    if sha256 and digest.hexdigest().lower() != sha256.strip().lower():
        tmp.unlink(missing_ok=True)
        return None, "sha256 mismatch"
    os.replace(tmp, dest)
    return dest, None


def _browse_dialog(kind: str) -> tuple[str | None, str | None]:
    title = {
        "addon": "选择 RAG addon 压缩包",
        "model": "选择 bge-m3 模型包",
        "rerank": "选择 bge-reranker 模型包",
    }.get(kind, "选择文件")
    if os.name == "nt":
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d=New-Object System.Windows.Forms.OpenFileDialog; "
            f"$d.Title='{title}'; "
            "$d.Filter='Archives|*.tar.gz;*.tgz;*.zip|All files|*.*'; "
            "if($d.ShowDialog() -eq 'OK'){Write-Output $d.FileName}"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", script],
                capture_output=True, text=True, timeout=300, check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return None, str(exc)
        path = (proc.stdout or "").strip()
        return (path, None) if path else (None, "未选择文件")
    if sys.platform == "darwin":
        script = f'POSIX path of (choose file with prompt "{title}")'
        try:
            proc = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True, text=True, timeout=300, check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return None, str(exc)
        path = (proc.stdout or "").strip()
        return (path, None) if path else (None, "未选择文件")
    tk_script = (
        "import sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "root=tk.Tk(); root.withdraw(); root.attributes('-topmost', True)\n"
        "title=sys.argv[1] if len(sys.argv)>1 else '选择文件'\n"
        "kind=sys.argv[2] if len(sys.argv)>2 else 'addon'\n"
        "types=[('Archives','*.tar.gz *.tgz *.zip'),('All files','*.*')] if kind in ('addon','rerank') else [('All files','*.*')]\n"
        "path=filedialog.askopenfilename(title=title, filetypes=types)\n"
        "print(path or '')\n"
        "root.destroy()\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", tk_script, title, kind],
            capture_output=True, text=True, timeout=300, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        tk_error = str(exc)
    else:
        if proc.returncode == 0:
            path = (proc.stdout or "").strip()
            return (path, None) if path else (None, "未选择文件")
        tk_error = (proc.stderr or proc.stdout or "tkinter dialog failed")[-300:]

    for cmd in (
        ["zenity", "--file-selection", "--title", title],
        ["kdialog", "--getopenfilename", str(Path.home()), "*.tar.gz *.tgz *.zip"],
    ):
        if not shutil.which(cmd[0]):
            continue
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            return None, str(exc)
        if proc.returncode != 0:
            continue
        path = (proc.stdout or "").strip()
        return (path, None) if path else (None, "未选择文件")
    return None, f"系统文件选择器不可用（tkinter/zenity/kdialog）；tkinter: {tk_error}；请手动输入路径"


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
    elif action == "register-codex-mcp":
        r = harness_codex.register_codex_mcp(home=home, dry_run=False)
    elif action == "uninstall-codex-mcp":
        r = harness_codex.unregister_codex_mcp(home=home, dry_run=False)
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
:root{--bg:#eef3f9;--card:#fff;--ink:#172033;--muted:#64748b;--line:#dbe3ee;--brand:#2563eb;--brand2:#1d4ed8;--ok:#047857;--bad:#b91c1c}
*{box-sizing:border-box}
body{margin:0;padding:36px 18px;background:linear-gradient(180deg,#f7faff 0%,var(--bg) 100%);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans SC",sans-serif;font-size:14px;line-height:1.6}
.topbar{max-width:820px;margin:0 auto 18px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.topbar h1{font-size:20px;margin:0}
.topbar .step{font-size:13px;color:#fff;background:var(--brand);padding:6px 12px;border-radius:999px}
.main{max-width:820px;margin:0 auto}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:0 8px 24px rgba(15,23,42,.06);margin-bottom:18px}
h2{font-size:18px;margin:0 0 10px} h3{font-size:15px;margin:18px 0 8px}
code{font-size:12px;background:#f1f5f9;padding:1px 5px;border-radius:5px}
table{width:100%;border-collapse:collapse} td,th{border-top:1px solid #edf1f6;padding:8px;text-align:left;vertical-align:top}
button{padding:10px 16px;border-radius:10px;border:1px solid var(--line);background:#fff;cursor:pointer;font-size:14px}
button.primary{background:var(--brand);border-color:var(--brand);color:#fff}
button.primary:hover{background:var(--brand2)}
button:disabled{opacity:.45;cursor:not-allowed}
a{color:var(--brand);text-decoration:none} a:hover{text-decoration:underline}
.actions{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;margin:20px 0}
.action{flex:1;min-width:210px;max-width:260px;border:1px solid var(--line);border-radius:14px;padding:20px;text-align:center;background:#fff}
.action .big{font-size:18px;font-weight:700;margin-bottom:6px}
.action .hint{color:var(--muted);font-size:13px;min-height:36px}
.action .btn{display:inline-block;margin-top:10px;padding:9px 18px;border-radius:9px;background:var(--brand);color:#fff}
.action.locked .btn{background:#cbd5e1;color:#475569;pointer-events:none}
.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;background:#e2e8f0;color:#334155}
.badge.ok{background:#d1fae5;color:#047857}.badge.bad{background:#fee2e2;color:#b91c1c}
.steps{display:flex;gap:8px;justify-content:center;margin:6px 0 18px;flex-wrap:wrap}
.step-dot{padding:6px 12px;border-radius:999px;background:#e2e8f0;color:#475569;font-size:12px}
.step-dot.active{background:var(--brand);color:#fff}
.small{color:var(--muted);font-size:13px}
.ok{color:var(--ok)}.bad{color:var(--bad)}
pre{white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:10px;overflow:auto;font-size:12px}
details.card>summary{cursor:pointer;font-weight:600;color:#334155}
.center{text-align:center}
"""
def _esc(value: object) -> str:
    import html
    return html.escape(str(value), quote=True)

def _layout(title: str, body: str, *, step: str = "") -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)} · aiflow</title><style>{_CSS}</style></head><body>
<div class="topbar"><h1>aiflow 安装向导</h1><span class="step">{_esc(step or '主页')}</span></div>
<main class="main">{body}</main></body></html>"""

def _status_rows(status: dict) -> str:
    return "".join(f"<tr><td>{_esc(k)}</td><td><code>{_esc(v)}</code></td></tr>" for k, v in status.items())

def _check_rows(integrity: dict | None) -> str:
    return "".join(
        f"<tr><td>{'✅' if c.get('ok') else '❌'}</td><td>{_esc(c.get('name'))}</td><td><code>{_esc(c.get('detail'))}</code></td></tr>"
        for c in ((integrity or {}).get("checks") or [])
    ) or "<tr><td colspan='3'>（尚未检查）</td></tr>"

def _menu_page(status: dict, integrity: dict | None, root: Path) -> str:
    ok = bool(integrity and integrity.get("ok"))
    check_badge = '<span class="badge ok">✅ 已通过</span>' if ok else '<span class="badge bad">未检查</span>'
    install_cls = "" if ok else " locked"
    install_hint = "下一步：选择目标" if ok else "请先完成完整性检查"
    body = f"""
<div class="card"><div class="actions">
  <div class="action"><div class="big">完整性检查</div><div class="hint">检查本体/cc_skills/版本/git 状态<br>{check_badge}</div><a class="btn" href="/check">开始检查</a></div>
  <div class="action{install_cls}"><div class="big">安装 / 配置</div><div class="hint">{install_hint}</div><a class="btn" href="/install/step1">进入安装</a></div>
  <div class="action"><div class="big">卸载</div><div class="hint">移除 MCP 与 CC skills；不需要检查</div><a class="btn" href="/uninstall">进入卸载</a></div>
</div>
<p class="small center">root: <code>{_esc(root)}</code></p></div>
<details class="card"><summary>当前状态（点击展开）</summary><table>{_status_rows(status)}</table></details>
"""
    return _layout("主页", body, step="主页")

def _check_page(integrity: dict | None, token: str, root: Path, repair: dict | None = None) -> str:
    ok = bool(integrity and integrity.get("ok"))
    next_link = '<p class="center"><a href="/install/step1">下一步：安装 →</a></p>' if ok else f'<p class="small">{_esc((integrity or {}).get("next_actions") or "")}</p>'
    repair_html = ""
    if repair:
        if repair.get("repaired"):
            warn = repair.get("fetch_error")
            repair_html = '<p class="center ok">✅ 修复完成</p>'
            if warn:
                repair_html += f'<p class="center small">git fetch 警告：{_esc(warn)}</p>'
        elif repair.get("error"):
            repair_html = f'<p class="center bad">修复失败：{_esc(repair.get("error"))}</p>'
        else:
            acts = "；".join(repair.get("actions") or []) or "无可用动作"
            repair_html = f'<p class="center bad">修复已执行，但仍有未通过项。动作：{_esc(acts)}</p>'
    body = f"""
<div class="card"><h2>第 1 步：完整性检查</h2>
<p class="small">root: <code>{_esc(root)}</code>。通过后才会解锁安装。</p>
<div class="center"><form method="post" action="/check"><input type="hidden" name="token" value="{_esc(token)}"><button class="primary" type="submit">开始检查</button></form></div>
<p class="center">{'<b class="ok">✅ 通过</b>' if ok else '<b class="bad">未通过/未检查</b>'}</p>
{repair_html}
<table><thead><tr><th></th><th>项</th><th>详情</th></tr></thead><tbody>{_check_rows(integrity)}</tbody></table>
{('<form method="post" action="/repair" class="center"><input type="hidden" name="token" value="' + _esc(token) + '"><button type="submit">在线修复（git fetch + 补缺失文件）</button></form>') if (not ok and (integrity or {}).get('can_online_repair')) else ''}
{'' if ok or (integrity or {}).get('can_online_repair') else '<p class="small center">离线包/无 git：请重新下载压缩包并解压。</p>'}
{next_link}<p class="center"><a href="/">← 返回主页</a></p></div>
"""
    return _layout("完整性检查", body, step="第 1 步 / 检查")

def _install_page(step: int, integrity: dict | None, status: dict, token: str, root: Path, result: dict | None = None, rag: dict | None = None, rerank: str | None = None, codex_selected: bool = False) -> str:
    if not (integrity and integrity.get("ok")):
        body = """<div class="card center"><h2>请先完成完整性检查</h2><p class="bad">安装/配置在检查通过前不可用。</p><p><a href="/check">去检查</a>　<a href="/">返回主页</a></p></div>"""
        return _layout("安装", body, step="安装")
    steps = "".join(f'<span class="step-dot{" active" if step == i else ""}">{i}. {label}</span>' for i, label in ((1,"选择目标"),(2,"可选配件"),(3,"确认安装")))
    if step == 1:
        body = f"""
<div class="card"><h2>安装：选择目标</h2><div class="steps">{steps}</div>
<p class="small">Claude Code 默认安装；Codex 只注册 MCP（不含 CC skills），需要配合 AGENTS.md 最小指令。</p>
<table>
<tr><td><input type="checkbox" checked disabled> <b>Claude Code</b></td><td>MCP + skills（默认）</td></tr>
<tr><td><input type="checkbox" name="harness_codex" value="1" {('checked' if codex_selected else '')}> <b>Codex</b></td><td>MCP 工具（experimental；不含 skills）</td></tr>
<tr><td><input type="checkbox" disabled> DeepSeek harness</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Cursor</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Workbuddy</td><td>后续适配</td></tr>
<tr><td><input type="checkbox" disabled> Codebuddy</td><td>后续适配</td></tr>
</table>
<form method="post" action="/install/step1"><input type="hidden" name="token" value="{_esc(token)}">
<div class="actions"><a class="btn" href="/" style="padding:9px 18px;border-radius:9px;background:#e2e8f0;color:#334155">取消</a><button class="primary" type="submit">下一步 →</button></div></form></div>
"""
    elif step == 2:
        rag_urls = resolve_rag_urls()
        official_urls = _release_rag_urls()
        addon_custom = bool(rag_urls["addon_url"]) and rag_urls["addon_url"] != official_urls.get("addon_url", "")
        model_custom = bool(rag_urls["model_url"]) and rag_urls["model_url"] != official_urls.get("model_url", "")
        rerank_url = resolve_rerank_url()
        official_rerank = _release_rerank_url()
        rerank_custom = bool(rerank_url) and rerank_url != official_rerank
        body = f"""
<div class="card"><h2>安装：可选配件</h2><div class="steps">{steps}</div>
{('<p class="bad">' + _esc(result.get('error')) + '</p>') if result and result.get('error') else ''}
<p class="small">不勾选则跳过；RAG/模型包需要绿色纯净版（含 RUNTIME.json）。</p>
<form method="post" action="/install/step2"><input type="hidden" name="token" value="{_esc(token)}">
<p><label><input type="checkbox" name="rag_enabled" value="1" id="rag_enabled" onchange="toggleRag()"> 安装 RAG 配件包</label></p>
<div id="rag_paths" style="display:none">
  <p><label><input type="radio" name="rag_mode" value="offline" checked onchange="toggleRagMode()"> 离线包</label>
     <label><input type="radio" name="rag_mode" value="online" onchange="toggleRagMode()"> 在线下载</label></p>
  <div id="rag_offline">
    <p><label>RAG addon 压缩包<br><input type="text" name="rag_addon" id="rag_addon" style="width:100%;padding:8px" placeholder="点击“浏览…”选择"><br>
    <button type="button" onclick="browseFile('addon')">浏览…</button></label></p>
    <p><label>bge-m3 模型包（可选）<br><input type="text" name="rag_model" id="rag_model" style="width:100%;padding:8px" placeholder="点击“浏览…”选择"><br>
    <button type="button" onclick="browseFile('model')">浏览…</button></label></p>
  </div>
  <div id="rag_online" style="display:none">
    {f'<p class="small">默认使用 GitHub release {RELEASE_TAG} 资产；可用环境变量 AIFLOW_RAG_ADDON_URL / AIFLOW_RAG_MODEL_URL 或 ~/.aiflow/defaults.yaml 的 rag.addon_url / rag.model_url 覆盖。</p>' if rag_urls['addon_url'] else '<p class="small">当前平台没有内置 addon 默认包，请手填 URL 或改用离线包。</p>'}
    <p><label>RAG addon URL<br><input type="text" name="addon_url" id="addon_url" value="{_esc(rag_urls['addon_url'])}" data-default="{_esc(official_urls.get('addon_url', ''))}" oninput="toggleShaFields()" style="width:100%;padding:8px" placeholder="https://.../aiflow-...-rag-cpu.tar.gz"></label></p>
    <p><label>模型包 URL（可选）<br><input type="text" name="model_url" id="model_url" value="{_esc(rag_urls['model_url'])}" data-default="{_esc(official_urls.get('model_url', ''))}" oninput="toggleShaFields()" style="width:100%;padding:8px" placeholder="https://.../aiflow-...-models-bge-m3.tar.gz"></label></p>
    <p id="addon_sha_row" style="display:{'block' if addon_custom else 'none'}"><label>addon sha256（可选；仅自定义 URL 时用于校验）<br><input type="text" name="addon_sha256" style="width:100%;padding:8px"></label></p>
    <p id="model_sha_row" style="display:{'block' if model_custom else 'none'}"><label>模型 sha256（可选；仅自定义 URL 时用于校验）<br><input type="text" name="model_sha256" style="width:100%;padding:8px"></label></p>
    <p class="small">使用默认 release URL 时会在后台自动校验 SHA-256；修改 URL 后才显示可选的手填校验值。</p>
    <p><button type="button" onclick="startDownload()">开始下载</button></p>
    <progress id="dl_progress" value="0" max="100" style="width:100%"></progress>
    <p id="dl_text" class="small">尚未下载</p>
  </div>
  <hr style="border:0;border-top:1px solid #edf1f6;margin:16px 0">
  <p><label><input type="checkbox" name="rerank_enabled" value="1" id="rerank_enabled" onchange="toggleRerank()"> 安装语义重排模型（可选，约 944MB；需 RAG 配件包）</label></p>
  <div id="rerank_paths" style="display:none">
    <p class="small">离线包与 URL 二选一；在线下载需选择“在线下载”模式。</p>
    <p><label>reranker 离线包<br><input type="text" name="rerank_model" id="rerank_model" style="width:100%;padding:8px" placeholder="点击“浏览…”选择"><br>
    <button type="button" onclick="browseFile('rerank')">浏览…</button></label></p>
    <p><label>reranker 模型 URL<br><input type="text" name="rerank_url" id="rerank_url" value="{_esc(rerank_url)}" data-default="{_esc(official_rerank)}" oninput="toggleShaFields()" style="width:100%;padding:8px" placeholder="https://.../aiflow-...-models-bge-reranker-base.tar.gz"></label></p>
    <p id="rerank_sha_row" style="display:{'block' if rerank_custom else 'none'}"><label>reranker sha256（可选；仅自定义 URL 时用于校验）<br><input type="text" name="rerank_sha256" style="width:100%;padding:8px"></label></p>
  </div>
</div>
<div class="actions"><a class="btn" href="/install/step1" style="padding:9px 18px;border-radius:9px;background:#e2e8f0;color:#334155">← 上一步</a><button type="submit" name="skip" value="1">跳过并继续 →</button><button class="primary" type="submit">下一步（安装所选）→</button></div></form>
<script>
function toggleRag(){{document.getElementById('rag_paths').style.display=document.getElementById('rag_enabled').checked?'block':'none';}}
function toggleRerank(){{document.getElementById('rerank_paths').style.display=document.getElementById('rerank_enabled').checked?'block':'none';}}
function toggleRagMode(){{
  const online=document.querySelector('input[name=rag_mode]:checked').value==='online';
  document.getElementById('rag_offline').style.display=online?'none':'block';
  document.getElementById('rag_online').style.display=online?'block':'none';
}}
function toggleShaFields(){{
  const a=document.getElementById('addon_url'), m=document.getElementById('model_url'), r=document.getElementById('rerank_url');
  const custom=(el)=>el.value.trim() && el.value.trim()!==(el.dataset.default||'');
  document.getElementById('addon_sha_row').style.display=custom(a)?'block':'none';
  document.getElementById('model_sha_row').style.display=custom(m)?'block':'none';
  document.getElementById('rerank_sha_row').style.display=custom(r)?'block':'none';
}}
async function browseFile(kind){{
  const token=document.querySelector('input[name=token]').value;
  const body='token='+encodeURIComponent(token)+'&kind='+encodeURIComponent(kind);
  const r=await fetch('/browse',{{method:'POST',headers:{{'Content-Type':'application/x-www-form-urlencoded'}},body}});
  const j=await r.json();
  const field=kind==='addon'?'rag_addon':(kind==='model'?'rag_model':'rerank_model');
  if(j.ok){{document.getElementById(field).value=j.path;}}
  else{{alert(j.error||'无法打开文件选择器');}}
}}
async function startDownload(){{
  const token=document.querySelector('input[name=token]').value;
  const rerankEnabled=document.getElementById('rerank_enabled').checked;
  const body=new URLSearchParams({{token, addon_url:document.getElementById('addon_url').value,
    model_url:document.getElementById('model_url').value,
    addon_sha256:document.querySelector('input[name=addon_sha256]').value,
    model_sha256:document.querySelector('input[name=model_sha256]').value,
    rerank_url:rerankEnabled?document.getElementById('rerank_url').value:'',
    rerank_sha256:rerankEnabled?document.querySelector('input[name=rerank_sha256]').value:''}});
  const r=await fetch('/download-rag',{{method:'POST',headers:{{'Content-Type':'application/x-www-form-urlencoded'}},body}});
  const j=await r.json();
  if(!j.ok){{alert(j.error||'下载启动失败');return;}}
  pollDownload();
}}
async function pollDownload(){{
  const r=await fetch('/download-status'); const j=await r.json();
  const bar=document.getElementById('dl_progress'), text=document.getElementById('dl_text');
  if(j.error){{text.textContent='下载失败：'+j.error; bar.value=0; return;}}
  if(j.running){{bar.value=j.percent||0; text.textContent=(j.label||'下载中')+' '+(j.percent||0)+'%'+(j.source?' · '+j.source:''); setTimeout(pollDownload,500); return;}}
  if(j.done){{bar.value=100; text.textContent='下载完成：'+(j.addon_path||'')+' '+(j.model_path||'')+' '+(j.rerank_path||'')+(j.source?'（最后源：'+j.source+'）':'');}}
}}
</script></div>
"""
    elif step == 3:
        body = f"""
<div class="card"><h2>安装：确认</h2><div class="steps">{steps}</div>
<p>将执行：注册 aiflow MCP、安装 CC skills、补齐 vault seed。</p>
{('<p><b>RAG 离线包</b>：<code>' + _esc(rag.get('addon')) + '</code>' + (('<br>模型：<code>' + _esc(rag.get('model')) + '</code>') if rag.get('model') else '') + '</p>') if rag else '<p class="small">未选择 RAG 配件包。</p>'}
{('<p><b>语义重排模型</b>：<code>' + _esc(rerank) + '</code></p>') if rerank else ''}
<form method="post" action="/install/step3"><input type="hidden" name="token" value="{_esc(token)}">
<p><label><input type="checkbox" name="ui_autostart" value="1"> 同时开启 UI 自动启动（可选）</label></p>
<div class="actions"><a class="btn" href="/install/step2" style="padding:9px 18px;border-radius:9px;background:#e2e8f0;color:#334155">← 上一步</a><button class="primary" type="submit">开始安装</button></div></form>
{('<pre>' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}</div>
"""
    else:
        body = f"""<div class="card center"><h2>安装完成</h2><p>core 配置动作已执行。请重启/重载 CC 让 MCP 与 skills 生效。</p><p class="small">之后在 VS Code 打开项目，直接说目标即可；CC 会选剧本并调用 aiflow，不需要你输入命令。</p>
{('<pre style="text-align:left">' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}
<p><a href="/">返回主页</a>　<a href="/uninstall">去卸载</a></p></div>"""
    return _layout("安装", body, step=f"安装 {min(step,3)}/3")

def _uninstall_page(status: dict, token: str, root: Path, result: dict | None = None, done: bool = False, home: Path | None = None) -> str:
    mcp = status.get("mcp") if isinstance(status.get("mcp"), dict) else {}
    skills = status.get("skills") if isinstance(status.get("skills"), dict) else {}
    installed = list(skills.get("installed") or [])
    codex = harness_codex.status(home=home) if home else {"registered": False}
    ui = ui_settings()
    vault = default_vault_root()
    data = DATA_DIR
    if done:
        body = f"""<div class="card center"><h2>卸载完成</h2>
<p>已按选择移除 aiflow 注册项；其他用户 skills 保留。</p>
{('<pre style="text-align:left">' + _esc(json.dumps(result, ensure_ascii=False, indent=2)) + '</pre>') if result else ''}
<p class="bad">请手动删除 aiflow 本体文件夹：<code>{_esc(root)}</code></p>
<p class="small">vault（项目记忆）保留在：<code>{_esc(vault)}</code><br>
data（缓存/执行配置）保留在：<code>{_esc(data)}</code><br>
确认不再需要时可手动删除，或运行 <code>aiflow clean --purge --global-cache --yes</code> 清理 data。</p>
<p><a href="/">返回主页</a></p></div>"""
        return _layout("卸载完成", body, step="卸载完成")
    body = f"""
<div class="card"><h2>卸载</h2>
{('<p class="bad">' + _esc(result.get('error')) + '</p>') if result and result.get('error') else ''}
<p>选择要移除的 aiflow 注册项；不会自动删除项目、vault 或 data。</p>
<table>
<tr><td>Claude Code MCP</td><td>{'已注册' if mcp.get('registered') else '未注册'}</td></tr>
<tr><td>CC skills</td><td>{len(installed)} 个：{_esc(', '.join(installed)) if installed else '（无）'}</td></tr>
<tr><td>Codex MCP</td><td>{'已注册' if codex.get('registered') else ('未管理条目' if codex.get('unmanaged') else '未注册')}</td></tr>
<tr><td>UI autostart</td><td>{'开启' if ui.get('autostart') else '关闭'}</td></tr>
<tr><td>aiflow 本体</td><td><code>{_esc(root)}</code>（完成页提示手动删除）</td></tr>
<tr><td>vault</td><td><code>{_esc(vault)}</code>（保留）</td></tr>
<tr><td>data</td><td><code>{_esc(data)}</code>（保留）</td></tr>
</table>
<form method="post" action="/uninstall"><input type="hidden" name="token" value="{_esc(token)}">
<p><label><input type="checkbox" name="remove_mcp" value="1" checked> 移除 Claude Code MCP 条目</label><br>
<label><input type="checkbox" name="remove_skills" value="1" checked> 移除 aiflow CC skills</label><br>
<label><input type="checkbox" name="remove_codex" value="1" {('checked' if codex.get('registered') else '')}> 移除 Codex MCP 条目</label></p>
<div class="center"><button class="primary" type="submit">开始卸载</button></div></form>
<p class="center"><a href="/">← 返回主页</a></p></div>
<details class="card"><summary>当前状态（点击展开）</summary><table>{_status_rows(status)}</table></details>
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
    state: dict = {"checked": None, "rag": None, "download": None, "repair_result": None, "harness_codex": False}

    def _start_download(
        addon_url: str, model_url: str, addon_sha: str,
        model_sha: str = "", rerank_url: str = "", rerank_sha: str = "",
    ) -> tuple[bool, str]:
        if state.get("download") and state["download"].get("running"):
            return False, "已有下载任务在运行"
        state["download"] = {
            "running": True, "done": False, "error": "", "label": "addon",
            "bytes": 0, "total": 0, "percent": 0, "addon_path": "", "model_path": "",
            "rerank_path": "", "source": "", "probes": [],
        }
        dest_dir = home_path / ".aiflow" / "downloads"

        def with_failover(urls: list[str], sha: str, progress_cb) -> Path:
            ranked, probes = mirrors.rank_urls(urls)
            state["download"]["probes"] = probes
            if not ranked:
                details = "; ".join(
                    f"{p['url']} ({p['error']})" for p in probes
                ) or "无候选源"
                raise RuntimeError(f"所有候选源均不可用: {details}")
            errors: list[str] = []
            for url in ranked:
                state["download"]["source"] = url
                path, error = _download_file(url, sha, dest_dir, progress_cb)
                if path is not None:
                    return path
                errors.append(f"{url}: {error}")
            raise RuntimeError("所有候选源下载失败: " + "; ".join(errors))

        def progress(label: str):
            def cb(received: int, total: int) -> None:
                state["download"].update({
                    "label": label, "bytes": received, "total": total,
                    "percent": int(received * 100 / total) if total else 0,
                })
            return cb

        def run() -> None:
            try:
                addon_path = with_failover(
                    _download_candidates(addon_url, "addon"),
                    addon_sha,
                    progress("addon"),
                )
                state["download"]["addon_path"] = str(addon_path)
                if model_url:
                    model_path = with_failover(
                        _download_candidates(model_url, "model"),
                        model_sha,
                        progress("model"),
                    )
                    state["download"]["model_path"] = str(model_path)
                if rerank_url:
                    rerank_path = with_failover(
                        _download_candidates(rerank_url, "rerank"),
                        rerank_sha,
                        progress("rerank"),
                    )
                    state["download"]["rerank_path"] = str(rerank_path)
                state["download"].update({"running": False, "done": True, "percent": 100, "label": "完成"})
            except Exception as exc:  # noqa: BLE001
                state["download"].update({"running": False, "error": str(exc), "label": "失败"})

        threading.Thread(target=run, daemon=True).start()
        return True, ""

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

        def _send_json(self, status: int, data: dict) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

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
            if not _host_allowed(self.headers.get("Host", "")) or not _origin_allowed(
                self.headers.get("Origin", "")
            ):
                self._send(403, _layout("无权限", '<div class="card"><p class="bad">仅允许本机访问。</p></div>'))
                return
            path = urlsplit(self.path).path
            if path == "/healthz":
                self._send(200, '{"ok": true}')
                return
            if path in ("/", "/index.html"):
                self._send(200, _menu_page(_status(home_path), state["checked"], root_path))
                return
            if path == "/check":
                self._send(200, _check_page(state["checked"], token, root_path, state.get("repair_result")))
                return
            if path == "/download-status":
                self._send_json(200, state.get("download") or {"running": False, "done": False, "error": ""})
                return
            if path == "/install/step1":
                self._send(200, _install_page(1, state["checked"], _status(home_path), token, root_path, codex_selected=bool(state.get("harness_codex"))))
                return
            if path == "/install/step2":
                self._send(200, _install_page(2, state["checked"], _status(home_path), token, root_path, rag=state.get("rag")))
                return
            if path == "/install/step3":
                self._send(200, _install_page(3, state["checked"], _status(home_path), token, root_path, rag=state.get("rag"), rerank=state.get("rerank")))
                return
            if path == "/install/done":
                self._send(200, _install_page(4, state["checked"], _status(home_path), token, root_path, result=state.get("install_result"), rag=state.get("rag")))
                return
            if path == "/uninstall":
                self._send(200, _uninstall_page(_status(home_path), token, root_path, home=home_path))
                return
            if path == "/uninstall/done":
                self._send(200, _uninstall_page(_status(home_path), token, root_path, result=state.get("uninstall_result"), done=True, home=home_path))
                return
            self._send(404, _layout("未找到", '<div class="card"><p>页面不存在。</p><p><a href="/">返回主页</a></p></div>'))

        def do_POST(self):  # noqa: N802
            if not _host_allowed(self.headers.get("Host", "")) or not _origin_allowed(
                self.headers.get("Origin", "")
            ):
                self._send(403, _layout("无权限", '<div class="card"><p class="bad">仅允许本机访问。</p></div>'))
                return
            path = urlsplit(self.path).path
            form = self._form()
            if form is None:
                self._send(400, _layout("请求错误", '<div class="card"><p class="bad">请求体无效或过大。</p></div>'))
                return
            if not self._token_ok(form):
                self._forbidden()
                return

            if path == "/download-rag":
                addon_url = str(form.get("addon_url") or "").strip()
                model_url = str(form.get("model_url") or "").strip()
                rerank_url = str(form.get("rerank_url") or "").strip()
                official = _release_rag_urls()
                addon_sha = _effective_sha(
                    addon_url, str(form.get("addon_sha256") or ""),
                    official.get("addon_url", ""), _addon_sha256(),
                )
                model_sha = _effective_sha(
                    model_url, str(form.get("model_sha256") or ""),
                    official.get("model_url", ""), RAG_MODEL_SHA256,
                )
                rerank_sha = _effective_sha(
                    rerank_url, str(form.get("rerank_sha256") or ""),
                    _release_rerank_url(), RERANK_MODEL_SHA256,
                )
                if not addon_url:
                    self._send_json(400, {"ok": False, "error": "addon_url is required"})
                    return
                ok, error = _start_download(
                    addon_url, model_url, addon_sha, model_sha, rerank_url, rerank_sha,
                )
                self._send_json(200 if ok else 409, {"ok": ok, "error": error})
                return

            if path == "/browse":
                kind = str(form.get("kind") or "")
                if kind not in {"addon", "model", "rerank"}:
                    self._send_json(400, {"ok": False, "error": "invalid kind"})
                    return
                selected, error = _browse_dialog(kind)
                self._send_json(200, {"ok": bool(selected), "path": selected or "", "error": error or ""})
                return

            if path == "/check":
                state["checked"] = check_integrity(root_path)
                state["repair_result"] = None
                self._redirect("/check")
                return

            if path == "/repair":
                result = repair_integrity(root_path)
                state["checked"] = result
                state["repair_result"] = result
                self._redirect("/check")
                return

            if path in {"/install/step1", "/install/step2", "/install/step3"}:
                if not (state["checked"] and state["checked"].get("ok")):
                    self._send(409, _install_page(1, state["checked"], _status(home_path), token, root_path))
                    return
                if path == "/install/step1":
                    state["harness_codex"] = str(form.get("harness_codex") or "") == "1"
                    self._redirect("/install/step2")
                    return
                if path == "/install/step2":
                    rag_enabled = str(form.get("rag_enabled") or "") == "1"
                    rerank_enabled = str(form.get("rerank_enabled") or "") == "1"
                    if rerank_enabled and not rag_enabled:
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": "reranker 依赖 RAG 配件包（sentence-transformers/torch），请先勾选 RAG"},
                        ))
                        return
                    if str(form.get("skip") or "") == "1" or not rag_enabled:
                        state["rag"] = None
                        state["rerank"] = None
                        self._redirect("/install/step3")
                        return
                    if str(form.get("rag_mode") or "offline") == "online":
                        download = state.get("download") or {}
                        if not (download.get("done") and download.get("addon_path")):
                            self._send(400, _install_page(
                                2, state["checked"], _status(home_path), token, root_path,
                                result={"error": "请先完成在线下载，再进入下一步"},
                            ))
                            return
                        if rerank_enabled and not download.get("rerank_path"):
                            self._send(400, _install_page(
                                2, state["checked"], _status(home_path), token, root_path,
                                result={"error": "已勾选 reranker，请先完成在线下载（或改用离线包）"},
                            ))
                            return
                        state["rag"] = {
                            "addon": download["addon_path"],
                            "model": download.get("model_path") or "",
                        }
                        state["rerank"] = download.get("rerank_path") or ""
                        self._redirect("/install/step3")
                        return
                    addon = str(form.get("rag_addon") or "").strip()
                    model = str(form.get("rag_model") or "").strip()
                    rerank_file = str(form.get("rerank_model") or "").strip()
                    if not addon:
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": "已勾选 RAG，请先选择 addon 压缩包"},
                        ))
                        return
                    addon_path = Path(addon).expanduser()
                    model_path = Path(model).expanduser() if model else None
                    if not addon_path.is_file():
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": f"addon 文件不存在: {addon_path}"},
                        ))
                        return
                    if model_path is not None and not model_path.is_file():
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": f"模型文件不存在: {model_path}"},
                        ))
                        return
                    if rerank_enabled and not rerank_file:
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": "已勾选 reranker，请选择离线包或改用在线下载"},
                        ))
                        return
                    rerank_path = Path(rerank_file).expanduser() if rerank_file else None
                    if rerank_path is not None and not rerank_path.is_file():
                        self._send(400, _install_page(
                            2, state["checked"], _status(home_path), token, root_path,
                            result={"error": f"reranker 文件不存在: {rerank_path}"},
                        ))
                        return
                    state["rag"] = {"addon": str(addon_path), "model": str(model_path) if model_path else ""}
                    state["rerank"] = str(rerank_path) if (rerank_enabled and rerank_path) else ""
                    self._redirect("/install/step3")
                    return
                results = []
                for action in ("register-mcp", "install-skills", "seed-vault"):
                    ok, result = _run_action(action, home_path)
                    results.append({"action": action, "ok": ok, "result": result})
                if state.get("harness_codex"):
                    ok, result = _run_action("register-codex-mcp", home_path)
                    results.append({"action": "register-codex-mcp", "ok": ok, "result": result})
                if str(form.get("ui_autostart") or "") == "1":
                    ok, result = _run_action("ui-autostart", home_path)
                    results.append({"action": "ui-autostart", "ok": ok, "result": result})
                if state.get("rag"):
                    ok, result = _install_rag(root_path, state["rag"]["addon"], state["rag"].get("model") or "")
                    results.append({"action": "rag-addon", "ok": ok, "result": result})
                if state.get("rerank"):
                    ok, result = _install_rerank(root_path, state["rerank"])
                    results.append({"action": "rerank-model", "ok": ok, "result": result})
                state["install_result"] = {"results": results}
                self._redirect("/install/done")
                return

            if path == "/uninstall":
                remove_mcp = str(form.get("remove_mcp") or "") == "1"
                remove_skills = str(form.get("remove_skills") or "") == "1"
                remove_codex = str(form.get("remove_codex") or "") == "1"
                if not (remove_mcp or remove_skills or remove_codex):
                    self._send(400, _uninstall_page(
                        _status(home_path), token, root_path,
                        result={"error": "至少勾选一项要卸载的内容"}, home=home_path,
                    ))
                    return
                results = []
                for action, enabled in (
                    ("uninstall-mcp", remove_mcp),
                    ("uninstall-skills", remove_skills),
                    ("uninstall-codex-mcp", remove_codex),
                ):
                    if not enabled:
                        continue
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
