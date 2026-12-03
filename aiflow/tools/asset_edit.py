"""Safe YAML asset editing（Phase 4 P4-2 backend）。

位置：aiflow/tools/asset_edit.py
依赖：aiflow.core.schema_lite、aiflow.core.state_machine、aiflow.core.vault_schema、pyyaml。
被依赖：cli.py、tests。

范围（v1，CLI-first；不做重 UI）：
- `aiflow edit role|playbook|state <name> --from <yaml>`：schema 校验 + diff；
- 默认 dry-run；`--yes` 才写；写前备份到 `vault/.history/<kind>/<name>/`；
- `aiflow edit history` / `rollback` 可查看/恢复版本；
- state 阶段变更默认必须满足状态机；`--force` 才绕过；
- 只写 vault，不写公司项目。
"""
from __future__ import annotations

import difflib
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.schema_lite import validate
from aiflow.core.state_machine import can_transition
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "edit"
KINDS = ("role", "playbook", "state")
_ROLE_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_PLAYBOOK_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_VERSION_RE = re.compile(r"^[0-9A-Za-z]+$")
_DIFF_LIMIT = 8000


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _name_re(kind: str):
    if kind == "state":
        return PROJECT_NAME_RE
    if kind == "playbook":
        return _PLAYBOOK_RE
    return _ROLE_RE


def _asset_path(kind: str, name: str, vault: Path) -> Path:
    if kind == "role":
        return vault / "roles" / name / "role.yaml"
    if kind == "playbook":
        return vault / "playbooks" / f"{name}.yaml"
    return vault / "projects" / name / "state.yaml"


def _history_dir(kind: str, name: str, vault: Path) -> Path:
    return vault / ".history" / kind / name


def _load_yaml_text(text: str) -> tuple[dict | None, str | None]:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return None, f"invalid YAML: {exc}"
    if not isinstance(data, dict):
        return None, "YAML root must be a mapping"
    return data, None


def _schema(kind: str) -> tuple[dict | None, str | None]:
    path = TOOL_ROOT / "docs" / "schema" / f"{kind}.schema.yaml"
    if not path.is_file():
        return None, f"schema not found: {path}"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return None, f"cannot read schema {path}: {exc}"
    return (data if isinstance(data, dict) else None), None


def _role_errors(data: dict, name: str) -> list[str]:
    schema, err = _schema("role")
    if err:
        return [err]
    errors = validate(data, schema or {})
    if data.get("name") != name:
        errors.append(f"name {data.get('name')!r} != asset name {name!r}")
    return errors


def _playbook_errors(data: dict, name: str, vault: Path) -> list[str]:
    schema, err = _schema("playbook")
    if err:
        return [err]
    errors = validate(data, schema or {})
    stages = data.get("stages") or []
    ids = [stage.get("id") for stage in stages if isinstance(stage, dict)]
    if len(ids) != len(set(ids)):
        errors.append(f"duplicate stage id: {ids}")
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        role = stage.get("role")
        if role == "conductor":
            continue
        if not (vault / "roles" / str(role) / "role.yaml").is_file():
            errors.append(f"stage {stage.get('id')!r}: role {role!r} not found in vault/roles")
    if data.get("name") != name:
        errors.append(f"name {data.get('name')!r} != asset name {name!r}")
    return errors


def _state_errors(
    data: dict,
    project: str,
    *,
    old: dict | None,
    allow_phase_change: bool,
) -> list[str]:
    schema, err = _schema("state")
    if err:
        return [err]
    errors = validate(data, schema or {})
    proj = data.get("project") if isinstance(data.get("project"), dict) else {}
    if proj.get("name") != project:
        errors.append(f"project.name {proj.get('name')!r} != project {project!r}")
    old_proj = (old or {}).get("project") if isinstance((old or {}).get("project"), dict) else {}
    old_phase = old_proj.get("phase")
    new_phase = proj.get("phase")
    if old_phase and new_phase and old_phase != new_phase and not allow_phase_change:
        if not can_transition(str(old_phase), str(new_phase)):
            errors.append(
                f"unsafe phase transition {old_phase!r} -> {new_phase!r} "
                "(use --force only for an intentional rollback)"
            )
    return errors


