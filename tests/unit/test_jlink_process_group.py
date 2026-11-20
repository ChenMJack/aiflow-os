"""P2-20：run_jlink_script 超时后清理整个进程组。

位置：tests/unit/test_jlink_process_group.py。
依赖：aiflow.tools.debug_jlink.run_jlink_script。
契约：
  1) POSIX 下用 Popen(start_new_session=True) 启动，JLink 子进程进入独立进程组；
  2) 超时后 os.killpg(SIGKILL) 杀掉整组，而不是只杀直接子进程；
  3) killpg 失败（进程已退出等）时回退到 p.kill()，不把清理异常抛给上层；
  4) 正常结束时返回 parsed 寄存器。
"""
from __future__ import annotations

import os
import signal
import subprocess
from unittest.mock import MagicMock

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.result import Status
from aiflow.tools import debug_jlink as dj


def _allow() -> PolicyDecision:
    return PolicyDecision(action="allow", mode="allow", reason="test")


def _prepare(tmp_path):
    script = tmp_path / "probe.jlink"
    script.write_text("connect\nhalt\nregs\nexit\n", encoding="utf-8")
    return str(script)


def _install(monkeypatch, tmp_path, popen_cls):
    monkeypatch.setattr(dj, "load_profile", lambda p: MagicMock())
    monkeypatch.setattr(dj, "_find_jlink_exe", lambda prof: "/fake/JLinkExe")
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(dj.subprocess, "Popen", popen_cls)
    return _prepare(tmp_path)


class _TimeoutPopen:
    instances: list["_TimeoutPopen"] = []

    def __init__(self, cmd, **kwargs):
        self.cmd = cmd
        self.kwargs = kwargs
        self.pid = 12345
        self.returncode = None
        self.calls: list = []
        self.killed = False
        _TimeoutPopen.instances.append(self)

    def communicate(self, timeout=None):
        self.calls.append(timeout)
        if len(self.calls) == 1:
            raise subprocess.TimeoutExpired(self.cmd, timeout or 0)
        self.returncode = -9
        return ("", "")

    def kill(self):
        self.killed = True


class _OkPopen:
    instances: list["_OkPopen"] = []

    def __init__(self, cmd, **kwargs):
        self.cmd = cmd
        self.kwargs = kwargs
        self.pid = 22222
        self.returncode = 0
        _OkPopen.instances.append(self)

    def communicate(self, timeout=None):
        self.returncode = 0
        return ("PC = 0x08001234\nLR = 0x08005678\nSP = 0x20001000\n", "")

    def kill(self):
        raise AssertionError("正常结束不应 kill")


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group semantics")
def test_timeout_starts_new_session_and_kills_group(tmp_path, monkeypatch):
    _TimeoutPopen.instances.clear()
    script = _install(monkeypatch, tmp_path, _TimeoutPopen)
    monkeypatch.setattr(dj.os, "getpgid", lambda pid: 999)
    killed: list = []
    monkeypatch.setattr(dj.os, "killpg", lambda pgid, sig: killed.append((pgid, sig)))

    r = dj.run_jlink_script("p.yaml", script, timeout=1)

    assert _TimeoutPopen.instances
    assert _TimeoutPopen.instances[0].kwargs.get("start_new_session") is True
    assert killed == [(999, signal.SIGKILL)]
    assert not r.ok
    assert r.errors[0].type == "timeout"


@pytest.mark.skipif(os.name != "posix", reason="POSIX process-group semantics")
def test_timeout_falls_back_to_kill_when_killpg_fails(tmp_path, monkeypatch):
    _TimeoutPopen.instances.clear()
    script = _install(monkeypatch, tmp_path, _TimeoutPopen)
    monkeypatch.setattr(dj.os, "getpgid", lambda pid: 999)

    def _bad_killpg(pgid, sig):
        raise ProcessLookupError("gone")

    monkeypatch.setattr(dj.os, "killpg", _bad_killpg)

    r = dj.run_jlink_script("p.yaml", script, timeout=1)

    assert not r.ok
    assert _TimeoutPopen.instances[0].killed is True


def test_success_uses_popen_and_parses_regs(tmp_path, monkeypatch):
    _OkPopen.instances.clear()
    script = _install(monkeypatch, tmp_path, _OkPopen)

    r = dj.run_jlink_script("p.yaml", script, timeout=5)

    assert r.ok, r.errors
    if os.name == "posix":
        assert _OkPopen.instances[0].kwargs.get("start_new_session") is True
    assert r.data["parsed"] == {
        "PC": "0x08001234", "LR": "0x08005678", "SP": "0x20001000",
    }


def test_popen_oserror_is_failure(tmp_path, monkeypatch):
    script = _install(monkeypatch, tmp_path, _OkPopen)

    def _raise(cmd, **kwargs):
        raise OSError("cannot exec")

    monkeypatch.setattr(dj.subprocess, "Popen", _raise)

    r = dj.run_jlink_script("p.yaml", script, timeout=5)

    assert not r.ok
    assert r.status is Status.FAILED
    assert "Exec error" in r.errors[0].message