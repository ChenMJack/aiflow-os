"""体验层：引导式本地安装/卸载向导。"""
from __future__ import annotations

import http.client
import json
import platform
import sys
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

from aiflow.tools.installer_server import create_installer_server

TOKEN = "test-installer-token"


def _get(port: int, path: str):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return r.status, r.read().decode("utf-8")


def _post(port: int, path: str, data: dict):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=body, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


@pytest.fixture
def installer(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "pkg"
    (root / "aiflow").mkdir(parents=True)
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8")
    monkeypatch.setenv("AIFLOW_VAULT_ROOT", str(tmp_path / "vault"))
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "aiflow-home"))
    monkeypatch.delenv("AIFLOW_RAG_ADDON_URL", raising=False)
    monkeypatch.delenv("AIFLOW_RAG_MODEL_URL", raising=False)
    monkeypatch.delenv("AIFLOW_RAG_ADDON_FALLBACK_URLS", raising=False)
    monkeypatch.delenv("AIFLOW_RAG_MODEL_FALLBACK_URLS", raising=False)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    server, token, err = create_installer_server(home=home, root=root, port=0, token=TOKEN)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    try:
        yield server.server_address[1], home, root
    finally:
        server.shutdown()
        server.server_close()


def test_menu_and_health(installer):
    port, _home, _root = installer
    status, body = _get(port, "/")
    assert status == 200
    assert "完整性检查" in body
    assert "进入安装" not in body or "请先完成完整性检查" in body
    assert "进入卸载" in body
    status, body = _get(port, "/healthz")
    assert status == 200 and "ok" in body


def test_check_requires_token_and_unlocks_install(installer):
    port, _home, _root = installer
    status, body = _post(port, "/check", {"token": ""})
    assert status == 403
    status, body = _post(port, "/check", {"token": TOKEN})
    assert status == 200 and "通过" in body
    status, body = _get(port, "/")
    assert "进入安装" in body


def test_install_blocked_before_check(installer):
    port, _home, _root = installer
    status, body = _get(port, "/install/step1")
    assert status == 200 and "请先完成完整性检查" in body
    status, body = _post(port, "/install/step1", {"token": TOKEN})
    assert status == 409


def test_install_registers_codex_mcp_when_selected(installer):
    port, home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step1", {"token": TOKEN, "harness_codex": "1"})
    assert status == 200 and "可选配件" in body
    assert _post(port, "/install/step2", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step3", {"token": TOKEN})[0] == 200

    config = home / ".codex" / "config.toml"
    text = config.read_text(encoding="utf-8")
    assert "[mcp_servers.aiflow]" in text
    assert "aiflow.cli" in text and "serve" in text
    assert "# >>> aiflow managed >>>" in text

    status, body = _post(port, "/uninstall", {"token": TOKEN, "remove_codex": "1"})
    assert status == 200
    remaining = config.read_text(encoding="utf-8") if config.exists() else ""
    assert "[mcp_servers.aiflow]" not in remaining


def test_install_without_codex_does_not_create_config(installer):
    port, home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step2", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step3", {"token": TOKEN})[0] == 200
    assert not (home / ".codex" / "config.toml").exists()


def test_guided_install_and_uninstall(installer):
    port, home, _root = installer
    status, _ = _post(port, "/check", {"token": TOKEN})
    assert status == 200
    status, body = _post(port, "/install/step1", {"token": TOKEN})
    assert status == 200 and "可选配件" in body
    status, body = _post(port, "/install/step2", {"token": TOKEN})
    assert status == 200 and "确认安装" in body
    status, body = _post(port, "/install/step3", {"token": TOKEN})
    assert status == 200 and "安装完成" in body

    config = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert "aiflow" in config["mcpServers"]
    assert (home / ".claude" / "skills").is_dir()

    status, body = _post(port, "/uninstall", {"token": TOKEN, "remove_mcp": "1", "remove_skills": "1"})
    assert status == 200 and "卸载完成" in body
    assert "手动删除 aiflow 本体文件夹" in body
    config = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert "aiflow" not in config.get("mcpServers", {})


def test_repo_installer_launchers_exist():
    root = Path(__file__).resolve().parents[2]
    posix = root / "aiflow-installer"
    windows = root / "aiflow-installer.cmd"
    assert posix.is_file() and "installer --root" in posix.read_text(encoding="utf-8")
    assert windows.is_file() and "installer --root" in windows.read_text(encoding="utf-8")


