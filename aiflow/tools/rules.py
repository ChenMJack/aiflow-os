"""规则来源解析（公司规则模型 P1）。

只读：列出规则优先级与来源文件，不执行、不合并自然语言规则。
- 安全红线（内置）
- 任务指令（当前消息，不持久化）
- 项目规则：vault/projects/<p>/standards/*.md + state.constraints
- 公司规则：vault/companies/<company>/rules/*.md（可选）
- 个人默认：vault/personal/defaults.yaml（可选）+ thinking-profile.md
- 行业包：packs/<industry>/

CLI/MCP 只展示“去读哪些文件”；真正的语义判断由主 CC/角色完成。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import INDUSTRIES, PROJECT_NAME_RE

TOOL_NAME = "rules"

PRECEDENCE = ("safety", "task", "project", "company", "personal", "packs")

BUILTIN_DEFAULTS: dict[str, Any] = {
    "version": 1,
    "language": "zh-CN",
    "platforms": ["linux", "windows"],
    "interaction": {"replies": "panel", "recommend": True},
    "confirmation": {
        "deploy": True,
        "restart": True,
        "source_write": True,
        "commit": True,
    },
    "defaults": {"build": "tool-first", "no_trace": True, "cross_platform": True},
}


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _load_personal_defaults(vault: Path) -> tuple[dict, bool, str | None]:
    path = vault / "personal" / "defaults.yaml"
    if not path.is_file():
        return dict(BUILTIN_DEFAULTS), False, None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return dict(BUILTIN_DEFAULTS), False, f"cannot read {path}: {e}"
    if not isinstance(data, dict):
        return dict(BUILTIN_DEFAULTS), False, f"{path} is not a mapping; using built-in defaults"
    return _deep_merge(BUILTIN_DEFAULTS, data), True, None


def _md_files(directory: Path) -> list[str]:
    if not directory.is_dir():
        return []
    return [str(p) for p in sorted(directory.glob("*.md"))]


def _safe_company_dir(vault: Path, company: str) -> tuple[Path | None, str | None]:
    name = (company or "").strip()
    if not name:
        return None, None
    if "/" in name or "\\" in name or name in {".", ".."}:
        return None, f"invalid company name {company!r}; company rules skipped"
    return vault / "companies" / name / "rules", None


def resolve_rules(
    project: str,
    *,
    vault_root: str | Path | None = None,
) -> tuple[dict | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    vault = _vault_root(vault_root)
    project_dir = vault / "projects" / project
    state_path = project_dir / "state.yaml"
    if not state_path.is_file():
        return None, f"state.yaml not found: {state_path} (run `aiflow project attach` first)"
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read {state_path}: {e}"
    project_state = state.get("project") or {}
    company = str(project_state.get("company") or "personal")
    industry = str(state.get("industry") or "linux")
    warnings: list[str] = []

    standards_dir = project_dir / "standards"
    project_standards = _md_files(standards_dir)
    constraints = list(project_state.get("constraints") or [])

    company_dir, company_warning = _safe_company_dir(vault, company)
    if company_warning:
        warnings.append(company_warning)
    company_rules = _md_files(company_dir) if company_dir is not None else []

    personal_defaults, defaults_exists, defaults_warning = _load_personal_defaults(vault)
    if defaults_warning:
        warnings.append(defaults_warning)
    thinking_profile = vault / "personal" / "thinking-profile.md"

    packs_dir = TOOL_ROOT / "packs" / industry
    if industry not in INDUSTRIES:
        warnings.append(f"unknown industry {industry!r}; pack lookup may fail")

    return {
        "project": project,
        "company": company,
        "industry": industry,
        "precedence": list(PRECEDENCE),
        "safety": ["no-trace", "irreversible-confirmation", "no-secrets"],
        "task": {"note": "current user message; not persisted"},
        "project_rules": {
            "constraints": constraints,
            "standards_dir": str(standards_dir),
            "standards": project_standards,
            "count": len(project_standards),
        },
        "company_rules": {
            "rules_dir": str(company_dir) if company_dir is not None else None,
            "rules": company_rules,
            "count": len(company_rules),
        },
        "personal": {
            "defaults_path": str(vault / "personal" / "defaults.yaml"),
            "defaults_exists": defaults_exists,
            "defaults": personal_defaults,
            "thinking_profile": str(thinking_profile),
            "thinking_profile_exists": thinking_profile.is_file(),
        },
        "packs": {
            "industry": industry,
            "path": str(packs_dir),
            "exists": packs_dir.is_dir(),
        },
        "warnings": warnings,
    }, None


def render_text(data: dict) -> str:
    lines = [
        f"Project: {data['project']} (company: {data['company']}; industry: {data['industry']})",
        f"Precedence: {' > '.join(data['precedence'])}",
        f"Safety: {', '.join(data['safety'])}",
        f"Task: {data['task']['note']}",
        "",
        f"Project rules: constraints={data['project_rules']['constraints'] or '[]'}; "
        f"standards={data['project_rules']['count']} file(s)",
    ]
    for path in data["project_rules"]["standards"]:
        lines.append(f"  - {path}")
    lines.append(
        f"Company rules: {data['company_rules']['count']} file(s)"
        + (f" ({data['company_rules']['rules_dir']})" if data['company_rules']['rules_dir'] else "")
    )
    for path in data["company_rules"]["rules"]:
        lines.append(f"  - {path}")
    lines.append(
        f"Personal defaults: {'vault/personal/defaults.yaml' if data['personal']['defaults_exists'] else 'built-in'}"
    )
    defaults = data["personal"]["defaults"]
    lines.append(
        f"  interaction.replies={defaults.get('interaction', {}).get('replies')}; "
        f"platforms={defaults.get('platforms')}; "
        f"confirmation={defaults.get('confirmation')}"
    )
    lines.append(
        f"  thinking-profile: {'yes' if data['personal']['thinking_profile_exists'] else 'no'}"
    )
    lines.append(
        f"Packs: {data['packs']['industry']} "
        f"({'exists' if data['packs']['exists'] else 'missing'}: {data['packs']['path']})"
    )
    if data["warnings"]:
        lines.append("")
        lines.append("Warnings:")
        for warning in data["warnings"]:
            lines.append(f"  - {warning}")
    lines.append("")
    lines.append(
        "Note: this lists rule sources; the main CC/roles must read the files. "
        "It does not auto-merge natural-language rules."
    )
    return "\n".join(lines)


def show_rules(project: str, *, vault_root: str | Path | None = None):
    data, err = resolve_rules(project, vault_root=vault_root)
    if err:
        return _failure(err)
    assert data is not None
    return make_success(
        TOOL_NAME,
        data={**data, "markdown": render_text(data)},
        warnings=data.get("warnings") or [],
    )