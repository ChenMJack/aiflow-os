"""C3：offline 安装契约（install.sh / install.ps1）。

位置：tests/contract/test_install_offline.py —— 用 fake python3/venv 执行
install.sh --offline，断言只走 --no-index、不写 HOME/pip.conf；静态检查
install.ps1 的 -Offline 分支。不建真 venv、不联网。
依赖：pytest、subprocess、json、pathlib。
被依赖：无。

契约：
  - 离线安装只使用 `--no-index --find-links wheels/`，不带 -i/--index-url；
  - 缺 wheels/ 或 BUNDLE.json 平台不匹配时明确失败；
  - `--skip-bundle-check` 可显式跳过兼容检查；
  - PIP_CACHE_DIR 指向工具目录内，不写 ~/.cache / ~/.config/pip。
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]
INSTALL = REPO / "install.sh"
PS1 = REPO / "install.ps1"
UNINSTALL = REPO / "scripts" / "uninstall.sh"

BASH_MISSING = pytest.mark.skipif(
    shutil.which("bash") is None, reason="install.sh requires bash"
)


def _current_os() -> str:
    name = platform.system().lower()
    if name == "windows":
        return "windows"
    if name == "darwin":
        return "macos"
    return "linux"


def _current_arch() -> str:
    machine = platform.machine().lower()
    return {
        "amd64": "x86_64",
        "x86_64": "x86_64",
        "arm64": "aarch64",
        "aarch64": "aarch64",
    }.get(machine, machine)


def _other_os() -> str:
    return "linux" if _current_os() != "linux" else "windows"


def _write_exe(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _fake_repo(tmp_path: Path, *, bundle_meta: dict | None) -> tuple[Path, Path, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    shutil.copy2(INSTALL, repo / "install.sh")
    (repo / "scripts").mkdir()
    shutil.copy2(REPO / "scripts" / "bundle_meta.py", repo / "scripts" / "bundle_meta.py")
    wheels = repo / "wheels"
    wheels.mkdir()
    (wheels / "dummy-1.0-py3-none-any.whl").write_bytes(b"fake")
    if bundle_meta is not None:
        (wheels / "BUNDLE.json").write_text(
            json.dumps(bundle_meta), encoding="utf-8"
        )

    venv_bin = repo / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    (venv_bin / "activate").write_text(
        f'export PATH="{venv_bin}:$PATH"\n', encoding="utf-8"
    )
    _write_exe(
        venv_bin / "python",
        '#!/bin/sh\necho "python $* PIP_CACHE_DIR=${PIP_CACHE_DIR:-}" >> "$AIFLOW_TEST_LOG"\nexit 0\n',
    )
    _write_exe(
        venv_bin / "aiflow",
        '#!/bin/sh\necho "aiflow $*" >> "$AIFLOW_TEST_LOG"\nexit 0\n',
    )

    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    real_py = sys.executable
    _write_exe(
        fakebin / "python3",
        "#!/bin/sh\n"
        'echo "python3 $* PIP_CACHE_DIR=${PIP_CACHE_DIR:-}" >> "$AIFLOW_TEST_LOG"\n'
        'case "$*" in\n'
        f'  *bundle_meta.py*) exec "{real_py}" "$@" ;;\n'
        "esac\n"
        "exit 0\n",
    )
    return repo, fakebin, venv_bin


def _run(repo: Path, fakebin: Path, home: Path, *args: str) -> tuple[subprocess.CompletedProcess[str], str]:
    log = repo / "calls.log"
    log.write_text("", encoding="utf-8")
    env = os.environ.copy()
    env["PATH"] = f"{fakebin}:{env['PATH']}"
    env["HOME"] = str(home)
    env["AIFLOW_TEST_LOG"] = str(log)
    r = subprocess.run(
        ["bash", str(repo / "install.sh"), *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
    )
    return r, log.read_text(encoding="utf-8")


def _meta(**overrides) -> dict:
    data = {
        "schema": "aiflow-bundle/v1",
        "kind": "wheels",
        "version": "0.1.0",
        "os": _current_os(),
        "arch": _current_arch(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
    }
    data.update(overrides)
    return data


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_install_uses_no_index_and_local_cache(tmp_path):
    repo, fakebin, _ = _fake_repo(tmp_path, bundle_meta=_meta())
    home = tmp_path / "home"
    (home / ".config" / "pip").mkdir(parents=True)
    pip_conf = home / ".config" / "pip" / "pip.conf"
    pip_conf.write_text("[global]\n", encoding="utf-8")
    before = pip_conf.stat().st_mtime_ns

    r, calls = _run(repo, fakebin, home, "--offline")

    assert r.returncode == 0, r.stderr + r.stdout
    assert "--no-index --find-links wheels" in calls
    assert "--index-url" not in calls
    assert "-i https://" not in calls
    # Git Bash's $PWD is /c/... while repo is C:\...; compare the POSIX tail.
    calls_posix = calls.replace("\\", "/")
    assert "PIP_CACHE_DIR=" in calls_posix
    assert "/.venv/.pip-cache" in calls_posix
    assert f"/{repo.name}/.venv/.pip-cache" in calls_posix
    assert not (home / ".cache").exists()
    assert pip_conf.stat().st_mtime_ns == before
    assert "华为云" not in r.stdout


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_install_requires_wheels(tmp_path):
    repo, fakebin, _ = _fake_repo(tmp_path, bundle_meta=_meta())
    shutil.rmtree(repo / "wheels")
    home = tmp_path / "home"

    r, _ = _run(repo, fakebin, home, "--offline")

    assert r.returncode != 0
    out = (r.stdout + r.stderr).lower()
    assert "wheels" in out
    assert "offline" in out


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_install_rejects_platform_mismatch(tmp_path):
    repo, fakebin, _ = _fake_repo(
        tmp_path, bundle_meta=_meta(os=_other_os(), arch=_current_arch())
    )
    home = tmp_path / "home"

    r, calls = _run(repo, fakebin, home, "--offline")

    assert r.returncode != 0
    assert "mismatch" in (r.stdout + r.stderr).lower()
    assert "--no-index" not in calls


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_install_skip_bundle_check(tmp_path):
    repo, fakebin, _ = _fake_repo(
        tmp_path, bundle_meta=_meta(os=_other_os(), arch=_current_arch())
    )
    home = tmp_path / "home"

    r, calls = _run(repo, fakebin, home, "--offline", "--skip-bundle-check")

    assert r.returncode == 0, r.stderr + r.stdout
    assert "--no-index --find-links wheels" in calls


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_rag_copies_model_to_tool_side(tmp_path):
    repo, fakebin, _ = _fake_repo(tmp_path, bundle_meta=_meta(kind="rag"))
    (repo / "wheels" / "rag" / "wheels").mkdir(parents=True)
    model_src = repo / "wheels" / "rag" / "models" / "bge-m3"
    model_src.mkdir(parents=True)
    (model_src / "model.txt").write_text("model", encoding="utf-8")
    home = tmp_path / "home"

    r, calls = _run(repo, fakebin, home, "--offline", "--with-rag")

    assert r.returncode == 0, r.stderr + r.stdout
    assert (repo / "data" / "models" / "bge-m3" / "model.txt").is_file()
    assert "--find-links wheels/rag/wheels" in calls


@pytest.mark.skipif(not INSTALL.is_file(), reason="install.sh missing")
@BASH_MISSING
def test_offline_rag_keeps_existing_model(tmp_path):
    repo, fakebin, _ = _fake_repo(tmp_path, bundle_meta=_meta(kind="rag"))
    model_src = repo / "wheels" / "rag" / "models" / "bge-m3"
    model_src.mkdir(parents=True)
    (model_src / "new.txt").write_text("new", encoding="utf-8")
    model_dst = repo / "data" / "models" / "bge-m3"
    model_dst.mkdir(parents=True)
    (model_dst / "keep.txt").write_text("keep", encoding="utf-8")
    home = tmp_path / "home"

    r, _ = _run(repo, fakebin, home, "--offline", "--with-rag")

    assert r.returncode == 0, r.stderr + r.stdout
    assert (model_dst / "keep.txt").is_file()
    assert not (model_dst / "new.txt").exists()


def test_ps1_declares_offline_mode_without_index():
    text = PS1.read_text(encoding="utf-8")
    assert "[switch]$Offline" in text
    assert "--no-index" in text
    assert "--find-links" in text
    assert "PIP_CACHE_DIR" in text
    assert "Wheels" in text
    assert "rag\\models\\bge-m3" in text
    assert "data\\models\\bge-m3" in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")
def test_shell_scripts_syntax():
    assert subprocess.run(["bash", "-n", str(INSTALL)]).returncode == 0
    if UNINSTALL.is_file():
        assert subprocess.run(["bash", "-n", str(UNINSTALL)]).returncode == 0