"""Portable Python runtime bundler（Phase 4 P4-4）。

位置：aiflow/tools/portable_runtime.py
依赖：标准库。
被依赖：scripts/bundle_runtime.py、tests。

产物（Linux 默认）：
  runtime/
    python/            python-build-standalone（独立解释器）
    app/               aiflow 源码（含 docs/schema/cc_skills/packs/skills）
    pylib/             core 依赖（pyyaml/mcp/pyserial）
    aiflow             启动器（不依赖系统 Python）
    RUNTIME.json

边界：构建机需要联网下载 python-build-standalone 和 core 依赖；
最终 runtime 包可离线运行。Windows 生成 .cmd，但未在 Windows 实机验收。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

RELEASE_API = "https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest"
# pytest 默认随 runtime 安装：同一个绿色纯净版既能日常使用，也能直接跑测试，
# 不再区分“发布 runtime / 开发 runtime”。--dev 仅为兼容旧命令保留。
CORE_REQUIREMENTS = ("pyyaml>=6.0", "mcp>=2.3,<3", "pyserial>=3.5", "pytest>=7.0")
DEV_REQUIREMENTS = ()
APP_EXCLUDES = (
    "data/", "dist/", "rag/", ".venv/", "wheels/", ".git/", "vault/",
    "__pycache__/", ".pytest_cache/", ".claude/",
)
# 只在顶层排除 data/dist/rag/wheels/vault；嵌套的 aiflow/cognition/rag 必须保留。
APP_EXCLUDE_TOP_DIRS = {"data", "dist", "rag", "wheels", "vault"}
# 这些缓存/环境目录在任何层级都排除。
APP_EXCLUDE_PARTS = ("__pycache__", ".pytest_cache", ".git", ".venv", ".claude")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_release(url: str = RELEASE_API, *, timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": "aiflow-runtime-bundler"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError("release API did not return an object")
    return data


def select_asset(release: dict[str, Any], *, python_version: str = "3.11", os_name: str = "linux", arch: str = "x86_64") -> dict[str, Any]:
    prefix = f"cpython-{python_version}."
    if os_name == "linux":
        suffixes = (
            f"-{arch}-unknown-linux-gnu-install_only_stripped.tar.gz",
            f"-{arch}-unknown-linux-gnu-install_only.tar.gz",
        )
    elif os_name == "windows":
        suffixes = (
            f"-{arch}-pc-windows-msvc-install_only.tar.gz",
            f"-{arch}-pc-windows-msvc-install_only_stripped.tar.gz",
        )
    else:
        raise ValueError(f"unsupported os: {os_name!r} (linux/windows)")
    assets = release.get("assets") if isinstance(release.get("assets"), list) else []
    for suffix in suffixes:
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name") or "")
            if name.startswith(prefix) and name.endswith(suffix) and asset.get("browser_download_url"):
                return asset
    raise ValueError(f"no runtime asset for python {python_version} / {os_name}-{arch}")


def download(asset: dict[str, Any], dest_dir: str | Path, *, timeout: int = 300) -> Path:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / str(asset["name"])
    request = urllib.request.Request(
        str(asset["browser_download_url"]),
        headers={"User-Agent": "aiflow-runtime-bundler"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response, target.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    digest = str(asset.get("digest") or "")
    if digest.startswith("sha256:"):
        expected = digest.split(":", 1)[1]
        actual = _sha256(target)
        if actual != expected:
            target.unlink(missing_ok=True)
            raise ValueError(f"sha256 mismatch for {target.name}: {actual} != {expected}")
    return target


def _normalized_parts(path: PurePosixPath) -> list[str] | None:
    parts: list[str] = []
    for part in path.parts:
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
            continue
        parts.append(part)
    return parts or None


def _safe_member(member: tarfile.TarInfo) -> bool:
    name = PurePosixPath(member.name)
    if name.is_absolute() or _normalized_parts(name) is None:
        return False
    if member.issym() or member.islnk():
        link = PurePosixPath(member.linkname)
        if link.is_absolute():
            return False
        if _normalized_parts(name.parent / link) is None:
            return False
    return True


def safe_extract(tar_path: str | Path, dest: str | Path) -> None:
    """拒绝绝对路径/.. /越界链接后再解压。"""
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "r:gz") as archive:
        members = archive.getmembers()
        bad = [member.name for member in members if not _safe_member(member)]
        if bad:
            raise ValueError(f"unsafe archive members: {bad[:5]}")
        for member in members:
            archive.extract(member, dest_path)


def _git_files(repo_root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [item for item in result.stdout.decode("utf-8", "replace").split("\x00") if item]


def _walk_files(repo_root: Path) -> list[str]:
    files: list[str] = []
    for root, dirs, names in os.walk(repo_root):
        rel_root = Path(root).relative_to(repo_root)
        is_top = not rel_root.parts
        dirs[:] = [
            d for d in dirs
            if d not in APP_EXCLUDE_PARTS and not (is_top and d in APP_EXCLUDE_TOP_DIRS)
        ]
        for name in names:
            rel = (rel_root / name).as_posix()
            if rel.startswith("./"):
                rel = rel[2:]
            files.append(rel)
    return files


def _excluded(rel: str) -> bool:
    if rel.startswith("./"):
        rel = rel[2:]
    if any(rel.startswith(prefix) for prefix in APP_EXCLUDES):
        return True
    if any(part in APP_EXCLUDE_PARTS for part in PurePosixPath(rel).parts):
        return True
    return rel.endswith((".pyc", ".pyo"))


def copy_app(repo_root: str | Path, app_dir: str | Path, *, version: str) -> int:
    root = Path(repo_root).resolve()
    dest = Path(app_dir)
    # 全量重建 app，避免复用旧 runtime 时残留已删除的文件。
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    files = _git_files(root) or _walk_files(root)
    copied = 0
    for rel in files:
        if _excluded(rel):
            continue
        source = root / rel
        if not source.is_file():
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1
    (dest / "VERSION").write_text(version + "\n", encoding="utf-8")
    return copied


def install_deps(
    python_bin: str | Path,
    pylib: str | Path,
    *,
    timeout: int = 900,
    dev: bool = False,
) -> str:
    target = Path(pylib)
    target.mkdir(parents=True, exist_ok=True)
    requirements = CORE_REQUIREMENTS + (DEV_REQUIREMENTS if dev else ())
    command = [
        str(python_bin), "-m", "pip", "install", "--no-cache-dir",
        "--disable-pip-version-check", "--target", str(target), *requirements,
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0 and "No module named pip" in (result.stderr or ""):
        subprocess.run([str(python_bin), "-m", "ensurepip", "--upgrade"], check=True)
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"pip install failed: {(result.stderr or result.stdout)[-2000:]}")
    return result.stdout[-2000:]


def write_launcher(runtime_dir: str | Path, *, os_name: str = "linux") -> Path:
    # 不 cd：保留调用者 cwd（brief/profile 等按 cwd 解析项目）。
    # -P：不把 cwd 放进 sys.path，避免项目里的同名包遮蔽 runtime。
    # PYTHONPATH 覆盖而非追加：空段等于 cwd，会破坏 -P 的隔离。
    # Windows 的 pywin32 用 .pth 配路径，PYTHONPATH 下不生效，需显式补 win32 目录。
    root = Path(runtime_dir)
    if os_name == "windows":
        path = root / "aiflow.cmd"
        path.write_text(
            "@echo off\r\n"
            "set \"ROOT=%~dp0\"\r\n"
            "set \"APP=%ROOT%app\"\r\n"
            # 绿色纯净版放在 git 仓库内（<repo>/runtime）时，自动跑仓库源码，
            # 这样同一份目录既能日常使用，也能直接改 aiflow 后重启生效。
            "for %%I in (\"%ROOT%..\") do set \"REPOROOT=%%~fI\"\r\n"
            "if exist \"%REPOROOT%\\pyproject.toml\" if exist \"%REPOROOT%\\aiflow\\cli.py\" set \"APP=%REPOROOT%\"\r\n"
            "if defined AIFLOW_DEV_REPO set \"APP=%AIFLOW_DEV_REPO%\"\r\n"
            "set \"PYTHONPATH=%APP%;%ROOT%pylib;%ROOT%pylib\\win32;%ROOT%pylib\\win32\\lib\"\r\n"
            "set \"PATH=%ROOT%pylib\\pywin32_system32;%PATH%\"\r\n"
            "\"%ROOT%python\\python.exe\" -P -m aiflow.cli %*\r\n",
            encoding="utf-8",
        )
        return path
    path = root / "aiflow"
    path.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        # 放在仓库内（<repo>/runtime）时自动跑仓库源码；独立解压时跑 app/ 快照。
        'REPO="$(cd "$ROOT/.." && pwd)"\n'
        'APP="$ROOT/app"\n'
        'if [[ -f "$REPO/pyproject.toml" && -f "$REPO/aiflow/cli.py" ]]; then APP="$REPO"; fi\n'
        # 显式覆盖优先：AIFLOW_DEV_REPO 指向仓库根时直接跑当前源码。
        'APP="${AIFLOW_DEV_REPO:-$APP}"\n'
        'export PYTHONPATH="$APP:$ROOT/pylib"\n'
        'exec "$ROOT/python/bin/python3" -P -m aiflow.cli "$@"\n',
        encoding="utf-8",
    )
    path.chmod(0o755)
    return path


def write_installer_launcher(runtime_dir: str | Path, *, os_name: str = "linux") -> Path:
    """Write the OS-specific installer launcher at the runtime root."""
    root = Path(runtime_dir)
    if os_name == "windows":
        path = root / "aiflow-installer.cmd"
        path.write_text(
            "@echo off\r\n"
            "setlocal\r\n"
            "set \"ROOT=%~dp0\"\r\n"
            "call \"%ROOT%aiflow.cmd\" installer --root \"%ROOT%\" --open %*\r\n",
            encoding="utf-8",
        )
        return path
    path = root / "aiflow-installer"
    path.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'exec "$ROOT/aiflow" installer --root "$ROOT" --open "$@"\n',
        encoding="utf-8",
    )
    path.chmod(0o755)
    return path


def write_manifest(runtime_dir: str | Path, data: dict[str, Any]) -> Path:
    path = Path(runtime_dir) / "RUNTIME.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _version(repo_root: Path) -> str:
    pyproject = repo_root / "pyproject.toml"
    try:
        for line in pyproject.read_text(encoding="utf-8").splitlines():
            if line.startswith("version") and "=" in line:
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "0.0.0"


def _package(runtime_dir: Path, out_dir: Path, version: str, os_name: str, arch: str, python_version: str) -> Path:
    suffix = ".zip" if os_name == "windows" else ".tar.gz"
    name = f"aiflow-{version}-green-pure-{os_name}-{arch}-cp{python_version.replace('.', '')}{suffix}"
    archive = out_dir / name
    archive.unlink(missing_ok=True)
    # 固定归档根为 runtime/：无论源目录叫什么，用户解压后路径一致。
    if os_name == "windows":
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for path in sorted(runtime_dir.rglob("*")):
                arcname = str(PurePosixPath("runtime") / path.relative_to(runtime_dir).as_posix())
                zf.write(path, arcname)
    else:
        with tarfile.open(archive, "w:gz") as tar:
            for path in sorted(runtime_dir.rglob("*")):
                arcname = str(PurePosixPath("runtime") / path.relative_to(runtime_dir).as_posix())
                tar.add(path, arcname=arcname, recursive=False)
    digest = _sha256(archive)
    (archive.with_suffix(archive.suffix + ".sha256")).write_text(
        f"{digest}  {archive.name}\n", encoding="utf-8"
    )
    return archive


def build(
    *,
    repo_root: str | Path,
    out_dir: str | Path,
    python_version: str = "3.11",
    os_name: str = "linux",
    arch: str = "x86_64",
    from_runtime: str | Path | None = None,
    asset_file: str | Path | None = None,
    dry_run: bool = False,
    release: dict[str, Any] | None = None,
    skip_smoke: bool = False,
    skip_deps: bool = False,
    keep_work: bool = False,
    dev: bool = False,
    unpack_to: str | Path | None = None,
) -> dict[str, Any]:
    root = Path(repo_root).resolve()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = _version(root)
    asset = None
    if from_runtime is None and asset_file is not None:
        archive_path = Path(asset_file).expanduser().resolve()
        if not archive_path.is_file():
            raise ValueError(f"asset file not found: {archive_path}")
        asset = {
            "name": archive_path.name,
            "browser_download_url": None,
            "digest": "sha256:" + _sha256(archive_path),
        }
    elif from_runtime is None:
        release_data = release or fetch_release()
        asset = select_asset(release_data, python_version=python_version, os_name=os_name, arch=arch)
    plan = {
        "aiflow_version": version,
        "python_version": python_version,
        "os": os_name,
        "arch": arch,
        "asset": asset.get("name") if asset else None,
        "asset_url": asset.get("browser_download_url") if asset else None,
        "repo_root": str(root),
        "out_dir": str(out),
        "dry_run": dry_run,
        "skip_deps": skip_deps,
    }
    if dry_run:
        return plan

    work = Path(tempfile.mkdtemp(prefix="aiflow-runtime-", dir=out))
    try:
        if from_runtime is not None:
            runtime_dir = Path(from_runtime).resolve()
            if not runtime_dir.is_dir():
                raise ValueError(f"from-runtime not found: {runtime_dir}")
        else:
            assert asset is not None
            if asset_file is not None:
                archive_path = Path(asset_file).expanduser().resolve()
                expected = str(asset.get("digest") or "")
                if expected.startswith("sha256:") and _sha256(archive_path) != expected.split(":", 1)[1]:
                    raise ValueError(f"sha256 mismatch for {archive_path}")
            else:
                download_dir = work / "download"
                archive_path = download(asset, download_dir)
            runtime_dir = work / "runtime"
            safe_extract(archive_path, runtime_dir)

        app_dir = runtime_dir / "app"
        pylib_dir = runtime_dir / "pylib"
        copied = copy_app(root, app_dir, version=version)
        python_bin = runtime_dir / ("python/python.exe" if os_name == "windows" else "python/bin/python3")
        if not python_bin.is_file():
            raise ValueError(f"runtime python not found: {python_bin}")
        if skip_deps:
            # 复用已有 runtime 时，pylib 已包含 core 依赖；离线环境不再访问 index。
            pip_log = "skipped (--skip-deps)"
        else:
            pip_log = install_deps(python_bin, pylib_dir, dev=dev)
        launcher = write_launcher(runtime_dir, os_name=os_name)
        installer_launcher = write_installer_launcher(runtime_dir, os_name=os_name)
        manifest = {
            "schema": "aiflow-runtime/v1",
            "created_at": _now(),
            "aiflow_version": version,
            "python_version": python_version,
            "os": os_name,
            "arch": arch,
            "asset": asset.get("name") if asset else None,
            "asset_url": asset.get("browser_download_url") if asset else None,
            "asset_sha256": _sha256(archive_path) if asset and from_runtime is None else None,
            "copied_files": copied,
            "requirements": list(CORE_REQUIREMENTS),
            "launcher": launcher.name,
            "installer_launcher": installer_launcher.name,
        }
        write_manifest(runtime_dir, manifest)

        smoke = ""
        if not skip_smoke:
            result = subprocess.run(
                [str(launcher), "--version"], capture_output=True, text=True, timeout=60,
            )
            smoke = (result.stdout or result.stderr).strip()
            if result.returncode != 0:
                raise RuntimeError(f"runtime smoke failed: {smoke[-1000:]}")

        archive = _package(runtime_dir, out, version, os_name, arch, python_version)
        manifest["archive"] = str(archive)
        manifest["archive_sha256"] = _sha256(archive)
        manifest["smoke"] = smoke
        if unpack_to:
            target = Path(unpack_to).expanduser().resolve()
            target.mkdir(parents=True, exist_ok=True)
            shutil.copytree(runtime_dir, target, dirs_exist_ok=True)
            manifest["unpacked_to"] = str(target)
        return {**plan, "manifest": manifest, "pip_log_tail": pip_log[-1000:]}
    finally:
        if not keep_work:
            shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a portable aiflow Python runtime")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--out", default="dist")
    parser.add_argument("--python-version", default="3.11")
    parser.add_argument("--os", dest="os_name", choices=["linux", "windows"], default="linux")
    parser.add_argument("--arch", default="x86_64")
    parser.add_argument("--from-runtime", default=None, help="reuse an existing runtime dir (no download)")
    parser.add_argument("--asset-file", default=None, help="use a pre-downloaded python-build-standalone archive")
    parser.add_argument("--release-url", default=RELEASE_API)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-smoke", action="store_true")
    parser.add_argument(
        "--skip-deps", action="store_true",
        help="reuse the runtime's existing pylib instead of pip install (offline rebuilds)",
    )
    parser.add_argument("--keep-work", action="store_true")
    parser.add_argument(
        "--dev", action="store_true",
        help="compat flag; pytest is now always included so the runtime can run tests",
    )
    parser.add_argument(
        "--unpack-to", default=None,
        help="also unpack the built runtime into this directory (e.g. ./runtime)",
    )
    args = parser.parse_args(argv)
    try:
        release = None if (args.from_runtime or args.asset_file) else fetch_release(args.release_url)
        result = build(
            repo_root=args.repo_root,
            out_dir=args.out,
            python_version=args.python_version,
            os_name=args.os_name,
            arch=args.arch,
            from_runtime=args.from_runtime,
            asset_file=args.asset_file,
            dry_run=args.dry_run,
            release=release,
            skip_smoke=args.skip_smoke,
            skip_deps=args.skip_deps,
            keep_work=args.keep_work,
            dev=args.dev,
            unpack_to=args.unpack_to,
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())