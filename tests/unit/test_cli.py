"""cli.py 单测：--version / ping / serve --check（mock mcp_server）/ 无子命令。"""
from __future__ import annotations

import json
import sys
import types
from importlib.metadata import PackageNotFoundError, version as _pkg_version

import pytest

import aiflow
from aiflow import cli


def _expected_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def test_version_flag_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert f"aiflow {_expected_version()}" in out


def test_no_command_prints_help(capsys):
    rc = cli.main([])
    assert rc == 0
    out = capsys.readouterr().out
    assert "usage:" in out


def test_ping_prints_json_and_returns_zero(capsys):
    rc = cli.main(["ping"])
    assert rc == 0
    out = capsys.readouterr().out.strip()
    obj = json.loads(out)
    assert obj["tool_name"] == "ping"
    assert obj["ok"] is True
    assert obj["status"] == "success"
    assert obj["policy_decision"] is not None
    assert obj["policy_decision"]["action"] == "allow"
    assert obj["data"] == {"pong": True, "message": "pong"}


def test_ping_with_custom_message(capsys):
    rc = cli.main(["ping", "--message", "hello"])
    assert rc == 0
    obj = json.loads(capsys.readouterr().out.strip())
    assert obj["data"]["message"] == "hello"


def test_ping_denied_returns_nonzero(monkeypatch, capsys):
    from aiflow.core.result import PolicyDecision
    from aiflow.tools import ping as ping_module

    fake = PolicyDecision(action="deny", mode="deny", reason="test deny")
    monkeypatch.setattr(ping_module.policy, "check", lambda ctx: fake)

    rc = cli.main(["ping"])
    assert rc == 1
    obj = json.loads(capsys.readouterr().out.strip())
    assert obj["ok"] is False
    assert obj["status"] == "denied"
    assert obj["policy_decision"]["action"] == "deny"


def _install_fake_mcp_server(monkeypatch, tool_names):
    """把 aiflow.mcp_server 替换成假模块，避免依赖真实 SDK 或真启动 server。

    关键：`from aiflow import mcp_server` 优先取 aiflow 模块属性，
    其次才看 sys.modules。所以必须 setattr 到 aiflow 上，两个都设最稳。
    """
    fake = types.ModuleType("aiflow.mcp_server")
    fake.list_tool_names = lambda: list(tool_names)  # type: ignore[attr-defined]
    fake.run = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "aiflow.mcp_server", fake)
    monkeypatch.setattr(aiflow, "mcp_server", fake, raising=False)
    return fake


def test_serve_check_prints_tool_count(monkeypatch, capsys):
    _install_fake_mcp_server(monkeypatch, ["ping"])
    rc = cli.main(["serve", "--check"])
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert "OK" in out
    assert "1 tool(s)" in out
    assert "ping" in out


def test_serve_without_check_calls_run(monkeypatch):
    called = {"run": 0}
    fake = types.ModuleType("aiflow.mcp_server")
    fake.list_tool_names = lambda: []  # type: ignore[attr-defined]

    def _fake_run():
        called["run"] += 1

    fake.run = _fake_run  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "aiflow.mcp_server", fake)
    monkeypatch.setattr(aiflow, "mcp_server", fake, raising=False)

    rc = cli.main(["serve"])
    assert rc == 0
    assert called["run"] == 1


def test_get_version_fallback_when_not_installed(monkeypatch):
    def boom(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(cli, "_pkg_version", boom)
    assert cli._get_version() == "0.0.0+unknown"


# ---------------------------------------------------------------------------
# W1-1：build --host/--target
# ---------------------------------------------------------------------------

def _parse_build(argv):
    try:
        return cli._build_parser().parse_args(argv)
    except SystemExit as e:
        pytest.fail(f"build 参数解析失败（W1-1 待修）: {e.code}")


def test_build_host_flag():
    args = _parse_build(["build", "--profile", "p.yaml", "--host"])
    assert args.side == "host"


def test_build_target_flag():
    args = _parse_build(["build", "--profile", "p.yaml", "--target"])
    assert args.side == "target"


def test_build_host_target_mutually_exclusive():
    with pytest.raises(SystemExit) as exc:
        cli._build_parser().parse_args(
            ["build", "--profile", "p.yaml", "--host", "--target"]
        )
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# W1-2：run
# ---------------------------------------------------------------------------

def _parse_run(argv):
    try:
        return cli._build_parser().parse_args(argv)
    except SystemExit as e:
        pytest.fail(f"run 参数解析失败（W1-2 待修）: {e.code}")


def test_run_defaults_to_host():
    args = _parse_run(["run", "--profile", "p.yaml"])
    assert args.side == "host"


def test_run_target_flag():
    args = _parse_run(["run", "--profile", "p.yaml", "--target"])
    assert args.side == "target"


def test_run_background_flag():
    args = _parse_run(["run", "--profile", "p.yaml", "--host", "--background"])
    assert args.background is True


def test_run_host_target_mutually_exclusive():
    with pytest.raises(SystemExit) as exc:
        cli._build_parser().parse_args(
            ["run", "--profile", "p.yaml", "--host", "--target"]
        )
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# W1-4：dmesg
# ---------------------------------------------------------------------------

def test_dmesg_args():
    args = cli._build_parser().parse_args(["dmesg", "--profile", "p.yaml", "--lines", "20"])
    assert args.profile == "p.yaml"
    assert args.lines == 20


# ---------------------------------------------------------------------------
# W1-5：debug
# ---------------------------------------------------------------------------

def test_debug_args():
    try:
        args = cli._build_parser().parse_args(
            ["debug", "--profile", "p.yaml", "--pid", "1234", "--port", "10001"]
        )
    except SystemExit as e:
        pytest.fail(f"debug 参数解析失败（W1-5 待修）: {e.code}")
    assert args.profile == "p.yaml"
    assert args.pid == 1234
    assert args.port == 10001


# ---------------------------------------------------------------------------
# W2：serial
# ---------------------------------------------------------------------------

def test_serial_args():
    args = cli._build_parser().parse_args(
        ["serial", "--port", "COM3", "--baudrate", "115200", "--timeout", "3"]
    )
    assert args.port == "COM3"
    assert args.baudrate == 115200
    assert args.timeout == 3
