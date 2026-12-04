"""Playbook CLI（Phase 1 P1-4）：list/show/validate vault/playbooks。

位置：aiflow/tools/playbooks.py
依赖：aiflow.core.schema_lite、aiflow.core.paths、pyyaml。
被依赖：cli.py。
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.schema_lite import validate
from aiflow.core.state_machine import PHASES

TOOL_NAME = "playbook"
_PLAYBOOK_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _playbooks_dir(vault_root: str | Path | None) -> Path:
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "playbooks"


def _roles_dir(vault_root: str | Path | None) -> Path:
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "roles"


def _load_schema() -> tuple[dict | None, str | None]:
    path = TOOL_ROOT / "docs" / "schema" / "playbook.schema.yaml"
    if not path.is_file():
        return None, f"playbook schema not found: {path}"
    try:
        schema = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read playbook schema: {e}"
    return (schema if isinstance(schema, dict) else None), None


def _load_playbook(path: Path) -> tuple[dict | None, str | None]:
    try:
        pb = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {path}: {e}"
    if not isinstance(pb, dict):
        return None, f"invalid playbook mapping: {path}"
    return pb, None


def _ref_errors(pb: dict, path: Path, roles_dir: Path) -> list[str]:
    errors: list[str] = []
    stages = pb.get("stages") or []
    ids = [s.get("id") for s in stages if isinstance(s, dict)]
    if len(ids) != len(set(ids)):
        errors.append(f"duplicate stage id: {ids}")
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        role = stage.get("role")
        if role == "conductor":
            continue
        if not (roles_dir / str(role) / "role.yaml").is_file():
            errors.append(f"stage {stage.get('id')!r}: role {role!r} not found in vault/roles")
    if pb.get("name") != path.stem:
        errors.append(f"name {pb.get('name')!r} != file stem {path.stem!r}")

    # next.routes：引用的 playbook 必须存在，phase 必须是已知状态。
    next_cfg = pb.get("next")
    if isinstance(next_cfg, dict):
        for i, route in enumerate(next_cfg.get("routes") or []):
            if not isinstance(route, dict):
                continue
            target = str(route.get("playbook") or "")
            if not (path.parent / f"{target}.yaml").is_file():
                errors.append(
                    f"next.routes[{i}]: playbook {target!r} not found in {path.parent}"
                )
            phase = str(route.get("phase") or "")
            if phase not in PHASES:
                errors.append(f"next.routes[{i}]: unknown phase {phase!r}")
    return errors


def list_playbooks(*, vault_root: str | Path | None = None):
    base = _playbooks_dir(vault_root)
    if not base.is_dir():
        return make_success(
            TOOL_NAME,
            data={"path": str(base), "playbooks": []},
            warnings=[
                f"vault playbooks not found: {base}; set AIFLOW_VAULT_ROOT "
                "or pass --vault-root"
            ],
        )
    items = []
    for path in sorted(base.glob("*.yaml")):
        pb, err = _load_playbook(path)
        stages = [s for s in ((pb or {}).get("stages") or []) if isinstance(s, dict)]
        items.append({
            "name": path.stem,
            "path": str(path),
            "version": (pb or {}).get("version"),
            "description": (pb or {}).get("description") or "",
            "stages": len(stages),
            "stage_ids": [str(s.get("id")) for s in stages if s.get("id")],
            "roles": sorted({
                str(s.get("role")) for s in stages
                if s.get("role") and str(s.get("role")) != "conductor"
            }),
            "error": err,
        })
    warnings = []
    if not items:
        warnings.append(
            f"no playbooks at {base}; set AIFLOW_VAULT_ROOT or pass --vault-root"
        )
    return make_success(TOOL_NAME, data={"path": str(base), "playbooks": items}, warnings=warnings)


def show_playbook(name: str, *, vault_root: str | Path | None = None):
    if not _PLAYBOOK_RE.fullmatch(name or ""):
        return _failure(f"invalid playbook name: {name!r}")
    path = _playbooks_dir(vault_root) / f"{name}.yaml"
    if not path.is_file():
        return _failure(
            f"playbook not found: {path}",
            actions=[
                "run `aiflow playbook list` to see available playbooks",
                "if using green-pure runtime, set AIFLOW_VAULT_ROOT or pass --vault-root",
            ],
        )
    pb, err = _load_playbook(path)
    if err:
        return _failure(err)
    schema, serr = _load_schema()
    if serr:
        return _failure(serr)
    assert schema is not None
    errors = validate(pb, schema) + _ref_errors(pb, path, _roles_dir(vault_root))
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "playbook": pb, "schema_errors": errors},
    )


def validate_playbooks(*, vault_root: str | Path | None = None):
    base = _playbooks_dir(vault_root)
    if not base.is_dir():
        return _failure(f"vault playbooks directory not found: {base}",
                        actions=["create vault/playbooks or pass --vault-root"])
    schema, err = _load_schema()
    if err:
        return _failure(err)
    assert schema is not None

    results = []
    errors: list[dict] = []
    for path in sorted(base.glob("*.yaml")):
        pb, lerr = _load_playbook(path)
        if lerr:
            errors.append({"type": "contract", "message": lerr})
            continue
        pb_errors = validate(pb, schema) + _ref_errors(pb, path, _roles_dir(vault_root))
        results.append({"name": path.stem, "path": str(path), "errors": pb_errors})
        for item in pb_errors:
            errors.append({"type": "contract", "message": f"{path}: {item}"})

    if errors:
        return make_failure(TOOL_NAME, errors=errors, data={"results": results})
    return make_success(TOOL_NAME, data={"path": str(base), "playbooks": results})