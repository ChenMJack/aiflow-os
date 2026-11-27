"""Pack CLI（Phase 2 P2-6）：list/show/validate packs/。"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.packs import PACKS_DIR, load_pack, validate_pack
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "pack"


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def list_packs(*, root: str | Path | None = None):
    base = Path(root) if root else PACKS_DIR
    if not base.is_dir():
        return make_success(TOOL_NAME, data={"path": str(base), "packs": []})
    packs = []
    for path in sorted(base.glob("*/pack.yaml")):
        pack, pack_dir, err = load_pack(path)
        packs.append({
            "name": (pack or {}).get("name", path.parent.name),
            "industry": (pack or {}).get("industry"),
            "areas": len((pack or {}).get("areas") or []),
            "path": str(path),
            "error": err,
        })
    return make_success(TOOL_NAME, data={"path": str(base), "packs": packs})


def show_pack(name: str, *, root: str | Path | None = None, vault_root=None):
    pack, pack_dir, err = load_pack(name, packs_root=root)
    if err:
        return _failure(err, actions=["run `aiflow pack list`"])
    assert pack is not None and pack_dir is not None
    errors = validate_pack(pack, pack_dir, vault_root=vault_root)
    return make_success(
        TOOL_NAME,
        data={"path": str(pack_dir / "pack.yaml"), "pack": pack, "errors": errors},
    )


def validate_packs(*, root: str | Path | None = None, vault_root=None, aiflow_version=None):
    base = Path(root) if root else PACKS_DIR
    if not base.is_dir():
        return _failure(f"packs directory not found: {base}",
                        actions=["pass --root or create packs/"])
    results = []
    errors: list[dict] = []
    for path in sorted(base.glob("*/pack.yaml")):
        pack, pack_dir, err = load_pack(path)
        if err:
            errors.append({"type": "contract", "message": err})
            continue
        assert pack is not None and pack_dir is not None
        pack_errors = validate_pack(
            pack, pack_dir, vault_root=vault_root, aiflow_version=aiflow_version,
        )
        results.append({"name": path.parent.name, "path": str(path), "errors": pack_errors})
        for item in pack_errors:
            errors.append({"type": "contract", "message": f"{path}: {item}"})
    if errors:
        return make_failure(TOOL_NAME, errors=errors, data={"results": results})
    return make_success(TOOL_NAME, data={"path": str(base), "packs": results})