def _validate(kind: str, data: dict, name: str, vault: Path, old: dict | None, *, force: bool) -> list[str]:
    if kind == "role":
        return _role_errors(data, name)
    if kind == "playbook":
        return _playbook_errors(data, name, vault)
    return _state_errors(data, name, old=old, allow_phase_change=force)


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".aiflow-tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def _backup(path: Path, kind: str, name: str, vault: Path) -> Path:
    history = _history_dir(kind, name, vault)
    history.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = history / f"{stamp}.yaml"
    target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return target


def _diff(old: str, new: str, fromfile: str, tofile: str) -> str:
    lines = list(difflib.unified_diff(
        old.splitlines(), new.splitlines(), fromfile=fromfile, tofile=tofile, lineterm="",
    ))
    text = "\n".join(lines)
    return text[-_DIFF_LIMIT:] if len(text) > _DIFF_LIMIT else text


def edit(
    kind: str,
    name: str,
    *,
    from_file: str | Path,
    vault_root=None,
    yes: bool = False,
    force: bool = False,
):
    """校验并（默认 dry-run）写入一个 vault YAML 资产。"""
    if kind not in KINDS:
        return _failure(f"unknown kind: {kind!r}", actions=[f"choose from {KINDS}"])
    regex = _name_re(kind)
    if not regex.fullmatch(name or "") or name in {".", ".."}:
        return _failure(f"invalid {kind} name: {name!r}")
    vault = _vault_root(vault_root)
    path = _asset_path(kind, name, vault)
    if not path.is_file():
        return _failure(f"{kind} asset not found: {path}",
                        actions=["create it via scaffold/attach first; edit does not create new assets"])
    source = Path(from_file).expanduser()
    if not source.is_file():
        return _failure(f"source YAML not found: {source}")
    try:
        new_text = source.read_text(encoding="utf-8")
    except OSError as exc:
        return _failure(f"cannot read {source}: {exc}")
    new_data, err = _load_yaml_text(new_text)
    if err:
        return _failure(f"{source}: {err}")

    old_text = path.read_text(encoding="utf-8")
    old_data, old_err = _load_yaml_text(old_text)
    if old_err:
        return _failure(f"existing {path}: {old_err}")
    errors = _validate(kind, new_data or {}, name, vault, old_data, force=force)
    diff = _diff(old_text, new_text, str(path), f"{path} (proposed)")

    data = {
        "kind": kind,
        "name": name,
        "path": str(path),
        "source": str(source),
        "changed": old_text != new_text,
        "validation_errors": errors,
        "diff": diff,
        "dry_run": not yes,
    }
    if errors:
        return _failure(
            f"{kind} validation failed ({len(errors)} error(s))",
            actions=["fix the YAML and re-run; nothing was written"],
            data=data,
        )
    if not yes or old_text == new_text:
        return make_success(TOOL_NAME, data=data)

    try:
        backup = _backup(path, kind, name, vault)
        _atomic_write(path, new_text)
    except OSError as exc:
        return _failure(f"write failed: {exc}", data=data)
    return make_success(TOOL_NAME, data={**data, "dry_run": False, "backup": str(backup)})


def history(kind: str, name: str, *, vault_root=None):
    if kind not in KINDS:
        return _failure(f"unknown kind: {kind!r}")
    vault = _vault_root(vault_root)
    base = _history_dir(kind, name, vault)
    versions = []
    if base.is_dir():
        for path in sorted(base.glob("*.yaml"), reverse=True):
            stat = path.stat()
            versions.append({
                "version": path.stem,
                "path": str(path),
                "size": stat.st_size,
                "mtime": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(timespec="seconds"),
            })
    return make_success(TOOL_NAME, data={
        "kind": kind, "name": name, "history_dir": str(base), "versions": versions,
    })


