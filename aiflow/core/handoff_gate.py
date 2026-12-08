"""Handoff frontmatter + 文件级质量门（Phase 1 P1-3）。

单一来源：CLI `handoff check` 与契约测试共用。
字段/状态来自 docs/VAULT.md §3.2-3.3；schema 对应 docs/schema/handoff.schema.yaml。
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from aiflow.core.paths import TOOL_ROOT
from aiflow.core.schema_lite import validate
from aiflow.core.textio import normalize_newlines
from aiflow.core.vault_schema import ROLES

STATUSES: tuple[str, ...] = (
    "draft", "needs_user_answers", "ready_for_review", "verified",
    "approved", "changes_requested", "done", "blocked",
)
CONFIDENCE: tuple[str, ...] = ("verified", "inferred", "unknown")
REQUIRED_FIELDS: tuple[str, ...] = (
    "task_id", "author_role", "created_at", "status", "evidence_refs", "confidence",
)
ALLOWED_EXTRA_FIELDS = {"build_ok", "parent_risk", "followup_of"}
NEXT_STAGES: tuple[str, ...] = ("development", "review", "test", "git")

_TASK_RE = re.compile(r"^T-[0-9A-Za-z-]+$")
_CREATED_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([+-][0-9]{2}:[0-9]{2}|Z)$"
)
_AUTHORS = set(ROLES) | {"conductor"}

CONFIDENCE_ALIASES: dict[str, str] = {
    "verified": "verified",
    "inferred": "inferred",
    "unknown": "unknown",
    "high": "inferred",
    "medium": "inferred",
    "low": "unknown",
    "mixed": "inferred",
}


def normalize_confidence(raw: object) -> str | None:
    """把 high/medium/low/mixed 以及 'mixed (verified/inferred)' 归一到 schema 值。"""
    text = re.sub(r"[（(][^)）]*[)）]", "", str(raw or "")).strip().lower()
    if text in CONFIDENCE_ALIASES:
        return CONFIDENCE_ALIASES[text]
    for part in re.split(r"[^a-z]+", text):
        if part in CONFIDENCE_ALIASES:
            return CONFIDENCE_ALIASES[part]
    return None


def _needs_yaml_quote(value: str) -> bool:
    """Plain scalar/list value that YAML would misread as a nested mapping."""
    if not value:
        return False
    if value[0] in "[{\"'|>#&*!%@`":
        return False
    if value in {"true", "false", "null", "~", "True", "False", "Null"}:
        return False
    return ": " in value or value.endswith(":") or " #" in value


def _quote_yaml_scalar(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def normalize_frontmatter_text(text: str) -> str:
    """Quote frontmatter values containing ': ' so YAML keeps them as strings.

    Dogfooding (2026-12-05): `evidence_refs` entries like
    `find/README scan: no README` and fields like `summary: 处理: 细节`
    were parsed as nested dicts and failed schema checks. Only plain values
    are touched; already-quoted / flow-style / block-style values are left.
    """
    out: list[str] = []
    for line in text.splitlines():
        item = re.match(r"^(\s*)-[ \t]+(.*)$", line)
        if item:
            indent, value = item.group(1), item.group(2).rstrip()
            if _needs_yaml_quote(value):
                line = f"{indent}- {_quote_yaml_scalar(value)}"
            out.append(line)
            continue
        pair = re.match(r"^([A-Za-z_][A-Za-z0-9_.-]*):[ \t]+(.*)$", line)
        if pair:
            key, value = pair.group(1), pair.group(2).rstrip()
            if _needs_yaml_quote(value):
                line = f"{key}: {_quote_yaml_scalar(value)}"
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def read_frontmatter(path: Path) -> dict[str, Any] | None:
    import yaml

    try:
        text = normalize_newlines(path.read_text(encoding="utf-8"))
    except OSError:
        return None
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end == -1:
        return None
    try:
        fm = yaml.safe_load(normalize_frontmatter_text(text[4:end]))
    except yaml.YAMLError:
        return None
    return fm if isinstance(fm, dict) else None


def validate_frontmatter(fm: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in fm:
            errors.append(f"missing field {field!r}")
    extra = set(fm) - set(REQUIRED_FIELDS) - ALLOWED_EXTRA_FIELDS
    if extra:
        errors.append(f"unexpected fields: {sorted(extra)}")

    task_id = fm.get("task_id")
    if task_id is not None and (not isinstance(task_id, str) or not _TASK_RE.fullmatch(task_id)):
        errors.append("task_id must match T-<alnum/->")
    author = fm.get("author_role")
    if author is not None and author not in _AUTHORS:
        errors.append(f"unknown author_role {author!r}")
    created = fm.get("created_at")
    if created is not None:
        # YAML 会把未加引号的 ISO 时间解析成 datetime；接受带时区的 datetime。
        if isinstance(created, datetime):
            if created.tzinfo is None:
                errors.append("created_at must include timezone")
        elif isinstance(created, date):
            errors.append("created_at must be a datetime with timezone")
        elif not isinstance(created, str) or not _CREATED_RE.fullmatch(created):
            errors.append("created_at must be ISO8601 with timezone")
    status = fm.get("status")
    if status is not None and status not in STATUSES:
        errors.append(f"invalid status {status!r}")
    refs = fm.get("evidence_refs")
    if refs is not None and (
        not isinstance(refs, list) or any(not isinstance(r, str) or not r for r in refs)
    ):
        errors.append("evidence_refs must be a list of non-empty strings")
    confidence = fm.get("confidence")
    if confidence is not None and confidence not in CONFIDENCE:
        errors.append(f"invalid confidence {confidence!r}")
    if "build_ok" in fm and not isinstance(fm["build_ok"], bool):
        errors.append("build_ok must be boolean")
    return errors


def validate_test_run(path: Path) -> list[str]:
    """校验 test-run.json（schema + failed==0）。"""
    import yaml

    if not path.is_file():
        return [f"missing {path.name}"]
    schema_path = TOOL_ROOT / "docs" / "schema" / "test-run.schema.yaml"
    if not schema_path.is_file():
        return [f"test-run schema not found: {schema_path}"]
    try:
        schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as e:
        return [f"{path.name}: cannot read: {e}"]
    errors = validate(data, schema)
    failed = (data.get("summary") or {}).get("failed") if isinstance(data, dict) else None
    if isinstance(failed, int) and failed != 0:
        errors.append(f"{path.name}: summary.failed must be 0 (got {failed})")
    return errors


def check_gate(handoff_dir: Path, next_stage: str) -> list[str]:
    """返回阻止进入 next_stage 的错误；空列表表示通过。"""
    errors: list[str] = []

    def need(name: str, frontmatter: bool = True) -> dict[str, Any] | None:
        path = handoff_dir / name
        if not path.is_file():
            errors.append(f"missing {name}")
            return None
        if not frontmatter:
            return {}
        fm = read_frontmatter(path)
        if fm is None:
            errors.append(f"{name}: missing or invalid frontmatter")
            return None
        for err in validate_frontmatter(fm):
            errors.append(f"{name}: {err}")
        return fm

    if next_stage == "development":
        req = need("requirement.md")
        need("summary.md")
        if req is not None:
            if req.get("status") != "approved":
                errors.append("requirement.md status must be approved")
            if not req.get("evidence_refs"):
                errors.append("requirement.md evidence_refs must be non-empty")
    elif next_stage == "review":
        need("impact.md")
        need("diff.patch", frontmatter=False)
        need("code-notes.md")
        verify = need("verify.md")
        if verify is not None and verify.get("build_ok") is not True:
            errors.append("verify.md build_ok must be true")
    elif next_stage == "test":
        review = need("review.md")
        need("test-plan.md")
        if review is not None and review.get("status") != "approved":
            errors.append("review.md status must be approved")
    elif next_stage == "git":
        review = need("review.md")
        need("summary.md")
        if review is not None and review.get("status") != "approved":
            errors.append("review.md status must be approved")
        # If a test plan exists, a passing test-run is required before git.
        if (handoff_dir / "test-plan.md").is_file():
            errors.extend(validate_test_run(handoff_dir / "test-run.json"))
    else:
        errors.append(f"unknown next_stage {next_stage!r}")

    return errors