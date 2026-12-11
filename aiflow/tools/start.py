"""一键准备项目：profile → vault attach → seed，并给出下一步。

位置：aiflow/tools/start.py
目的：新项目/新机器第一次接手时，不再让 CC 读源码/猜环境变量：
  aiflow start <project_dir>
幂等：已 attach/profile 已存在时只做检查和汇报；不创建 task、不改源码。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.paths import DATA_DIR, default_vault_root, workspace_dir_for
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_seed import ensure_vault_seeded
from aiflow.tools.init import init_project
from aiflow.tools.project import attach_project

TOOL_NAME = "onboard"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _read_state(project_dir: Path) -> dict[str, Any]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def start_project(
    project_dir: str | Path | None = None,
    *,
    name: str | None = None,
    vault_root: str | Path | None = None,
    data_root: str | Path | None = None,
):
    """准备一个项目：生成 profile（如缺失）、attach 到 vault、补 seed。"""
    t0 = time.monotonic()
    root = Path(project_dir or ".").expanduser()
    if not root.is_absolute():
        root = (Path.cwd() / root)
    root = root.resolve()
    if not root.is_dir():
        return _failure(f"project directory not found: {root}")

    project_name = (name or root.name).strip()
    vault = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
    data = Path(data_root).expanduser().resolve() if data_root else DATA_DIR
    ws = workspace_dir_for(root, data_root=data)
    profile_path = ws / "profile.yaml"

    warnings: list[str] = []
    profile_created = False
    if not profile_path.is_file():
        init_result = init_project(str(root), output_dir=str(ws), name=project_name)
        if not init_result.ok:
            message = init_result.errors[0].message if init_result.errors else "profile init failed"
            return _failure(
                f"cannot create profile: {message}",
                actions=[f"run `aiflow init {root}` and fix the reported issue"],
            )
        profile_created = True
        warnings.extend(init_result.warnings or [])

    attach = attach_project(
        root,
        name=project_name,
        vault_root=vault,
        data_root=data,
        profile_path=profile_path,
    )
    if not attach.ok:
        message = attach.errors[0].message if attach.errors else "attach failed"
        return _failure(message, actions=[f"check `{vault}/projects/index.yaml` or pass --name"])

    seeded = ensure_vault_seeded(vault)
    warnings.extend(seeded.get("warnings") or [])
    if not seeded.get("ok"):
        warnings.append(str(seeded.get("error") or "vault seed failed"))

    project_dir_path = vault / "projects" / project_name
    state = _read_state(project_dir_path)
    project_state = state.get("project") if isinstance(state.get("project"), dict) else {}
    active_task = str(project_state.get("active_task") or "").strip()
    active_stage = str(project_state.get("active_stage") or "").strip()
    playbook = str(project_state.get("playbook") or "").strip()
    bootstrap = project_state.get("bootstrap")
    if not isinstance(bootstrap, dict):
        bootstrap = {}

    next_actions = [
        f"aiflow conductor start --project {project_name} --intent onboard "
        f"--vault-root {vault}",
        f"aiflow brief {root} --project {project_name}",
    ]
    if active_task:
        next_actions.insert(0, f"aiflow resume --project {project_name} --vault-root {vault}")

    # Profile v2 只有 host 时，明确提示 target 未配置，避免手跑 qmake/make。
    try:
        from aiflow.core.profile import load_profile

        prof = load_profile(profile_path)
        if (
            getattr(prof, "version", 1) == 2
            and getattr(prof, "build_host", None) is not None
            and getattr(prof, "build_target", None) is None
        ):
            next_actions.append(
                "confirm target kit/board with the user, then add build.target to "
                f"{profile_path}; --target stays unavailable until then"
            )
    except Exception:  # noqa: BLE001 - onboard must not fail on optional hint
        pass

    return make_success(
        TOOL_NAME,
        data={
            "ready": True,
            "project": project_name,
            "code_root": str(root),
            "profile": str(profile_path),
            "profile_created": profile_created,
            "vault": str(vault),
            "data": str(data),
            "seeded": seeded.get("seeded") or [],
            "active_task": active_task,
            "active_stage": active_stage,
            "playbook": playbook,
            "bootstrap": bootstrap.get("status") or "pending",
            "bootstrap_artifacts": bootstrap.get("artifacts") or [],
            "next_actions": next_actions,
            "note": (
                "项目已就绪；不要读 aiflow 源码或猜环境变量。"
                "需要任务时运行 next_actions 的第一条。"
            ),
            "warnings": warnings,
        },
        warnings=warnings,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )