"""仓库根安装器：首次自动获取/校验/解压绿色纯净版 runtime，然后进入向导。

契约：
  - 有 ./runtime 时直接进入向导；
  - 没有时按 pyproject 版本拼 release URL，下载并校验 SHA-256，解压到 ./runtime；
  - --runtime-zip 支持离线包，--print-plan 只打印计划不下载。
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
POSIX = ROOT / "aiflow-installer"
WINDOWS = ROOT / "aiflow-installer.cmd"


def _pyproject(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8"
    )


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_sha(archive: Path, value: str | None = None) -> None:
    digest = value if value is not None else _sha(archive)
    Path(str(archive) + ".sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )


def _prepare(tmp_path: Path) -> tuple[list[str], Path]:
    """按当前平台准备“仓库 + 本地 runtime 包 + 启动命令”。"""
    repo = tmp_path / "repo"
    _pyproject(repo)
    if os.name == "nt":
        script = repo / "aiflow-installer.cmd"
        shutil.copy2(WINDOWS, script)
        archive = tmp_path / "runtime.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr(
                "runtime/aiflow.cmd",
                "@echo off\r\necho FAKE-INSTALLER %*\r\nexit /b 0\r\n",
            )
        return ["cmd", "/c", str(script)], archive

    if shutil.which("bash") is None:
        pytest.skip("bash not available")
    script = repo / "aiflow-installer"
    shutil.copy2(POSIX, script)
    script.chmod(0o755)
    archive = tmp_path / "runtime.tar.gz"
    body = b'#!/usr/bin/env bash\necho FAKE-INSTALLER "$@"\nexit 0\n'
    info = tarfile.TarInfo("runtime/aiflow")
    info.size = len(body)
    info.mode = 0o755
    with tarfile.open(archive, "w:gz") as tf:
        tf.addfile(info, io.BytesIO(body))
    return ["bash", str(script)], archive


def test_bootstrappers_declare_release_assets():
    assert POSIX.is_file()
    assert WINDOWS.is_file()
    posix = POSIX.read_text(encoding="utf-8")
    windows = WINDOWS.read_text(encoding="utf-8")
    for body in (posix, windows):
        assert "--runtime-zip" in body
        assert "--print-plan" in body
        assert "releases/download" in body
        assert "installer --root" in body
        assert "AIFLOW_DEV_REPO" in body
    assert "sha256sum" in posix
    assert "Get-FileHash" in windows


def test_posix_bootstrap_print_plan(tmp_path):
    if shutil.which("bash") is None:
        pytest.skip("bash not available")
    _pyproject(tmp_path)
    script = tmp_path / "aiflow-installer"
    shutil.copy2(POSIX, script)
    script.chmod(0o755)

    r = subprocess.run(
        ["bash", str(script), "--print-plan"], capture_output=True, text=True
    )

    assert r.returncode == 0, r.stderr
    assert "aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz" in r.stdout
    assert "releases/download/v0.1.0" in r.stdout


@pytest.mark.skipif(os.name != "nt", reason="cmd launcher is Windows-only")
def test_windows_bootstrap_print_plan(tmp_path):
    _pyproject(tmp_path)
    script = tmp_path / "aiflow-installer.cmd"
    shutil.copy2(WINDOWS, script)

    r = subprocess.run(
        ["cmd", "/c", str(script), "--print-plan"], capture_output=True, text=True
    )

    assert r.returncode == 0, r.stderr
    assert "aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip" in r.stdout
    assert "releases/download/v0.1.0" in r.stdout


def test_bootstrap_verifies_and_extracts_local_runtime(tmp_path):
    command, archive = _prepare(tmp_path)
    _write_sha(archive)

    r = subprocess.run(
        [*command, "--runtime-zip", str(archive)], capture_output=True, text=True
    )

    assert r.returncode == 0, r.stderr + r.stdout
    assert "sha256 OK" in r.stdout
    assert "FAKE-INSTALLER" in r.stdout
    assert "installer --root" in r.stdout


def test_bootstrap_rejects_sha_mismatch(tmp_path):
    command, archive = _prepare(tmp_path)
    _write_sha(archive, "0" * 64)

    r = subprocess.run(
        [*command, "--runtime-zip", str(archive)], capture_output=True, text=True
    )

    assert r.returncode != 0
    assert "sha256 mismatch" in (r.stdout + r.stderr)