def rollback(
    kind: str,
    name: str,
    *,
    version: str | None = None,
    vault_root=None,
    yes: bool = False,
    force: bool = False,
):
    """恢复历史版本（默认最新）；恢复前先备份当前文件。"""
    if kind not in KINDS:
        return _failure(f"unknown kind: {kind!r}")
    if version is not None and not _VERSION_RE.fullmatch(version):
        return _failure(f"invalid version: {version!r}")
    vault = _vault_root(vault_root)
    path = _asset_path(kind, name, vault)
    if not path.is_file():
        return _failure(f"{kind} asset not found: {path}")
    base = _history_dir(kind, name, vault)
    available = sorted(base.glob("*.yaml")) if base.is_dir() else []
    if not available:
        return _failure(f"no history for {kind} {name!r}", actions=["run an edit first"])
    chosen = (base / f"{version}.yaml") if version else available[-1]
    if not chosen.is_file():
        return _failure(f"version not found: {chosen.name}")

    old_text = path.read_text(encoding="utf-8")
    new_text = chosen.read_text(encoding="utf-8")
    new_data, err = _load_yaml_text(new_text)
    if err:
        return _failure(f"{chosen}: {err}")
    old_data, old_err = _load_yaml_text(old_text)
    if old_err:
        return _failure(f"existing {path}: {old_err}")
    errors = _validate(kind, new_data or {}, name, vault, old_data, force=force)
    diff = _diff(old_text, new_text, str(path), f"{chosen.name} (rollback)")
    data = {
        "kind": kind,
        "name": name,
        "path": str(path),
        "version": chosen.stem,
        "validation_errors": errors,
        "diff": diff,
        "dry_run": not yes,
    }
    if errors:
        return _failure(
            f"rollback target failed validation ({len(errors)} error(s))",
            actions=["use --force only if the phase transition is intentional"],
            data=data,
        )
    if not yes:
        return make_success(TOOL_NAME, data=data)
    try:
        backup = _backup(path, kind, name, vault)
        _atomic_write(path, new_text)
    except OSError as exc:
        return _failure(f"rollback write failed: {exc}", data=data)
    return make_success(TOOL_NAME, data={**data, "dry_run": False, "backup": str(backup)})

def _role_template(name: str) -> dict:
    return {
        "name": name,
        "version": 1,
        "purpose": "TODO: 一句话职责",
        "stages": ["development"],
        "model": "default",
        "inputs": ["state.yaml"],
        "outputs": ["handoffs/<task>/summary.md"],
        "read_first": ["state.yaml"],
        "do_not_read": [".env / 凭据 / 私钥"],
        "recommended_tools": ["brief", "retrieve"],
        "forbidden_actions": ["write_project", "deploy", "flash", "commit", "push"],
        "question_protocol": {"batch": True, "max_rounds": 3, "max_questions_per_round": 8},
        "stop_rules": {"max_tool_calls": 20, "max_wall_minutes": 30},
        "handoff": {"to": ["reviewer"], "files": ["summary.md"]},
        "eval": {"scenarios": ["C1"]},
    }


def _role_skill_template(name: str) -> str:
    return f"""---
name: {name}
description: TODO: 角色视角与检查表
---

# {name}

## 视角

TODO：这个角色回答什么问题。

## 检查表

- TODO

## 禁止

- 不写项目、不部署、不提交
"""


def _playbook_template(name: str) -> dict:
    return {
        "name": name,
        "version": 1,
        "description": "TODO: 一句话流程",
        "stages": [{
            "id": "start",
            "role": "conductor",
            "entry": "user starts this playbook",
            "outputs": ["vault/projects/<p>/handoffs/<task>/summary.md"],
        }],
        "budgets": {
            "max_review_loops": 3,
            "max_questions_per_role": 8,
            "max_question_rounds": 3,
        },
    }


