"""policy.py workspace 越界测试（N11 / D22 / §5.6）。"""
import pytest

from aiflow.core.policy import (
    ActionContext,
    WorkspacePolicy,
    check,
    check_workspace,
)


@pytest.fixture
def repo(tmp_path):
    """造一个假 repo：app/ tests/ 可写，kernel/ third_party/ 只读。"""
    (tmp_path / "app").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "kernel").mkdir()
    (tmp_path / "third_party").mkdir()
    return tmp_path


@pytest.fixture
def ws(repo):
    return WorkspacePolicy(
        write_paths=[str(repo / "app"), str(repo / "tests")],
        readonly_paths=[str(repo / "kernel"), str(repo / "third_party")],
        allow_modify_outside_write_paths=False,
    )


# ---------------------------------------------------------------------------
# 直接对 check_workspace 单测
# ---------------------------------------------------------------------------

def test_inside_write_paths_returns_none(repo, ws):
    assert check_workspace(str(repo / "app" / "main.py"), ws) is None


def test_outside_write_paths_denies(repo, ws):
    d = check_workspace(str(repo / "README.md"), ws)
    assert d is not None
    assert d.action == "deny"
    assert "outside write_paths" in d.reason


def test_readonly_path_denies_even_if_also_write(repo):
    # 故意把 kernel 同时放进 write 和 readonly，readonly 应胜出
    ws = WorkspacePolicy(
        write_paths=[str(repo / "kernel")],
        readonly_paths=[str(repo / "kernel")],
        allow_modify_outside_write_paths=False,
    )
    d = check_workspace(str(repo / "kernel" / "x.c"), ws)
    assert d is not None
    assert d.action == "deny"
    assert "read-only" in d.reason


def test_outside_with_override_returns_ask(repo):
    ws = WorkspacePolicy(
        write_paths=[str(repo / "app")],
        readonly_paths=[],
        allow_modify_outside_write_paths=True,
    )
    d = check_workspace(str(repo / "kernel" / "x.c"), ws)
    assert d is not None
    assert d.action == "ask"
    assert d.mode == "always_ask"
    assert "override allowed" in d.reason


def test_resolve_handles_relative(repo, ws, monkeypatch):
    # 用相对路径配置也应正确 resolve
    monkeypatch.chdir(repo)
    ws_rel = WorkspacePolicy(
        write_paths=["app"],
        readonly_paths=["kernel"],
        allow_modify_outside_write_paths=False,
    )
    assert check_workspace("app/main.py", ws_rel) is None
    d = check_workspace("kernel/x.c", ws_rel)
    assert d is not None
    assert d.action == "deny"


# ---------------------------------------------------------------------------
# 通过 check() 端到端
# ---------------------------------------------------------------------------

def test_check_allow_when_inside(repo, ws):
    d = check(ActionContext(
        action="apply_patch",
        target_path=str(repo / "app" / "main.py"),
        workspace=ws,
    ))
    # apply_patch 是未知动作，默认 ask；workspace 不越界，所以走到默认档
    assert d.action == "ask"


def test_check_denied_when_outside(repo, ws):
    d = check(ActionContext(
        action="apply_patch",
        target_path=str(repo / "kernel" / "x.c"),
        workspace=ws,
    ))
    assert d.action == "deny"
    assert "read-only" in d.reason


def test_check_denied_outside_write_not_in_readonly(repo, ws):
    d = check(ActionContext(
        action="apply_patch",
        target_path=str(repo / "notes.txt"),  # 既不在 write 也不在 readonly
        workspace=ws,
    ))
    assert d.action == "deny"
    assert "outside write_paths" in d.reason


def test_check_no_workspace_skips_workspace_check():
    # 没有 workspace 就不做越界检查（ping 场景）
    d = check(ActionContext(action="ping"))
    assert d.action == "allow"


def test_check_empty_write_paths_denies_everything(repo):
    ws = WorkspacePolicy(write_paths=[], readonly_paths=[], allow_modify_outside_write_paths=False)
    d = check(ActionContext(
        action="apply_patch",
        target_path=str(repo / "any.txt"),
        workspace=ws,
    ))
    assert d.action == "deny"
