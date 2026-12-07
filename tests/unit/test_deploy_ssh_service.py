"""W1-3：deploy_ssh 的 systemd service 语义（settle / is-active / journal）。

位置：tests/unit/test_deploy_ssh_service.py。
依赖：aiflow.tools.deploy_ssh、aiflow.core.profile、aiflow.core.policy。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.tools import deploy_ssh as ds


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _ok(rc=0, out="", err=""):
    return subprocess.CompletedProcess(["ssh"], rc, out, err)


def _mk_profile(tmp_path, *, restart_cmd="systemctl restart app", service="app"):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = tmp_path / "D8013.bin"
    artifact.write_text("bin", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: deploy-svc, type: qt-qmake, root: {root}}}
deploy:
  adapter: ssh
  host: 192.168.1.10
  user: root
  port: 22
  target_dir: /opt/app
  artifact: {artifact}
  service: {service}
  restart_cmd: {restart_cmd if restart_cmd else 'null'}
  settle_seconds: 0
""",
        encoding="utf-8",
    )
    return str(p), artifact


def _run_deploy(profile_path, monkeypatch, *, active=(True, "active"), journal="started app"):
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return _ok()

    monkeypatch.setattr(ds.subprocess, "run", fake_run)
    monkeypatch.setattr(ds, "_board_now", lambda remote, port: "2026-11-19 12:00:00")
    monkeypatch.setattr(ds, "_service_active", lambda *a, **k: active, raising=False)
    monkeypatch.setattr(ds, "_journal", lambda *a, **k: journal, raising=False)
    monkeypatch.setattr(ds.policy, "check", lambda ctx: _allow())

    prof = load_profile(profile_path)
    r = ds.SshDeployAdapter().deploy(prof, rebuild=False)
    return r, calls


def test_service_active_after_restart(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    r, calls = _run_deploy(profile, monkeypatch)

    assert r.ok, r.errors
    assert r.data["service"] == "app"
    assert r.data["service_active"] is True
    assert r.data["journal_tail"] == "started app"
    assert any(c == ["ssh", "-p", "22", "root@192.168.1.10", "systemctl restart app"] for c in calls)


def test_service_details_reported(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        ds, "_service_details",
        lambda *a, **k: {
            "MainPID": "38298", "NRestarts": "0",
            "Result": "success", "ExecMainStartTimestamp": "Mon 2026-12-07 11:35:51 UTC",
        },
        raising=False,
    )
    r, _ = _run_deploy(profile, monkeypatch)

    assert r.ok, r.errors
    assert r.data["new_pid"] == "38298"
    assert r.data["n_restarts"] == "0"
    assert r.data["service_result"] == "success"


def test_service_inactive_is_failure(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    r, _ = _run_deploy(profile, monkeypatch, active=(False, "inactive"))

    assert not r.ok
    assert r.data["service_active"] is False
    assert r.next_actions
    assert "not active" in r.errors[0].message


def test_service_derives_restart_cmd(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path, restart_cmd="")
    r, calls = _run_deploy(profile, monkeypatch)

    assert r.ok, r.errors
    assert any(c == ["ssh", "-p", "22", "root@192.168.1.10", "systemctl restart app"] for c in calls)


def test_service_policy_ask_blocks_restart(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        ds.policy, "check",
        lambda ctx: PolicyDecision(action="ask", mode="ask", reason="need-approval"),
    )
    monkeypatch.setattr(ds, "_board_now", lambda remote, port: "2026-11-19 12:00:00")
    monkeypatch.setattr(ds.subprocess, "run", lambda argv, **kw: _ok())

    prof = load_profile(profile)
    r = ds.SshDeployAdapter().deploy(prof, rebuild=False)

    assert not r.ok
    assert r.errors[0].type == "policy_denied"


def test_no_service_keeps_old_behavior(tmp_path, monkeypatch):
    """未配置 service 时不得额外调用 is-active/journal，保持 v1 行为。"""
    profile, _ = _mk_profile(tmp_path, service="", restart_cmd="systemctl restart app")
    called = {"active": 0, "journal": 0}
    monkeypatch.setattr(
        ds, "_service_active",
        lambda *a, **k: called.__setitem__("active", called["active"] + 1) or (True, "active"),
        raising=False,
    )
    monkeypatch.setattr(
        ds, "_journal",
        lambda *a, **k: called.__setitem__("journal", called["journal"] + 1) or "",
        raising=False,
    )
    r, _ = _run_deploy(profile, monkeypatch)

    assert r.ok, r.errors
    assert called == {"active": 0, "journal": 0}
    assert "service_active" not in r.data

def test_artifact_resolved_from_build_dir(tmp_path, monkeypatch):
    """deploy.artifact 相对名应先找 root，再找 build_dir。"""
    root = tmp_path / "proj"
    root.mkdir()
    build_dir = tmp_path / "build-target"
    build_dir.mkdir()
    (build_dir / "D8013.bin").write_text("bin", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: deploy-art, type: qt-qmake, root: {root}}}
build:
  target: {{adapter: qmake, build_dir: {build_dir}}}
deploy:
  adapter: ssh
  host: 192.168.1.10
  user: root
  target_dir: /opt/app
  artifact: D8013.bin
""",
        encoding="utf-8",
    )
    calls = []
    monkeypatch.setattr(ds.subprocess, "run", lambda argv, **kw: calls.append(argv) or _ok())
    monkeypatch.setattr(ds.policy, "check", lambda ctx: _allow())

    prof = load_profile(str(p))
    r = ds.SshDeployAdapter().deploy(prof, rebuild=False)
    assert r.ok, r.errors
    assert r.data["artifact"] == str(build_dir / "D8013.bin")
