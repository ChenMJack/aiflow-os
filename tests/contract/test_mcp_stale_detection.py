"""T-5.37（G2）：MCP server 代码指纹与 stale 检测。

长驻 `aiflow serve` 不会自动加载新代码（W-5.4 复验教训）。这里不热重载
整个包，而是：
- 启动时记录代码指纹；
- 每次工具返回时对比；变化则加 warning + next_action；
- 写运行状态文件，供 `serve --check` 查看运行中 server 是否 stale。
"""
from __future__ import annotations

from pathlib import Path

from aiflow import mcp_server


def test_fingerprint_detects_python_file_changes(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    fp1 = mcp_server.compute_code_fingerprint(tmp_path)
    (tmp_path / "b.py").write_text("y = 1\n", encoding="utf-8")
    fp2 = mcp_server.compute_code_fingerprint(tmp_path)
    assert fp1 and fp1 != fp2


def test_finish_adds_stale_warning(monkeypatch):
    monkeypatch.setattr(mcp_server, "_SERVER_FINGERPRINT", "old")
    monkeypatch.setattr(
        mcp_server, "compute_code_fingerprint", lambda root=None: "new"
    )
    r = mcp_server._finish(
        "brief", {"ok": True, "warnings": [], "next_actions": []}, 0.0
    )
    assert any("stale" in w for w in r["warnings"])
    assert any("restart" in a.lower() for a in r["next_actions"])
    assert any("`aiflow` CLI" in a for a in r["next_actions"])


def test_finish_no_warning_when_fresh(monkeypatch):
    monkeypatch.setattr(mcp_server, "_SERVER_FINGERPRINT", "same")
    monkeypatch.setattr(
        mcp_server, "compute_code_fingerprint", lambda root=None: "same"
    )
    r = mcp_server._finish(
        "brief", {"ok": True, "warnings": [], "next_actions": []}, 0.0
    )
    assert r["warnings"] == []
    assert not any("restart" in a.lower() for a in r["next_actions"])


def test_serve_status_roundtrip_and_stale(tmp_path):
    path = tmp_path / "serve_status.json"
    mcp_server.write_serve_status(
        path, pid=1234, fingerprint="abc", namespace="aiflow",
        started_at="2026-11-20T00:00:00+00:00",
    )
    status = mcp_server.read_serve_status(path)
    assert status["pid"] == 1234
    assert status["fingerprint"] == "abc"
    assert status["namespace"] == "aiflow"
    assert mcp_server.status_is_stale(status, "def") is True
    assert mcp_server.status_is_stale(status, "abc") is False


def test_read_missing_status_is_empty(tmp_path):
    assert mcp_server.read_serve_status(Path(tmp_path) / "nope.json") == {}


def test_pid_alive_current_process():
    import os

    assert mcp_server.pid_alive(os.getpid()) is True
    assert mcp_server.pid_alive("not-a-pid") is False


def test_pid_alive_delegates_to_safe_helper(monkeypatch):
    """回归：Windows 上 os.kill(pid,0) 是 TerminateProcess；必须走 core.process。"""
    from aiflow.core import process

    calls = []
    monkeypatch.setattr(
        process, "pid_alive", lambda pid: calls.append(pid) or (pid == 123)
    )
    assert mcp_server.pid_alive(123) is True
    assert mcp_server.pid_alive("not-a-pid") is False
    assert calls == [123]


def _fake_running(monkeypatch, *, status_fp: str, current_fp: str, alive: bool = True):
    from aiflow import mcp_server

    monkeypatch.setattr(mcp_server, "list_tool_names", lambda: ["brief", "doctor"])
    monkeypatch.setattr(mcp_server, "compute_code_fingerprint", lambda *a, **k: current_fp)
    monkeypatch.setattr(
        mcp_server,
        "read_serve_status",
        lambda *a, **k: {"pid": 1234, "fingerprint": status_fp, "started_at": "t0"},
    )
    monkeypatch.setattr(mcp_server, "pid_alive", lambda p: alive)


def test_serve_check_reports_fingerprint(capsys, monkeypatch):
    from aiflow import cli

    _fake_running(monkeypatch, status_fp="abc", current_fp="abc")
    rc = cli.main(["serve", "--check"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "current_fingerprint=" in out or "current=" in out


def test_serve_check_stale_exits_nonzero(capsys, monkeypatch):
    from aiflow import cli

    _fake_running(monkeypatch, status_fp="old", current_fp="new")
    rc = cli.main(["serve", "--check"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "STALE" in out
    assert "CLI" in out
    assert "reload" in out.lower()


def test_serve_check_json_reports_stale_and_actions(capsys, monkeypatch):
    import json

    from aiflow import cli

    _fake_running(monkeypatch, status_fp="old", current_fp="new")
    rc = cli.main(["serve", "--check", "--json"])
    obj = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert obj["ok"] is False
    assert obj["count"] == 2
    assert obj["running"]["stale"] is True
    assert len(obj["next_actions"]) == 2


def test_serve_check_json_fresh_returns_zero(capsys, monkeypatch):
    import json

    from aiflow import cli

    _fake_running(monkeypatch, status_fp="same", current_fp="same")
    rc = cli.main(["serve", "--check", "--json"])
    obj = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert obj["ok"] is True
    assert obj["next_actions"] == []