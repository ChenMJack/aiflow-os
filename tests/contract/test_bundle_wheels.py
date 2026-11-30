"""C3：平台配件包（wheels bundle）命令映射与归档契约。

位置：tests/contract/test_bundle_wheels.py —— 用 --dry-run 检查目标平台参数，
用 --from-dir 检查归档/元数据/SHA256，不访问网络。
依赖：pytest、subprocess、tar。
被依赖：无。

契约：
  - linux 目标不带 --platform；windows 目标带 win_amd64 + pyver + cp + only-binary；
  - --with-rag 使用 .[rag] 并落到 wheels/rag/；
  - --from-dir 可打包既有 wheels，产物含 BUNDLE.json / MANIFEST.txt / SHA256SUMS；
  - 缺少 --from-dir 目录时明确失败。
"""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "bundle_wheels.sh"

BASH_MISSING = pytest.mark.skipif(
    shutil.which("bash") is None, reason="bundle_wheels.sh requires bash"
)


def _host_os() -> str:
    name = platform.system().lower()
    if name == "windows":
        return "windows"
    if name == "darwin":
        return "macos"
    return "linux"


# These plans assume a Linux host: linux targets, or cross-building to Windows.
LINUX_ONLY = pytest.mark.skipif(
    _host_os() != "linux", reason="requires a Linux host for linux/cross plans"
)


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


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    return root


def _run(root: Path, out: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), "--repo-root", str(root), "--out", str(out), *extra],
        capture_output=True,
        text=True,
    )


@BASH_MISSING
@LINUX_ONLY
def test_dry_run_linux_plan(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--os", "linux", "--python-version", "3.10",
             "--extras", "core,dev", "--dry-run")

    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "--no-index" not in out  # plan 阶段不是安装
    assert "pip download" in out
    assert ".[core,dev]" in out
    assert "--only-binary=:all:" in out
    assert "--platform" not in out
    assert "pip setuptools wheel" in out


@BASH_MISSING
@LINUX_ONLY
def test_dry_run_windows_plan_uses_cross_platform_flags(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--os", "windows", "--python-version", "3.10",
             "--extras", "core,dev", "--dry-run")

    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "--platform win_amd64" in out
    assert "--python-version 310" in out
    assert "--implementation cp" in out
    assert "--only-binary=:all:" in out


@BASH_MISSING
@pytest.mark.skipif(_host_os() != "windows", reason="requires a Windows host")
def test_dry_run_windows_native_plan_has_no_cross_flags(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--os", "windows", "--arch", "x86_64",
             "--python-version", "3.10", "--extras", "core,dev", "--dry-run")

    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "--platform" not in out
    assert ".[core,dev]" in out
    assert "aiflow-0.1.0-wheels-windows-x86_64-cp310.zip" in out


@BASH_MISSING
@LINUX_ONLY
def test_dry_run_with_rag_uses_rag_extras_and_dir(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--os", "linux", "--python-version", "3.10",
             "--extras", "core,dev", "--with-rag", "--dry-run")

    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert ".[core,dev]" in out
    assert ".[rag]" in out
    assert "wheels/rag" in out
    assert "kind=rag" in out
    assert "-rag.tar.gz" in out


@BASH_MISSING
@LINUX_ONLY
def test_cpu_torch_dry_run_uses_cpu_index_and_rag_cpu_suffix(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--os", "linux", "--python-version", "3.10",
             "--extras", "core,dev", "--with-rag", "--cpu-torch",
             "--torch-version", "2.14.1", "--dry-run")

    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "--extra-index-url https://download.pytorch.org/whl/cpu" in out
    assert "--constraint" in out
    assert "torch-cpu-constraints.txt" in out
    assert "-rag-cpu.tar.gz" in out
    assert "kind=rag" in out


