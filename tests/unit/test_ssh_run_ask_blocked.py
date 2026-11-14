"""P0-10：ssh_run / deploy_ssh 的 restart_cmd 在 policy 返回 ask 时必须阻止执行。

改前：ssh_run 对 ask 只加 warning，命令照跑；deploy_ssh 的 restart_cmd 段不检查 ask，直接执行。
改后：两者都在 ask 时返回 denied/failure，不执行命令。
"""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import yaml

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.tools import ssh


def _ask():
    return PolicyDecision(action="ask", mode="ask_once_then_allow", reason="needs confirmation")


@pytest.fixture
def profile_file(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    d = proj / ".aiflow"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: rk3568-qt\n"
        "  type: linux-qt\n"
        f"  root: {proj}\n"
        "deploy:\n"
        "  host: 192.168.31.172\n"
        "  user: root\n"
        "  target_dir: /opt/app\n"
    )
    return str(p)


def test_ssh_run_ask_returns_denied_and_does_not_run(profile_file):
    with patch("aiflow.tools.ssh.policy.check", return_value=_ask()):
        with patch("aiflow.tools.ssh._run_cmd") as mock_run:
            r = ssh.ssh_run(profile_file, "ls -l")
    assert r.status.value == "denied", f"ask 时应返回 denied，实际 status={r.status.value}"
    mock_run.assert_not_called()


def test_ssh_run_ask_error_mentions_policy(profile_file):
    with patch("aiflow.tools.ssh.policy.check", return_value=_ask()):
        with patch("aiflow.tools.ssh._run_cmd"):
            r = ssh.ssh_run(profile_file, "ls")
    assert r.errors, "denied 时必须带 errors"
    msg = r.errors[0].message.lower()
    assert "confirmation" in msg or "policy" in msg, f"错误信息应提到 policy/confirmation，实际: {msg}"


@pytest.fixture
def deploy_profile(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    af = proj / ".aiflow"
    af.mkdir()
    art = proj / "build" / "app"
    art.parent.mkdir(parents=True)
    art.write_text("")
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "qt-qmake", "root": "."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "build": {"adapter": "qmake"},
        "deploy": {
            "adapter": "ssh",
            "host": "192.168.1.10",
            "user": "root",
            "target_dir": "/opt/app",
            "local_artifact": str(art),
            "restart_cmd": "systemctl restart app",
        },
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return load_profile(str(pp))


def _ok(rc=0, out="", err=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)


def test_deploy_ssh_restart_ask_blocked(deploy_profile, monkeypatch):
    monkeypatch.setattr(
        "aiflow.tools.deploy_ssh._board_now",
        lambda remote, port: "2026-11-06 13:00:00",
    )
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    from aiflow.tools.deploy_ssh import SshDeployAdapter

    with patch("aiflow.tools.deploy_ssh.policy.check", return_value=_ask()):
        with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
            r = SshDeployAdapter().deploy(deploy_profile, rebuild=False)

    assert not r.ok
    assert r.to_dict()["errors"][0]["type"] == "policy_denied", f"期望 policy_denied，实际 {r.to_dict().get('errors')}"
    # P0-5：调用序列为 mkdir + scp(临时文件) + ssh mv，共 3 次
    assert len(calls) == 3, f"应为 mkdir + scp + mv，实际 calls={calls}"
    assert calls[0][0] == "ssh"
    assert calls[1][0] == "scp"
    assert any("mv" in str(x) for x in calls[2]), f"第 3 次应是 mv，实际: {calls[2]}"
    # 核心意图：restart 命令绝不能被执行
    assert not any("systemctl" in " ".join(c) for c in calls), (
        f"restart_cmd 被 policy ask 阻断后不应执行，实际 calls={calls}"
    )
