"""P4-4 契约：绿色 Python runtime 打包。

位置：tests/contract/test_portable_runtime.py
契约：
  1) 选择 python-build-standalone 资产（Linux stripped / Windows）；
  2) 解压拒绝 ../、绝对路径、越界链接；
  3) app 复制排除 data/dist/wheels/vault/__pycache__；
  4) launcher/manifest 生成；dry-run 不下载；
  5) from-runtime 全流程（无网络）可产出 runtime 包。
"""
from __future__ import annotations

import io
import json
import os
import tarfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

from aiflow.tools.portable_runtime import (
    build,
    copy_app,
    safe_extract,
    select_asset,
    write_installer_launcher,
    write_launcher,
    write_manifest,
)


def _release() -> dict:
    return {
        "tag_name": "20260101",
        "assets": [
            {
                "name": "cpython-3.12.1+20260101-x86_64-unknown-linux-gnu-install_only.tar.gz",
                "browser_download_url": "https://example/312",
                "digest": "sha256:abc",
            },
            {
                "name": "cpython-3.11.1+20260101-x86_64-unknown-linux-gnu-install_only.tar.gz",
                "browser_download_url": "https://example/311",
                "digest": "sha256:def",
            },
            {
                "name": "cpython-3.11.1+20260101-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
                "browser_download_url": "https://example/311-stripped",
                "digest": "sha256:ghi",
            },
            {
                "name": "cpython-3.11.1+20260101-x86_64-pc-windows-msvc-install_only.tar.gz",
                "browser_download_url": "https://example/win",
                "digest": "sha256:jkl",
            },
        ],
    }


def test_select_asset_linux_prefers_stripped():
    asset = select_asset(_release(), python_version="3.11", os_name="linux")
    assert asset["name"].endswith("install_only_stripped.tar.gz")
    assert asset["browser_download_url"] == "https://example/311-stripped"


def test_select_asset_windows_and_missing():
    asset = select_asset(_release(), python_version="3.11", os_name="windows")
    assert "pc-windows-msvc" in asset["name"]
    with pytest.raises(ValueError):
        select_asset(_release(), python_version="3.10", os_name="linux")


def _tar_with(tmp_path: Path, names: list[tuple[str, str | None]]) -> Path:
    path = tmp_path / "runtime.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name, link in names:
            info = tarfile.TarInfo(name)
            if link:
                info.type = tarfile.SYMTYPE
                info.linkname = link
                archive.addfile(info)
            else:
                data = b"x"
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    return path


def test_safe_extract_rejects_traversal_and_links(tmp_path):
    with pytest.raises(ValueError):
        safe_extract(_tar_with(tmp_path, [("../evil", None)]), tmp_path / "out")

    with pytest.raises(ValueError):
        safe_extract(_tar_with(tmp_path, [("python/link", "../../etc")]), tmp_path / "out2")

    safe_extract(_tar_with(tmp_path, [("python/bin/python3", None)]), tmp_path / "ok")
    assert (tmp_path / "ok" / "python" / "bin" / "python3").is_file()

    # relative symlink with .. that stays inside the archive is allowed
    safe_extract(
        _tar_with(tmp_path, [("python/share/terminfo/1/1178", "../a/adm1178")]),
        tmp_path / "ok2",
    )
    assert (tmp_path / "ok2" / "python" / "share" / "terminfo" / "1" / "1178").is_symlink()


