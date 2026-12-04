"""安装向导完整性检查：repo / green-pure runtime 包。只读。"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

TOOL_NAME = "installer_integrity"


def tool_root(start: Path | None = None) -> Path:
    """找 pyproject.toml（repo）或 RUNTIME.json（green-pure runtime）所在目录。"""
    here = (start or Path(__file__)).resolve()
    for parent in [here, *here.parents]:
        if (parent / "RUNTIME.json").is_file() or (parent / "pyproject.toml").is_file():
            return parent
    return here.parents[2]


def _check(name: str, ok: bool, detail: str = "") -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _git(root: Path) -> tuple[bool, str, list[str]]:
    git = shutil.which("git")
    if not git:
        return False, "git not found", []
    try:
        proc = subprocess.run(
            [git, "fsck", "--no-progress"], cwd=str(root),
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc), []
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout or "git fsck failed")[-500:], []
    try:
        deleted = subprocess.run(
            [git, "ls-files", "--deleted"], cwd=str(root),
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc), []
    missing = [line for line in deleted.stdout.splitlines() if line.strip()]
    if missing:
        return False, "missing tracked files: " + ", ".join(missing[:10]), missing
    return True, "git fsck ok", []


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
    app_dir = base / "app" if (base / "app").is_dir() else base
    checks.append(_check("aiflow-package", (app_dir / "aiflow").is_dir(), str(app_dir / "aiflow")))
    checks.append(_check("cc-skills-manifest", (app_dir / "cc_skills" / "manifest.yaml").is_file(), str(app_dir / "cc_skills" / "manifest.yaml")))

    kind = "runtime" if runtime else ("git-repo" if (base / ".git").is_dir() else "directory")
    can_online_repair = False
    missing_files: list[str] = []
    if (base / ".git").is_dir():
        ok, detail, missing_files = _git(base)
        checks.append(_check("git-fsck", ok, detail))
        can_online_repair = shutil.which("git") is not None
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
                raw = json.loads(path.read_text(encoding="utf-8"))
                version = str(raw.get("aiflow_version") or raw.get("version") or "")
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
        "missing_files": missing_files,
        "can_online_repair": can_online_repair,
        "next_actions": [] if ok else (
            ["在线：git fetch + 补回缺失文件"] if can_online_repair
            else ["离线：重新下载压缩包并解压，再打开启动器"]
        ),
    }


def _git_ref_exists(git: str, base: Path, ref: str) -> bool:
    proc = subprocess.run(
        [git, "rev-parse", "--verify", "--quiet", ref], cwd=str(base),
        capture_output=True, text=True, timeout=15, check=False,
    )
    return proc.returncode == 0


def _repair_remote_head(base: Path) -> list[str]:
    """修复失效的 refs/remotes/origin/HEAD（指向已不存在的远端分支）。

    `git fsck` 会把它报成 "invalid sha1 pointer 0000…"；普通 fetch 不会修。
    只在本地改符号引用，不删任何分支；优先指向 origin/main，其次 origin/master
    或第一个远端分支，都没有则删除该便利引用。
    """
    git = shutil.which("git")
    if not git:
        return []
    ref = "refs/remotes/origin/HEAD"
    proc = subprocess.run(
        [git, "symbolic-ref", "-q", ref], cwd=str(base),
        capture_output=True, text=True, timeout=15, check=False,
    )
    if proc.returncode == 0:
        target = proc.stdout.strip()
        if target and _git_ref_exists(git, base, target):
            return []

    candidates = ["refs/remotes/origin/main", "refs/remotes/origin/master"]
    branches = subprocess.run(
        [git, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/"],
        cwd=str(base), capture_output=True, text=True, timeout=15, check=False,
    )
    for line in branches.stdout.splitlines():
        name = line.strip()
        if name and not name.endswith("/HEAD") and name not in candidates:
            candidates.append(name)

    chosen = next((c for c in candidates if _git_ref_exists(git, base, c)), None)
    if chosen:
        set_proc = subprocess.run(
            [git, "symbolic-ref", ref, chosen], cwd=str(base),
            capture_output=True, text=True, timeout=15, check=False,
        )
        if set_proc.returncode == 0:
            return [f"git symbolic-ref {ref} -> {chosen}"]
    delete_proc = subprocess.run(
        [git, "symbolic-ref", "--delete", ref], cwd=str(base),
        capture_output=True, text=True, timeout=15, check=False,
    )
    if delete_proc.returncode == 0:
        return [f"git symbolic-ref --delete {ref}"]
    reset_proc = subprocess.run(
        [git, "update-ref", "-d", ref], cwd=str(base),
        capture_output=True, text=True, timeout=15, check=False,
    )
    if reset_proc.returncode == 0:
        return [f"git update-ref -d {ref}"]
    return []


def repair_integrity(root: str | Path | None = None) -> dict:
    """在线修复 git 包：修 remote HEAD + fetch，只补回缺失的跟踪文件，不改用户改动。"""
    base = Path(root).expanduser().resolve() if root else tool_root()
    if not (base / ".git").is_dir():
        return {
            "ok": False,
            "error": "not a git repository; offline re-extract is required",
            "root": str(base),
        }
    git = shutil.which("git")
    if not git:
        return {"ok": False, "error": "git not found", "root": str(base)}
    actions: list[str] = _repair_remote_head(base)
    fetch_error = ""
    try:
        fetch = subprocess.run(
            [git, "fetch", "--all", "--prune"], cwd=str(base),
            capture_output=True, text=True, timeout=60, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        fetch_error = str(exc)
    else:
        actions.append("git fetch --all --prune")
        if fetch.returncode != 0:
            fetch_error = (fetch.stderr or fetch.stdout or "git fetch failed")[-500:]
    check = check_integrity(base)
    missing = list(check.get("missing_files") or [])
    if missing and fetch_error:
        return {
            "ok": False,
            "error": f"git fetch failed: {fetch_error}",
            "root": str(base),
            "actions": actions,
        }
    if missing:
        try:
            checkout = subprocess.run(
                [git, "checkout", "--", *missing], cwd=str(base),
                capture_output=True, text=True, timeout=30, check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": str(exc), "root": str(base), "actions": actions}
        actions.append(f"git checkout -- {len(missing)} missing file(s)")
        if checkout.returncode != 0:
            return {
                "ok": False,
                "error": (checkout.stderr or checkout.stdout or "git checkout failed")[-500:],
                "root": str(base),
                "actions": actions,
            }
    result = check_integrity(base)
    result["repaired"] = bool(result.get("ok"))
    result["actions"] = actions
    if fetch_error:
        # 不影响本地修复结果；仅提示网络问题（补缺失文件时才致命）。
        result["fetch_error"] = fetch_error
    return result
