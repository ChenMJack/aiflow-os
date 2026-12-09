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
from aiflow.core.vault_schema import (
    AGENT_ONLY,
    COST_TIERS,
    EXECUTIONS,
    FAMILIES,
    HAT_ELIGIBLE,
    LADDERS,
    USER_GATE_IDS,
)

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

    # ADR-102 role-plan metadata / execution policy.
    family = pb.get("family")
    if family is not None and family not in FAMILIES:
        errors.append(f"unknown family {family!r}")
    ladder = pb.get("ladder")
    if ladder is not None and ladder not in LADDERS:
        errors.append(f"unknown ladder {ladder!r}")
    cost = pb.get("cost_profile")
    if isinstance(cost, dict):
        tier = cost.get("tier")
        if tier is not None and tier not in COST_TIERS:
            errors.append(f"unknown cost tier {tier!r}")
    for i, gate in enumerate(pb.get("user_gates") or []):
        if not isinstance(gate, dict):
            continue
        gid = gate.get("id")
        if gid is not None and gid not in USER_GATE_IDS:
            errors.append(f"user_gates[{i}]: unknown gate {gid!r}")

    min_roles = pb.get("min_roles")
    max_roles = pb.get("max_roles")
    if isinstance(min_roles, int) and isinstance(max_roles, int) and min_roles > max_roles:
        errors.append(f"min_roles {min_roles} > max_roles {max_roles}")

    worker_roles: set[str] = set()
    required_roles: set[str] = set()
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        role = str(stage.get("role") or "")
        if role == "conductor":
            execution = stage.get("execution")
            if execution is not None and execution != "conductor":
                errors.append(
                    f"stage {stage.get('id')!r}: conductor stage execution must be 'conductor'"
                )
            continue
        worker_roles.add(role)
        gate = str(stage.get("gate") or "required")
        if gate not in {"required", "optional", "skip_if_clear"}:
            errors.append(f"stage {stage.get('id')!r}: unknown gate {gate!r}")
        if gate == "required":
            required_roles.add(role)
        execution = stage.get("execution")
        if execution is None:
            continue
        if execution not in EXECUTIONS:
            errors.append(f"stage {stage.get('id')!r}: unknown execution {execution!r}")
            continue
        if execution == "conductor":
            errors.append(
                f"stage {stage.get('id')!r}: non-conductor role cannot use execution 'conductor'"
            )
        if execution == "hat" and role not in HAT_ELIGIBLE:
            errors.append(
                f"stage {stage.get('id')!r}: role {role!r} is agent-only, not hat-eligible"
            )
        if role == "reviewer" and execution != "agent":
            errors.append(f"stage {stage.get('id')!r}: reviewer must run as agent")

    worker_total = len(worker_roles)
    worker_required = len(required_roles)
    if isinstance(min_roles, int) and worker_required < min_roles:
        errors.append(f"min_roles {min_roles} > required worker roles {worker_required}")
    if isinstance(max_roles, int) and worker_total > max_roles:
        errors.append(f"max_roles {max_roles} < worker roles {worker_total}")

    replaced_by = pb.get("replaced_by")
    if replaced_by and not (path.parent / f"{replaced_by}.yaml").is_file():
        errors.append(f"replaced_by {replaced_by!r} not found in {path.parent}")
    return errors


def _role_plan(pb: dict) -> list[dict]:
    """Derived view of stages for selection panels; stages remain the source."""
    plan: list[dict] = []
    for stage in pb.get("stages") or []:
        if not isinstance(stage, dict):
            continue
        role = str(stage.get("role") or "")
        execution = stage.get("execution")
        if execution is None:
            execution = "conductor" if role == "conductor" else "agent"
        plan.append({
            "id": stage.get("id"),
            "role": role,
            "execution": execution,
            "gate": stage.get("gate") or "required",
            "inputs": stage.get("inputs") or [],
            "outputs": stage.get("outputs") or [],
            "budget": stage.get("budget") or {},
            "model_hint": stage.get("model_hint"),
            "worker": role != "conductor",
        })
    return plan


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
        playbook = pb or {}
        items.append({
            "name": path.stem,
            "path": str(path),
            "version": playbook.get("version"),
            "description": playbook.get("description") or "",
            "family": playbook.get("family"),
            "variant": playbook.get("variant"),
            "ladder": playbook.get("ladder"),
            "complexity": playbook.get("complexity"),
            "when_to_use": playbook.get("when_to_use") or "",
            "not_for": playbook.get("not_for") or "",
            "min_roles": playbook.get("min_roles"),
            "max_roles": playbook.get("max_roles"),
            "cost_profile": playbook.get("cost_profile") or {},
            "user_gates": playbook.get("user_gates") or [],
            "deprecated": bool(playbook.get("deprecated")),
            "replaced_by": playbook.get("replaced_by"),
            "stages": len(stages),
            "stage_ids": [str(s.get("id")) for s in stages if s.get("id")],
            "roles": sorted({
                str(s.get("role")) for s in stages
                if s.get("role") and str(s.get("role")) != "conductor"
            }),
            "role_plan": _role_plan(playbook),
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
        data={
            "path": str(path),
            "playbook": pb,
            "schema_errors": errors,
            "role_plan": _role_plan(pb),
        },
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