def test_online_repair_route(tmp_path, monkeypatch):
    import shutil
    import subprocess

    if not shutil.which("git"):
        pytest.skip("git not installed")
    root = tmp_path / "pkg"
    (root / "aiflow").mkdir(parents=True)
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8")
    (root / "aiflow" / "x.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
    (root / "aiflow" / "x.py").unlink()

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("AIFLOW_VAULT_ROOT", str(tmp_path / "vault"))
    server, _token, err = create_installer_server(home=home, root=root, port=0, token=TOKEN)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        status, body = _post(port, "/check", {"token": TOKEN})
        assert status == 200 and "在线修复" in body
        status, body = _post(port, "/repair", {"token": TOKEN})
        assert status == 200 and "✅ 通过" in body
        assert "修复完成" in body
        assert (root / "aiflow" / "x.py").is_file()
    finally:
        server.shutdown()
        server.server_close()


def test_rag_offline_path_install(installer, tmp_path, monkeypatch):
    from aiflow.core.result import make_success

    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    addon = tmp_path / "aiflow-rag-addon.tar.gz"
    model = tmp_path / "aiflow-models-bge-m3.tar.gz"
    addon.write_text("addon", encoding="utf-8")
    model.write_text("model", encoding="utf-8")
    calls = {}

    def fake_install(addon_path, **kwargs):
        calls["addon"] = str(addon_path)
        calls["model"] = kwargs.get("model_archive")
        return make_success("rag_addon", data={"installed": True})

    monkeypatch.setattr("aiflow.tools.rag_addon.install_addon", fake_install)
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step2", {
        "token": TOKEN, "rag_enabled": "1", "rag_addon": str(addon), "rag_model": str(model),
    })
    assert status == 200 and "RAG 离线包" in body
    status, body = _post(port, "/install/step3", {"token": TOKEN})
    assert status == 200 and "rag-addon" in body
    assert calls["addon"].endswith("aiflow-rag-addon.tar.gz")
    assert str(calls["model"]).endswith("aiflow-models-bge-m3.tar.gz")


def test_rerank_offline_install(installer, tmp_path, monkeypatch):
    from aiflow.core.result import make_success

    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    addon = tmp_path / "addon.tar.gz"
    model = tmp_path / "bge-m3.tar.gz"
    rerank = tmp_path / "bge-reranker-base.tar.gz"
    for path in (addon, model, rerank):
        path.write_text("x", encoding="utf-8")
    calls = {}

    def fake_rag(addon_path, **kwargs):
        calls["addon"] = str(addon_path)
        return make_success("rag_addon", data={"installed": True})

    def fake_rerank(path, **kwargs):
        calls["rerank"] = str(path)
        return make_success("rerank_model", data={"installed": True})

    monkeypatch.setattr("aiflow.tools.rag_addon.install_addon", fake_rag)
    monkeypatch.setattr("aiflow.tools.rag_addon.install_rerank_model", fake_rerank)
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step2", {
        "token": TOKEN, "rag_enabled": "1", "rag_addon": str(addon),
        "rag_model": str(model), "rerank_enabled": "1", "rerank_model": str(rerank),
    })
    assert status == 200 and "语义重排模型" in body
    status, body = _post(port, "/install/step3", {"token": TOKEN})
    assert status == 200
    assert "rag-addon" in body and "rerank-model" in body
    assert calls["rerank"].endswith("bge-reranker-base.tar.gz")


def test_rerank_requires_rag(installer, tmp_path):
    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    rerank = tmp_path / "bge-reranker-base.tar.gz"
    rerank.write_text("x", encoding="utf-8")
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step2", {
        "token": TOKEN, "rerank_enabled": "1", "rerank_model": str(rerank),
    })
    assert status == 400 and "依赖 RAG" in body


def test_rerank_offline_missing_path_rejected(installer):
    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    addon = root / "addon.tar.gz"
    addon.write_text("x", encoding="utf-8")
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step2", {
        "token": TOKEN, "rag_enabled": "1", "rag_addon": str(addon),
        "rerank_enabled": "1",
    })
    assert status == 400 and "请选择离线包" in body


