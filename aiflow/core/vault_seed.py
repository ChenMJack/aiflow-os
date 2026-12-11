"""Seed a vault root with the default roles/playbooks/skills.

The personal vault (`vault/`) is git-ignored and is the user's editable asset
store. A fresh machine, a green-pure runtime, or an isolated `--vault-root` may not
have `roles/` or `playbooks/` yet. `vault_seed/` in the tool root is the
tracked template; this module copies missing assets into the target vault.

Rules:
- never overwrite existing files unless `force=True`;
- never touch `projects/`, `personal/`, or `exports/`;
- return a plain dict so CLI/MCP callers can render it.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from aiflow.core.paths import TOOL_ROOT

ASSET_DIRS: tuple[str, ...] = ("roles", "playbooks", "skills")
MANIFEST_NAME = ".seed-manifest.json"


def seed_source_dir() -> Path:
    """Default seed directory; override with `AIFLOW_VAULT_SEED`."""
    env = os.environ.get("AIFLOW_VAULT_SEED")
    return Path(env).expanduser().resolve() if env else (TOOL_ROOT / "vault_seed")


def _has_assets(path: Path) -> bool:
    return path.is_dir() and any(p.is_file() for p in path.rglob("*"))


def missing_assets(vault_root: str | Path) -> list[str]:
    vault = Path(vault_root).expanduser().resolve()
    return [name for name in ASSET_DIRS if not _has_assets(vault / name)]


def seed_vault(
    vault_root: str | Path,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Copy missing roles/playbooks/skills from the seed into `vault_root`.

    Returns a dict with `ok`, `vault`, `source`, `seeded`, `skipped`,
    `warnings`, and `dry_run`. Existing files are preserved unless `force`.
    """
    vault = Path(vault_root).expanduser().resolve()
    source = seed_source_dir()
    result: dict = {
        "ok": True,
        "vault": str(vault),
        "source": str(source),
        "seeded": [],
        "skipped": [],
        "warnings": [],
        "dry_run": dry_run,
    }
    if not source.is_dir():
        result.update(
            ok=False,
            error=f"vault seed not found: {source}",
            warnings=[
                "set AIFLOW_VAULT_SEED to a directory containing roles/, playbooks/ and skills/, "
                "or copy your personal vault/roles, vault/playbooks and vault/skills there",
            ],
        )
        return result

    for name in ASSET_DIRS:
        src = source / name
        dst = vault / name
        if not src.is_dir():
            result["skipped"].append({"name": name, "reason": "seed source missing"})
            continue
        if _has_assets(dst) and not force:
            result["skipped"].append({"name": name, "reason": "target already has assets"})
            continue
        if dry_run:
            result["seeded"].append(
                {"name": name, "files": sum(1 for p in src.rglob("*") if p.is_file()), "planned": True}
            )
            continue
        copied = 0
        skipped = 0
        try:
            for path in src.rglob("*"):
                if not path.is_file():
                    continue
                rel = path.relative_to(src)
                target = dst / rel
                if target.exists() and not force:
                    skipped += 1
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                copied += 1
        except OSError as e:
            result.update(ok=False, error=f"cannot seed {name}: {e}")
            return result
        result["seeded"].append({"name": name, "files": copied, "skipped_existing": skipped})

    if not result["seeded"] and result["skipped"]:
        result["warnings"].append("vault already has roles/playbooks/skills; nothing seeded")
    if not dry_run:
        _record_seed_hashes(vault, source)
    return result


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _manifest_path(vault: Path) -> Path:
    return vault / MANIFEST_NAME