@BASH_MISSING
@LINUX_ONLY
def test_from_dir_cpu_torch_metadata_and_suffix(tmp_path):
    root = _repo(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    (src / "core-1.0-py3-none-any.whl").write_bytes(b"core")
    rag_src = tmp_path / "rag"
    rag_src.mkdir()
    (rag_src / "torch-2.14.1+cpu-cp310-cp310-manylinux_2_28_x86_64.whl").write_bytes(b"torch")
    out = tmp_path / "dist"

    r = _run(root, out, "--os", "linux", "--python-version", "3.10",
             "--from-dir", str(src), "--rag-from-dir", str(rag_src),
             "--cpu-torch", "--torch-version", "2.14.1", "--no-verify")
    assert r.returncode == 0, r.stderr + r.stdout

    archive = out / "aiflow-0.1.0-wheels-linux-x86_64-cp310-rag-cpu.tar.gz"
    assert archive.is_file()
    extract = tmp_path / "extract"
    extract.mkdir()
    with tarfile.open(archive) as tf:
        tf.extractall(extract)
    wheels = extract / "wheels"
    meta = json.loads((wheels / "BUNDLE.json").read_text(encoding="utf-8"))
    assert meta["kind"] == "rag"
    assert meta["with_rag"] is True
    assert meta["cpu_torch"] is True
    assert (wheels / "rag" / "wheels" / "torch-2.14.1+cpu-cp310-cp310-manylinux_2_28_x86_64.whl").is_file()


@BASH_MISSING
def test_from_dir_builds_archive_with_metadata_and_sha(tmp_path):
    root = _repo(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    (src / "foo-1.0-py3-none-any.whl").write_bytes(b"fake-wheel")
    (src / "bar-2.0-py3-none-any.whl").write_bytes(b"fake-wheel-2")
    out = tmp_path / "dist"

    target_os = _host_os()
    r = _run(root, out, "--os", target_os, "--arch", "x86_64",
             "--python-version", "3.10", "--extras", "core,dev",
             "--from-dir", str(src), "--format", "tar.gz", "--no-verify")
    assert r.returncode == 0, r.stderr + r.stdout

    archive = out / f"aiflow-0.1.0-wheels-{target_os}-x86_64-cp310.tar.gz"
    assert archive.is_file()
    assert (out / (archive.name + ".sha256")).is_file()

    extract = tmp_path / "extract"
    extract.mkdir()
    with tarfile.open(archive) as tf:
        tf.extractall(extract)
    wheels = extract / "wheels"

    assert (wheels / "foo-1.0-py3-none-any.whl").is_file()
    assert (wheels / "bar-2.0-py3-none-any.whl").is_file()
    meta = json.loads((wheels / "BUNDLE.json").read_text(encoding="utf-8"))
    assert meta["kind"] == "wheels"
    assert meta["os"] == target_os
    assert meta["arch"] == "x86_64"
    assert meta["python_version"] == "3.10"
    assert meta["extras"] == "core,dev"
    assert meta["with_rag"] is False
    assert meta["wheel_count"] == 2

    manifest = (wheels / "MANIFEST.txt").read_text(encoding="utf-8")
    assert "foo-1.0-py3-none-any.whl" in manifest
    assert (wheels / "SHA256SUMS").is_file()

    _check_sha256sums(wheels)
    _check_sidecar(archive)


@BASH_MISSING
@LINUX_ONLY
def test_rag_from_dir_implies_rag_kind_and_keeps_core_archive(tmp_path):
    root = _repo(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    (src / "core-1.0-py3-none-any.whl").write_bytes(b"core")
    rag_src = tmp_path / "rag"
    rag_src.mkdir()
    (rag_src / "ragpkg-1.0-py3-none-any.whl").write_bytes(b"rag")
    out = tmp_path / "dist"

    core = _run(root, out, "--os", "linux", "--python-version", "3.10",
                "--from-dir", str(src), "--no-verify")
    assert core.returncode == 0, core.stderr + core.stdout
    core_archive = out / "aiflow-0.1.0-wheels-linux-x86_64-cp310.tar.gz"
    assert core_archive.is_file()
    core_before = core_archive.read_bytes()

    # 不显式传 --with-rag：--rag-from-dir 应隐含 RAG 模式
    rag = _run(root, out, "--os", "linux", "--python-version", "3.10",
               "--from-dir", str(src), "--rag-from-dir", str(rag_src), "--no-verify")
    assert rag.returncode == 0, rag.stderr + rag.stdout

    rag_archive = out / "aiflow-0.1.0-wheels-linux-x86_64-cp310-rag.tar.gz"
    assert rag_archive.is_file()
    assert core_archive.read_bytes() == core_before, "RAG pack must not overwrite core pack"

    extract = tmp_path / "extract"
    extract.mkdir()
    with tarfile.open(rag_archive) as tf:
        tf.extractall(extract)
    wheels = extract / "wheels"
    assert (wheels / "core-1.0-py3-none-any.whl").is_file()
    assert (wheels / "rag" / "wheels" / "ragpkg-1.0-py3-none-any.whl").is_file()
    meta = json.loads((wheels / "BUNDLE.json").read_text(encoding="utf-8"))
    assert meta["kind"] == "rag"
    assert meta["with_rag"] is True
    _check_sha256sums(wheels)
    _check_sidecar(rag_archive)


@BASH_MISSING
def test_from_dir_missing_fails(tmp_path):
    root = _repo(tmp_path)
    r = _run(root, tmp_path / "dist", "--from-dir", str(tmp_path / "nope"), "--no-verify")

    assert r.returncode != 0
    assert "not found" in (r.stdout + r.stderr).lower() or "missing" in (r.stdout + r.stderr).lower()


def test_bundle_wheels_uses_pigz_when_available():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "pigz" in text
    assert "use-compress-program" in text


def test_legacy_pack_scripts_delegate_to_bundle_wheels():
    for name in ("pack_wheels.sh", "pack_offline.sh"):
        text = (REPO / "scripts" / name).read_text(encoding="utf-8")
        assert "bundle_wheels.sh" in text, name
        assert "DEPRECATED" in text, name


def test_ps1_bundle_scripts_declare_expected_flags():
    core = REPO / "scripts" / "bundle_core.ps1"
    wheels = REPO / "scripts" / "bundle_wheels.ps1"

    assert core.is_file()
    assert wheels.is_file()

    wt = wheels.read_text(encoding="utf-8")
    assert "--only-binary=:all:" in wt
    assert "--no-index" in wt
    assert "bundle_meta.py" in wt
    assert "New-AiflowZipArchive" in wt
    assert "zip_util.ps1" in wt
    assert "$ragSuffix" in wt
    assert '"-rag"' in wt
    assert "$bundleKind" in wt
    assert "$CpuTorch" in wt
    assert "--cpu-torch" in wt
    assert "download.pytorch.org/whl/cpu" in wt
    # PS 5.1 strips embedded double quotes from native args.
    assert 'torch.__version__.split("+")' not in wt
    assert "torch.__version__.split(chr(43))" in wt

    ct = core.read_text(encoding="utf-8")
    assert "New-AiflowZipArchive" in ct
    assert "zip_util.ps1" in ct
    assert "bundle_meta.py" in ct
    assert "SHA256SUMS" in ct

    helper = REPO / "scripts" / "zip_util.ps1"
    assert helper.is_file()
    ht = helper.read_text(encoding="utf-8")
    assert "tar.exe" in ht
    assert "Compress-Archive" in ht