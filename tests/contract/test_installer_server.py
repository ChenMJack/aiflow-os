"""体验层 MVP：本地安装/卸载向导。"""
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
def installer(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "pkg"
    (root / "aiflow").mkdir(parents=True)
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8")
    server, token, err = create_installer_server(home=home, root=root, port=0, token=TOKEN)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    try:
        yield server.server_address[1], home
    finally:
        server.shutdown()
        server.server_close()


def test_installer_page_and_health(installer):
    port, _home = installer
    status, body = _get(port, "/")
    assert status == 200
    assert "aiflow 安装向导" in body
    assert "检查完整性" in body
    assert "目标 harness" in body
    assert "当前状态" in body
    status, body = _get(port, "/healthz")
    assert status == 200 and "ok" in body


def test_installer_requires_token_and_known_action(installer):
    port, _home = installer
    status, _ = _post(port, "/action", {"action": "register-mcp"})
    assert status == 403
    status, _ = _post(port, "/action", {"token": TOKEN, "action": "rm-rf"})
    assert status == 400


def test_installer_blocks_install_until_check(installer):
    port, _home = installer
    status, body = _post(port, "/action", {"token": TOKEN, "action": "register-mcp"})
    assert status == 409
    assert "完整性" in body


def test_installer_register_mcp_and_skills(installer):
    port, home = installer
    status, body = _post(port, "/action", {"token": TOKEN, "action": "check-integrity"})
    assert status == 200
    assert "通过" in body
    status, body = _post(port, "/action", {"token": TOKEN, "action": "register-mcp"})
    assert status == 200
    assert "ok" in body.lower()
    config = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert "aiflow" in config["mcpServers"]

    status, body = _post(port, "/action", {"token": TOKEN, "action": "install-skills"})
    assert status == 200
    assert (home / ".claude" / "skills").is_dir()


def test_repo_installer_launchers_exist():
    root = Path(__file__).resolve().parents[2]
    posix = root / "aiflow-installer"
    windows = root / "aiflow-installer.cmd"
    assert posix.is_file() and "installer --root" in posix.read_text(encoding="utf-8")
    assert windows.is_file() and "installer --root" in windows.read_text(encoding="utf-8")
