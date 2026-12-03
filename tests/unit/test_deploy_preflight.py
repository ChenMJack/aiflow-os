"""deploy --preflight：只读检查，不写远端。"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import yaml

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.tools.deploy_ssh import _local_sha, preflight_ssh


def _profile(tmp_path, artifact):
    root = tmp_path / "proj"
    root.mkdir()
    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "qt-qmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "build": {"adapter": "qmake"},
        "deploy": {
            "adapter": "ssh", "host": "192.168.1.10", "user": "root",
            "target_dir": "/opt/app", "service": "app",
            "local_artifact": str(artifact),
        },
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return load_profile(str(pp))


def _ok(out="", rc=0):
    return SimpleNamespace(returncode=rc, stdout=out, stderr="")


def test_preflight_reports_same_binary_and_backup(tmp_path):
    art = tmp_path / "app"
    art.write_bytes(b"hello")
    sha = _local_sha(art)
    prof = _profile(tmp_path, art)

    def fake_run(argv, **kw):
        cmd = argv[-1]
        if cmd.startswith("test -d"):
            return _ok()
        if cmd.startswith("sha256sum"):
            return _ok(out=f"{sha}  /opt/app/app\n")
        if cmd.startswith("ls -1t"):
            return _ok(out="/opt/app/app.bak-20261203-090000\n")
        if "is-active" in cmd:
            return _ok(out="active\n")
        return _ok()

    with patch("aiflow.tools.deploy_ssh.run_capture", side_effect=fake_run):
        with patch("aiflow.tools.deploy_ssh.policy.check", return_value=PolicyDecision(action="allow", mode="allow", reason="ok")):
            r = preflight_ssh(prof)

    assert r.ok, r.to_dict()
    assert r.data["same_binary"] is True
    assert r.data["backup"].endswith("app.bak-20261203-090000")
    assert r.data["service_active"] is True
    assert r.data["policy_blocked"] is False
    assert any("already matches" in w for w in r.data["warnings"])


def test_preflight_marks_policy_blocked(tmp_path):
    art = tmp_path / "app"
    art.write_bytes(b"hello")
    prof = _profile(tmp_path, art)

    def fake_run(argv, **kw):
        cmd = argv[-1]
        if cmd.startswith("test -d"):
            return _ok()
        if cmd.startswith("sha256sum"):
            return _ok(out="")
        if cmd.startswith("ls -1t"):
            return _ok(out="")
        if "is-active" in cmd:
            return _ok(out="inactive\n")
        return _ok()

    with patch("aiflow.tools.deploy_ssh.run_capture", side_effect=fake_run):
        with patch("aiflow.tools.deploy_ssh.policy.check", return_value=PolicyDecision(action="ask", mode="ask", reason="need-approval")):
            r = preflight_ssh(prof)

    assert r.ok
    assert r.data["policy_blocked"] is True
    assert any("blocked by policy" in w for w in r.data["warnings"])


def test_preflight_missing_target_dir_fails(tmp_path):
    art = tmp_path / "app"
    art.write_bytes(b"hello")
    prof = _profile(tmp_path, art)

    with patch("aiflow.tools.deploy_ssh.run_capture", return_value=_ok(rc=1)):
        r = preflight_ssh(prof)
    assert not r.ok
    assert "target_dir" in r.errors[0].message
