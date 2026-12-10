"""git.py 单测：造真实 repo，测 status / diff / commit / push / 冲突策略。"""
import subprocess
from pathlib import Path

import pytest

from aiflow.core.policy import make_policy_store
from aiflow.tools import git


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _git_out(cwd, *args) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


@pytest.fixture
def real_repo(tmp_path):
    root = tmp_path / "myrepo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "master")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")

    (root / "app").mkdir()
    (root / "app" / "main.c").write_text("int main(){return 0;}")
    (root / "kernel").mkdir()
    (root / "kernel" / "x.c").write_text("kernel code")
    (root / "README.md").write_text("# repo\n")

    profile_dir = root / ".aiflow"
    profile_dir.mkdir()
    p = profile_dir / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: git-test
  root: ..
workspace:
  vcs: git
  write_paths:
    - app/
  readonly_paths:
    - kernel/
  allow_modify_outside_write_paths: false
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    (root / ".gitignore").write_text(".aiflow/artifacts/\n.aiflow/cache/\n")

    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "init")
    return str(p), root


@pytest.fixture
def review_repo(real_repo):
    """在 real_repo 基础上加 git.push_mode: review。"""
    p, root = real_repo
    profile_path = Path(p)
    text = profile_path.read_text()
    if "git:" not in text:
        text += "\ngit:\n  push_mode: review\n"
    profile_path.write_text(text)
    _git(root, "add", ".aiflow/profile.yaml")
    _git(root, "commit", "-q", "-m", "set push_mode review")
    return p, root


def test_git_status_clean(real_repo):
    prof, root = real_repo
    r = git.git_status(prof)
    assert r.ok
    assert r.data["dirty"] is False
    assert r.data["count"] == 0


def test_git_status_dirty(real_repo):
    prof, root = real_repo
    (root / "app" / "main.c").write_text("int main(){return 1;}")
    r = git.git_status(prof)
    assert r.ok
    assert r.data["dirty"] is True
    assert any("main.c" in f for f in r.data["files"])


def test_git_diff(real_repo):
    prof, root = real_repo
    (root / "app" / "main.c").write_text("int main(){return 1;}")
    r = git.git_diff(prof)
    assert r.ok
    assert "return 1" in r.data["diff"]


def test_git_commit_inside_write_paths(real_repo):
    prof, root = real_repo
    make_policy_store(root).set_rule("git_commit", "allow", "project")
    (root / "app" / "new.c").write_text("new file")
    _git(root, "add", "app/new.c")
    r = git.git_commit(prof, "add new.c")
    assert r.ok


def test_git_commit_first_time_requires_confirmation(real_repo):
    """默认 ask_once_then_allow：首次 commit 必须阻断，不能静默执行。"""
    prof, root = real_repo
    before = _git_out(root, "rev-list", "--count", "HEAD")
    (root / "app" / "new.c").write_text("new file")
    _git(root, "add", "app/new.c")
    r = git.git_commit(prof, "add new.c")
    assert not r.ok
    assert r.status.value == "denied"
    assert "policy set git_commit" in r.errors[0].message
    assert _git_out(root, "rev-list", "--count", "HEAD") == before


def test_git_commit_empty_write_paths_denied(real_repo):
    """空 workspace.write_paths 不能跳过越界检查。"""
    _, root = real_repo
    profile = root / ".aiflow" / "profile-empty.yaml"
    profile.write_text(
        "version: 1\nproject:\n  name: git-test\n  root: ..\n"
        "workspace:\n  vcs: git\n  write_paths: []\n"
        "  readonly_paths: []\n  allow_modify_outside_write_paths: false\n",
        encoding="utf-8",
    )
    (root / "app" / "new.c").write_text("new file")
    _git(root, "add", "app/new.c")
    r = git.git_commit(str(profile), "add new.c")
    assert not r.ok
    assert r.status.value == "denied"
    assert r.errors[0].type == "workspace_denied"


def test_git_push_default_always_ask_denied(real_repo):
    """默认 git_push=always_ask：必须阻断，不能直接推送。"""
    prof, _ = real_repo
    r = git.git_push(prof, branch="feature/x")
    assert not r.ok
    assert r.status.value == "denied"
    assert "policy set git_push" in r.errors[0].message


def test_git_commit_outside_write_paths_denied_no_files(real_repo):
    prof, root = real_repo
    (root / "kernel" / "y.c").write_text("bad")
    _git(root, "add", "kernel/y.c")
    r = git.git_commit(prof, "try to commit kernel")
    assert not r.ok
    assert r.status.value == "denied"
    assert r.errors[0].type == "workspace_denied"


def test_git_commit_outside_write_paths_denied_explicit_files(real_repo):
    prof, root = real_repo
    (root / "kernel" / "y.c").write_text("bad")
    _git(root, "add", "kernel/y.c")
    r = git.git_commit(prof, "try to commit kernel", files=["kernel/y.c"])
    assert not r.ok
    assert r.status.value == "denied"
    assert r.errors[0].type == "workspace_denied"


def test_git_push_force_denied(real_repo):
    prof, _ = real_repo
    r = git.git_push(prof, force=True)
    assert not r.ok
    assert r.status.value == "denied"
    assert "force" in r.errors[0].message


def test_git_push_protected_branch_denied(real_repo):
    prof, _ = real_repo
    r = git.git_push(prof, branch="master")
    assert not r.ok
    assert "protected" in r.errors[0].message


def test_git_push_review_mode_not_implemented(review_repo):
    """push_mode: review 应返回 not_implemented，不崩溃。"""
    prof, _ = review_repo
    r = git.git_push(prof, branch="feature/x")
    assert not r.ok
    assert r.status.value == "not_implemented"
    assert "stage 8" in r.errors[0].message


def test_git_apply_strategy_unknown(real_repo):
    prof, _ = real_repo
    r = git.git_apply_strategy(prof, "app/main.c", "bogus")
    assert not r.ok


def test_git_apply_strategy_outside_write_paths(real_repo):
    prof, _ = real_repo
    r = git.git_apply_strategy(prof, "kernel/x.c", "ours")
    assert not r.ok
    assert r.errors[0].type == "workspace_denied"


def test_git_list_conflicts_none(real_repo):
    prof, _ = real_repo
    r = git.git_list_conflicts(prof)
    assert r.ok
    assert r.data["conflict_count"] == 0


def test_git_apply_strategy_ours(real_repo):
    prof, root = real_repo
    _git(root, "checkout", "-q", "-b", "feature")
    (root / "app" / "main.c").write_text("int main(){return 100;}")
    _git(root, "commit", "-qam", "feature change")
    _git(root, "checkout", "-q", "master")
    (root / "app" / "main.c").write_text("int main(){return 200;}")
    _git(root, "commit", "-qam", "master change")
    subprocess.run(["git", "merge", "feature"], cwd=root, capture_output=True, text=True)

    r = git.git_list_conflicts(prof)
    assert r.ok
    assert "app/main.c" in r.data["files"]

    r2 = git.git_apply_strategy(prof, "app/main.c", "ours")
    assert r2.ok, f"got {r2.to_dict()}"
    content = (root / "app" / "main.c").read_text()
    assert "return 200" in content
    backup_files = list(Path(r2.data["backup_dir"]).iterdir())
    assert len(backup_files) == 1