def test_copy_app_excludes_runtime_noise(tmp_path):
    repo = tmp_path / "repo"
    for rel in (
        "aiflow/__init__.py",
        "aiflow/cognition/rag/embedder.py",
        "docs/schema/role.schema.yaml",
        "README.md",
        "data/secret.txt",
        "dist/bundle.tar.gz",
        "wheels/x.whl",
        "vault/personal/x.md",
        "__pycache__/x.pyc",
    ):
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")

    app = tmp_path / "runtime" / "app"
    copied = copy_app(repo, app, version="0.1.0")

    assert copied == 4
    assert (app / "aiflow" / "__init__.py").is_file()
    assert (app / "aiflow" / "cognition" / "rag" / "embedder.py").is_file()
    assert (app / "docs" / "schema" / "role.schema.yaml").is_file()
    assert (app / "README.md").is_file()
    assert not (app / "data").exists()
    assert not (app / "wheels").exists()
    assert not (app / "vault").exists()
    assert (app / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"


def test_launcher_and_manifest(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    launcher = write_launcher(runtime)
    assert launcher.is_file() and os.access(launcher, os.X_OK)
    body = launcher.read_text(encoding="utf-8")
    assert "PYTHONPATH" in body and "python/bin/python3" in body and "aiflow.cli" in body
    assert "-P" in body
    assert 'cd "$ROOT"' not in body
    # 放在仓库内（<repo>/runtime）时自动跑仓库源码；AIFLOW_DEV_REPO 显式覆盖。
    assert "pyproject.toml" in body and "aiflow/cli.py" in body
    assert "AIFLOW_DEV_REPO" in body

    manifest = write_manifest(runtime, {"schema": "aiflow-runtime/v1"})
    assert json.loads(manifest.read_text(encoding="utf-8"))["schema"] == "aiflow-runtime/v1"


def test_windows_launcher_has_pywin32_paths(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    launcher = write_launcher(runtime, os_name="windows")
    assert launcher.name == "aiflow.cmd"
    body = launcher.read_text(encoding="utf-8")
    assert "python\\python.exe" in body
    assert "pylib\\win32" in body and "pylib\\win32\\lib" in body
    assert "pywin32_system32" in body
    assert "-P" in body and "-m aiflow.cli" in body
    assert "cd /d" not in body
    assert "pyproject.toml" in body and "aiflow\\cli.py" in body
    assert "AIFLOW_DEV_REPO" in body


def test_installer_launchers(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    linux = write_installer_launcher(runtime)
    assert linux.name == "aiflow-installer"
    assert os.access(linux, os.X_OK)
    assert "installer --root" in linux.read_text(encoding="utf-8")

    windows = write_installer_launcher(runtime, os_name="windows")
    assert windows.name == "aiflow-installer.cmd"
    assert "installer --root" in windows.read_text(encoding="utf-8")


def test_build_dry_run_does_not_download(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "pyproject.toml").write_text('version = "0.1.0"\n', encoding="utf-8")
    result = build(
        repo_root=repo,
        out_dir=tmp_path / "dist",
        release=_release(),
        dry_run=True,
    )
    assert result["dry_run"] is True
    assert result["asset"].endswith("install_only_stripped.tar.gz")
    assert not (tmp_path / "dist").exists() or not list((tmp_path / "dist").iterdir())


@pytest.mark.skipif(
    os.name != "posix",
    reason="fake python is a POSIX shebang script; Windows launcher covered by test_windows_launcher_has_pywin32_paths",
)
def test_build_from_runtime_end_to_end_without_network(tmp_path):
    repo = tmp_path / "repo"
    (repo / "aiflow").mkdir(parents=True)
    (repo / "aiflow" / "cli.py").write_text("print('x')\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('version = "0.1.0"\n', encoding="utf-8")

    runtime = tmp_path / "runtime"
    python_bin = runtime / "python" / "bin" / "python3"
    python_bin.parent.mkdir(parents=True)
    python_bin.write_text("#!/usr/bin/env bash\necho 'aiflow 0.1.0'\nexit 0\n", encoding="utf-8")
    python_bin.chmod(0o755)

    result = build(
        repo_root=repo,
        out_dir=tmp_path / "dist",
        from_runtime=runtime,
        skip_smoke=False,
    )

    assert result["manifest"]["aiflow_version"] == "0.1.0"
    assert (runtime / "app" / "aiflow" / "cli.py").is_file()
    assert (runtime / "RUNTIME.json").is_file()
    archive = Path(result["manifest"]["archive"])
    assert archive.is_file()
    assert Path(str(archive) + ".sha256").is_file()
    assert "aiflow 0.1.0" in result["manifest"]["smoke"]


@pytest.mark.skipif(
    os.name != "posix",
    reason="fake python is a POSIX shebang script",
)
def test_build_skip_deps_reuses_pylib_without_pip(tmp_path, monkeypatch):
    import aiflow.tools.portable_runtime as pr

    repo = tmp_path / "repo"
    (repo / "aiflow").mkdir(parents=True)
    (repo / "aiflow" / "cli.py").write_text("print('x')\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('version = "0.1.0"\n', encoding="utf-8")

    runtime = tmp_path / "runtime"
    python_bin = runtime / "python" / "bin" / "python3"
    python_bin.parent.mkdir(parents=True)
    python_bin.write_text("#!/usr/bin/env bash\necho 'aiflow 0.1.0'\nexit 0\n", encoding="utf-8")
    python_bin.chmod(0o755)

    calls: list[object] = []
    monkeypatch.setattr(pr, "install_deps", lambda *a, **k: calls.append(a) or "installed")

    result = build(
        repo_root=repo,
        out_dir=tmp_path / "dist",
        from_runtime=runtime,
        skip_deps=True,
        skip_smoke=True,
    )
    assert calls == [], "skip_deps must not invoke pip"
    assert result["pip_log_tail"] == "skipped (--skip-deps)"
    assert result["skip_deps"] is True


def test_install_deps_dev_includes_pytest(tmp_path, monkeypatch):
    import aiflow.tools.portable_runtime as pr

    captured: dict = {}

    class _Result:
        returncode = 0
        stdout = "installed"
        stderr = ""

    def fake_run(command, **kwargs):
        captured["command"] = command
        return _Result()

    monkeypatch.setattr(pr.subprocess, "run", fake_run)
    pr.install_deps(tmp_path / "python", tmp_path / "pylib", dev=True)

    command = captured["command"]
    assert "pyyaml>=6.0" in command
    assert "pytest>=7.0" in command


def test_install_deps_includes_pytest_by_default(tmp_path, monkeypatch):
    """同一个 runtime 同时用于使用和开发：不再依赖 --dev。"""
    import aiflow.tools.portable_runtime as pr

    captured: dict = {}

    class _Result:
        returncode = 0
        stdout = "installed"
        stderr = ""

    def fake_run(command, **kwargs):
        captured["command"] = command
        return _Result()

    monkeypatch.setattr(pr.subprocess, "run", fake_run)
    pr.install_deps(tmp_path / "python", tmp_path / "pylib")

    assert "pytest>=7.0" in captured["command"]


@pytest.mark.skipif(
    os.name != "posix",
    reason="fake python is a POSIX shebang script",
)
def test_build_unpack_to_writes_runtime_dir(tmp_path):
    repo = tmp_path / "repo"
    (repo / "aiflow").mkdir(parents=True)
    (repo / "aiflow" / "cli.py").write_text("print('x')\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('version = "0.1.0"\n', encoding="utf-8")

    runtime = tmp_path / "green-pure-release-src"
    python_bin = runtime / "python" / "bin" / "python3"
    python_bin.parent.mkdir(parents=True)
    python_bin.write_text("#!/usr/bin/env bash\necho 'aiflow 0.1.0'\nexit 0\n", encoding="utf-8")
    python_bin.chmod(0o755)

    unpacked = tmp_path / "dev-runtime"
    result = build(
        repo_root=repo,
        out_dir=tmp_path / "dist",
        from_runtime=runtime,
        skip_deps=True,
        skip_smoke=True,
        unpack_to=unpacked,
    )

    assert result["manifest"]["unpacked_to"] == str(unpacked.resolve())
    assert (unpacked / "RUNTIME.json").is_file()
    assert (unpacked / "aiflow").is_file()
    archive = Path(result["manifest"]["archive"])
    assert archive.name.startswith("aiflow-0.1.0-green-pure-")
    import tarfile

    with tarfile.open(archive, "r:gz") as tar:
        names = tar.getnames()
    assert names and all(n == "runtime" or n.startswith("runtime/") for n in names)
    assert "runtime/RUNTIME.json" in names


def test_copy_app_removes_stale_files(tmp_path):
    import aiflow.tools.portable_runtime as pr

    repo = tmp_path / "repo"
    (repo / "aiflow").mkdir(parents=True)
    (repo / "aiflow" / "keep.py").write_text("x\n", encoding="utf-8")
    app = tmp_path / "app"

    pr.copy_app(repo, app, version="0.1.0")
    assert (app / "aiflow" / "keep.py").is_file()

    (repo / "aiflow" / "keep.py").unlink()
    (repo / "aiflow" / "new.py").write_text("y\n", encoding="utf-8")
    pr.copy_app(repo, app, version="0.1.0")

    assert not (app / "aiflow" / "keep.py").exists()
    assert (app / "aiflow" / "new.py").is_file()


def test_package_windows_zip_uses_runtime_root(tmp_path):
    import zipfile

    import aiflow.tools.portable_runtime as pr

    runtime = tmp_path / "src"
    runtime.mkdir()
    (runtime / "aiflow.cmd").write_text("x\n", encoding="utf-8")
    (tmp_path / "dist").mkdir()

    archive = pr._package(runtime, tmp_path / "dist", "0.1.0", "windows", "x86_64", "3.11")

    assert archive.name == "aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip"
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
    assert "runtime/aiflow.cmd" in names