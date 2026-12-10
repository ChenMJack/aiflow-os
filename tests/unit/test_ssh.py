"""ssh.py 单测：mock subprocess，验证参数拼装、越界、危险命令。"""
from unittest.mock import patch, MagicMock
from pathlib import Path

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.tools import ssh


@pytest.fixture
def profile_file(tmp_path):
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: rk3568-qt
  type: linux-qt
  root: {tmp_path}/proj
deploy:
  host: 192.168.31.172
  user: root
  target_dir: /opt/app
""")
    return str(p)


@pytest.fixture
def mock_subprocess():
    with patch("subprocess.run") as mock:
        mock.return_value = MagicMock(returncode=0, stdout="mocked stdout", stderr="")
        yield mock


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test allow")


def test_ssh_run_success(profile_file, mock_subprocess):
    with patch("aiflow.tools.ssh.policy.check", return_value=_allow()):
        r = ssh.ssh_run(profile_file, "ls -l")
    assert r.ok
    assert r.tool_name == "ssh_run"
    assert r.data["stdout"] == "mocked stdout"
    
    # 验证底层命令拼装
    args, kwargs = mock_subprocess.call_args
    cmd = args[0]
    assert cmd[0] == "ssh"
    assert "-o" in cmd and "BatchMode=yes" in cmd
    assert "root@192.168.31.172" in cmd
    assert cmd[-1] == "ls -l"


def test_ssh_run_denied_by_policy(profile_file, mock_subprocess):
    # 这个命令会被 policy 硬编码拦截
    r = ssh.ssh_run(profile_file, "rm -rf /")
    assert not r.ok
    assert r.status.value == "denied"
    assert "dangerous pattern" in r.errors[0].message
    mock_subprocess.assert_not_called()


def test_ssh_run_subprocess_fail(profile_file, mock_subprocess):
    mock_subprocess.return_value = MagicMock(returncode=255, stdout="", stderr="Connection refused")
    with patch("aiflow.tools.ssh.policy.check", return_value=_allow()):
        r = ssh.ssh_run(profile_file, "ls")
    assert not r.ok
    assert r.exit_code == 255
    assert r.errors[0].type == "network"


def test_scp_put_src_outside_project(profile_file, mock_subprocess):
    # 尝试传一个不在项目根目录下的文件
    r = ssh.scp_put(profile_file, "/etc/passwd", "/opt/app/passwd")
    assert not r.ok
    assert r.errors[0].type == "workspace_denied"
    assert "source outside project root" in r.errors[0].message
    mock_subprocess.assert_not_called()


def test_scp_put_target_outside_target_dir(profile_file, mock_subprocess, tmp_path):
    # 造一个合法的本地文件
    proj_root = Path(profile_file).parents[1]
    local_file = proj_root / "test.txt"
    local_file.write_text("hello")

    # 目标是 /etc/test.txt，越界
    r = ssh.scp_put(profile_file, str(local_file), "/etc/test.txt")
    assert not r.ok
    assert r.errors[0].type == "workspace_denied"
    assert "remote target outside" in r.errors[0].message
    mock_subprocess.assert_not_called()


def test_scp_put_ask_blocks(profile_file, mock_subprocess):
    """workspace ask（allow_modify_outside）必须阻断 scp，不执行传输。"""
    proj_root = Path(profile_file).parents[1]
    local_file = proj_root / "test.txt"
    local_file.write_text("hello")
    ask = PolicyDecision(action="ask", mode="always_ask", reason="outside write_paths")
    with patch("aiflow.tools.ssh.policy.check", return_value=ask):
        r = ssh.scp_put(profile_file, str(local_file), "/opt/app/test.txt")
    assert not r.ok
    assert r.status.value == "denied"
    mock_subprocess.assert_not_called()


def test_scp_put_success(profile_file, mock_subprocess):
    proj_root = Path(profile_file).parents[1]
    local_file = proj_root / "test.txt"
    local_file.write_text("hello")
    
    r = ssh.scp_put(profile_file, str(local_file), "/opt/app/test.txt")
    assert r.ok
    
    args, kwargs = mock_subprocess.call_args
    cmd = args[0]
    assert cmd[0] == "scp"
    assert "BatchMode=yes" in cmd
    assert str(local_file) in cmd
    assert "root@192.168.31.172:/opt/app/test.txt" in cmd


# ---------------------------------------------------------------------------
# W1-2：ssh_run 必须使用 profile.deploy.port
# ---------------------------------------------------------------------------

def test_ssh_run_uses_profile_port(tmp_path, mock_subprocess):
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: port-test
  root: {tmp_path}/proj
deploy:
  host: 192.168.31.172
  user: root
  port: 2222
  target_dir: /opt/app
""", encoding="utf-8")

    with patch("aiflow.tools.ssh.policy.check", return_value=_allow()):
        r = ssh.ssh_run(str(p), "ls")
    assert r.ok

    cmd = mock_subprocess.call_args[0][0]
    assert "-p" in cmd
    assert cmd[cmd.index("-p") + 1] == "2222"
