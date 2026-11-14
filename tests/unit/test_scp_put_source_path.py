"""P0-9：policy.check 缺 source_path 校验。

改前：check() 只对 ctx.target_path 调 check_workspace，ctx.source_path 从未被检查；
      scp_put 甚至不构造 ActionContext，policy 层完全不参与。
改后：policy.check_workspace_read 校验 source_path；check() 对 source_path 也走 workspace 校验；
      scp_put 构造 ActionContext(source_path=...) 并调 policy.check。
"""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from aiflow.core import policy
from aiflow.tools import ssh


def _get_check_workspace_read():
    fn = getattr(policy, "check_workspace_read", None)
    if fn is None:
        pytest.fail("policy.check_workspace_read 未实现（P0-9 待修）")
    return fn


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "kernel").mkdir()
    (tmp_path / "secret.txt").write_text("secret")
    (tmp_path / "ok.txt").write_text("ok")
    return tmp_path


# ---------- 单元：check_workspace_read ----------

def test_outside_workspace_denied(repo):
    fn = _get_check_workspace_read()
    ws = policy.WorkspacePolicy(write_paths=[str(repo / "app")], readonly_paths=[])
    d = fn(str(repo / "secret.txt"), ws, fallback_root=repo)
    assert d is not None
    assert d.action == "deny", f"secret.txt 不在 write_paths，应 deny，实际 {d.action}"


def test_in_write_paths_allowed(repo):
    fn = _get_check_workspace_read()
    ws = policy.WorkspacePolicy(write_paths=[str(repo / "app")], readonly_paths=[])
    d = fn(str(repo / "app" / "main.c"), ws, fallback_root=repo)
    assert d is None, f"app/main.c 在 write_paths，应放行，实际 {d}"


def test_in_readonly_paths_allowed(repo):
    fn = _get_check_workspace_read()
    ws = policy.WorkspacePolicy(
        write_paths=[],
        readonly_paths=[str(repo / "kernel")],
    )
    d = fn(str(repo / "kernel" / "x.c"), ws, fallback_root=repo)
    assert d is None, f"kernel/x.c 在 readonly_paths，读操作应放行，实际 {d}"


def test_empty_workspace_falls_back_to_root(repo):
    fn = _get_check_workspace_read()
    ws = policy.WorkspacePolicy(write_paths=[], readonly_paths=[])
    d = fn(str(repo / "ok.txt"), ws, fallback_root=repo)
    assert d is None, f"空 workspace + 在 profile.root 内，应兜底放行，实际 {d}"


# ---------- 集成：scp_put 的 source_path 走 policy ----------

@pytest.fixture
def profile_file(repo):
    d = repo / ".aiflow"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text(
        "version: 1\n"
        "project:\n"
        "  name: rk3568-qt\n"
        "  type: linux-qt\n"
        f"  root: {repo}\n"
        "workspace:\n"
        '  write_paths: ["app"]\n'
        "deploy:\n"
        "  host: 192.168.31.172\n"
        "  user: root\n"
        "  target_dir: /opt/app\n"
    )
    return str(p)


def test_scp_put_source_outside_workspace_denied(profile_file, repo):
    """源文件在 profile.root 内但不在 write_paths，P0-9 应在 policy 层 deny。"""
    secret = repo / "secret.txt"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        r = ssh.scp_put(profile_file, str(secret), "/opt/app/secret.txt")
    assert not r.ok, "secret.txt 不在 write_paths，scp_put 应被 policy 层拒"
    assert r.errors[0].type == "workspace_denied", f"期望 workspace_denied，实际 {r.to_dict().get('errors')}"
    mock_run.assert_not_called()
