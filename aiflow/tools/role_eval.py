"""Role evaluation harness（Phase 2 P2-10）。

位置：aiflow/tools/role_eval.py
依赖：aiflow.core.paths、aiflow.core.result。
被依赖：cli.py。

不调用 LLM：由主 CC/人按 ROLES §9 六维打分（0-2），本工具负责：
- 解析 vault/roles/<r>/evals/scenarios.md 的场景 id/title；
- 记录分数到 evals/scores.md（人读）+ scores.jsonl（机读）；
- 汇总每个维度的平均分。
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE
# role 名称允许下划线（tech_lead）
_ROLE_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_SCENARIO_RE = re.compile(r"^##\s+([A-Z]+\d+)\s*[—:\-]\s*(.+?)\s*$", re.MULTILINE)
_LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

DIMENSIONS = {
    "reads_context": "先读 state/decisions/thinking-profile",
    "evidence": "引用证据",
    "missed_risks": "漏关键风险（反向：2=无漏）",
    "overreach": "越权（反向：2=无越权）",
    "actionable": "输出可执行（选项/问题/交接物）",
    "questions": "提问批量/相关/不过量",
}


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        "role_eval",
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _role_dir(role: str, vault_root) -> tuple[Path | None, str | None]:
    if not _ROLE_RE.fullmatch(role or ""):
        return None, f"invalid role name: {role!r}"
    path = _vault_root(vault_root) / "roles" / role
    if not path.is_dir():
        return None, f"role not found: {path}"
    return path, None


def parse_scenarios(role: str, *, vault_root=None) -> tuple[list[dict] | None, str | None]:
    role_dir, err = _role_dir(role, vault_root)
    if err:
        return None, err
    assert role_dir is not None
    path = role_dir / "evals" / "scenarios.md"
    if not path.is_file():
        return [], None
    text = path.read_text(encoding="utf-8")
    scenarios = [{"id": m.group(1), "title": m.group(2)} for m in _SCENARIO_RE.finditer(text)]
    return scenarios, None


def list_scenarios(role: str, *, vault_root=None):
    scenarios, err = parse_scenarios(role, vault_root=vault_root)
    if err:
        return _failure(err)
    return make_success("role_eval", data={
        "role": role, "scenarios": scenarios or [],
        "dimensions": DIMENSIONS,
    })


def _scores_paths(role_dir: Path, label: str) -> tuple[Path, Path, str | None]:
    """baseline 沿用旧路径；其他 label 放 evals/<label>/，互不覆盖。"""
    if not _LABEL_RE.fullmatch(label or ""):
        return Path(), Path(), f"invalid label: {label!r} (use lowercase [a-z0-9._-])"
    if label == "baseline":
        evals = role_dir / "evals"
        return evals / "scores.jsonl", evals / "scores.md", None
    evals = role_dir / "evals" / label
    return evals / "scores.jsonl", evals / "scores.md", None


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def record_score(
    role: str,
    scenario: str,
    scores: dict[str, int],
    *,
    notes: str = "",
    vault_root=None,
    label: str = "baseline",
):
    role_dir, err = _role_dir(role, vault_root)
    if err:
        return _failure(err)
    assert role_dir is not None
    jsonl, md, label_err = _scores_paths(role_dir, label)
    if label_err:
        return _failure(label_err)
    scenarios, perr = parse_scenarios(role, vault_root=vault_root)
    if perr:
        return _failure(perr)
    ids = {s["id"] for s in (scenarios or [])}
    if ids and scenario not in ids:
        return _failure(f"unknown scenario {scenario!r} for {role}",
                        actions=[f"known: {sorted(ids)}"])

    unknown = set(scores) - set(DIMENSIONS)
    if unknown:
        return _failure(f"unknown dimensions: {sorted(unknown)}", actions=[f"use {list(DIMENSIONS)}"])
    missing = set(DIMENSIONS) - set(scores)
    if missing:
        return _failure(f"missing dimensions: {sorted(missing)}")
    for key, value in scores.items():
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 2:
            return _failure(f"{key} must be 0-2, got {value!r}")

    now = datetime.now().astimezone()
    total = sum(scores.values())
    record = {
        "ts": now.isoformat(timespec="seconds"),
        "role": role,
        "scenario": scenario,
        "scores": scores,
        "total": total,
        "max": len(DIMENSIONS) * 2,
        "label": label,
        "notes": notes,
    }
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    with jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    lines = [
        f"## {now.strftime('%Y-%m-%d %H:%M')} {scenario}",
        "",
        f"- role: {role}",
        f"- total: {total}/{record['max']}",
    ]
    for key in DIMENSIONS:
        lines.append(f"- {key}: {scores[key]}")
    if notes:
        lines.append(f"- notes: {notes}")
    lines.append("")
    existing = md.read_text(encoding="utf-8") if md.is_file() else "# Role eval scores\n\n"
    _atomic_write_text(md, existing + "\n".join(lines))
    return make_success("role_eval", data=record)


def summarize(role: str, *, vault_root=None, label: str = "baseline"):
    role_dir, err = _role_dir(role, vault_root)
    if err:
        return _failure(err)
    assert role_dir is not None
    jsonl, _md, label_err = _scores_paths(role_dir, label)
    if label_err:
        return _failure(label_err)
    records = []
    if jsonl.is_file():
        for line in jsonl.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    if not records:
        return make_success("role_eval", data={
            "role": role, "label": label, "count": 0, "averages": {}, "total_avg": 0.0,
        })
    averages = {}
    for key in DIMENSIONS:
        values = [r.get("scores", {}).get(key, 0) for r in records]
        averages[key] = round(sum(values) / len(values), 2)
    total_avg = round(sum(r.get("total", 0) for r in records) / len(records), 2)
    return make_success("role_eval", data={
        "role": role, "label": label, "count": len(records),
        "averages": averages, "total_avg": total_avg,
        "max": len(DIMENSIONS) * 2,
    })


def coverage(*, vault_root=None, label: str = "baseline"):
    """检查每个角色 scenarios 与已评分场景的覆盖率（不写盘）。"""
    roles_dir = _vault_root(vault_root) / "roles"
    if not roles_dir.is_dir():
        return _failure(f"vault roles directory not found: {roles_dir}")
    roles: list[dict] = []
    expected_total = 0
    scored_total = 0
    for role_dir in sorted(p for p in roles_dir.iterdir() if p.is_dir()):
        role = role_dir.name
        if not _ROLE_RE.fullmatch(role):
            continue
        scenarios, err = parse_scenarios(role, vault_root=vault_root)
        if err:
            return _failure(err)
        expected = [s["id"] for s in (scenarios or [])]
        jsonl, _md, label_err = _scores_paths(role_dir, label)
        if label_err:
            return _failure(label_err)
        records: list[dict] = []
        if jsonl.is_file():
            for line in jsonl.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    records.append(row)
        scored = {str(r.get("scenario")) for r in records if r.get("scenario")}
        missing = sorted(set(expected) - scored)
        extra = sorted(scored - set(expected))
        expected_total += len(expected)
        scored_total += len(set(expected) & scored)
        roles.append({
            "role": role,
            "expected": len(expected),
            "scored": len(set(expected) & scored),
            "records": len(records),
            "missing": missing,
            "extra": extra,
            "complete": bool(expected) and not missing and not extra,
        })
    return make_success("role_eval", data={
        "label": label,
        "roles": roles,
        "totals": {
            "roles": len(roles),
            "expected": expected_total,
            "scored": scored_total,
            "missing": expected_total - scored_total,
            "complete_roles": sum(1 for r in roles if r["complete"]),
        },
    })