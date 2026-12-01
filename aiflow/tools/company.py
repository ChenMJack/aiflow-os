"""公司数据隔离（W6-3 + Phase 1 P1-6）：company 信息与 per-company purge。

位置：aiflow/tools/company.py
依赖：aiflow.core.profile、aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py。

安全约束：
- data purge 只删 <data_root>/workspaces，不删 data_root 其他资产；
- 指定 --company 时，同时删除 vault/projects 中 company 匹配的项目目录（ADR-065）；
- 默认 dry-run；危险路径（/、$HOME、cwd、工具根、全局 DATA_DIR）拒绝；
- 不写项目目录；不删 vault/roles、playbooks、personal。
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import yaml

from aiflow.core.audit import audit
from aiflow.core.paths import DATA_DIR, TOOL_ROOT, default_vault_root
from aiflow.core.profile import load_profile
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE


def company_info(profile_path: str):
    """返回 profile 的 company 配置与解析后的 workspace 目录（只读）。"""
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "company", errors=[{"type": "env", "message": str(e)}],
            next_actions=["check the profile path and YAML syntax"],
        )
    return make_success(
        "company",
        data={
            "name": prof.company.name,
            "data_root": prof.company.data_root,
            "purge_on_switch": prof.company.purge_on_switch,
            "workspace_dir": str(prof.workspace_dir),
        },
    )


def _forbidden_roots() -> set[Path]:
    return {
        Path("/"),
        Path.home().resolve(),
        Path.cwd().resolve(),
        Path(TOOL_ROOT).resolve(),
        Path(DATA_DIR).resolve(),
    }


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


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _vault_project_targets(company: str, vault_root: str | Path | None):
    """返回 (targets, index, projects_dir, error)；targets 为 (entry, path)。"""
    vault = _vault_root(vault_root)
    projects_dir = vault / "projects"
    index_path = projects_dir / "index.yaml"
    if not index_path.is_file():
        return [], None, projects_dir, None
    try:
        index = yaml.safe_load(index_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        return [], None, projects_dir, f"cannot read vault index {index_path}: {e}"
    if not isinstance(index, dict) or not isinstance(index.get("projects", []), list):
        return [], None, projects_dir, f"invalid vault index shape: {index_path}"

    targets = []
    for entry in index.get("projects", []):
        if not isinstance(entry, dict) or entry.get("company") != company:
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not PROJECT_NAME_RE.fullmatch(name) or name in {".", ".."}:
            return [], None, projects_dir, f"invalid project name in vault index: {name!r}"
        target = (projects_dir / name).resolve()
        if projects_dir.resolve() not in target.parents:
            return [], None, projects_dir, f"project escapes vault/projects: {target}"
        targets.append((entry, target))
    return targets, index, projects_dir, None


def purge_company_data(
    data_root: str,
    yes: bool = False,
    *,
    company: str | None = None,
    vault_root: str | Path | None = None,
    confirm: str | None = None,
):
    """删除 <data_root>/workspaces；若指定 company，同时删 vault 内该公司项目。

    默认 dry-run。未指定 company 时保持旧行为（只删 data workspaces）。
    """
    raw = Path(data_root)
    if not raw.is_absolute():
        return make_failure(
            "company_purge",
            errors=[{"type": "env", "message": "data_root must be an absolute path"}],
            next_actions=["pass the company data root explicitly"],
        )

    root = raw.expanduser().resolve()
    if root in _forbidden_roots():
        return make_failure(
            "company_purge",
            errors=[{"type": "policy_denied", "message": f"refusing to purge dangerous path: {root}"}],
        )

    target = root / "workspaces"
    if target.is_symlink():
        return make_failure(
            "company_purge",
            errors=[{"type": "policy_denied", "message": f"refusing to purge symlinked workspaces: {target}"}],
        )
    has_workspaces = target.is_dir()
    if not has_workspaces and not company:
        return make_failure(
            "company_purge",
            errors=[{"type": "env", "message": f"no workspaces directory under: {root}"}],
            next_actions=["check --data-root; nothing was deleted"],
        )

    entries = sorted(p.name for p in target.iterdir()) if has_workspaces else []

    vault_targets: list[tuple[dict, Path]] = []
    index = None
    projects_dir = None
    if company:
        vault_targets, index, projects_dir, err = _vault_project_targets(company, vault_root)
        if err:
            return make_failure(
                "company_purge",
                errors=[{"type": "env", "message": err}],
                next_actions=["fix vault/projects/index.yaml; nothing was deleted"],
            )

    vault_names = [path.name for _, path in vault_targets]
    if company and yes and confirm != company:
        return make_failure(
            "company_purge",
            errors=[{
                "type": "policy_denied",
                "message": f"second confirmation required: pass --confirm {company}",
            }],
            next_actions=["re-run with --confirm <company> after checking the dry-run"],
        )

    if not yes:
        audit("company_purge", data_root=str(root), company=company, dry_run=True,
              workspaces=len(entries), vault_projects=len(vault_targets))
        return make_success(
            "company_purge",
            data={
                "data_root": str(root),
                "workspaces": str(target),
                "dry_run": True,
                "would_delete": entries,
                "company": company,
                "vault_root": str(_vault_root(vault_root)),
                "vault_would_delete": vault_names,
                "confirmed": False,
            },
        )

    if has_workspaces:
        shutil.rmtree(target)
    for _, path in vault_targets:
        if path.is_dir():
            shutil.rmtree(path)
    if company and index is not None and projects_dir is not None:
        removed = {path.name for _, path in vault_targets}
        index["projects"] = [
            e for e in index.get("projects", [])
            if not (isinstance(e, dict) and e.get("name") in removed and e.get("company") == company)
        ]
        _atomic_write_text(
            projects_dir / "index.yaml",
            yaml.safe_dump(index, allow_unicode=True, sort_keys=False),
        )

    audit("company_purge", data_root=str(root), company=company, dry_run=False,
          workspaces=len(entries), vault_projects=len(vault_targets))
    return make_success(
        "company_purge",
        data={
            "data_root": str(root),
            "workspaces": str(target),
            "dry_run": False,
            "deleted": entries,
            "company": company,
            "vault_root": str(_vault_root(vault_root)),
            "vault_deleted": vault_names,
            "confirmed": bool(company and confirm == company),
        },
    )