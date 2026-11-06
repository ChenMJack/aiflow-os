"""service_logs since 参数测试：透传、格式校验、无 since 不变。"""
from __future__ import annotations

from unittest.mock import patch

from aiflow.core.result import make_success
from aiflow.tools import telemetry


def _fake_ssh(captured):
    def f(profile_path, cmd, timeout=60):
        captured["cmd"] = cmd
        return make_success("ssh_run", data={"stdout": "log line"})
    return f


def test_since_passed_to_journalctl():
    cap = {}
    with patch.object(telemetry, "ssh_run", side_effect=_fake_ssh(cap)):
        r = telemetry.service_logs("/p.yaml", "svc", since="2026-11-06 13:33:00")
    assert r.ok
    assert '--since "2026-11-06 13:33:00"' in cap["cmd"]
    assert r.data["since"] == "2026-11-06 13:33:00"


def test_no_since_unchanged():
    cap = {}
    with patch.object(telemetry, "ssh_run", side_effect=_fake_ssh(cap)):
        r = telemetry.service_logs("/p.yaml", "svc")
    assert "--since" not in cap["cmd"]
    assert r.data["since"] is None


def test_invalid_since_rejected():
    with patch.object(telemetry, "ssh_run") as m:
        r = telemetry.service_logs("/p.yaml", "svc", since="2026; rm -rf /")
    assert not r.ok
    assert "invalid since" in r.to_dict()["errors"][0]["message"]
    m.assert_not_called()


def test_relative_since_allowed():
    cap = {}
    with patch.object(telemetry, "ssh_run", side_effect=_fake_ssh(cap)):
        r = telemetry.service_logs("/p.yaml", "svc", since="-5min")
    assert r.ok
    assert '--since "-5min"' in cap["cmd"]
