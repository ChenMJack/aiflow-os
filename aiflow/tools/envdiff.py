"""环境 diff（W6-1）：比较两个 collect bundle。

位置：aiflow/tools/envdiff.py
依赖：标准库、aiflow.core.result。
被依赖：cli.py。

只读：不修改任何 bundle；输出 versions / profile / evidence 差异 + next_actions。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from aiflow.core.result import make_failure, make_success

_MISSING = "<missing>"


def _bundle_dir(path: str) -> Path | None:
    p = Path(path)
    if p.is_file() and p.name == "summary.json":
        return p.parent
    if p.is_dir():
        return p
    return None


def _load_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for key in sorted(obj, key=str):
            child = f"{prefix}.{key}" if prefix else str(key)
            out.update(_flatten(obj[key], child))
        return out

    if isinstance(obj, list) and all(
        isinstance(item, dict) and "name" in item for item in obj
    ):
        names = sorted(str(item["name"]) for item in obj)
        out[f"{prefix}._names" if prefix else "_names"] = names
        for item in obj:
            child = f"{prefix}[{item['name']}]" if prefix else f"[{item['name']}]"
            rest = {k: v for k, v in item.items() if k != "name"}
            out.update(_flatten(rest, child))
        return out

    key = prefix or "$"
    if isinstance(obj, list):
        out[key] = json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)
    else:
        out[key] = obj
    return out


def _severity(area: str, path: str) -> str:
    if area == "versions":
        return "warn"
    if area == "profile":
        if path in ("profile.root", "profile.name", "profile.deploy.host", "profile.deploy.service"):
            return "info"
        if path.startswith("profile.deploy."):
            return "info"
        return "warn"
    return "warn"


def _compare(
    dev: dict[str, Any], field: dict[str, Any], area: str
) -> list[dict[str, Any]]:
    diffs: list[dict[str, Any]] = []
    for key in sorted(set(dev) | set(field)):
        dv = dev.get(key, _MISSING)
        fv = field.get(key, _MISSING)
        if dv == fv:
            continue
        if dv is _MISSING:
            kind = "added_in_field"
        elif fv is _MISSING:
            kind = "removed_in_field"
        else:
            kind = "changed"
        path = f"{area}.{key}"
        diffs.append({
            "area": area,
            "path": path,
            "kind": kind,
            "dev": dv,
            "field": fv,
            "severity": _severity(area, path),
        })
    return diffs


def _compare_evidence(
    dev_entries: Any, field_entries: Any
) -> list[dict[str, Any]]:
    def by_source(entries: Any) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for item in entries or []:
            if isinstance(item, dict) and item.get("source"):
                out[str(item["source"])] = item
        return out

    dev = by_source(dev_entries)
    field = by_source(field_entries)
    diffs: list[dict[str, Any]] = []
    for source in sorted(set(dev) | set(field)):
        d = dev.get(source)
        f = field.get(source)
        if d is None or f is None:
            diffs.append({
                "area": "evidence", "path": f"evidence.{source}",
                "kind": "added_in_field" if d is None else "removed_in_field",
                "dev": "present" if d is not None else _MISSING,
                "field": "present" if f is not None else _MISSING,
                "severity": "warn",
            })
            continue
        for key in ("ok", "error", "bytes"):
            dv = d.get(key)
            fv = f.get(key)
            if dv != fv:
                diffs.append({
                    "area": "evidence",
                    "path": f"evidence.{source}.{key}",
                    "kind": "changed",
                    "dev": dv,
                    "field": fv,
                    "severity": "warn" if key in ("ok", "error") else "info",
                })
    return diffs


def _next_actions(differences: list[dict[str, Any]]) -> list[str]:
    actions: list[str] = []

    def add(value: str) -> None:
        if value not in actions:
            actions.append(value)

    for diff in differences:
        path = str(diff["path"])
        if diff["area"] == "versions":
            if "adapters" in path:
                add("compare build/deploy adapters between dev and field; install the missing adapter")
            else:
                add("compare toolchain/library versions; pin the field environment to dev")
        elif diff["area"] == "profile":
            if path in ("profile.type", "profile.chip", "profile.board"):
                add("confirm both bundles are from the same project/board/chip")
            elif path.startswith("profile.deploy."):
                add("deploy host/service differs: expected for dev vs field; verify intentionally")
            else:
                add("review profile differences; they may change build/deploy behavior")
        elif diff["area"] == "evidence":
            if path.endswith(".ok") or path.endswith(".error"):
                add("inspect the field bundle journal/dmesg; evidence collection failed or differs")
    return actions


def render_diff(data: dict[str, Any]) -> str:
    lines = ["# Environment Diff", ""]
    lines.append(f"Dev:   {data.get('dev_bundle')}")
    lines.append(f"Field: {data.get('field_bundle')}")
    lines.append("")
    if data.get("identical"):
        lines.append("No differences detected in bundle scope.")
        return "\n".join(lines)

    for area in ("versions", "profile", "evidence"):
        items = [d for d in data.get("differences", []) if d["area"] == area]
        if not items:
            continue
        lines.append(f"## {area}")
        for diff in items:
            lines.append(
                f"- [{diff['severity']}] {diff['path']}: "
                f"{diff['dev']!r} -> {diff['field']!r} ({diff['kind']})"
            )
        lines.append("")

    actions = data.get("next_actions") or []
    if actions:
        lines.append("## Next actions")
        lines.extend(f"- {a}" for a in actions)
    return "\n".join(lines)


def diff_bundles(dev_bundle: str, field_bundle: str) -> Any:
    """比较两个 collect bundle（只读）。"""
    t0 = time.monotonic()
    dev_dir = _bundle_dir(dev_bundle)
    field_dir = _bundle_dir(field_bundle)

    if dev_dir is None or not (dev_dir / "summary.json").exists():
        return make_failure(
            "diff",
            errors=[{"type": "env", "message": f"dev bundle not found or missing summary.json: {dev_bundle}"}],
            next_actions=["run `aiflow collect --profile <p>` to create a bundle"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    if field_dir is None or not (field_dir / "summary.json").exists():
        return make_failure(
            "diff",
            errors=[{"type": "env", "message": f"field bundle not found or missing summary.json: {field_bundle}"}],
            next_actions=["run `aiflow collect --profile <p>` on the field environment"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    dev_summary = _load_json(dev_dir / "summary.json") or {}
    field_summary = _load_json(field_dir / "summary.json") or {}
    dev_versions = _load_json(dev_dir / "versions.json")
    field_versions = _load_json(field_dir / "versions.json")
    dev_profile = _load_json(dev_dir / "profile_summary.json")
    field_profile = _load_json(field_dir / "profile_summary.json")

    differences: list[dict[str, Any]] = []

    if dev_versions is None or field_versions is None:
        differences.append({
            "area": "versions", "path": "versions.json", "kind": "missing",
            "dev": "present" if dev_versions is not None else _MISSING,
            "field": "present" if field_versions is not None else _MISSING,
            "severity": "warn",
        })
    else:
        differences.extend(
            _compare(_flatten(dev_versions), _flatten(field_versions), "versions")
        )

    if dev_profile is None or field_profile is None:
        differences.append({
            "area": "profile", "path": "profile_summary.json", "kind": "missing",
            "dev": "present" if dev_profile is not None else _MISSING,
            "field": "present" if field_profile is not None else _MISSING,
            "severity": "warn",
        })
    else:
        differences.extend(
            _compare(_flatten(dev_profile), _flatten(field_profile), "profile")
        )

    differences.extend(
        _compare_evidence(
            dev_summary.get("entries"), field_summary.get("entries"),
        )
    )

    by_area: dict[str, int] = {}
    for diff in differences:
        by_area[diff["area"]] = by_area.get(diff["area"], 0) + 1

    actions = _next_actions(differences)
    data = {
        "dev_bundle": str(dev_dir),
        "field_bundle": str(field_dir),
        "identical": not differences,
        "differences": differences,
        "summary": {
            "total": len(differences),
            "warn": sum(1 for d in differences if d["severity"] == "warn"),
            "by_area": dict(sorted(by_area.items())),
        },
        "next_actions": actions,
    }
    return make_success(
        "diff",
        data=data,
        raw_tail=render_diff(data),
        duration_ms=int((time.monotonic() - t0) * 1000),
    )