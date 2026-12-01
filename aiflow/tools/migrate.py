"""Memory migration data/workspaces -> vault/projects（Phase 1 P1-5 / ADR-065）。

位置：aiflow/tools/migrate.py
依赖：aiflow.core.paths、aiflow.core.result、pyyaml。
被依赖：cli.py。

契约：
- 只移动 knowledge/、cases/、references/；profile/db/ledger/artifacts/collect/index 留 data；
- **合并 move**：attach 会建空骨架目录，迁移把文件逐个移入，冲突跳过并报告；
- 默认 dry-run；`--yes` 才实际移动；
- 先写 manifest（file-level from/to），失败可回滚；生成 MIGRATION.md；
- 不写公司代码目录。
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

import yaml

from aiflow.core.paths import TOOL_ROOT, workspace_dir_for, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "project_migrate"
ITEMS: tuple[str, ...] = ("knowledge", "cases", "references")
STAY_IN_DATA: tuple[str, ...] = (
    "profile.yaml", "profile.md", "aiflow.db", "ledger.jsonl",
    "artifacts", "collect", "index",
)


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _state_root(project: str, vault: Path) -> tuple[str | None, str | None, Path | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}", None
    project_dir = vault / "projects" / project
    state_path = project_dir / "state.yaml"
    if not state_path.is_file():
        return None, f"state.yaml not found: {state_path}", None
    try:
        state = yaml.safe_load(state_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read state.yaml: {e}", None
    root = (state.get("project") or {}).get("root")
    if not isinstance(root, str) or not root:
        return None, "state.project.root is missing", project_dir
    return root, None, project_dir


def _collect_moves(src: Path, dst: Path) -> tuple[list[tuple[Path, Path]], list[dict]]:
    """返回 (可移动文件对, 冲突列表)；支持 src 为文件或目录。"""
    if src.is_file():
        if dst.exists():
            return [], [{"item": src.name, "from": str(src), "to": str(dst), "reason": "target exists"}]
        return [(src, dst)], []
    moves: list[tuple[Path, Path]] = []
    conflicts: list[dict] = []
    for child in sorted(p for p in src.rglob("*") if p.is_file()):
        target = dst / child.relative_to(src)
        if target.exists():
            conflicts.append({"item": child.name, "from": str(child), "to": str(target), "reason": "target exists"})
        else:
            moves.append((child, target))
    return moves, conflicts


def _cleanup_empty_dirs(root: Path) -> None:
    if not root.is_dir():
        return
    for directory in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass
    try:
        root.rmdir()
    except OSError:
        pass


def migrate_project(
    project: str,
    *,
    vault_root: str | Path | None = None,
    workspace: str | Path | None = None,
    data_root: str | Path | None = None,
    dry_run: bool = True,
):
    vault = _vault_root(vault_root)
    root, err, project_dir = _state_root(project, vault)
    if err:
        return _failure(err)
    assert root is not None and project_dir is not None

    ws = Path(workspace).expanduser().resolve() if workspace else workspace_dir_for(root, data_root=data_root)
    if not ws.is_dir():
        return _failure(
            f"workspace not found: {ws}",
            actions=["pass --workspace or run `aiflow init` first"],
        )
    if not project_dir.is_dir():
        return _failure(f"vault project not found: {project_dir}")

    moves: list[tuple[Path, Path]] = []
    conflicts: list[dict] = []
    per_item: dict[str, int] = {}
    for item in ITEMS:
        src = ws / item
        if not src.exists():
            continue
        item_moves, item_conflicts = _collect_moves(src, project_dir / item)
        moves.extend(item_moves)
        conflicts.extend(item_conflicts)
        per_item[item] = len(item_moves)

    plan = [{"from": str(s), "to": str(d)} for s, d in moves]
    base_data = {
        "project": project,
        "workspace": str(ws),
        "project_dir": str(project_dir),
        "moves": plan,
        "counts": per_item,
        "conflicts": conflicts,
        "stays_in_data": list(STAY_IN_DATA),
    }
    if dry_run:
        return make_success(TOOL_NAME, data={**base_data, "dry_run": True})

    if not moves:
        return make_success(TOOL_NAME, data={
            **base_data, "dry_run": False, "moved": 0,
            "message": "nothing to migrate" if not conflicts else "only conflicts; nothing moved",
        })

    manifest_path = project_dir / f"migration-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    manifest = {
        "version": 1,
        "project": project,
        "created_at": _now(),
        "workspace": str(ws),
        "moves": plan,
    }
    _atomic_write_text(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2))

    completed: list[tuple[Path, Path]] = []
    try:
        for src, dst in moves:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            completed.append((src, dst))
    except OSError as e:
        for src, dst in reversed(completed):
            try:
                if dst.exists() and not src.exists():
                    src.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(dst), str(src))
            except OSError:
                pass
        return _failure(
            f"migration failed, rolled back completed moves: {e}",
            data={**base_data, "manifest": str(manifest_path)},
        )

    for item in ITEMS:
        _cleanup_empty_dirs(ws / item)

    migration_md = project_dir / "MIGRATION.md"
    lines = [
        f"# MIGRATION: {project}",
        "",
        f"- at: {_now()}",
        f"- workspace: {ws}",
        f"- project_dir: {project_dir}",
        "- moved:",
        *[f"  - {item}: {count} file(s)" for item, count in per_item.items()],
        f"- left in data: {', '.join(STAY_IN_DATA)}",
        f"- manifest: {manifest_path}",
        f"- rollback: `aiflow project rollback --project {project} --manifest {manifest_path}`",
        "- docs/ 未自动迁移（VAULT §5）；代码永不复制。",
        "",
    ]
    _atomic_write_text(migration_md, "\n".join(lines))

    return make_success(TOOL_NAME, data={
        **base_data,
        "dry_run": False,
        "moved": len(moves),
        "manifest": str(manifest_path),
        "migration_md": str(migration_md),
    })


def rollback_migration(
    project: str,
    manifest: str | Path,
    *,
    vault_root: str | Path | None = None,
):
    vault = _vault_root(vault_root)
    root, err, project_dir = _state_root(project, vault)
    if err:
        return _failure(err)
    manifest_path = Path(manifest).expanduser()
    if not manifest_path.is_file():
        return _failure(f"manifest not found: {manifest_path}")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return _failure(f"cannot read manifest: {e}")

    restored = 0
    skipped: list[dict] = []
    for move in reversed(data.get("moves") or []):
        src = Path(move["from"])
        dst = Path(move["to"])
        if not dst.exists():
            skipped.append({"from": str(src), "to": str(dst), "reason": "moved file missing"})
            continue
        if src.exists():
            skipped.append({"from": str(src), "to": str(dst), "reason": "original path exists"})
            continue
        src.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(src))
        restored += 1

    return make_success(TOOL_NAME, data={
        "project": project,
        "manifest": str(manifest_path),
        "restored": restored,
        "skipped": skipped,
    })