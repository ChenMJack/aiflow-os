"""W1-5：gdbserver + 交叉 gdb attach。

位置：tests/unit/test_debug_gdbserver.py。
依赖：aiflow.tools.debug_gdbserver、aiflow.core.profile、aiflow.core.policy。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.tools import debug_gdbserver as dgs
from aiflow.core.result import Status, make_success


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


@pytest.fixture(autouse=True)
def _no_settle(monkeypatch):
    monkeypatch.setattr(dgs.time, "sleep", lambda *_: None)


def _fn(name):
    fn = getattr(dgs, name, None)
    if fn is None:
        pytest.fail(f"{name} 未实现（W1-5 待修）")
    return fn


def _mk_profile(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    elf = tmp_path / "build-target" / "D8013.bin"
    elf.parent.mkdir()
    elf.write_text("elf", encoding="utf-8")
    sysroot = tmp_path / "sysroot"
    sysroot.mkdir()
    gdb = tmp_path / "bin" / "aarch64-gdb"
    gdb.parent.mkdir()
    gdb.write_text("", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: dbg, type: qt-qmake, root: {root}}}
deploy:
  adapter: ssh
  host: 192.168.1.10
  user: root
  port: 22
  service: main_application
debug:
  target:
    adapter: gdbserver
    host: 192.168.1.10
    port: 10000
    gdbserver: /usr/bin/gdbserver
    gdb: {gdb}
    sysroot: {sysroot}
    elf: {elf}
""",
        encoding="utf-8",
    )
    return str(p)


def _ok_ssh(out=""):
    return make_success("ssh_run", data={"stdout": out, "stderr": ""})


def test_attach_resolves_pid_from_service_and_runs_gdb(tmp_path, monkeypatch):
    profile = _mk_profile(tmp_path)
    ssh_calls = []
    gdb_argv = {}

    def fake_ssh(profile_path, command, timeout=60):
        ssh_calls.append(command)
        if command.startswith("systemctl show"):
            return _ok_ssh("4321")
        if command.startswith("nohup") or "gdbserver" in command:
            return _ok_ssh("5555")
        if command.startswith("kill"):
            return _ok_ssh("")
        return _ok_ssh("")

    def fake_run(argv, **kwargs):
        gdb_argv["argv"] = argv
        gdb_argv["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            argv, 0,
            "Thread 1\n#0  main ()\nR0 0x1\n",
            "",
        )

    monkeypatch.setattr(dgs, "ssh_run", fake_ssh)
    monkeypatch.setattr(dgs.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(dgs.subprocess, "run", fake_run)

    r = _fn("gdbserver_attach")(profile, timeout=10)

    assert r.ok, r.errors
    assert r.data["pid"] == 4321
    assert r.data["gdbserver_pid"] == 5555
    assert any("gdbserver" in c and "--attach" in c for c in ssh_calls)
    argv = gdb_argv["argv"]
    assert f"target remote 192.168.1.10:10000" in argv
    assert any("thread apply all bt" in a for a in argv)
    assert any("info registers" in a for a in argv)
    assert "set sysroot target:" in argv
    assert any("detach" in a for a in argv)
    assert r.data["artifact"] and Path(r.data["artifact"]).exists()


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_policy_blocks_before_ssh(tmp_path, monkeypatch, action):
    profile = _mk_profile(tmp_path)
    monkeypatch.setattr(
        dgs.policy, "check",
        lambda ctx: PolicyDecision(action=action, mode=action, reason="test"),
    )
    with patch.object(dgs, "ssh_run") as mock_ssh:
        r = _fn("gdbserver_attach")(profile, pid=1234)
    assert r.status is Status.DENIED
    mock_ssh.assert_not_called()


def test_missing_gdb_is_env_failure(tmp_path, monkeypatch):
    profile = _mk_profile(tmp_path)
    # 删除 gdb 文件
    from aiflow.core.profile import load_profile as _load
    prof = _load(profile)
    Path(prof.debug["target"]["gdb"]).unlink()
    monkeypatch.setattr(dgs.policy, "check", lambda ctx: _allow())

    r = _fn("gdbserver_attach")(profile, pid=1234)
    assert not r.ok
    assert r.errors[0].type == "env"


def test_invalid_pid_rejected(tmp_path, monkeypatch):
    profile = _mk_profile(tmp_path)
    monkeypatch.setattr(dgs.policy, "check", lambda ctx: _allow())
    r = _fn("gdbserver_attach")(profile, pid="12; rm -rf /")
    assert not r.ok
    assert "pid" in r.errors[0].message


def test_process_name_falls_back_to_safe_pgrep(tmp_path, monkeypatch):
    profile = _mk_profile(tmp_path)
    ssh_calls = []

    def fake_ssh(profile_path, command, timeout=60):
        ssh_calls.append(command)
        if "pgrep -f" in command:
            return _ok_ssh("777")  # 模拟 systemctl=0 后的 fallback 结果
        if "systemctl show" in command:
            return _ok_ssh("0")
        if "gdbserver" in command:
            return _ok_ssh("888")
        return _ok_ssh("")

    monkeypatch.setattr(dgs, "ssh_run", fake_ssh)
    monkeypatch.setattr(dgs.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        dgs.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""),
    )

    r = _fn("gdbserver_attach")(profile, process_name="main app; rm -rf /")
    assert r.ok, r.errors
    assert any("systemctl show -p MainPID --value" in c for c in ssh_calls)
    assert any("pgrep -f --" in c and 'grep -vx "$$"' in c for c in ssh_calls)
    assert r.data["pid"] == 777


def test_process_name_prefers_systemd_mainpid(tmp_path, monkeypatch):
    profile = _mk_profile(tmp_path)
    ssh_calls = []

    def fake_ssh(profile_path, command, timeout=60):
        ssh_calls.append(command)
        if "systemctl show" in command:
            return _ok_ssh("4321")
        if "gdbserver" in command:
            return _ok_ssh("888")
        return _ok_ssh("")

    monkeypatch.setattr(dgs, "ssh_run", fake_ssh)
    monkeypatch.setattr(dgs.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        dgs.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""),
    )

    r = _fn("gdbserver_attach")(profile, process_name="main_application")
    assert r.ok, r.errors
    assert r.data["pid"] == 4321
    resolve = next(c for c in ssh_calls if "systemctl show" in c)
    assert 'if [ -z "$PID" ] || [ "$PID" = "0" ]' in resolve