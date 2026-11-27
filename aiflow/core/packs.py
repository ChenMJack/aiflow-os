"""Industry pack loader/validator（Phase 2 P2-6）。

位置：aiflow/core/packs.py
依赖：aiflow.core.paths、aiflow.core.schema_lite、pyyaml。
被依赖：aiflow/tools/packs.py、cli.py、tests。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import TOOL_ROOT
from aiflow.core.schema_lite import validate

PACKS_DIR = TOOL_ROOT / "packs"
SCHEMA_PATH = TOOL_ROOT / "docs" / "schema" / "pack.schema.yaml"


def current_aiflow_version() -> str:
    try:
        from importlib.metadata import version
        return version("aiflow")
    except Exception:
        return "0.1.0"


def load_schema() -> tuple[dict[str, Any] | None, str | None]:
    if not SCHEMA_PATH.is_file():
        return None, f"pack schema not found: {SCHEMA_PATH}"
    try:
        schema = yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read pack schema: {e}"
    return (schema if isinstance(schema, dict) else None), None


def _version_tuple(text: str) -> tuple[int, ...] | None:
    nums = re.findall(r"\d+", str(text))
    if not nums:
        return None
    return tuple(int(x) for x in nums)


def _cmp(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    width = max(len(a), len(b))
    a = a + (0,) * (width - len(a))
    b = b + (0,) * (width - len(b))
    return (a > b) - (a < b)


def check_requires(pack: dict, aiflow_version: str | None = None) -> list[str]:
    req = (pack.get("requires") or {}).get("aiflow")
    if not req:
        return []
    current = aiflow_version or current_aiflow_version()
    m = re.fullmatch(r"(>=|==|>)\s*(\d+(?:\.\d+)*)", str(req).strip())
    if not m:
        return [f"unsupported requires.aiflow: {req!r} (use >= / == / >)"]
    op, want_s = m.groups()
    want = _version_tuple(want_s)
    cur = _version_tuple(current)
    if want is None or cur is None:
        return [f"cannot compare aiflow version: requires {req}, current {current}"]
    cmp = _cmp(cur, want)
    ok = (op == ">=" and cmp >= 0) or (op == "==" and cmp == 0) or (op == ">" and cmp > 0)
    return [] if ok else [f"requires aiflow {req}, current {current}"]


def load_pack(
    name_or_path: str | Path,
    *,
    packs_root: str | Path | None = None,
) -> tuple[dict[str, Any] | None, Path | None, str | None]:
    """加载 pack.yaml；返回 (pack, pack_dir, error)。"""
    root = Path(packs_root) if packs_root else PACKS_DIR
    raw = Path(name_or_path)
    if raw.is_absolute() or raw.name.endswith(".yaml") or raw.exists():
        pack_dir = raw.parent if raw.is_file() else raw
        path = raw if raw.is_file() else raw / "pack.yaml"
    else:
        pack_dir = root / raw
        path = pack_dir / "pack.yaml"
    if not path.is_file():
        return None, None, f"pack not found: {path}"
    try:
        pack = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return None, None, f"cannot read {path}: {e}"
    if not isinstance(pack, dict):
        return None, None, f"invalid pack mapping: {path}"
    return pack, pack_dir, None


def validate_pack(
    pack: dict,
    pack_dir: Path,
    *,
    aiflow_version: str | None = None,
    vault_root: str | Path | None = None,
) -> list[str]:
    schema, err = load_schema()
    if err:
        return [err]
    assert schema is not None
    errors = validate(pack, schema)

    missing = []
    for area in pack.get("areas", []) or []:
        for doc in area.get("docs", []) or []:
            if not (pack_dir / doc).is_file():
                missing.append(f"{area.get('id')}: {doc}")
    if missing:
        errors.append(f"missing docs: {missing}")

    if vault_root is not None:
        vault = Path(vault_root)
        for area in pack.get("areas", []) or []:
            for playbook in area.get("playbooks", []) or []:
                if not (vault / "playbooks" / f"{playbook}.yaml").is_file():
                    errors.append(f"area {area.get('id')}: missing playbook {playbook}")
            for role in area.get("roles", []) or []:
                if not (vault / "roles" / role / "role.yaml").is_file():
                    errors.append(f"area {area.get('id')}: missing role {role}")

    errors.extend(check_requires(pack, aiflow_version))
    return errors