def test_rag_offline_missing_path_rejected(installer):
    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, _body = _post(port, "/install/step2", {
        "token": TOKEN, "rag_enabled": "1", "rag_addon": "/no/such/addon.tar.gz",
    })
    assert status == 400


def test_browse_endpoint(installer, monkeypatch):
    port, _home, _root = installer
    monkeypatch.setattr(
        "aiflow.tools.installer_server._browse_dialog",
        lambda kind: ("/tmp/selected.tar.gz", None),
    )
    status, body = _post(port, "/browse", {"token": TOKEN, "kind": "addon"})
    assert status == 200
    payload = json.loads(body)
    assert payload["ok"] is True and payload["path"] == "/tmp/selected.tar.gz"


def test_rag_unchecked_skips_even_with_path(installer, tmp_path):
    port, _home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    addon = tmp_path / "addon.tar.gz"
    addon.write_text("x", encoding="utf-8")
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    status, body = _post(port, "/install/step2", {
        "token": TOKEN, "rag_addon": str(addon),
    })
    assert status == 200 and "未选择 RAG 配件包" in body


def test_uninstall_inventory_and_partial_remove(installer):
    port, home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step2", {"token": TOKEN})[0] == 200
    assert _post(port, "/install/step3", {"token": TOKEN})[0] == 200

    status, body = _get(port, "/uninstall")
    assert status == 200
    assert "MCP 条目" in body and "CC skills" in body
    assert "vault" in body and "data" in body

    status, body = _post(port, "/uninstall", {"token": TOKEN, "remove_skills": "1"})
    assert status == 200 and "卸载完成" in body
    config = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert "aiflow" in config["mcpServers"]
    assert not (home / ".claude" / "skills" / "aiflow-conductor").exists()


def test_uninstall_requires_selection(installer):
    port, _home, _root = installer
    status, body = _post(port, "/uninstall", {"token": TOKEN})
    assert status == 400 and "至少勾选一项" in body


RELEASE_BASE = "https://github.com/ChenMJack/aiflow-os/releases/download/v0.1.0"


@pytest.mark.skipif(
    not (
        (sys.platform.startswith("linux") or sys.platform == "win32")
        and platform.machine().lower() in {"x86_64", "amd64"}
    ),
    reason="release addon defaults exist for Linux/Windows x86_64",
)
def test_step2_prefills_release_rag_urls(installer):
    port, _home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    status, body = _get(port, "/install/step2")
    assert status == 200
    platform_name = "windows" if sys.platform == "win32" else "linux"
    addon = f"{RELEASE_BASE}/aiflow-0.1.0-rag-addon-{platform_name}-x86_64-cp311-cpu.tar.gz"
    assert addon in body
    assert f"{RELEASE_BASE}/aiflow-0.1.0-models-bge-m3.tar.gz" in body
    assert f"{RELEASE_BASE}/aiflow-0.1.0-models-bge-reranker-base.tar.gz" in body
    # 默认 URL 自动校验：sha 行默认隐藏，URL 带 data-default 供前端切换。
    assert 'id="addon_sha_row" style="display:none"' in body
    assert 'id="model_sha_row" style="display:none"' in body
    assert 'id="rerank_sha_row" style="display:none"' in body
    assert f'data-default="{addon}"' in body


def test_effective_sha_only_applies_to_official_urls():
    from aiflow.tools import installer_server as srv

    official = "https://example.test/addon.tar.gz"
    assert srv._effective_sha(official, "", official, srv.RAG_ADDON_SHA256) == srv.RAG_ADDON_SHA256
    assert srv._effective_sha("https://mirror.test/x", "", official, srv.RAG_ADDON_SHA256) == ""
    assert srv._effective_sha("https://mirror.test/x", " ABC ", official, srv.RAG_ADDON_SHA256) == "abc"


def test_rag_url_env_overrides_release(installer, monkeypatch):
    monkeypatch.setenv("AIFLOW_RAG_ADDON_URL", "https://example.test/custom-addon.tar.gz")
    monkeypatch.setenv("AIFLOW_RAG_MODEL_URL", "https://example.test/custom-model.tar.gz")
    port, _home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    _status, body = _get(port, "/install/step2")
    assert 'value="https://example.test/custom-addon.tar.gz"' in body
    assert 'value="https://example.test/custom-model.tar.gz"' in body
    # 自定义 URL：sha 行显示（可选手填）。
    assert 'id="addon_sha_row" style="display:block"' in body
    assert 'id="model_sha_row" style="display:block"' in body


