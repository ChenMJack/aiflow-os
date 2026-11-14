"""P0-2：scp_put 的 startswith 前缀绕过。

改前：str(src).startswith(str(root)) 和 remote_dst.startswith(target_dir) 是字符串前缀匹配，
      /opt/app_backup 会匹配 /opt/app，/opt/app/../etc 也会匹配。
改后：本地源用 Path.is_relative_to，远程目标用 posixpath.normpath + PurePosixPath.relative_to。
"""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from aiflow.tools import ssh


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
        "workspace:\n"
        '  write_paths: ["app", "."]\n'
        "deploy:\n"
        "  host: 192.168.31.172\n"
        "  user: root\n"
        "  target_dir: /opt/app\n"
    )
    (proj / "ok.txt").write_text("ok")
    return str(p)


@pytest.fixture
def mock_subprocess():
    with patch("subprocess.run") as mock:
        mock.return_value = MagicMock(returncode=0, stdout="", stderr="")
        yield mock


def _proj_root(profile_file):
    return Path(profile_file).parents[1]


def test_remote_dst_sibling_prefix_denied(profile_file, mock_subprocess):
    src = _proj_root(profile_file) / "ok.txt"
    r = ssh.scp_put(profile_file, str(src), "/opt/app_backup/x")
    assert not r.ok, "startswith 误匹配，/opt/app_backup/x 应被拒"
    assert r.errors[0].type == "workspace_denied"
    mock_subprocess.assert_not_called()


def test_remote_dst_dotdot_escape_denied(profile_file, mock_subprocess):
    src = _proj_root(profile_file) / "ok.txt"
    r = ssh.scp_put(profile_file, str(src), "/opt/app/../etc/cron.d/evil")
    assert not r.ok, "../ 逃逸应被拒"
    assert r.errors[0].type == "workspace_denied"
    mock_subprocess.assert_not_called()


def test_local_src_sibling_prefix_denied(profile_file, mock_subprocess, tmp_path):
    proj_backup = tmp_path / "proj_backup"
    proj_backup.mkdir()
    secret = proj_backup / "secret.txt"
    secret.write_text("secret")
    r = ssh.scp_put(profile_file, str(secret), "/opt/app/secret.txt")
    assert not r.ok, "项目根的兄弟目录应被拒（startswith 误匹配）"
    assert r.errors[0].type == "workspace_denied"
    mock_subprocess.assert_not_called()


def test_normal_path_still_works(profile_file, mock_subprocess):
    src = _proj_root(profile_file) / "ok.txt"
    r = ssh.scp_put(profile_file, str(src), "/opt/app/ok.txt")
    assert r.ok, f"正常路径被误拦: {r.to_dict().get('errors')}"
    mock_subprocess.assert_called_once()
