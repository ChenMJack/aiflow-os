"""UI P1：daemon ensure/status/stop。"""
from __future__ import annotations

import socket

import pytest

from aiflow.tools.ui_daemon import ensure_ui, status_ui, stop_ui

pytestmark = pytest.mark.slow


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_ensure_status_stop(tmp_path, monkeypatch):
    port = _free_port()
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AIFLOW_UI_PORT", str(port))
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True)

    try:
        data, err = ensure_ui(vault_root=vault, port=port, wait_seconds=12)
        if err:
            stop_ui()
            data, err = ensure_ui(vault_root=vault, port=port, wait_seconds=12)
        assert err is None, err
        assert data["healthy"] is True
        assert data["url"].startswith("http://127.0.0.1:")

        st = status_ui(port=port)
        assert st["alive"] is True and st["healthy"] is True

        stopped = stop_ui()
        assert stopped.get("stopped") or not status_ui(port=port)["alive"]
        assert status_ui(port=port)["alive"] is False
    finally:
        stop_ui()


def test_maybe_open_project_url(monkeypatch):
    from aiflow.tools.ui_daemon import _maybe_open

    calls = []
    monkeypatch.setattr("webbrowser.open", lambda url: calls.append(url) or True)
    target = _maybe_open("http://127.0.0.1:8766/", "proj", True)
    assert target == "http://127.0.0.1:8766/session/proj"
    assert calls == [target]
    assert _maybe_open("http://127.0.0.1:8766/", "../bad", True) == "http://127.0.0.1:8766/"
