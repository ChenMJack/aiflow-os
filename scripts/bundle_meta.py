#!/usr/bin/env python3
"""bundle 元数据 / 平台兼容 / SHA256 助手（C3）。
位置：scripts/bundle_meta.py —— 被 bundle_core.sh / bundle_wheels.sh /
install.sh 调用，也供 tests 直接导入；不联网、不写项目目录。
依赖：仅标准库（argparse/json/hashlib/platform/subprocess/pathlib）。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "aiflow-bundle/v1"

_ARCH_ALIASES = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "x64": "x86_64",
    "aarch64": "aarch64",
    "arm64": "aarch64",
}

_OS_ALIASES = {
    "linux": "linux",
    "windows": "windows",
    "win": "windows",
    "win32": "windows",
    "macos": "macos",
    "darwin": "macos",
}


def normalize_os(value: str) -> str:
    return _OS_ALIASES.get((value or "").strip().lower(), (value or "").strip().lower())


def normalize_arch(value: str) -> str:
    return _ARCH_ALIASES.get((value or "").strip().lower(), (value or "").strip().lower())


def normalize_pyver(value: str) -> str:
    parts = (value or "").strip().split(".")
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}"
    return (value or "").strip()


def detect_os() -> str:
    if os.name == "nt" or sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def detect_arch() -> str:
    return normalize_arch(platform.machine())


def detect_pyver() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def git_commit(repo: Path) -> str:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def build_meta(
    *,
    kind: str,
    version: str,
    repo: str | Path,
    os_name: str | None = None,
    arch: str | None = None,
    python_version: str | None = None,
    extras: str = "",
    with_rag: bool = False,
    cpu_torch: bool = False,
    wheel_count: int = 0,
    total_bytes: int = 0,
    pip_version: str = "",
) -> dict[str, Any]:
    repo_path = Path(repo)
    return {
        "schema": SCHEMA,
        "kind": kind,
        "version": version,
        "os": normalize_os(os_name or detect_os()),
        "arch": normalize_arch(arch or detect_arch()),
        "python_version": normalize_pyver(python_version or detect_pyver()),
        "implementation": "cp",
        "extras": extras,
        "with_rag": bool(with_rag),
        "cpu_torch": bool(cpu_torch),
        "wheel_count": int(wheel_count),
        "total_bytes": int(total_bytes),
        "pip_version": pip_version,
        "git_commit": git_commit(repo_path),
        "built_at": _now(),
    }


def write_meta(path: str | Path, **kwargs: Any) -> dict[str, Any]:
    data = build_meta(**kwargs)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def check_compat(
    meta: dict[str, Any],
    *,
    os_name: str | None = None,
    arch: str | None = None,
    python_version: str | None = None,
) -> list[str]:
    errors: list[str] = []
    cur_os = normalize_os(os_name or detect_os())
    cur_arch = normalize_arch(arch or detect_arch())
    cur_py = normalize_pyver(python_version or detect_pyver())

    meta_os = normalize_os(str(meta.get("os") or ""))
    meta_arch = normalize_arch(str(meta.get("arch") or ""))
    meta_py = normalize_pyver(str(meta.get("python_version") or ""))

    if meta_os and meta_os != cur_os:
        errors.append(f"os mismatch: bundle={meta_os} current={cur_os}")
    if meta_arch and meta_arch != cur_arch:
        errors.append(f"arch mismatch: bundle={meta_arch} current={cur_arch}")
    if meta_py and meta_py != cur_py:
        errors.append(f"python mismatch: bundle={meta_py} current={cur_py}")
    return errors


def write_sha256sums(directory: str | Path, out_path: str | Path) -> int:
    root = Path(directory)
    out = Path(out_path)
    entries: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.resolve() == out.resolve():
            continue
        rel = path.relative_to(root).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append(f"{digest}  {rel}\n")
    out.write_text("".join(entries), encoding="utf-8")
    return len(entries)


def _cli_write(args: argparse.Namespace) -> int:
    wheels_dir = Path(args.wheels_dir) if args.wheels_dir else None
    wheel_count = 0
    total_bytes = 0
    if wheels_dir is not None:
        files = sorted(wheels_dir.rglob("*.whl"))
        wheel_count = len(files)
        total_bytes = sum(p.stat().st_size for p in files)
    write_meta(
        args.out,
        kind=args.kind,
        version=args.version,
        repo=args.repo,
        os_name=args.os,
        arch=args.arch,
        python_version=args.python_version,
        extras=args.extras,
        with_rag=args.with_rag,
        cpu_torch=args.cpu_torch,
        wheel_count=wheel_count,
        total_bytes=total_bytes,
        pip_version=args.pip_version,
    )
    return 0


def _cli_check(args: argparse.Namespace) -> int:
    meta_path = Path(args.bundle_dir) / "BUNDLE.json"
    if not meta_path.is_file():
        print(f"missing {meta_path}", file=sys.stderr)
        return 2
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"cannot read {meta_path}: {e}", file=sys.stderr)
        return 2
    errors = check_compat(
        meta,
        os_name=args.os,
        arch=args.arch,
        python_version=args.python_version,
    )
    if errors:
        print("bundle platform mismatch:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(
        "bundle compatible: "
        f"os={meta.get('os')} arch={meta.get('arch')} "
        f"python={meta.get('python_version')}"
    )
    return 0


def _cli_sha256(args: argparse.Namespace) -> int:
    count = write_sha256sums(args.dir, args.out)
    print(f"wrote {count} checksum(s) to {args.out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="aiflow bundle metadata helper")
    sub = p.add_subparsers(dest="cmd", required=True)

    w = sub.add_parser("write", help="write BUNDLE.json")
    w.add_argument("--out", required=True)
    w.add_argument("--kind", required=True, choices=["core", "wheels", "rag"])
    w.add_argument("--version", required=True)
    w.add_argument("--repo", required=True)
    w.add_argument("--os", default=None)
    w.add_argument("--arch", default=None)
    w.add_argument("--python-version", default=None)
    w.add_argument("--extras", default="")
    w.add_argument("--with-rag", action="store_true")
    w.add_argument("--cpu-torch", action="store_true")
    w.add_argument("--wheels-dir", default=None)
    w.add_argument("--pip-version", default="")
    w.set_defaults(func=_cli_write)

    c = sub.add_parser("check", help="check BUNDLE.json against current platform")
    c.add_argument("--bundle-dir", required=True)
    c.add_argument("--os", default=None)
    c.add_argument("--arch", default=None)
    c.add_argument("--python-version", default=None)
    c.set_defaults(func=_cli_check)

    s = sub.add_parser("sha256", help="write SHA256SUMS for a directory")
    s.add_argument("--dir", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(func=_cli_sha256)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())