"""角色 skill 组合（公司规则模型 P3）。

vault/skills/<name>/SKILL.md 是“怎么做”的检查表；skill.yaml 可选，
用 applies_to.roles/companies/industries 限定适用范围。

只做加载/解析/展示；不执行、不注入模型。主 CC 派角色时把 skill 路径
和规则来源一起传给子 agent。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "skills"
SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _load_skill(vault: Path, name: str, *, source: str) -> tuple[dict | None, str | None]:
    if not SKILL_NAME_RE.fullmatch(name):
        return None, f"invalid skill name: {name!r}"
    base = vault / "skills" / name
    skill_md = base / "SKILL.md"
    if not skill_md.is_file():
        return None, f"skill not found: {skill_md}"
    meta: dict[str, Any] = {}
    meta_path = base / "skill.yaml"
    if meta_path.is_file():
        try:
            raw = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as e:
            return None, f"cannot read {meta_path}: {e}"
        if not isinstance(raw, dict):
            return None, f"{meta_path} is not a mapping"
        meta = raw
    applies_to = meta.get("applies_to") if isinstance(meta.get("applies_to"), dict) else {}
    return {
        "name": name,
        "path": str(base),
        "skill_md": str(skill_md),
        "description": str(meta.get("description") or ""),
        "applies_to": applies_to,
        "source": source,
    }, None


def _role_skill_names(vault: Path, role: str) -> tuple[list[str], str | None]:
    path = vault / "roles" / role / "role.yaml"
    if not path.is_file():
        return [], f"role not found: {path}"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return [], f"cannot read {path}: {e}"
    raw = data.get("skills") if isinstance(data, dict) else None
    return [str(x) for x in (raw or []) if str(x).strip()], None


def _stage_skill_names(vault: Path, playbook: str | None, stage: str | None) -> tuple[list[str], str | None]:
    if not playbook or not stage:
        return [], None
    path = vault / "playbooks" / f"{playbook}.yaml"
    if not path.is_file():
        return [], f"playbook not found: {path}"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return [], f"cannot read {path}: {e}"
    for item in data.get("stages") or []:
        if isinstance(item, dict) and item.get("id") == stage:
            return [str(x) for x in (item.get("skills") or []) if str(x).strip()], None
    return [], f"stage {stage!r} not found in playbook {playbook!r}"


def _applies(skill: dict, *, role: str, company: str, industry: str) -> bool:
    applies = skill.get("applies_to") or {}
    if not isinstance(applies, dict):
        return True
    for key, value in (("roles", role), ("companies", company), ("industries", industry)):
        allowed = applies.get(key) or []
        if allowed and value not in allowed:
            return False
    return True


def list_skills(*, vault_root=None):
    vault = _vault_root(vault_root)
    base = vault / "skills"
    items: list[dict] = []
    warnings: list[str] = []
    if not base.is_dir():
        return make_success(TOOL_NAME, data={"vault": str(vault), "skills": []})
    for path in sorted(base.iterdir()):
        if not path.is_dir():
            continue
        skill, err = _load_skill(vault, path.name, source="library")
        if err:
            warnings.append(err)
            continue
        items.append(skill)
    return make_success(
        TOOL_NAME, data={"vault": str(vault), "skills": items, "warnings": warnings}, warnings=warnings,
    )


def resolve_skills(
    *,
    role: str,
    stage: str | None = None,
    playbook: str | None = None,
    company: str = "",
    industry: str = "",
    vault_root=None,
):
    vault = _vault_root(vault_root)
    warnings: list[str] = []
    names: list[tuple[str, str]] = []
    role_names, err = _role_skill_names(vault, role)
    if err:
        warnings.append(err)
    for name in role_names:
        names.append((name, "role"))
    stage_names, err = _stage_skill_names(vault, playbook, stage)
    if err:
        warnings.append(err)
    for name in stage_names:
        names.append((name, "stage"))

    seen: dict[str, str] = {}
    for name, source in names:
        if name in seen:
            if source not in seen[name]:
                seen[name] = f"{seen[name]}+{source}"
        else:
            seen[name] = source

    skills: list[dict] = []
    for name, source in seen.items():
        skill, err = _load_skill(vault, name, source=source)
        if err:
            warnings.append(err)
            continue
        if not _applies(skill, role=role, company=company, industry=industry):
            continue
        skills.append(skill)
    return make_success(
        TOOL_NAME,
        data={
            "vault": str(vault),
            "role": role,
            "stage": stage,
            "playbook": playbook,
            "company": company,
            "industry": industry,
            "skills": skills,
            "warnings": warnings,
        },
        warnings=warnings,
    )


def render_text(data: dict) -> str:
    lines = [
        f"Role: {data.get('role') or '-'}    Stage: {data.get('stage') or '-'}"
        f"    Playbook: {data.get('playbook') or '-'}",
        f"Company: {data.get('company') or '-'}    Industry: {data.get('industry') or '-'}",
        "",
        "Skills:",
    ]
    if data.get("skills"):
        for skill in data["skills"]:
            lines.append(
                f"  - {skill['name']} ({skill.get('source')}): {skill.get('skill_md')}"
            )
            if skill.get("description"):
                lines.append(f"    {skill['description']}")
    else:
        lines.append("  (none)")
    if data.get("warnings"):
        lines.append("")
        lines.append("Warnings:")
        for warning in data["warnings"]:
            lines.append(f"  - {warning}")
    return "\n".join(lines)