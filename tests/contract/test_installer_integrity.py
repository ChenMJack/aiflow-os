"""安装器完整性检查。"""
from __future__ import annotations

from pathlib import Path

from aiflow.tools.installer_integrity import check_integrity, repair_integrity, tool_root


def _pkg(tmp_path: Path) -> Path:
    root = tmp_path / "pkg"
    (root / "aiflow").mkdir(parents=True)
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8",
    )
    return root


def test_integrity_ok_for_minimal_package(tmp_path):
    root = _pkg(tmp_path)
    r = check_integrity(root)
    assert r["ok"] is True
    assert r["version"] == "0.1.0"
    assert r["kind"] in {"directory", "git-repo"}
    assert all(c["ok"] for c in r["checks"])


def test_integrity_reports_missing_skills(tmp_path):
    root = _pkg(tmp_path)
    (root / "cc_skills" / "manifest.yaml").unlink()
    r = check_integrity(root)
    assert r["ok"] is False
    assert any(c["name"] == "cc-skills-manifest" and not c["ok"] for c in r["checks"])
    assert r["missing"]


def test_tool_root_finds_package_marker(tmp_path):
    root = _pkg(tmp_path)
    assert tool_root(root / "aiflow" / "x.py") == root


def test_repair_restores_missing_tracked_file(tmp_path):
    import shutil
    import subprocess

    import pytest

    if not shutil.which("git"):
        pytest.skip("git not installed")
    root = _pkg(tmp_path)
    (root / "aiflow" / "x.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)

    (root / "aiflow" / "x.py").unlink()
    broken = check_integrity(root)
    assert not broken["ok"]
    assert "aiflow/x.py" in broken["missing_files"]
    assert broken["can_online_repair"] is True

    repaired = repair_integrity(root)
    assert repaired["ok"], repaired
    assert repaired["repaired"] is True
    assert (root / "aiflow" / "x.py").read_text(encoding="utf-8") == "VALUE = 1\n"


def test_repair_fixes_stale_remote_head(tmp_path):
    """origin/HEAD 指向不存在的 origin/master 时，fsck 报错；在线修复应改指 origin/main。"""
    import shutil
    import subprocess

    import pytest

    if not shutil.which("git"):
        pytest.skip("git not installed")
    root = _pkg(tmp_path)
    (root / "aiflow" / "x.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True,
    ).stdout.strip()
    subprocess.run(["git", "update-ref", "refs/remotes/origin/main", sha], cwd=root, check=True)
    subprocess.run(
        ["git", "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master"],
        cwd=root, check=True,
    )

    broken = check_integrity(root)
    assert broken["ok"] is False
    assert any(c["name"] == "git-fsck" and not c["ok"] for c in broken["checks"])

    repaired = repair_integrity(root)
    assert repaired["ok"] is True, repaired
    assert repaired["repaired"] is True
    assert any("origin/HEAD" in action for action in repaired["actions"])
    head = subprocess.run(
        ["git", "symbolic-ref", "refs/remotes/origin/HEAD"],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert head == "refs/remotes/origin/main"


def test_integrity_green_runtime_layout(tmp_path):
    root = tmp_path / "runtime"
    (root / "app" / "aiflow").mkdir(parents=True)
    (root / "app" / "cc_skills").mkdir()
    (root / "app" / "cc_skills" / "manifest.yaml").write_text("version: 1\nskills: []\n", encoding="utf-8")
    (root / "RUNTIME.json").write_text('{"aiflow_version": "0.1.0"}', encoding="utf-8")
    r = check_integrity(root)
    assert r["ok"] is True, r
    assert r["kind"] == "runtime"
    assert r["version"] == "0.1.0"
