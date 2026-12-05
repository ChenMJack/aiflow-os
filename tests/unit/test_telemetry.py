"""telemetry.py 单测：service_logs 成功、journalctl 不可用回退 systemctl。"""
from unittest.mock import patch

from aiflow.core.result import make_failure, make_success
from aiflow.tools import telemetry


def test_service_logs_success():
    fake = make_success("ssh_run", data={"stdout": "log line 1\nlog line 2"})
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake) as mock_run:
        r = telemetry.service_logs("/p.yaml", "mysvc", lines=50)
    assert r.ok
    assert r.tool_name == "service_logs"
    assert r.data["logs"] == "log line 1\nlog line 2"
    assert r.data["service"] == "mysvc"

    # 验证实际命令
    args, _ = mock_run.call_args
    assert "journalctl -u mysvc -n 50" in args[1]


def test_service_logs_fallback_to_systemctl():
    fail = make_failure(
        "ssh_run",
        errors=[{"type": "unknown", "message": "Failed"}],
        raw_tail="No journal files were found.",
    )
    ok = make_success("ssh_run", data={"stdout": "systemctl output"})

    with patch("aiflow.tools.telemetry.ssh_run", side_effect=[fail, ok]) as mock_run:
        r = telemetry.service_logs("/p.yaml", "mysvc", lines=10)
    assert r.ok
    assert r.data["logs"] == "systemctl output"
    # 第二次调用应该走 systemctl status
    assert mock_run.call_count == 2
    args, _ = mock_run.call_args
    assert "systemctl status mysvc" in args[1]


def test_service_logs_fail_no_fallback():
    fail = make_failure(
        "ssh_run",
        errors=[{"type": "network", "message": "Connection refused"}],
        raw_tail="Connection refused",
    )
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fail):
        r = telemetry.service_logs("/p.yaml", "mysvc")
    assert not r.ok
    assert r.errors[0].type == "network"


def test_dmesg_success():
    fake = make_success("ssh_run", data={"stdout": "[0.0] boot\n[1.0] init"})
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake) as mock_run:
        r = telemetry.dmesg("/p.yaml", lines=20)
    assert r.ok
    assert r.tool_name == "dmesg"
    args, _ = mock_run.call_args
    assert "dmesg | tail -n 20" in args[1]


# ---------- W0：service 名不得注入远端 shell ----------

def test_service_logs_rejects_injection():
    with patch("aiflow.tools.telemetry.ssh_run") as mock_run:
        r = telemetry.service_logs("/p.yaml", "mysvc; rm -rf /", lines=10)
    assert not r.ok
    assert "invalid service" in r.errors[0].message
    assert mock_run.call_count == 0


def test_service_logs_accepts_systemd_name():
    fake = make_success("ssh_run", data={"stdout": "ok"})
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake) as mock_run:
        r = telemetry.service_logs("/p.yaml", "main_application@1.service", lines=5)
    assert r.ok
    args, _ = mock_run.call_args
    assert "journalctl -u main_application@1.service -n 5" in args[1]


def test_service_logs_rejects_bad_lines():
    with patch("aiflow.tools.telemetry.ssh_run") as mock_run:
        r = telemetry.service_logs("/p.yaml", "mysvc", lines="10; rm -rf /")
    assert not r.ok
    assert mock_run.call_count == 0


# ---------- 日志回传脱敏（模型可见路径） ----------

def test_service_logs_redacts_secrets_by_default():
    fake = make_success(
        "ssh_run",
        data={"stdout": "password=supersecretpassword123\nconnect 192.168.1.7\n"},
    )
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake):
        r = telemetry.service_logs("/p.yaml", "mysvc")
    assert r.ok
    assert "supersecretpassword123" not in r.data["logs"]
    assert "192.168.1.7" not in r.data["logs"]
    assert "<INTERNAL_IP>" in r.data["logs"]


def test_service_logs_can_keep_raw_for_local_artifact():
    fake = make_success("ssh_run", data={"stdout": "password=supersecretpassword123\n"})
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake):
        r = telemetry.service_logs("/p.yaml", "mysvc", redact_logs=False)
    assert r.ok
    assert "supersecretpassword123" in r.data["logs"]


def test_dmesg_redacts_private_ip_by_default():
    fake = make_success("ssh_run", data={"stdout": "[0.0] boot from 10.1.2.3\n"})
    with patch("aiflow.tools.telemetry.ssh_run", return_value=fake):
        r = telemetry.dmesg("/p.yaml", lines=20)
    assert r.ok
    assert "10.1.2.3" not in r.data["logs"]
    assert "<INTERNAL_IP>" in r.data["logs"]
