"""deploy_ssh adapter 测试：mock subprocess，覆盖各失败路径与成功流程。"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import yaml

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.core.result import make_failure, make_success
from aiflow.tools.deploy_ssh import SshDeployAdapter


def _profile(tmp_path, artifact=None, restart_cmd=None, port=None):
    root = tmp_path / "proj"
    root.mkdir(exist_ok=True)
    af = root / ".aiflow"
    af.mkdir()
    deploy = {
        "adapter": "ssh",
        "host": "192.168.1.10",
        "user": "root",
        "target_dir": "/opt/app",
        "restart_cmd": restart_cmd,
    }
    if artifact:
        deploy["local_artifact"] = artifact
    if port:
        deploy["port"] = port
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "qt-qmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "build": {"adapter": "qmake"},
        "deploy": deploy,
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return root, load_profile(str(pp))


import pytest


@pytest.fixture(autouse=True)
def _stub_board_now(monkeypatch):
    """_board_now 走独立 ssh 调用，stub 掉避免打乱 subprocess.run 的 mock 序列。"""
    monkeypatch.setattr(
        "aiflow.tools.deploy_ssh._board_now",
        lambda remote, port: "2026-11-06 13:00:00",
    )


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test allow")


def _ok(rc=0, out="", err=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)


def _make_artifact(root, name="app"):
    p = root / "build" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("", encoding="utf-8")
    return p


# ---------- 注册（防装饰器挂错对象类 bug）----------

def test_ssh_adapter_registered_in_registry():
    from aiflow.core import registry
    import aiflow.tools.deploy_ssh as m
    assert registry.resolve_adapter("deploy", "ssh") is m.SshDeployAdapter


def test_board_now_is_module_level_not_decorated():
    """_board_now 必须是普通模块函数，不能被 register_adapter 装饰（曾误插导致注册错对象）。"""
    import aiflow.tools.deploy_ssh as m
    assert callable(m._board_now)
    # 不应是 DeployAdapter 子类（说明装饰器没挂到它身上）
    assert not (isinstance(m._board_now, type) and issubclass(m._board_now, m.DeployAdapter))


# ---------- 配置缺失 ----------

def test_missing_host(tmp_path):
    root, prof = _profile(tmp_path)
    prof.deploy.host = ""
    r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "host missing" in r.to_dict()["errors"][0]["message"]


def test_missing_target_dir(tmp_path):
    root, prof = _profile(tmp_path)
    prof.deploy.target_dir = ""
    r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "target_dir missing" in r.to_dict()["errors"][0]["message"]


# ---------- 产物解析 ----------

def test_no_artifact_rebuild_false(tmp_path):
    root, prof = _profile(tmp_path)
    r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "no artifact to deploy" in r.to_dict()["errors"][0]["message"]


def test_artifact_not_found(tmp_path):
    root, prof = _profile(tmp_path, artifact="build/nope")
    r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "artifact not found" in r.to_dict()["errors"][0]["message"]


def test_rebuild_failure_does_not_deploy(tmp_path):
    root, prof = _profile(tmp_path)
    fail = make_failure("build_qmake", errors=[{"type": "build", "message": "compile error"}])
    with patch("aiflow.tools.deploy_ssh._run_build", return_value=fail):
        r = SshDeployAdapter().deploy(prof, rebuild=True)
    assert not r.ok
    assert "not deploying" in r.to_dict()["errors"][0]["message"]


def test_rebuild_artifact_from_build_result(tmp_path):
    root, prof = _profile(tmp_path)
    art = _make_artifact(root)
    build_ok = make_success("build_qmake", data={"adapter": "qmake", "artifact": str(art)})
    calls = []

    def fake_run(argv, **kw):
        calls.append(argv[0])
        return _ok()

    with patch("aiflow.tools.deploy_ssh._run_build", return_value=build_ok):
        with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
            r = SshDeployAdapter().deploy(prof, rebuild=True)
    assert r.ok
    # P0-5：mkdir + scp(临时文件) + ssh mv，3 次调用
    assert calls == ["ssh", "scp", "ssh"]


# ---------- 成功流程 ----------

def test_success_scp_only(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok
    assert r.data["remote_path"] == "/opt/app/app"
    assert r.data["restart_ran"] is False
    # mkdir + scp
    assert calls[0][0] == "ssh" and "mkdir -p /opt/app" in calls[0]
    assert calls[1][0] == "scp"


def test_success_with_restart(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art), restart_cmd="systemctl restart app")
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.policy.check", return_value=_allow()):
        with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
            r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok
    assert r.data["restart_ran"] is True
    assert calls[-1] == ["ssh", "-p", "22", "root@192.168.1.10", "systemctl restart app"]


def test_custom_port(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art), port=2222)
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        SshDeployAdapter().deploy(prof, rebuild=False)
    assert calls[0][1] == "-p" and calls[0][2] == "2222"


# ---------- 失败路径 ----------

def test_ssh_mkdir_failure(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    with patch("aiflow.tools.deploy_ssh.subprocess.run", return_value=_ok(rc=255, err="auth failed")):
        r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "ssh mkdir failed" in r.to_dict()["errors"][0]["message"]


def test_scp_failure(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    seq = iter([_ok(), _ok(rc=1, err="scp err")])
    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=lambda a, **k: next(seq)):
        r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "scp failed" in r.to_dict()["errors"][0]["message"]


def test_restart_cmd_policy_denied(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art), restart_cmd="rm -rf /")
    seq = iter([_ok(), _ok(), _ok()])  # mkdir + scp + mv（P0-5）
    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=lambda a, **k: next(seq)):
        r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert r.to_dict()["errors"][0]["type"] == "policy_denied"


def test_restart_cmd_failure(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art), restart_cmd="systemctl restart app")
    seq = iter([_ok(), _ok(), _ok(), _ok(rc=1, err="unit not found")])  # mkdir + scp + mv + restart
    with patch("aiflow.tools.deploy_ssh.policy.check", return_value=_allow()):
        with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=lambda a, **k: next(seq)):
            r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "restart_cmd failed" in r.to_dict()["errors"][0]["message"]


def test_scp_timeout(tmp_path):
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    import subprocess as sp

    def fake_run(argv, **kw):
        if argv[0] == "scp":
            raise sp.TimeoutExpired("scp", 60)
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)
    assert not r.ok
    assert "scp timed out" in r.to_dict()["errors"][0]["message"]
