"""host.py 单测：LocalHost 真跑、SshHost argv 构造、get_host 派发、WinHost 兼容。"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.host import Host, LocalHost, SshHost, WinHost, get_host


# ---------------------------------------------------------------------------
# LocalHost
# ---------------------------------------------------------------------------

def test_localhost_run_echo():
    r = LocalHost().run([sys.executable, "-c", "print('hello')"])
    assert r.ok
    assert r.data["stdout"].strip() == "hello"
    assert r.data["exit_code"] == 0


def test_localhost_run_nonzero_exit():
    r = LocalHost().run([sys.executable, "-c", "raise SystemExit(3)"])
    assert not r.ok
    assert r.exit_code == 3


def test_localhost_run_missing_command():
    r = LocalHost().run(["definitely-not-a-real-command-xyz"])
    assert not r.ok
    assert r.errors[0].type == "env"


def test_localhost_run_timeout():
    r = LocalHost().run(
        [sys.executable, "-c", "import time; time.sleep(0.8)"], timeout=0.3,
    )
    assert not r.ok
    assert r.errors[0].type == "timeout"


def test_localhost_run_with_env():
    env = os.environ.copy()
    env["FOO"] = "bar"
    r = LocalHost().run(
        [sys.executable, "-c", "import os; print(os.environ.get('FOO', ''))"],
        env=env,
    )
    assert r.ok
    assert r.data["stdout"].strip() == "bar"


def test_localhost_run_with_cwd(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("data")
    r = LocalHost().run(
        [sys.executable, "-c", "import os; print(os.listdir('.'))"],
        cwd=str(tmp_path),
    )
    assert r.ok
    assert "x.txt" in r.data["stdout"]


def test_localhost_put_get(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("hello")
    dst = tmp_path / "b.txt"
    r = LocalHost().put(str(src), str(dst))
    assert r.ok
    assert dst.read_text() == "hello"

    back = tmp_path / "c.txt"
    r2 = LocalHost().get(str(dst), str(back))
    assert r2.ok
    assert back.read_text() == "hello"


# ---------------------------------------------------------------------------
# SshHost：构造 argv 的逻辑（不真连 ssh）
# ---------------------------------------------------------------------------

def test_sshhost_target_format():
    assert SshHost(host="1.2.3.4", user="root")._target() == "root@1.2.3.4"
    assert SshHost(host="1.2.3.4", user="")._target() == "1.2.3.4"


@patch("aiflow.core.host._run_result")
def test_sshhost_run_constructs_command(mock_run):
    from aiflow.core.result import make_success
    mock_run.return_value = make_success("host.run", data={"stdout": "", "stderr": "", "exit_code": 0})

    h = SshHost(host="1.2.3.4", user="root", port=2222)
    h.run(["ls", "-la"], cwd="/opt/app", env={"FOO": "bar"})

    args, kwargs = mock_run.call_args
    full_argv = args[0]
    # 有 ssh + BatchMode + port + root@host
    assert full_argv[0] == "ssh"
    assert "BatchMode=yes" in full_argv
    assert "2222" in full_argv
    assert "root@1.2.3.4" in full_argv
    # 最后一个参数是合并好的远端命令
    remote = full_argv[-1]
    assert "cd /opt/app" in remote
    assert "FOO=bar" in remote
    assert "ls -la" in remote


@patch("aiflow.core.host._run_result")
def test_sshhost_put_constructs_scp(mock_run):
    from aiflow.core.result import make_success
    mock_run.return_value = make_success("host.run")

    SshHost(host="1.2.3.4", user="root").put("/local/x", "/remote/y")
    args, _ = mock_run.call_args
    full = args[0]
    assert full[0] == "scp"
    assert "/local/x" in full
    assert "root@1.2.3.4:/remote/y" in full


@patch("aiflow.core.host._run_result")
def test_sshhost_get_constructs_scp(mock_run):
    from aiflow.core.result import make_success
    mock_run.return_value = make_success("host.run")

    SshHost(host="1.2.3.4", user="root").get("/remote/y", "/local/x")
    args, _ = mock_run.call_args
    full = args[0]
    assert "root@1.2.3.4:/remote/y" in full
    assert "/local/x" in full


# ---------------------------------------------------------------------------
# WinHost（在 Linux 上按 LocalHost 跑，阶段 7 Windows 上按 cmd 跑）
# ---------------------------------------------------------------------------

def test_winhost_runs_locally_on_linux():
    r = WinHost().run(["echo", "hi"])
    assert r.ok
    assert r.data["stdout"].strip() == "hi"


# ---------------------------------------------------------------------------
# get_host 派发
# ---------------------------------------------------------------------------

def test_get_host_none_returns_local():
    assert isinstance(get_host(None), LocalHost)


def test_get_host_from_dict_no_deploy():
    assert isinstance(get_host({"project": {"name": "x"}}), LocalHost)


def test_get_host_from_dict_local():
    cfg = {"deploy": {"adapter": "ssh", "host": "", "user": "", "target_dir": "/tmp"}}
    assert isinstance(get_host(cfg), LocalHost)


def test_get_host_from_dict_ssh():
    cfg = {"deploy": {"adapter": "ssh", "host": "1.2.3.4", "user": "root"}}
    h = get_host(cfg)
    assert isinstance(h, SshHost)
    assert h.host == "1.2.3.4"
    assert h.user == "root"
    assert h.port == 22


def test_get_host_from_dict_ssh_with_port():
    cfg = {"deploy": {"adapter": "ssh", "host": "1.2.3.4", "user": "u", "port": 2222}}
    h = get_host(cfg)
    assert h.port == 2222


def test_get_host_from_profile_object(tmp_path):
    """用真实 Profile 对象验证。"""
    from aiflow.core.profile import load_profile

    profile_dir = tmp_path / ".aiflow"
    profile_dir.mkdir()
    p = profile_dir / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: host-test
  root: ..
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  target_dir: /opt/app
""")
    prof = load_profile(p)
    h = get_host(prof)
    assert isinstance(h, SshHost)
    assert h.host == "192.168.31.172"
    assert h.user == "root"


# ---------------------------------------------------------------------------
# 抽象完整性
# ---------------------------------------------------------------------------

def test_all_hosts_are_host():
    assert isinstance(LocalHost(), Host)
    assert isinstance(SshHost(host="x", user="y"), Host)
    assert isinstance(WinHost(), Host)


def test_host_abc_cannot_instantiate():
    with pytest.raises(TypeError):
        Host()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# 阶段 7：get_host → WinHost 派发
# ---------------------------------------------------------------------------

def test_get_host_win_adapter_no_host():
    cfg = {"deploy": {"adapter": "win"}}
    assert isinstance(get_host(cfg), WinHost)


def test_get_host_win_adapter_with_host():
    """adapter=win 优先于 host_val，不被 SshHost 抢走。"""
    cfg = {"deploy": {"adapter": "win", "host": "1.2.3.4"}}
    assert isinstance(get_host(cfg), WinHost)


def test_get_host_win_from_profile_object(tmp_path):
    from aiflow.core.profile import load_profile

    profile_dir = tmp_path / ".aiflow"
    profile_dir.mkdir()
    p = profile_dir / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: win-test
  root: ..
deploy:
  adapter: win
  target_dir: C:/app
""")
    prof = load_profile(p)
    assert isinstance(get_host(prof), WinHost)
