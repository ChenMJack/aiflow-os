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

import hashlib
import json
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "bundle_core.sh"

pytestmark = [pytest.mark.slow, pytest.mark.skipif(
    shutil.which("bash") is None, reason="bundle_core.sh requires bash"
)]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_sha256sums(root: Path) -> None:
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert _sha256(root / name) == digest, name


def _check_sidecar(archive: Path) -> None:
    sidecar = archive.with_name(archive.name + ".sha256")
    digest, name = sidecar.read_text(encoding="utf-8").split()
    # Git Bash's sha256sum may emit "hash *file" (binary mode); accept both.
    assert name.lstrip("*") == archive.name
    assert _sha256(archive) == digest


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


def test_core_bundle_uses_pigz_when_available():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "pigz" in text
    assert "use-compress-program" in text


def test_core_bundle_layout_and_excludes(tmp_path):
    _need("git")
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
    with tarfile.open(archive) as tf:
        tf.extractall(extract)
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

    _check_sha256sums(root)
    _check_sidecar(archive)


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
    repo = tmp_path / "repo"
    _make_repo(repo)
    (repo / "new_module.py").write_text("x = 1\n", encoding="utf-8")

    r = _run(repo, tmp_path / "dist", "--allow-dirty")
    assert r.returncode == 0, r.stderr + r.stdout

    extract = tmp_path / "extract"
    extract.mkdir()
    archive = tmp_path / "dist" / "aiflow-0.1.0-core.tar.gz"
    with tarfile.open(archive) as tf:
        tf.extractall(extract)
    assert (extract / "aiflow-0.1.0" / "new_module.py").is_file()


def test_core_bundle_zip_format(tmp_path):
    _need("git")
    _need("zip")
    repo = tmp_path / "repo"
    _make_repo(repo)
    out = tmp_path / "dist"

    r = _run(repo, out, "--format", "zip")
    assert r.returncode == 0, r.stderr + r.stdout

    archive = out / "aiflow-0.1.0-core.zip"
    assert archive.is_file()
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
    assert "aiflow-0.1.0/VERSION" in names
    assert "data/secret.txt" not in names