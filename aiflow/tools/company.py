"""公司数据隔离（W6-3）：company 信息与 per-company purge。

位置：aiflow/tools/company.py
依赖：aiflow.core.profile、aiflow.core.paths、aiflow.core.result。
被依赖：cli.py。

安全约束：
- purge 只删 <data_root>/workspaces，不删 data_root 其他资产；
- 默认 dry-run；危险路径（/、$HOME、cwd、工具根、全局 DATA_DIR）拒绝；
- 不写项目目录。
"""
from __future__ import annotations

import shutil
from pathlib import Path

from aiflow.core.paths import DATA_DIR, TOOL_ROOT
from aiflow.core.profile import load_profile
from aiflow.core.result import make_failure, make_success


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


def purge_company_data(data_root: str, yes: bool = False):
    """删除 <data_root>/workspaces；默认 dry-run。"""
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
    if not target.is_dir():
        return make_failure(
            "company_purge",
            errors=[{"type": "env", "message": f"no workspaces directory under: {root}"}],
            next_actions=["check --data-root; nothing was deleted"],
        )

    entries = sorted(p.name for p in target.iterdir())
    if not yes:
        return make_success(
            "company_purge",
            data={
                "data_root": str(root),
                "workspaces": str(target),
                "dry_run": True,
                "would_delete": entries,
            },
        )

    shutil.rmtree(target)
    return make_success(
        "company_purge",
        data={
            "data_root": str(root),
            "workspaces": str(target),
            "dry_run": False,
            "deleted": entries,
        },
    )