def test_rag_url_defaults_yaml_overrides_release(installer, monkeypatch, tmp_path):
    cfg = tmp_path / "cfg-home"
    cfg.mkdir()
    (cfg / "defaults.yaml").write_text(
        "rag:\n  addon_url: https://example.test/yaml-addon.tar.gz\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AIFLOW_HOME", str(cfg))
    port, _home, _root = installer
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    _status, body = _get(port, "/install/step2")
    assert "https://example.test/yaml-addon.tar.gz" in body
    # 未配置的 model 仍回退到 release 默认。
    assert f"{RELEASE_BASE}/aiflow-0.1.0-models-bge-m3.tar.gz" in body


def test_release_addon_url_selects_platform(monkeypatch):
    from aiflow.tools import installer_server

    monkeypatch.setenv("AIFLOW_HOME", "/nonexistent-aiflow-home")
    monkeypatch.delenv("AIFLOW_RAG_ADDON_URL", raising=False)
    monkeypatch.delenv("AIFLOW_RAG_MODEL_URL", raising=False)

    monkeypatch.setattr(installer_server.sys, "platform", "win32")
    monkeypatch.setattr(installer_server.platform, "machine", lambda: "AMD64")
    urls = installer_server.resolve_rag_urls()
    assert urls["addon_url"] == (
        f"{RELEASE_BASE}/aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz"
    )
    assert installer_server._addon_sha256() == installer_server.RAG_ADDON_SHA256_WINDOWS
    assert urls["model_url"] == f"{RELEASE_BASE}/aiflow-0.1.0-models-bge-m3.tar.gz"

    monkeypatch.setattr(installer_server.sys, "platform", "linux")
    monkeypatch.setattr(installer_server.platform, "machine", lambda: "x86_64")
    urls = installer_server.resolve_rag_urls()
    assert urls["addon_url"] == (
        f"{RELEASE_BASE}/aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz"
    )
    assert installer_server._addon_sha256() == installer_server.RAG_ADDON_SHA256


class _RagSourceHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path.startswith("/slow"):
            time.sleep(0.35)
        body = b"fast-addon" if self.path.startswith("/fast") else b"slow-addon"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def _serve_rag_sources():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _RagSourceHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def _wait_download(port: int, attempts: int = 200) -> dict:
    state: dict = {}
    for _ in range(attempts):
        _status, body = _get(port, "/download-status")
        state = json.loads(body)
        if state.get("done") or state.get("error"):
            break
        time.sleep(0.05)
    return state


def test_download_switches_to_faster_fallback(installer, monkeypatch):
    from aiflow.tools import installer_server

    port, home, root = installer
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    httpd, base = _serve_rag_sources()
    monkeypatch.setenv("AIFLOW_RAG_ADDON_FALLBACK_URLS", f"{base}/fast/addon.tar.gz")
    monkeypatch.setattr(installer_server, "RELEASE_BASE_URL", "http://127.0.0.1:1/releases")
    try:
        assert _post(port, "/check", {"token": TOKEN})[0] == 200
        status, _body = _post(port, "/download-rag", {
            "token": TOKEN, "addon_url": f"{base}/slow/addon.tar.gz",
        })
        assert status == 200
        state = _wait_download(port)
        assert state.get("done") is True, state
        assert str(state.get("source") or "").endswith("/fast/addon.tar.gz")
        assert len(state.get("probes") or []) >= 2
        downloaded = home / ".aiflow" / "downloads" / "addon.tar.gz"
        assert downloaded.read_bytes() == b"fast-addon"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_download_rejects_bad_user_sha(installer, monkeypatch):
    from aiflow.tools import installer_server

    port, home, _root = installer
    httpd, base = _serve_rag_sources()
    monkeypatch.setattr(installer_server, "RELEASE_BASE_URL", "http://127.0.0.1:1/releases")
    try:
        assert _post(port, "/check", {"token": TOKEN})[0] == 200
        status, _body = _post(port, "/download-rag", {
            "token": TOKEN,
            "addon_url": f"{base}/fast/addon.tar.gz",
            "addon_sha256": "deadbeef",
        })
        assert status == 200
        state = _wait_download(port)
        assert state.get("done") is not True
        assert "sha256" in (state.get("error") or "").lower()
        downloads = home / ".aiflow" / "downloads"
        assert not downloads.exists() or not list(downloads.iterdir())
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_download_all_sources_dead_does_not_half_install(installer, monkeypatch):
    from aiflow.tools import installer_server

    port, home, _root = installer
    monkeypatch.setattr(installer_server, "RELEASE_BASE_URL", "http://127.0.0.1:1/releases")
    assert _post(port, "/check", {"token": TOKEN})[0] == 200
    status, _body = _post(port, "/download-rag", {
        "token": TOKEN, "addon_url": "http://127.0.0.1:1/addon.tar.gz",
    })
    assert status == 200
    state = _wait_download(port)
    assert state.get("done") is not True
    assert "所有候选源" in (state.get("error") or "")
    downloads = home / ".aiflow" / "downloads"
    assert not downloads.exists() or not list(downloads.iterdir())


