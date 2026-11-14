"""T-1.1 + T-1.5：init 后项目目录零污染，.gitignore 不被修改。

设计：
  - 用真实 subprocess 调 aiflow init（与 test_ping_cli_mcp.py 风格一致）
  - tmp_path 建临时 git 仓库，先 commit 一个 .gitignore 让 baseline 干净
  - 断言 init 后 .gitignore 内容/mtime 未变（T-1.5）
  - 断言 init 后 git status --porcelain 为空（T-1.1）
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _run_init(cwd: Path) -> subprocess.CompletedProcess[str]:
    exe = shutil.which("aiflow")
    if exe:
        cmd = [exe, "init", "."]
    else:
        cmd = [sys.executable, "-m", "aiflow.cli", "init", "."]
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=30)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, timeout=10
    )


def _setup_git_proj(proj: Path, gitignore_content: str) -> None:
    proj.mkdir()
    (proj / ".gitignore").write_text(gitignore_content, encoding="utf-8")
    _git(proj, "init")
    _git(proj, "add", ".gitignore")
    _git(proj, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "init")


def test_init_does_not_modify_gitignore(tmp_path):
    """T-1.5：init 不改用户已有的 .gitignore。"""
    proj = tmp_path / "proj"
    original = "*.pyc\n__pycache__/\n"
    _setup_git_proj(proj, original)

    before = (proj / ".gitignore").read_text(encoding="utf-8")
    before_mtime = (proj / ".gitignore").stat().st_mtime_ns

    cp = _run_init(proj)
    assert cp.returncode == 0, f"init failed: {cp.stderr}"

    after = (proj / ".gitignore").read_text(encoding="utf-8")
    after_mtime = (proj / ".gitignore").stat().st_mtime_ns
    assert after == before, f".gitignore 被修改: before={before!r} after={after!r}"
    assert after_mtime == before_mtime, ".gitignore mtime 变了"


def test_init_leaves_git_status_clean(tmp_path):
    """T-1.1：init 后 git status --porcelain 为空。"""
    proj = tmp_path / "proj"
    _setup_git_proj(proj, "*.pyc\n")

    cp = _run_init(proj)
    assert cp.returncode == 0, f"init failed: {cp.stderr}"

    status = _git(proj, "status", "--porcelain")
    assert status.stdout.strip() == "", f"init 污染了项目目录: {status.stdout!r}"