def _load_manifest(vault: Path) -> dict[str, str]:
    try:
        data = json.loads(_manifest_path(vault).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    files = data.get("files") if isinstance(data, dict) else None
    return {str(k): str(v) for k, v in files.items()} if isinstance(files, dict) else {}


def _save_manifest(vault: Path, files: dict[str, str]) -> None:
    path = _manifest_path(vault)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps({"version": 1, "files": files}, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


def _iter_seed_files(source: Path):
    for name in ASSET_DIRS:
        root = source / name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file():
                yield f"{name}/{path.relative_to(root).as_posix()}", path


def seed_status(vault_root: str | Path) -> dict:
    """Compare seed files against a vault without writing anything.

    status: missing / current / outdated (live == last seed, new seed differs) /
    modified (live differs from last seed) / drift-unmanaged (no manifest entry).
    """
    vault = Path(vault_root).expanduser().resolve()
    source = seed_source_dir()
    if not source.is_dir():
        return {"ok": False, "error": f"vault seed not found: {source}", "entries": []}
    manifest = _load_manifest(vault)
    entries: list[dict] = []
    for rel, src in _iter_seed_files(source):
        live = vault / rel
        seed_hash = _sha256(src)
        if not live.is_file():
            status = "missing"
            live_hash = None
        else:
            live_hash = _sha256(live)
            if live_hash == seed_hash:
                status = "current"
            else:
                old = manifest.get(rel)
                if old and live_hash == old:
                    status = "outdated"
                elif old:
                    status = "modified"
                else:
                    status = "drift-unmanaged"
        entries.append({
            "path": rel, "status": status,
            "seed_hash": seed_hash, "live_hash": live_hash,
        })
    counts: dict[str, int] = {}
    for entry in entries:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    return {
        "ok": True, "vault": str(vault), "source": str(source),
        "entries": entries, "counts": counts,
    }


def seed_upgrade(
    vault_root: str | Path,
    *,
    dry_run: bool = True,
    force: bool = False,
) -> dict:
    """Safely update seed-managed files.

    - missing / outdated: copy;
    - modified / drift-unmanaged: skip unless force;
    - current: no copy.
    """
    status = seed_status(vault_root)
    if not status.get("ok"):
        return status
    vault = Path(status["vault"])
    source = Path(status["source"])
    copied: list[str] = []
    conflicts: list[str] = []
    for entry in status["entries"]:
        rel = entry["path"]
        state = entry["status"]
        if state == "current":
            continue
        if state in {"missing", "outdated"} or force:
            if not dry_run:
                dst = vault / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / rel, dst)
            copied.append(rel)
        else:
            conflicts.append(rel)
    if not dry_run:
        manifest = _load_manifest(vault)
        for rel, src in _iter_seed_files(source):
            live = vault / rel
            if live.is_file() and _sha256(live) == _sha256(src):
                manifest[rel] = _sha256(src)
        _save_manifest(vault, manifest)
    return {
        "ok": True, "vault": str(vault), "source": str(source),
        "dry_run": dry_run, "copied": copied, "conflicts": conflicts,
        "counts": status["counts"], "force": force,
    }


def fill_missing_seed_files(vault_root: str | Path, *, dry_run: bool = False) -> list[str]:
    """Copy seed files that are absent from an existing vault (never overwrite)."""
    vault = Path(vault_root).expanduser().resolve()
    source = seed_source_dir()
    if not source.is_dir():
        return []
    copied: list[str] = []
    for rel, src in _iter_seed_files(source):
        dst = vault / rel
        if dst.exists():
            continue
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        copied.append(rel)
    if copied and not dry_run:
        _record_seed_hashes(vault, source)
    return copied


def _record_seed_hashes(vault: Path, source: Path) -> None:
    manifest = _load_manifest(vault)
    for rel, src in _iter_seed_files(source):
        live = vault / rel
        if live.is_file() and _sha256(live) == _sha256(src):
            manifest[rel] = _sha256(src)
    _save_manifest(vault, manifest)


def ensure_vault_seeded(vault_root: str | Path, *, dry_run: bool = False) -> dict:
    """Seed missing dirs and missing files; never overwrite existing files."""
    missing = missing_assets(vault_root)
    result = seed_vault(vault_root, dry_run=dry_run) if missing else {
        "ok": True,
        "vault": str(Path(vault_root).expanduser().resolve()),
        "source": str(seed_source_dir()),
        "seeded": [],
        "skipped": [{"name": name, "reason": "present"} for name in ASSET_DIRS],
        "warnings": [],
        "dry_run": dry_run,
    }
    if not result.get("ok"):
        return result
    extra = fill_missing_seed_files(vault_root, dry_run=dry_run)
    if result.get("seeded"):
        names = ", ".join(str(x.get("name")) for x in result["seeded"])
        result["warnings"].append(f"seeded missing vault assets: {names}")
    if extra:
        result["warnings"].append(f"seeded {len(extra)} missing seed file(s)")
        result["seeded_files"] = extra
    return result