def test_online_rag_download(installer, tmp_path, monkeypatch):
    import functools
    import http.server
    import time

    from aiflow.tools import installer_server

    port, home, root = installer
    monkeypatch.setattr(installer_server, "RELEASE_BASE_URL", "http://127.0.0.1:1/releases")
    (root / "RUNTIME.json").write_text('{"version": "0.1.0"}', encoding="utf-8")
    payload = tmp_path / "addon.tar.gz"
    payload.write_bytes(b"fake-addon")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/addon.tar.gz"
    try:
        assert _post(port, "/check", {"token": TOKEN})[0] == 200
        assert _post(port, "/install/step1", {"token": TOKEN})[0] == 200
        status, body = _post(port, "/download-rag", {"token": TOKEN, "addon_url": url})
        assert status == 200 and json.loads(body)["ok"] is True
        for _ in range(100):
            status, body = _get(port, "/download-status")
            state = json.loads(body)
            if state.get("done") or state.get("error"):
                break
            time.sleep(0.05)
        assert state.get("done") is True, state
        downloaded = home / ".aiflow" / "downloads" / "addon.tar.gz"
        assert downloaded.read_bytes() == b"fake-addon"

        status, body = _post(port, "/install/step2", {
            "token": TOKEN, "rag_enabled": "1", "rag_mode": "online",
        })
        assert status == 200 and "RAG 离线包" in body
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_online_rerank_download(installer, tmp_path, monkeypatch):
    import functools
    import http.server

    from aiflow.tools import installer_server

    port, home, _root = installer
    monkeypatch.setattr(installer_server, "RELEASE_BASE_URL", "http://127.0.0.1:1/releases")
    (tmp_path / "addon.tar.gz").write_bytes(b"fake-addon")
    (tmp_path / "rerank.tar.gz").write_bytes(b"fake-rerank")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert _post(port, "/check", {"token": TOKEN})[0] == 200
        status, body = _post(port, "/download-rag", {
            "token": TOKEN,
            "addon_url": f"{base}/addon.tar.gz",
            "rerank_url": f"{base}/rerank.tar.gz",
        })
        assert status == 200 and json.loads(body)["ok"] is True
        state = _wait_download(port)
        assert state.get("done") is True, state
        assert str(state.get("rerank_path") or "").endswith("rerank.tar.gz")
        assert (home / ".aiflow" / "downloads" / "rerank.tar.gz").read_bytes() == b"fake-rerank"
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------- Host / Origin 防 DNS rebinding ----------

def test_host_and_origin_guard_helpers():
    from aiflow.tools.installer_server import _host_allowed, _origin_allowed

    assert _host_allowed("127.0.0.1:8768")
    assert _host_allowed("localhost:8768")
    assert _host_allowed("[::1]:8768")
    assert not _host_allowed("evil.example:8768")

    assert _origin_allowed("")
    assert _origin_allowed("http://127.0.0.1:8768")
    assert _origin_allowed("http://localhost:8768")
    assert not _origin_allowed("http://evil.example")


def test_get_rejects_non_loopback_host(installer):
    port, _home, _root = installer
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", "/", headers={"Host": "evil.example:8768"})
        response = conn.getresponse()
        assert response.status == 403
        response.read()
    finally:
        conn.close()


def test_post_rejects_cross_origin(installer):
    port, _home, _root = installer
    body = urllib.parse.urlencode({"token": TOKEN}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/check", data=body, method="POST",
        headers={"Origin": "http://evil.example"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 403
