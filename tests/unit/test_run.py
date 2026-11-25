"""W1-2：run 工具（host 进程 / target systemd service）。

位置：tests/unit/test_run.py。
依赖：aiflow.tools.run、aiflow.core.profile、aiflow.core.policy。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.result import PolicyDecision, Status
from aiflow.tools import run as run_mod


@pytest.fixture(autouse=True)
def _no_settle(monkeypatch):
    monkeypatch.setattr(run_mod.time, "sleep", lambda *_: None)


def _fn(name):
    fn = getattr(run_mod, name, None)
    if fn is None:
        pytest.fail(f"{name} 未实现（W1-2 待修）")
    return fn


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _mk_host_profile(tmp_path, *, command="./app.bin", args=None, background_env=None):
    root = tmp_path / "proj"
    root.mkdir()
    profile = root / "profile.yaml"
    args_yaml = "[" + ", ".join(args or []) + "]"
    profile.write_text(
        f"""
version: 2
project: {{name: run-host, type: qt-qmake, root: {root}}}
run:
  host:
    command: {command}
    cwd: {root}
    args: {args_yaml}
    env: {{AIFLOW_TEST_ENV: "1"}}
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  port: 22
  target_dir: /userdata/D8013/Firmware
  service: main_application
  restart_cmd: systemctl restart main_application
  settle_seconds: 2
""",
        encoding="utf-8",
    )
    return str(profile), root


def _mk_target_profile(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    profile = root / "profile.yaml"
    profile.write_text(
        f"""
version: 2
project: {{name: run-target, type: qt-qmake, root: {root}}}
run:
  target:
    service: main_application
    restart_cmd: systemctl restart main_application
    wait_seconds: 2
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  port: 2222
  target_dir: /userdata/D8013/Firmware
  service: main_application
  settle_seconds: 2
""",
        encoding="utf-8",
    )
    return str(profile)


# ---------------------------------------------------------------------------
# host
# ---------------------------------------------------------------------------

def test_run_host_argv_cwd_env(tmp_path):
    profile, root = _mk_host_profile(
        tmp_path, command="./app.bin", args=["-i", "-v101b"],
    )
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, "hello\n", "")

    with patch.object(run_mod.subprocess, "run", side_effect=fake_run):
        r = _fn("run_host")(profile, timeout=5)

    assert r.ok, r.errors
    assert captured["argv"] == ["./app.bin", "-i", "-v101b"]
    assert captured["kwargs"]["cwd"] == str(root.resolve())
    assert captured["kwargs"]["env"]["AIFLOW_TEST_ENV"] == "1"
    assert r.data["stdout"] == "hello\n"
    assert r.data["exit_code"] == 0


def test_run_host_nonzero_is_failure(tmp_path):
    profile, _ = _mk_host_profile(tmp_path)
    with patch.object(
        run_mod.subprocess, "run",
        return_value=subprocess.CompletedProcess([], 3, "", "boom"),
    ):
        r = _fn("run_host")(profile, timeout=5)
    assert r.status is Status.FAILED
    assert r.exit_code == 3
    assert "boom" in r.raw_tail


def test_run_host_timeout_returns_timeout(tmp_path):
    profile, _ = _mk_host_profile(tmp_path)
    with patch.object(
        run_mod.subprocess, "run",
        side_effect=subprocess.TimeoutExpired(["app"], 5),
    ):
        r = _fn("run_host")(profile, timeout=5)
    assert r.status is Status.TIMEOUT
    assert r.next_actions


def test_run_host_missing_command(tmp_path):
    profile, _ = _mk_host_profile(tmp_path, command="")
    r = _fn("run_host")(profile, timeout=5)
    assert not r.ok
    assert "run.host.command" in r.errors[0].message


def test_run_host_policy_deny(tmp_path):
    profile, _ = _mk_host_profile(tmp_path)
    with patch.object(
        run_mod.policy, "check",
        return_value=PolicyDecision(action="deny", mode="deny", reason="no"),
    ), patch.object(run_mod.subprocess, "run") as mock_run:
        r = _fn("run_host")(profile, timeout=5)
    assert r.status is Status.DENIED
    mock_run.assert_not_called()


# ---------------------------------------------------------------------------
# target
# ---------------------------------------------------------------------------

def test_run_target_restart_and_active(tmp_path):
    profile = _mk_target_profile(tmp_path)
    calls: list[tuple[str, int, str]] = []

    def fake_ssh(remote, port, cmd, timeout=30):
        calls.append((remote, port, cmd))
        if cmd.startswith("date "):
            return 0, "2026-11-19 11:30:00", ""
        if cmd.startswith("systemctl restart"):
            return 0, "", ""
        if cmd.startswith("systemctl is-active"):
            return 0, "active", ""
        if cmd.startswith("journalctl"):
            return 0, "started main_application", ""
        return 0, "", ""

    with patch.object(run_mod, "_ssh_exec", create=True, side_effect=fake_ssh), \
         patch.object(run_mod.policy, "check", return_value=_allow()):
        r = _fn("run_target")(profile, lines=50)

    assert r.ok, r.errors
    assert r.data["service_active"] is True
    assert "main_application" in r.data["journal_tail"]
    assert all(port == 2222 for _, port, _ in calls)
    assert any(cmd == "systemctl restart main_application" for _, _, cmd in calls)


def test_run_target_inactive_is_failure(tmp_path):
    profile = _mk_target_profile(tmp_path)

    def fake_ssh(remote, port, cmd, timeout=30):
        if cmd.startswith("date "):
            return 0, "2026-11-19 11:30:00", ""
        if cmd.startswith("systemctl is-active"):
            return 3, "inactive", ""
        if cmd.startswith("journalctl"):
            return 0, "failed to start", ""
        return 0, "", ""

    with patch.object(run_mod, "_ssh_exec", create=True, side_effect=fake_ssh), \
         patch.object(run_mod.policy, "check", return_value=_allow()):
        r = _fn("run_target")(profile, lines=50)

    assert r.status is Status.FAILED
    assert r.data["service_active"] is False
    assert r.next_actions


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_run_target_policy_blocks(tmp_path, action):
    profile = _mk_target_profile(tmp_path)
    with patch.object(
        run_mod.policy, "check",
        return_value=PolicyDecision(action=action, mode=action, reason="test"),
    ), patch.object(run_mod, "_ssh_exec", create=True) as mock_ssh:
        r = _fn("run_target")(profile, lines=50)
    assert r.status is Status.DENIED
    mock_ssh.assert_not_called()


# ---------------------------------------------------------------------------
# dispatcher
# ---------------------------------------------------------------------------

def test_run_dispatch_unknown_side(tmp_path):
    profile = _mk_host_profile(tmp_path)[0]
    r = _fn("run")(profile, side="bogus")
    assert not r.ok
    assert "side" in r.errors[0].message