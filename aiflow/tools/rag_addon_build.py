"""Build the optional RAG add-on archive for the portable runtime（P4-10）。

位置：aiflow/tools/rag_addon_build.py
依赖：标准库；首次真实构建时调用 pip download（需网络）。
被依赖：scripts/bundle_rag_addon.py、tests。

产物（默认 CPU-only，独立于 core runtime）：
  aiflow-<ver>-rag-addon-<os>-<arch>-cp<py>-cpu.tar.gz
  aiflow-<ver>-models-bge-m3.tar.gz（可选，单独）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

from aiflow.tools.rag_addon import ADDON_KIND, ADDON_SCHEMA

TORCH_CPU_INDEX = "https://download.pytorch.org/whl/cpu"
RAG_REQUIREMENTS = (
    "lancedb>=0.20",
    "sentence-transformers>=3.0",
    "pymupdf>=1.24",
    "pdfplumber>=0.11",
    "tree-sitter>=0.25",
    "tree-sitter-language-pack>=0.1",
)


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _version(repo_root: Path) -> str:
    try:
        for line in (repo_root / "pyproject.toml").read_text(encoding="utf-8").splitlines():
            if line.startswith("version") and "=" in line:
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "0.0.0"


def _git_commit(repo_root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


_ARCH_ALIASES = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}


def _normalize_arch(value: str) -> str:
    text = str(value or "").strip().lower()
    return _ARCH_ALIASES.get(text, text)


def _current_os_name() -> str:
    system = platform.system().lower()
    return {"darwin": "macos", "windows": "windows"}.get(system, "linux")


def _cross_args(
    os_name: str, python_version: str, arch: str, *, current_os: str | None = None
) -> list[str]:
    """把 pip download 约束到目标 Python（Linux 也要，避免用构建机的 3.10）。

    Windows 目标只在**跨平台构建**时加 `--platform`；在 Windows 本机构建时
    只约束 python/abi，避免 pip 把本机平台误当交叉目标。
    """
    ver = python_version.replace(".", "")
    args = [
        "--python-version", ver,
        "--implementation", "cp",
        "--abi", f"cp{ver}",
    ]
    current = current_os or _current_os_name()
    if os_name == "windows" and current != "windows":
        platform = "win_arm64" if _normalize_arch(arch) == "aarch64" else "win_amd64"
        args = ["--platform", platform, *args]
    return args


def _addon_name(version: str, os_name: str, arch: str, python_version: str) -> str:
    return f"aiflow-{version}-rag-addon-{os_name}-{arch}-cp{python_version.replace('.', '')}-cpu.tar.gz"


def _model_name(version: str) -> str:
    return f"aiflow-{version}-models-bge-m3.tar.gz"


def plan_build(
    *,
    repo_root: str | Path,
    out_dir: str | Path,
    python_version: str = "3.11",
    os_name: str = "linux",
    arch: str = "x86_64",
    from_dir: str | Path | None = None,
    model_from: str | Path | None = None,
    include_model: bool = True,
    torch_version: str | None = None,
) -> dict[str, Any]:
    root = Path(repo_root).expanduser().resolve()
    out = Path(out_dir).expanduser().resolve()
    version = _version(root)
    arch = _normalize_arch(arch)
    include_model = bool(include_model and model_from)
    return {
        "dry_run": True,
        "aiflow_version": version,
        "python_version": python_version,
        "os": os_name,
        "arch": arch,
        "addon_archive": str(out / _addon_name(version, os_name, arch, python_version)),
        "model_archive": str(out / _model_name(version)) if include_model else None,
        "wheels_source": str(Path(from_dir).expanduser().resolve()) if from_dir else "pip download",
        "model_from": str(Path(model_from).expanduser().resolve()) if include_model else None,
        "requirements": list(RAG_REQUIREMENTS),
        "torch_version": torch_version,
        "commands": (
            []
            if from_dir
            else [
                "python -m pip download --only-binary=:all: --dest <wheels> "
                f"--extra-index-url {TORCH_CPU_INDEX} "
                f"--constraint <torch=={torch_version or '<version>'}+cpu> "
                + " ".join(RAG_REQUIREMENTS)
            ]
        ),
    }


def _collect_wheels(
    wheels_dir: Path,
    *,
    from_dir: str | Path | None,
    python_version: str,
    os_name: str,
    arch: str,
    torch_version: str | None,
    timeout: int,
) -> list[Path]:
    wheels_dir.mkdir(parents=True, exist_ok=True)
    if from_dir is not None:
        source = Path(from_dir).expanduser().resolve()
        if not source.is_dir():
            raise ValueError(f"wheels source not found: {source}")
        wheels = sorted(source.glob("*.whl"))
        if not wheels:
            raise ValueError(f"no *.whl found in {source}")
        for wheel in wheels:
            shutil.copy2(wheel, wheels_dir / wheel.name)
    else:
        if not torch_version:
            raise ValueError("--torch-version is required when downloading (CPU torch)")
        constraint = wheels_dir.parent / "torch-cpu-constraints.txt"
        constraint.write_text(f"torch=={torch_version}+cpu\n", encoding="utf-8")
        command = [
            os.environ.get("AIFLOW_PYTHON", "python3"), "-m", "pip", "download",
            "--dest", str(wheels_dir), "--only-binary=:all:",
            *_cross_args(os_name, python_version, arch),
            "--extra-index-url", TORCH_CPU_INDEX,
            "--constraint", str(constraint),
            *RAG_REQUIREMENTS,
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        if result.returncode != 0:
            raise RuntimeError(f"pip download failed: {(result.stderr or result.stdout)[-2000:]}")

    wheels = sorted(wheels_dir.glob("*.whl"))
    if not wheels:
        raise ValueError(f"pip produced no wheels in {wheels_dir}")
    return wheels


def _write_addon_manifest(
    path: Path,
    *,
    version: str,
    python_version: str,
    os_name: str,
    arch: str,
    wheels: list[Path],
    model_archive: str | None,
    repo_root: Path,
) -> dict[str, Any]:
    manifest = {
        "schema": ADDON_SCHEMA,
        "kind": ADDON_KIND,
        "aiflow_version": version,
        "python_version": python_version,
        "implementation": "cp",
        "os": os_name,
        "arch": arch,
        "cpu_torch": True,
        "packages": list(RAG_REQUIREMENTS),
        "wheel_count": len(wheels),
        "total_bytes": sum(wheel.stat().st_size for wheel in wheels),
        "model": {
            "required": True,
            "name": "bge-m3",
            "archive": model_archive,
        },
        "git_commit": _git_commit(repo_root),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def _pack_addon(
    archive: Path, *, work: Path, manifest: dict[str, Any], wheels: list[Path]
) -> None:
    rag = work / "rag"
    rag.mkdir(parents=True, exist_ok=True)
    (rag / "ADDON.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    sums: list[str] = []
    (rag / "wheels").mkdir(parents=True, exist_ok=True)
    for wheel in wheels:
        shutil.copy2(wheel, rag / "wheels" / wheel.name)
        sums.append(f"{_sha256(wheel)}  {wheel.name}")
    (rag / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    archive.unlink(missing_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for name in ("rag/ADDON.json", "rag/SHA256SUMS"):
            tar.add(work / name, arcname=name)
        for wheel in sorted((rag / "wheels").glob("*.whl")):
            tar.add(wheel, arcname=f"rag/wheels/{wheel.name}")


def _pack_model(archive: Path, *, model_dir: Path) -> None:
    archive.unlink(missing_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(model_dir.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=f"models/bge-m3/{path.relative_to(model_dir).as_posix()}")


def build(
    *,
    repo_root: str | Path,
    out_dir: str | Path,
    python_version: str = "3.11",
    os_name: str = "linux",
    arch: str = "x86_64",
    from_dir: str | Path | None = None,
    model_from: str | Path | None = None,
    include_model: bool = True,
    torch_version: str | None = None,
    dry_run: bool = False,
    timeout: int = 1800,
) -> dict[str, Any]:
    plan = plan_build(
        repo_root=repo_root, out_dir=out_dir, python_version=python_version,
        os_name=os_name, arch=arch, from_dir=from_dir, model_from=model_from,
        include_model=include_model, torch_version=torch_version,
    )
    if dry_run:
        return plan

    root = Path(repo_root).expanduser().resolve()
    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = plan["aiflow_version"]
    arch = plan["arch"]
    addon_archive = Path(plan["addon_archive"])
    model_archive = Path(plan["model_archive"]) if plan["model_archive"] else None
    if model_archive is not None and not Path(model_from).expanduser().is_dir():  # type: ignore[arg-type]
        raise ValueError(f"model dir not found: {model_from}")
    work = Path(tempfile.mkdtemp(prefix="aiflow-rag-addon-build-", dir=out))
    try:
        wheels = _collect_wheels(
            work / "wheels", from_dir=from_dir, python_version=python_version,
            os_name=os_name, arch=arch, torch_version=torch_version, timeout=timeout,
        )
        manifest = _write_addon_manifest(
            work / "ADDON.json", version=version, python_version=python_version,
            os_name=os_name, arch=arch, wheels=wheels,
            model_archive=model_archive.name if model_archive else None,
            repo_root=root,
        )
        _pack_addon(addon_archive, work=work, manifest=manifest, wheels=wheels)
        (addon_archive.with_suffix(addon_archive.suffix + ".sha256")).write_text(
            f"{_sha256(addon_archive)}  {addon_archive.name}\n", encoding="utf-8"
        )
        if model_archive is not None:
            model_dir = Path(model_from).expanduser().resolve()  # type: ignore[arg-type]
            if not model_dir.is_dir():
                raise ValueError(f"model dir not found: {model_dir}")
            _pack_model(model_archive, model_dir=model_dir)
            (model_archive.with_suffix(model_archive.suffix + ".sha256")).write_text(
                f"{_sha256(model_archive)}  {model_archive.name}\n", encoding="utf-8"
            )
        return {
            "dry_run": False,
            "addon_archive": str(addon_archive),
            "addon_sha256": _sha256(addon_archive),
            "model_archive": str(model_archive) if model_archive else None,
            "wheel_count": len(wheels),
            "total_bytes": sum(wheel.stat().st_size for wheel in wheels),
            "python_version": python_version,
            "os": os_name,
            "arch": arch,
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _current_os() -> str:
    system = platform.system().lower()
    return {"darwin": "macos"}.get(system, "windows" if system == "windows" else "linux")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bundle_rag_addon",
        description="Build the optional CPU-only RAG add-on for a portable runtime.",
    )
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--out", default=None, help="output dir (default: <repo>/dist)")
    parser.add_argument("--python-version", default="3.11")
    parser.add_argument("--os", default=_current_os(), choices=["linux", "windows", "macos"])
    parser.add_argument("--arch", default=platform.machine() or "x86_64")
    parser.add_argument("--from-dir", default=None, help="reuse existing *.whl files (no network)")
    parser.add_argument("--model-from", default=None, help="bge-m3 model dir to pack separately")
    parser.add_argument("--no-model", action="store_true", help="do not build the model archive")
    parser.add_argument("--torch-version", default=None, help="CPU torch version (required for download)")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).expanduser().resolve()
    out_dir = Path(args.out).expanduser().resolve() if args.out else repo_root / "dist"
    model_from = Path(args.model_from).expanduser() if args.model_from else repo_root / "data" / "models" / "bge-m3"
    include_model = not args.no_model and model_from.is_dir()
    try:
        result = build(
            repo_root=repo_root,
            out_dir=out_dir,
            python_version=args.python_version,
            os_name=args.os,
            arch=args.arch,
            from_dir=args.from_dir,
            model_from=str(model_from) if include_model else None,
            include_model=include_model,
            torch_version=args.torch_version,
            dry_run=args.dry_run,
            timeout=args.timeout,
        )
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0