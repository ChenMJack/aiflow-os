"""policy.py 三档 + 作用域 + 持久化单测。"""
from pathlib import Path

import pytest
import yaml

from aiflow.core import policy
from aiflow.core.policy import (
    ActionContext,
    PolicyStore,
    check,
    make_policy_store,
)


@pytest.fixture(autouse=True)
def _isolate_workspaces(tmp_path, monkeypatch):
    """P0-12 后 default_project_policy_path 走工具侧 WORKSPACES_DIR，测试需隔离。"""
    from aiflow.core import paths
    monkeypatch.setattr(paths, "WORKSPACES_DIR", tmp_path / "workspaces")


@pytest.fixture
def store(tmp_path):
    gp = tmp_path / "global" / "policy.global.yaml"
    pp = policy.default_project_policy_path(tmp_path / "proj")
    return PolicyStore(gp, pp)


# ---------------------------------------------------------------------------
# PolicyStore 基础行为
# ---------------------------------------------------------------------------

def test_default_mode_no_rules(store):
    mode, approved, source = store.effective_mode("deploy")
    assert mode == "ask_once_then_allow"
    assert approved is False
    assert source == "default"


def test_set_and_get_project_rule(store):
    store.set_rule("deploy", "allow", "project")
    mode, approved, source = store.effective_mode("deploy")
    assert mode == "allow"
    assert source == "project"


def test_set_global_rule(store):
    store.set_rule("deploy", "deny", "global")
    mode, approved, source = store.effective_mode("deploy")
    assert mode == "deny"
    assert source == "global"


def test_project_overrides_global(store):
    store.set_rule("deploy", "deny", "global")
    store.set_rule("deploy", "allow", "project")
    mode, _, source = store.effective_mode("deploy")
    assert mode == "allow"
    assert source == "project"


def test_invalid_mode_raises(store):
    with pytest.raises(ValueError, match="invalid mode"):
        store.set_rule("deploy", "bogus", "project")


def test_invalid_scope_raises(store):
    with pytest.raises(ValueError, match="invalid scope"):
        store.set_rule("deploy", "allow", "bogus")


def test_mark_approved(store):
    store.set_rule("deploy", "ask_once_then_allow", "project")
    assert store.mark_approved("deploy", "project") is True
    mode, approved, source = store.effective_mode("deploy")
    assert approved is True


def test_mark_approved_missing(store):
    assert store.mark_approved("nonexistent", "project") is False


def test_revoke_project(store):
    store.set_rule("deploy", "allow", "project")
    assert store.revoke("deploy", "project") is True
    mode, _, source = store.effective_mode("deploy")
    assert source == "default"


def test_revoke_missing(store):
    assert store.revoke("deploy", "project") is False


# ---------------------------------------------------------------------------
# 持久化
# ---------------------------------------------------------------------------

def test_persistence_project(tmp_path):
    gp = tmp_path / "g.yaml"
    pp = tmp_path / "p" / "policy.yaml"
    s1 = PolicyStore(gp, pp)
    s1.set_rule("deploy", "allow", "project")

    # 重新加载
    s2 = PolicyStore(gp, pp)
    mode, _, source = s2.effective_mode("deploy")
    assert mode == "allow"
    assert source == "project"


def test_persistence_global(tmp_path):
    gp = tmp_path / "g.yaml"
    s1 = PolicyStore(gp, None)
    s1.set_rule("deploy", "deny", "global")
    s2 = PolicyStore(gp, None)
    assert s2.effective_mode("deploy")[0] == "deny"


def test_yaml_structure(tmp_path):
    gp = tmp_path / "g.yaml"
    store = PolicyStore(gp, None)
    store.set_rule("deploy", "allow", "global")
    data = yaml.safe_load(gp.read_text())
    assert data["version"] == 1
    assert data["rules"]["deploy"]["mode"] == "allow"
    assert data["rules"]["deploy"]["approved"] is False


def test_approved_persists(tmp_path):
    gp = tmp_path / "g.yaml"
    s1 = PolicyStore(gp, None)
    s1.set_rule("deploy", "ask_once_then_allow", "global")
    s1.mark_approved("deploy", "global")
    s2 = PolicyStore(gp, None)
    _, approved, _ = s2.effective_mode("deploy")
    assert approved is True


