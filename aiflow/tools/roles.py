"""Role CLI（Phase 1 P1-4）：list/show/validate vault/roles。

位置：aiflow/tools/roles.py
依赖：aiflow.core.schema_lite、aiflow.core.paths、pyyaml。
被依赖：cli.py。
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.role_guard import guard as _guard
from aiflow.core.schema_lite import validate

TOOL_NAME = "role"
_ROLE_RE = re.compile(r"^[a-z][a-z0-9_-]*$")


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _roles_dir(vault_root: str | Path | None) -> Path:
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    return vault / "roles"


def _load_schema() -> tuple[dict | None, str | None]:
    path = TOOL_ROOT / "docs" / "schema" / "role.schema.yaml"
    if not path.is_file():
        return None, f"role schema not found: {path}"
    try:
        schema = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read role schema: {e}"
    return (schema if isinstance(schema, dict) else None), None


def _load_role(path: Path) -> tuple[dict | None, str | None]:
    try:
        role = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {path}: {e}"
    if not isinstance(role, dict):
        return None, f"invalid role mapping: {path}"
    return role, None


def list_roles(*, vault_root: str | Path | None = None):
    base = _roles_dir(vault_root)
    if not base.is_dir():
        return make_success(TOOL_NAME, data={"path": str(base), "roles": []})
    roles = []
    for directory in sorted(p for p in base.iterdir() if p.is_dir()):
        path = directory / "role.yaml"
        if not path.is_file():
            continue
        role, err = _load_role(path)
        roles.append({
            "name": directory.name,
            "path": str(path),
            "version": (role or {}).get("version"),
            "purpose": (role or {}).get("purpose"),
            "stages": (role or {}).get("stages") or [],
            "model": (role or {}).get("model"),
            "read_only": bool((role or {}).get("read_only")),
            "error": err,
        })
    return make_success(TOOL_NAME, data={"path": str(base), "roles": roles})


def show_role(name: str, *, vault_root: str | Path | None = None):
    if not _ROLE_RE.fullmatch(name or ""):
        return _failure(f"invalid role name: {name!r}")
    path = _roles_dir(vault_root) / name / "role.yaml"
    if not path.is_file():
        return _failure(f"role not found: {path}",
                        actions=["run `aiflow role list` to see available roles"])
    role, err = _load_role(path)
    if err:
        return _failure(err)
    schema, serr = _load_schema()
    if serr:
        return _failure(serr)
    assert schema is not None
    errors = validate(role, schema)
    if role.get("name") != path.parent.name:
        errors.append(f"name {role.get('name')!r} != directory {path.parent.name!r}")
    return make_success(
        TOOL_NAME,
        data={"path": str(path), "role": role, "schema_errors": errors},
    )


def guard_role(
    name: str,
    action: str,
    *,
    tool: str | None = None,
    vault_root: str | Path | None = None,
):
    allowed, reason = _guard(name, action, tool=tool, vault_root=vault_root)
    if allowed:
        return make_success(TOOL_NAME, data={
            "role": name, "action": action, "tool": tool, "allowed": True, "reason": reason,
        })
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "policy_denied", "message": reason}],
        data={"role": name, "action": action, "tool": tool, "allowed": False},
    )


def validate_roles(*, vault_root: str | Path | None = None):
    base = _roles_dir(vault_root)
    if not base.is_dir():
        return _failure(f"vault roles directory not found: {base}",
                        actions=["create vault/roles or pass --vault-root"])
    schema, err = _load_schema()
    if err:
        return _failure(err)
    assert schema is not None

    results = []
    errors: list[dict] = []
    for directory in sorted(p for p in base.iterdir() if p.is_dir()):
        path = directory / "role.yaml"
        if not path.is_file():
            errors.append({"type": "contract", "message": f"{directory}: missing role.yaml"})
            continue
        role, lerr = _load_role(path)
        if lerr:
            errors.append({"type": "contract", "message": lerr})
            continue
        role_errors = validate(role, schema)
        if role.get("name") != directory.name:
            role_errors.append(
                f"name {role.get('name')!r} != directory {directory.name!r}"
            )
        results.append({"name": directory.name, "path": str(path), "errors": role_errors})
        for item in role_errors:
            errors.append({"type": "contract", "message": f"{path}: {item}"})

    if errors:
        return make_failure(TOOL_NAME, errors=errors, data={"results": results})
    return make_success(TOOL_NAME, data={"path": str(base), "roles": results})