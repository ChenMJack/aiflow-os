"""W1-6：apport core（/var/crash/*.crash）识别与不可解析时的诚实返回。

位置：tests/unit/test_core_dump_apport.py。
依赖：aiflow.tools.core_dump。
"""
from __future__ import annotations

from unittest.mock import patch

from aiflow.core.result import make_success
from aiflow.tools import core_dump as cd


def test_info_detects_apport_crash():
    def fake_ssh(pp, cmd, timeout=60):
        if cmd == "ulimit -c":
            return make_success("ssh_run", data={"stdout": "unlimited\n"})
        if "core_pattern" in cmd:
            return make_success("ssh_run", data={
                "stdout": "|/usr/share/apport/apport -p%p -s%s -c%c -d%d -P%P -- %E\n",
            })
        return make_success("ssh_run", data={
            "stdout": (
                "1700000000 /var/crash/_usr_bin_app.123.crash\n"
                "1699999000 /var/crash/core.app.122\n"
            ),
        })

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_info("/fake/profile.yaml")

    assert r.ok
    assert r.data["apport_detected"] is True
    kinds = {c["path"]: c["kind"] for c in r.data["candidates"]}
    assert kinds["/var/crash/_usr_bin_app.123.crash"] == "apport_crash"
    assert kinds["/var/crash/core.app.122"] == "core_file"


def test_backtrace_apport_crash_is_not_faked():
    with patch.object(cd, "ssh_run") as mock_ssh:
        r = cd.core_dump_backtrace("/fake/profile.yaml", "/var/crash/_usr_bin_app.123.crash")

    assert not r.ok
    assert r.data["method"] == "apport_crash"
    assert r.next_actions
    mock_ssh.assert_not_called()

def test_info_service_limitcore_overrides_shell_ulimit(tmp_path):
    prof = tmp_path / "profile.yaml"
    prof.write_text(
        """
version: 2
project: {name: core-test, type: qt-qmake, root: .}
deploy:
  adapter: ssh
  host: 192.168.1.10
  user: root
  service: main_application
""",
        encoding="utf-8",
    )

    def fake_ssh(pp, cmd, timeout=60):
        if cmd == "ulimit -c":
            return make_success("ssh_run", data={"stdout": "0\n"})
        if "core_pattern" in cmd:
            return make_success("ssh_run", data={"stdout": "|/usr/share/apport/apport\n"})
        if "LimitCORE" in cmd:
            return make_success("ssh_run", data={"stdout": "infinity\n"})
        return make_success("ssh_run", data={"stdout": ""})

    with patch.object(cd, "ssh_run", side_effect=fake_ssh):
        r = cd.core_dump_info(str(prof))

    assert r.ok
    assert r.data["service_limit_core"] == "infinity"
    assert r.data["core_dump_disabled"] is False
