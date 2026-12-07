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

import os
import shutil
from pathlib import Path

from aiflow.core.paths import TOOL_ROOT

ASSET_DIRS: tuple[str, ...] = ("roles", "playbooks", "skills")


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
    return result


def ensure_vault_seeded(vault_root: str | Path, *, dry_run: bool = False) -> dict:
    """Seed only when roles/playbooks/skills are missing; no-op otherwise."""
    missing = missing_assets(vault_root)
    if not missing:
        return {
            "ok": True,
            "vault": str(Path(vault_root).expanduser().resolve()),
            "seeded": [],
            "skipped": [{"name": name, "reason": "present"} for name in ASSET_DIRS],
            "warnings": [],
            "dry_run": dry_run,
        }
    result = seed_vault(vault_root, dry_run=dry_run)
    if result.get("seeded"):
        names = ", ".join(str(x.get("name")) for x in result["seeded"])
        result["warnings"].append(f"seeded missing vault assets: {names}")
    return result