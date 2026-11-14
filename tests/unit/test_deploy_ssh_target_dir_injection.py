"""P0-11：deploy_ssh 的 target_dir 未 shlex.quote，远程命令注入。

改前：mkdir -p {target_dir} 和 scp remote:{target_dir}/ 都是裸拼，target_dir 含 ; / $() 会逃逸。
改后：mkdir 和 scp 的 remote 路径都用 shlex.quote 包裹，target_dir 整体作为一个参数。
"""
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import yaml

from aiflow.core.profile import load_profile
from aiflow.tools.deploy_ssh import SshDeployAdapter


def _profile(tmp_path, target_dir="/opt/app"):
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
            "target_dir": target_dir,
            "local_artifact": str(art),
        },
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return load_profile(str(pp))


def _ok(rc=0, out="", err=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)


@pytest.fixture(autouse=True)
def _stub_board_now(monkeypatch):
    monkeypatch.setattr(
        "aiflow.tools.deploy_ssh._board_now",
        lambda remote, port: "2026-11-06 13:00:00",
    )


def test_mkdir_quotes_target_dir(tmp_path):
    """target_dir 含 ; 时，mkdir 命令里 target_dir 必须被 shlex.quote 成单个参数。"""
    prof = _profile(tmp_path, target_dir="/opt/app; touch /tmp/pwned")
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok, f"部署应成功（quote 后不注入），实际: {r.to_dict().get('errors')}"
    mkdir_cmd = calls[0][-1]
    assert mkdir_cmd == "mkdir -p '/opt/app; touch /tmp/pwned'", (
        f"mkdir 未正确 quote，实际: {mkdir_cmd!r}"
    )


def test_scp_remote_path_quotes_target_dir(tmp_path):
    """scp 的 remote 路径里 target_dir 必须被 quote。"""
    prof = _profile(tmp_path, target_dir="/opt/app; touch /tmp/pwned")
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        SshDeployAdapter().deploy(prof, rebuild=False)

    scp_cmd = calls[1]
    remote_arg = scp_cmd[-1]
    # P0-5：scp 目标从"最终路径"改为"同目录临时文件"
    assert remote_arg.startswith("root@192.168.1.10:'/opt/app; touch /tmp/pwned'/"), (
        f"scp remote 路径未 quote，实际: {remote_arg!r}"
    )
    assert remote_arg.endswith(".tmp"), f"scp 应写临时文件，实际: {remote_arg!r}"


def test_normal_target_dir_not_broken(tmp_path):
    """不回归：正常 target_dir 不因 quote 而多出引号。"""
    prof = _profile(tmp_path, target_dir="/opt/app")
    calls = []

    def fake_run(argv, **kw):
        calls.append(list(argv))
        return _ok()

    with patch("aiflow.tools.deploy_ssh.subprocess.run", side_effect=fake_run):
        r = SshDeployAdapter().deploy(prof, rebuild=False)

    assert r.ok
    assert calls[0][-1] == "mkdir -p /opt/app"
    # P0-5：scp 目标是同目录临时文件；正常路径不应因 quote 多出引号
    scp_dst = calls[1][-1]
    assert scp_dst.startswith("root@192.168.1.10:/opt/app/"), (
        f"scp remote 路径前缀不对，实际: {scp_dst!r}"
    )
    assert scp_dst.endswith(".tmp"), f"scp 应写临时文件，实际: {scp_dst!r}"
    assert "'" not in scp_dst, f"正常 target_dir 不应多出引号，实际: {scp_dst!r}"