def test_show(store):
    store.set_rule("deploy", "allow", "project")
    store.set_rule("build", "deny", "global")
    d = store.show()
    assert d["project_rules"]["deploy"]["mode"] == "allow"
    assert d["global_rules"]["build"]["mode"] == "deny"


def test_bad_yaml_does_not_crash(tmp_path):
    gp = tmp_path / "g.yaml"
    gp.write_text("this is: [not valid yaml")
    store = PolicyStore(gp, None)  # 不抛
    assert store.effective_mode("deploy")[0] == "ask_once_then_allow"


# ---------------------------------------------------------------------------
# check() 三档 + 硬编码底线
# ---------------------------------------------------------------------------

def test_check_ask_once_not_approved(store, tmp_path):
    gp = store.global_path
    s = store
    s.set_rule("deploy", "ask_once_then_allow", "project")
    # 用 ctx.project_root 触发三档
    ctx = ActionContext(
        action="deploy",
        project_root=tmp_path,
    )
    # 因为项目 policy 还没 approved
    d = check(ctx)
    assert d.action == "ask"
    assert d.mode == "ask_once_then_allow"


def test_check_ask_once_after_approval(tmp_path):
    proj = tmp_path
    pp = policy.default_project_policy_path(proj)
    gp = tmp_path / "global.yaml"
    s = PolicyStore(gp, pp)
    s.set_rule("deploy", "ask_once_then_allow", "project")
    s.mark_approved("deploy", "project")

    d = check(ActionContext(action="deploy", project_root=proj))
    assert d.action == "allow"
    assert "approved" in d.reason


def test_check_always_ask(tmp_path):
    pp = policy.default_project_policy_path(tmp_path)
    gp = tmp_path / "global.yaml"
    s = PolicyStore(gp, pp)
    s.set_rule("git_push", "always_ask", "project")

    d = check(ActionContext(
        action="git_push",
        target_branch="feature/x",
        project_root=tmp_path,
    ))
    assert d.action == "ask"
    assert d.mode == "always_ask"


def test_check_allow(tmp_path):
    pp = policy.default_project_policy_path(tmp_path)
    s = PolicyStore(tmp_path / "g.yaml", pp)
    s.set_rule("build", "allow", "project")

    d = check(ActionContext(action="build", project_root=tmp_path))
    assert d.action == "allow"


def test_check_deny(tmp_path):
    pp = policy.default_project_policy_path(tmp_path)
    s = PolicyStore(tmp_path / "g.yaml", pp)
    s.set_rule("git_push", "deny", "project")

    d = check(ActionContext(
        action="git_push",
        target_branch="feature/x",
        project_root=tmp_path,
    ))
    assert d.action == "deny"


def test_hardcoded_force_push_wins_over_allow(tmp_path):
    """policy.yaml 写了 allow，force push 依然被硬编码底线 deny。"""
    pp = policy.default_project_policy_path(tmp_path)
    s = PolicyStore(tmp_path / "g.yaml", pp)
    s.set_rule("git_push", "allow", "project")

    d = check(ActionContext(
        action="git_push",
        command="git push --force origin feature/x",
        target_branch="feature/x",
        project_root=tmp_path,
    ))
    assert d.action == "deny"
    assert "force" in d.reason


def test_hardcoded_protected_branch_wins(tmp_path):
    pp = policy.default_project_policy_path(tmp_path)
    s = PolicyStore(tmp_path / "g.yaml", pp)
    s.set_rule("git_push", "allow", "project")

    d = check(ActionContext(
        action="git_push",
        target_branch="main",
        project_root=tmp_path,
    ))
    assert d.action == "deny"
    assert "protected" in d.reason


def test_no_project_root_uses_defaults():
    """project_root=None 时走默认档（向后兼容）。"""
    d = check(ActionContext(action="ping"))
    assert d.action == "allow"

    d = check(ActionContext(action="deploy"))
    assert d.action == "ask"


def test_make_policy_store_no_project():
    s = make_policy_store(None)
    assert s.global_path is not None
    assert s.project_path is None
