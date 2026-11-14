"""P0-12：default_project_policy_path 无痕化。

改前：default_project_policy_path 返回 project_root / ".aiflow" / "policy.yaml"，
      aiflow policy set/approve --scope project 会在用户项目目录建 .aiflow/，
      直接违背无痕原则（README §6.2 说项目级 policy 应在工具侧 data/workspaces/）。
改后：返回工具侧路径（复用 paths 的 workspace 目录规则），不在 project_root 下。
"""
from pathlib import Path

import pytest

from aiflow.core import policy


@pytest.fixture
def project_root(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "src").mkdir()
    (proj / "src" / "main.c").write_text("int main(){}")
    return proj


def test_project_policy_path_not_under_project_root(project_root):
    """项目级 policy 路径不能落在 project_root 下。"""
    path = policy.default_project_policy_path(project_root)
    assert not Path(path).resolve().is_relative_to(project_root.resolve()), (
        f"项目级 policy 路径在 project_root 下，违背无痕: {path}"
    )


def test_project_policy_path_not_dot_aiflow(project_root):
    """项目级 policy 路径不能是 project_root/.aiflow/policy.yaml。"""
    path = Path(policy.default_project_policy_path(project_root)).resolve()
    legacy = (project_root / ".aiflow" / "policy.yaml").resolve()
    assert path != legacy, f"项目级 policy 仍是旧路径 .aiflow/policy.yaml: {path}"


def test_set_project_rule_does_not_create_dot_aiflow(project_root):
    """aiflow policy set --scope project 后，project_root 下不能新增 .aiflow/。"""
    store = policy.make_policy_store(project_root)
    store.set_rule("ssh_run", "always_ask", "project")
    assert not (project_root / ".aiflow").exists(), (
        "set_rule(scope=project) 在项目目录建了 .aiflow/，违背无痕"
    )


def test_global_policy_path_unchanged():
    """全局 policy 路径保持 ~/.aiflow/policy.global.yaml（不在项目目录，无痕）。"""
    gp = policy.default_global_policy_path()
    assert gp == Path.home() / ".aiflow" / "policy.global.yaml"
