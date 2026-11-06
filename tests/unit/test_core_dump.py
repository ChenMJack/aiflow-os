"""测试 core_dump 工具：core_dump_info + core_dump_backtrace。"""
from unittest.mock import patch
import pytest

from aiflow.tools import core_dump as cd
from aiflow.core.result import make_success, make_failure


def test_info_ulimit_zero_warns():
    def fake_ssh(pp, cmd, timeout=60):
        if cmd == "ulimit -c":
            return make_success("ssh_run", data={"stdout": "0\n"})
        if "core_pattern" in cmd:
            return make_success("ssh_run", data={"stdout": "core\n"})
        return make_success("ssh_run", data={"stdout": ""})

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_info("/fake/profile.yaml")
    assert r.ok
    assert r.data["core_dump_disabled"] is True
    assert r.data["core_pattern"] == "core"
    assert r.data["candidate_count"] == 0


def test_info_finds_candidates():
    def fake_ssh(pp, cmd, timeout=60):
        if cmd == "ulimit -c":
            return make_success("ssh_run", data={"stdout": "unlimited\n"})
        if "core_pattern" in cmd:
            return make_success("ssh_run", data={"stdout": "/var/crash/core.%e.%p\n"})
        # find 命令返回两行
        return make_success("ssh_run", data={"stdout": "1700000000 /var/crash/core.app.123\n1699999000 /var/crash/core.app.122\n"})

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_info("/fake/profile.yaml")
    assert r.ok
    assert r.data["core_dump_disabled"] is False
    assert r.data["candidate_count"] == 2
    assert r.data["candidates"][0]["path"] == "/var/crash/core.app.123"


def test_backtrace_invalid_path():
    r = cd.core_dump_backtrace("/fake/profile.yaml", "/etc/passwd; rm -rf /")
    assert not r.ok
    assert "invalid core_path" in r.errors[0].message


def test_backtrace_uses_gdb_when_exe_configured(tmp_path):
    # 伪造 profile 带 executable
    prof = tmp_path / "profile.yaml"
    prof.write_text("""
version: 1
project:
  name: t
  type: linux-arm
  root: .
  executable: /opt/app/bin/dashboard
""", encoding="utf-8")

    gdb_output = "#0  PageStack::pop () at PageStack.cpp:42\n#1  MainWindow::onPageSwitch () at MainWindow.cpp:156\n"
    def fake_ssh(pp, cmd, timeout=60):
        return make_success("ssh_run", data={"stdout": gdb_output})

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_backtrace(str(prof), "/var/crash/core.app.123")
    assert r.ok
    assert r.data["method"] == "gdb"
    assert "PageStack::pop" in r.data["backtrace"]


def test_backtrace_falls_back_to_readelf(tmp_path):
    # profile 无 executable → 走 readelf
    prof = tmp_path / "profile.yaml"
    prof.write_text("""
version: 1
project:
  name: t
  type: linux-arm
  root: .
""", encoding="utf-8")

    readelf_output = "NT_PRSTATUS ... si_signo: 11 (SIGSEGV)\n"
    def fake_ssh(pp, cmd, timeout=60):
        return make_success("ssh_run", data={"stdout": readelf_output})

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_backtrace(str(prof), "/var/crash/core.app.123")
    assert r.ok
    assert r.data["method"] == "readelf"
    assert "SIGSEGV" in r.data["backtrace"]
