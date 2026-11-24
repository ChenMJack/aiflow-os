"""C3：本体包（core bundle）布局与排除项契约。

位置：tests/contract/test_bundle_core.py —— 在临时 git 仓库中运行
scripts/bundle_core.sh，检查归档内容、元数据、SHA256 与脏工作区保护。
依赖：pytest、subprocess、tar/unzip、git。
被依赖：无。

契约：
  - 归档含 VERSION / BUNDLE.json / SHA256SUMS / 源码 / 安装卸载脚本；
  - 归档不含 data/、.venv/、dist/、wheels/*.whl、__pycache__、*.egg-info、.git/；
  - 默认拒绝脏工作区，--allow-dirty 放行；
  - SHA256SUMS 可校验，sidecar .sha256 可校验归档本身。
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "bundle_core.sh"


def _need(cmd: str) -> None:
    if shutil.which(cmd) is None:
        pytest.skip(f"{cmd} not available")


def _make_repo(root: Path) -> None:
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (root / "aiflow").mkdir()
    (root / "aiflow" / "__init__.py").write_text("", encoding="utf-8")
    (root / "cc_skills").mkdir()
    (root / "cc_skills" / "manifest.yaml").write_text("skills: []\n", encoding="utf-8")
    (root / "install.sh").write_text("#!/usr/bin/env bash\ntrue\n", encoding="utf-8")
    (root / "uninstall.sh").write_text("#!/usr/bin/env bash\ntrue\n", encoding="utf-8")
    (root / "wheels").mkdir()
    (root / "wheels" / ".gitkeep").write_text("", encoding="utf-8")
    # 必须被排除的内容：即使被 git 跟踪也不得进包
    (root / "wheels" / "leak.whl").write_text("leak", encoding="utf-8")
    (root / "data").mkdir()
    (root / "data" / "secret.txt").write_text("secret", encoding="utf-8")
    (root / ".venv").mkdir()
    (root / ".venv" / "tracked.txt").write_text("venv", encoding="utf-8")
    (root / "dist").mkdir()
    (root / "dist" / "tracked.txt").write_text("dist", encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "x.pyc").write_text("pyc", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)


def _run(root: Path, out: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "bash",
            str(SCRIPT),
            "--repo-root",
            str(root),
            "--out",
            str(out),
            *extra,
        ],
        capture_output=True,
        text=True,
    )


def test_core_bundle_layout_and_excludes(tmp_path):
    _need("git")
    _need("tar")
    repo = tmp_path / "repo"
    _make_repo(repo)
    out = tmp_path / "dist"

    r = _run(repo, out)
    assert r.returncode == 0, r.stderr + r.stdout

    archive = out / "aiflow-0.1.0-core.tar.gz"
    assert archive.is_file()
    assert (out / "aiflow-0.1.0-core.tar.gz.sha256").is_file()

    extract = tmp_path / "extract"
    extract.mkdir()
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(extract)], check=True)
    root = extract / "aiflow-0.1.0"

    assert (root / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"
    assert (root / "pyproject.toml").is_file()
    assert (root / "aiflow" / "__init__.py").is_file()
    assert (root / "cc_skills" / "manifest.yaml").is_file()
    assert (root / "install.sh").is_file()
    assert (root / "uninstall.sh").is_file()
    assert (root / "wheels" / ".gitkeep").is_file()

    meta = json.loads((root / "BUNDLE.json").read_text(encoding="utf-8"))
    assert meta["kind"] == "core"
    assert meta["version"] == "0.1.0"

    for leaked in (
        "data/secret.txt",
        ".venv/tracked.txt",
        "dist/tracked.txt",
        "wheels/leak.whl",
        "__pycache__/x.pyc",
    ):
        assert not (root / leaked).exists(), f"should be excluded: {leaked}"

    check = subprocess.run(
        ["sha256sum", "-c", "SHA256SUMS"], cwd=root, capture_output=True, text=True
    )
    assert check.returncode == 0, check.stdout + check.stderr
    sidecar = subprocess.run(
        ["sha256sum", "-c", archive.name + ".sha256"],
        cwd=out,
        capture_output=True,
        text=True,
    )
    assert sidecar.returncode == 0, sidecar.stdout + sidecar.stderr


def test_core_bundle_rejects_dirty_tree(tmp_path):
    _need("git")
    repo = tmp_path / "repo"
    _make_repo(repo)
    (repo / "untracked.txt").write_text("dirty", encoding="utf-8")

    r = _run(repo, tmp_path / "dist")

    assert r.returncode != 0
    assert "dirty" in (r.stdout + r.stderr).lower()


def test_core_bundle_allow_dirty_includes_untracked_source(tmp_path):
    _need("git")
    _need("tar")
    repo = tmp_path / "repo"
    _make_repo(repo)
    (repo / "new_module.py").write_text("x = 1\n", encoding="utf-8")

    r = _run(repo, tmp_path / "dist", "--allow-dirty")
    assert r.returncode == 0, r.stderr + r.stdout

    extract = tmp_path / "extract"
    extract.mkdir()
    archive = tmp_path / "dist" / "aiflow-0.1.0-core.tar.gz"
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(extract)], check=True)
    assert (extract / "aiflow-0.1.0" / "new_module.py").is_file()


def test_core_bundle_zip_format(tmp_path):
    _need("git")
    _need("unzip")
    repo = tmp_path / "repo"
    _make_repo(repo)
    out = tmp_path / "dist"

    r = _run(repo, out, "--format", "zip")
    assert r.returncode == 0, r.stderr + r.stdout

    archive = out / "aiflow-0.1.0-core.zip"
    assert archive.is_file()
    listing = subprocess.run(
        ["unzip", "-l", str(archive)], capture_output=True, text=True, check=True
    ).stdout
    assert "aiflow-0.1.0/VERSION" in listing
    assert "data/secret.txt" not in listing