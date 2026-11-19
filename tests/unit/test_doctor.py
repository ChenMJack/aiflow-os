"""doctor.py 单测：本机检查、工程检查、目标板检查的 mock 验证。"""
from unittest.mock import patch, MagicMock
from pathlib import Path

import pytest

from aiflow.doctor import checks
from aiflow.doctor.checks import DoctorReport, run_doctor


@pytest.fixture
def profile_file(tmp_path):
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: doc-test
  root: {tmp_path}/proj
build:
  adapter: cmake
  toolchain:
    path: {tmp_path}/nonexistent-toolchain
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp/doc-target
""")
    return str(p)


def test_local_checks_basic():
    r = run_doctor()
    names = [i.name for i in r.items]
    assert "python" in names
    assert "git" in names
    assert "ssh" in names
    # 本机一定有 python，且 >=3.10
    py_item = next(i for i in r.items if i.name == "python")
    assert py_item.status == "ok"


def test_project_checks_missing_toolchain(profile_file):
    r = run_doctor(profile_file)
    tc = next(i for i in r.items if i.name == "toolchain")
    assert tc.status == "fail"
    assert "not found" in tc.message


def test_project_checks_missing_profile():
    r = run_doctor("/nonexistent/profile.yaml")
    p_item = next(i for i in r.items if i.name == "profile")
    assert p_item.status == "fail"


@patch("subprocess.run")
def test_target_checks_all_ok(mock_run, profile_file):
    # 按命令内容 mock，避免 Windows 上 check_local 额外调用导致序列错位
    def fake_run(cmd, *args, **kwargs):
        text = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd)
        if "ping" in text:
            return MagicMock(returncode=0, stdout="", stderr="")
        if "echo ok" in text:
            return MagicMock(returncode=0, stdout="ok", stderr="")
        if "stat -c" in text:
            return MagicMock(returncode=0, stdout="700 root:root", stderr="")
        return MagicMock(returncode=0, stdout="", stderr="")

    mock_run.side_effect = fake_run
    r = run_doctor(profile_file, check_target_host=True)
    for name in ("target_ping", "target_ssh", "target_root_perm", "target_dir"):
        item = next(i for i in r.items if i.name == name)
        assert item.status == "ok", f"{name} failed: {item.message}"


@patch("subprocess.run")
def test_target_checks_bad_root_perm(mock_run, profile_file):
    mock_run.side_effect = [
        MagicMock(returncode=0, stdout="", stderr=""),                  # ping
        MagicMock(returncode=0, stdout="ok", stderr=""),                # ssh
        MagicMock(returncode=0, stdout="775 1001:spi", stderr=""),      # bad perms
        MagicMock(returncode=0, stdout="", stderr=""),                  # dir
    ]
    r = run_doctor(profile_file, check_target_host=True)
    perm = next(i for i in r.items if i.name == "target_root_perm")
    assert perm.status == "warn"
    assert "chown root:root /root" in perm.message


@patch("subprocess.run")
def test_target_ssh_fail(mock_run, profile_file):
    mock_run.side_effect = [
        MagicMock(returncode=0, stdout="", stderr=""),                          # ping ok
        MagicMock(returncode=255, stdout="", stderr="Permission denied"),       # ssh fail
    ]
    r = run_doctor(profile_file, check_target_host=True)
    ssh_item = next(i for i in r.items if i.name == "target_ssh")
    assert ssh_item.status == "fail"
    assert "Permission denied" in ssh_item.message or "prompted" in ssh_item.message
