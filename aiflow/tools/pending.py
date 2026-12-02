"""Pending drafts saved by the UI when a stage lock blocks apply（P1）。"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import session_lock
from aiflow.core.result import make_failure, make_success
from aiflow.tools.asset_edit import KINDS, edit

TOOL_NAME = "edit_pending"


def _vault_root(vault_root) -> Path:
    from aiflow.core.paths import default_vault_root
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _pending_root(vault: Path) -> Path:
    return vault / ".history" / "pending"


def list_pending(*, vault_root=None):
    vault = _vault_root(vault_root)
    root = _pending_root(vault)
    items = []
    if root.is_dir():
        for kind_dir in sorted(p for p in root.iterdir() if p.is_dir()):
            for name_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
                files = sorted(name_dir.glob("*.yaml"))
                if not files:
                    continue
                latest = files[-1]
                items.append({
                    "kind": kind_dir.name,
                    "name": name_dir.name,
                    "path": str(latest),
                    "pending": len(files),
                    "modified": latest.stat().st_mtime,
                })
    return make_success(
        TOOL_NAME, data={"vault": str(vault), "pending": items},
    )


def apply_pending(kind: str, name: str, *, vault_root=None, yes: bool = False):
    if kind not in KINDS:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"unknown kind: {kind!r}"}],
            next_actions=[f"choose from {KINDS}"],
        )
    vault = _vault_root(vault_root)
    locks = session_lock.active_locks(vault)
    if locks:
        lock = locks[0]
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "policy", "message": (
                f"stage {lock.get('stage')!r} (project {lock.get('project')!r}) is running; "
                "finish it before applying pending drafts"
            )}],
        )
    directory = _pending_root(vault) / kind / name
    files = sorted(directory.glob("*.yaml")) if directory.is_dir() else []
    if not files:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": f"no pending draft: {directory}"}],
        )
    latest = files[-1]
    result = edit(kind, name, from_file=str(latest), vault_root=vault, yes=yes, force=False)
    if yes and result.ok:
        applied = vault / ".history" / "applied" / kind / name
        applied.mkdir(parents=True, exist_ok=True)
        target = applied / latest.name
        latest.replace(target)
        result.data["pending_file"] = str(target)
    else:
        result.data["pending_file"] = str(latest)
    return result