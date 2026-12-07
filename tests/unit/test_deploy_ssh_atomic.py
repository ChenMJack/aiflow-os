"""P0-5: deploy_ssh 原子部署测试（红阶段）。

覆盖 ARCHITECTURE.md §8 P0-5：
- scp 必须传到同目录临时文件，然后 ssh mv -f 到最终路径（原子替换）
- scp 失败时不执行 mv
- mv 失败返回 failure（不假装成功）
- restart_cmd 存在时，mv 必须在 restart 之前
- 临时文件名每次不同（防并发上传冲突）

当前实现（修复前）：
- scp 直接写最终路径，无临时文件、无 mv

红阶段预期：4 failed + 1 passed（保护性）。
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import yaml

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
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


def _ok(rc=0, out="", err=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)


def _make_artifact(root, name="app"):
    p = root / "build" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("", encoding="utf-8")
    return p


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test allow")


def _stub_board_now(monkeypatch):
    monkeypatch.setattr(
        "aiflow.tools.deploy_ssh._board_now",
        lambda remote, port: "2026-11-06 13:00:00",
    )


def _is_mv(argv: list) -> bool:
    """判断一条 argv 是否是 ssh mv 命令。"""
    return argv and argv[0] == "ssh" and any("mv" in str(x) for x in argv)


# ---------- T-P0-5-1: scp 到临时文件 + ssh mv ----------

def test_p05_scp_uploads_to_temp_then_mv(tmp_path, monkeypatch):
    _stub_board_now(monkeypatch)
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok
    scp_calls = [c for c in calls if c[0] == "scp"]
    assert len(scp_calls) == 1, f"应恰有 1 次 scp，实际 {len(scp_calls)}: {scp_calls}"
    scp_dst = scp_calls[0][-1]
    assert not scp_dst.endswith("/opt/app/app"), (
        f"scp 不应直接写最终路径（应先写临时文件）: {scp_dst}"
    )
    assert "/opt/app/" in scp_dst, f"临时文件应在 target_dir 同目录: {scp_dst}"
    mv_calls = [c for c in calls if _is_mv(c)]
    assert len(mv_calls) == 1, f"应恰有 1 次 ssh mv，实际 {len(mv_calls)}: {calls}"
    assert r.data["remote_path"] == "/opt/app/app", "对外契约 remote_path 不变"


def test_deploy_reports_backup_path(tmp_path, monkeypatch):
    """mv 同一次 ssh 内先备份；stdout 的 AIFLOW_BACKUP 标记要回传。"""
    _stub_board_now(monkeypatch)
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    backup = "/opt/app/app.bak-20261207-113508"

    def fake_run(argv, **kw):
        if _is_mv(list(argv)):
            return _ok(out=f"AIFLOW_BACKUP:{backup}\n")
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok, r.to_dict()
    assert r.data["backup_created"] is True
    assert r.data["backup_path"] == backup


# ---------- T-P0-5-2: scp 失败时不 mv（保护性，当前应通过）----------

def test_p05_scp_failure_does_not_mv(tmp_path, monkeypatch):
    _stub_board_now(monkeypatch)
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        if argv[0] == "scp":
            return _ok(rc=1, err="scp err")
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert not r.ok
    mv_calls = [c for c in calls if _is_mv(c)]
    assert len(mv_calls) == 0, f"scp 失败时不应执行 mv: {mv_calls}"


# ---------- T-P0-5-3: mv 失败返回 failure ----------

def test_p05_mv_failure_returns_failure(tmp_path, monkeypatch):
    _stub_board_now(monkeypatch)
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        if _is_mv(list(argv)):
            return _ok(rc=1, err="mv: permission denied")
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert not r.ok, "mv 失败必须返回 failure，不能假装成功"
    err = r.to_dict()["errors"][0]["message"].lower()
    assert "mv" in err, f"失败信息应提及 mv: {err}"


# ---------- T-P0-5-4: mv 在 restart 之前 ----------

def test_p05_mv_before_restart(tmp_path, monkeypatch):
    _stub_board_now(monkeypatch)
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
    mv_idx = next((i for i, c in enumerate(calls) if _is_mv(c)), None)
    assert mv_idx is not None, f"应执行 mv: {calls}"
    restart_idx = next(
        (i for i, c in enumerate(calls)
         if c == ["ssh", "-p", "22", "root@192.168.1.10", "systemctl restart app"]),
        None,
    )
    assert restart_idx is not None, f"应执行 restart: {calls}"
    assert mv_idx < restart_idx, (
        f"mv 必须在 restart 之前（先替换文件再重启服务）: mv_idx={mv_idx}, restart_idx={restart_idx}"
    )


# ---------- T-P0-5-5: 临时文件名每次唯一 ----------

def test_p05_temp_name_unique_per_call(tmp_path, monkeypatch):
    _stub_board_now(monkeypatch)
    art = _make_artifact(tmp_path / "proj")
    root, prof = _profile(tmp_path, artifact=str(art))
    scp_dsts = []

    def fake_run(argv, **kw):
        if argv[0] == "scp":
            scp_dsts.append(argv[-1])
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        SshDeployAdapter().deploy(prof, rebuild=False)
        SshDeployAdapter().deploy(prof, rebuild=False)

    assert len(scp_dsts) == 2
    assert scp_dsts[0] != scp_dsts[1], (
        f"两次部署的临时文件名必须不同（防并发冲突）: {scp_dsts}"
    )
