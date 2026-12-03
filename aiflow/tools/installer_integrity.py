"""安装向导完整性检查：repo / green runtime 包。只读。"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

TOOL_NAME = "installer_integrity"


def tool_root(start: Path | None = None) -> Path:
    """找 pyproject.toml（repo）或 RUNTIME.json（green runtime）所在目录。"""
    here = (start or Path(__file__)).resolve()
    for parent in [here, *here.parents]:
        if (parent / "RUNTIME.json").is_file() or (parent / "pyproject.toml").is_file():
            return parent
    return here.parents[2]


def _check(name: str, ok: bool, detail: str = "") -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _git(root: Path) -> tuple[bool, str]:
    git = shutil.which("git")
    if not git:
        return False, "git not found"
    try:
        proc = subprocess.run(
            [git, "fsck", "--no-progress"], cwd=str(root),
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout or "git fsck failed")[-500:]
    try:
        deleted = subprocess.run(
            [git, "ls-files", "--deleted"], cwd=str(root),
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    missing = [line for line in deleted.stdout.splitlines() if line.strip()]
    if missing:
        return False, "missing tracked files: " + ", ".join(missing[:10])
    return True, "git fsck ok"


def _verify_sums(root: Path) -> tuple[bool, str]:
    sums = root / "SHA256SUMS"
    if not sums.is_file():
        return True, "no SHA256SUMS"
    import hashlib

    bad = []
    for line in sums.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, rel = parts[0], parts[1].lstrip("*")
        path = root / rel
        if not path.is_file():
            bad.append(f"missing {rel}")
            continue
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h != digest:
            bad.append(f"sha mismatch {rel}")
    if bad:
        return False, "; ".join(bad[:5])
    return True, "SHA256SUMS ok"


def check_integrity(root: str | Path | None = None) -> dict:
    base = Path(root).expanduser().resolve() if root else tool_root()
    checks: list[dict] = []
    checks.append(_check("root", base.is_dir(), str(base)))
    runtime = (base / "RUNTIME.json").is_file()
    repo = (base / "pyproject.toml").is_file()
    checks.append(_check("package-marker", runtime or repo, "RUNTIME.json" if runtime else ("pyproject.toml" if repo else "missing")))
    checks.append(_check("aiflow-package", (base / "aiflow").is_dir(), str(base / "aiflow")))
    checks.append(_check("cc-skills-manifest", (base / "cc_skills" / "manifest.yaml").is_file(), str(base / "cc_skills" / "manifest.yaml")))

    kind = "runtime" if runtime else ("git-repo" if (base / ".git").is_dir() else "directory")
    can_online_repair = False
    if (base / ".git").is_dir():
        ok, detail = _git(base)
        checks.append(_check("git-fsck", ok, detail))
        can_online_repair = ok and shutil.which("git") is not None
    else:
        ok, detail = _verify_sums(base)
        checks.append(_check("checksums", ok, detail))

    version = ""
    for name in ("VERSION", "RUNTIME.json"):
        path = base / name
        if not path.is_file():
            continue
        try:
            if path.suffix == ".json":
                version = str(json.loads(path.read_text(encoding="utf-8")).get("version") or "")
            else:
                version = path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            pass
        if version:
            break
    if not version and repo:
        try:
            import re

            match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', (base / "pyproject.toml").read_text(encoding="utf-8"))
            version = match.group(1) if match else ""
        except OSError:
            pass
    checks.append(_check("version", bool(version), version or "missing VERSION/RUNTIME.json version"))

    ok = all(c["ok"] for c in checks)
    return {
        "ok": ok,
        "root": str(base),
        "kind": kind,
        "version": version,
        "checks": checks,
        "missing": [c["detail"] for c in checks if not c["ok"]],
        "can_online_repair": can_online_repair,
        "next_actions": [] if ok else (
            ["在线：git fetch/clone 修复（后续实现）"] if can_online_repair
            else ["离线：重新下载压缩包并解压，再打开启动器"]
        ),
    }
