"""体验层：引导式本地安装/卸载向导。"""
from __future__ import annotations

import json
import threading
import urllib.error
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


def test_online_rag_download(installer, tmp_path):
    import functools
    import http.server
    import time

    port, home, root = installer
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