def create_asset(
    kind: str,
    name: str,
    *,
    from_file: str | Path | None = None,
    vault_root=None,
    yes: bool = False,
    force: bool = False,
):
    """创建一个新的 role/playbook（默认 dry-run）；role 同时写最小 SKILL.md。"""
    if kind not in ("role", "playbook"):
        return _failure(f"create supports role/playbook, not {kind!r}")
    regex = _name_re(kind)
    if not regex.fullmatch(name or "") or name in {".", ".."}:
        return _failure(f"invalid {kind} name: {name!r}")
    vault = _vault_root(vault_root)
    path = _asset_path(kind, name, vault)
    if path.exists() and not force:
        return _failure(
            f"{kind} already exists: {path}",
            actions=["use `aiflow edit ...` to modify it, or pass --force"],
        )
    if path.exists() and force and from_file is None:
        return _failure(
            f"{kind} already exists: {path}",
            actions=["pass --from <yaml> to overwrite with history, or delete it first"],
        )

    if from_file is not None:
        source = Path(from_file).expanduser()
        if not source.is_file():
            return _failure(f"source YAML not found: {source}")
        try:
            text = source.read_text(encoding="utf-8")
        except OSError as exc:
            return _failure(f"cannot read {source}: {exc}")
        data, err = _load_yaml_text(text)
        if err:
            return _failure(f"{source}: {err}")
        source_display = str(source)
    else:
        data = _role_template(name) if kind == "role" else _playbook_template(name)
        text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        source_display = "(built-in template)"

    errors = _validate(kind, data or {}, name, vault, None, force=False)
    result = {
        "kind": kind,
        "name": name,
        "path": str(path),
        "source": source_display,
        "validation_errors": errors,
        "dry_run": not yes,
        "created": False,
    }
    if errors:
        return _failure(
            f"{kind} validation failed ({len(errors)} error(s))",
            actions=["fix the YAML and re-run; nothing was written"],
            data=result,
        )
    if not yes:
        return make_success(TOOL_NAME, data=result)

    if path.exists() and force and from_file is not None:
        return edit(kind, name, from_file=from_file, vault_root=vault, yes=True, force=False)
    try:
        _atomic_write(path, text)
        if kind == "role":
            skill_path = vault / "roles" / name / "SKILL.md"
            if not skill_path.exists():
                _atomic_write(skill_path, _role_skill_template(name))
        result["created"] = True
    except OSError as exc:
        return _failure(f"write failed: {exc}", data=result)
    return make_success(TOOL_NAME, data={**result, "dry_run": False})


def delete_asset(kind: str, name: str, *, vault_root=None, yes: bool = False):
    """把 role/playbook 移到 vault/.history/trash/（默认 dry-run）。"""
    if kind not in ("role", "playbook"):
        return _failure(f"delete supports role/playbook, not {kind!r}")
    regex = _name_re(kind)
    if not regex.fullmatch(name or "") or name in {".", ".."}:
        return _failure(f"invalid {kind} name: {name!r}")
    vault = _vault_root(vault_root)
    path = _asset_path(kind, name, vault)
    if not path.exists():
        return _failure(f"{kind} not found: {path}")
    from aiflow.core import session_lock

    locks = session_lock.active_locks(vault)
    if locks:
        lock = locks[0]
        return _failure(
            f"stage {lock.get('stage')!r} (project {lock.get('project')!r}) is running; "
            "finish it before deleting assets"
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target_dir = vault / ".history" / "trash" / kind / name / stamp
    result = {
        "kind": kind,
        "name": name,
        "path": str(path),
        "trash": str(target_dir),
        "dry_run": not yes,
        "deleted": False,
    }
    if not yes:
        return make_success(TOOL_NAME, data=result)
    try:
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        source = path if kind == "playbook" else path.parent
        if kind == "playbook":
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / path.name
        else:
            target = target_dir
        shutil.move(str(source), str(target))
        result["deleted"] = True
    except OSError as exc:
        return _failure(f"move to trash failed: {exc}", data=result)
    return make_success(TOOL_NAME, data={**result, "dry_run": False})
