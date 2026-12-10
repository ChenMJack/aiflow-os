"""ADR-102 file-level project state + delta.

`vault/projects/<p>/project.state.json` tracks changed files (hash/mtime/size),
read/understood flags, sessions, and next actions. `state update` only touches
files reported by `git status`; `brief_delta` returns a compact changed/unknown
packet (<= max_files) instead of rescanning the repository.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import yaml

from aiflow.core.paths import default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import MODES

TOOL_NAME = "project_state"
_SKIP_PARTS = {
    ".git", "build", "dist", "node_modules", "__pycache__", ".venv",
    ".pytest_cache",
}
_MAX_FILE_BYTES = 2 * 1024 * 1024


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root: str | Path | None) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _project_dir(project: str, vault_root: str | Path | None) -> Path:
    return _vault_root(vault_root) / "projects" / project


def _state_path(project: str, vault_root: str | Path | None) -> Path:
    return _project_dir(project, vault_root) / "project.state.json"


def _code_root(project: str, vault_root: str | Path | None) -> Path | None:
    path = _project_dir(project, vault_root) / "state.yaml"
    try:
        state = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    project_data = state.get("project") or {}
    workspace = state.get("workspace") or {}
    raw = workspace.get("code_root") or project_data.get("root")
    return Path(str(raw)).expanduser().resolve() if raw else None


def _load(project: str, vault_root: str | Path | None) -> tuple[dict, str | None]:
    path = _state_path(project, vault_root)
    if not path.is_file():
        return {}, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, f"cannot read {path}: {e}"
    return (data if isinstance(data, dict) else {}), None


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = path.with_name(path.name + ".bak")
    if path.is_file():
        backup.write_text(path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _skip(rel: str) -> bool:
    parts = Path(rel).parts
    if not parts or any(part in _SKIP_PARTS for part in parts):
        return True
    return Path(rel).name.startswith(".")


def _recipe_looks_cwd_dependent(command: str) -> bool:
    """Heuristic: recipes should run from the project root, not a build dir."""
    cmd = command.strip()
    if "../" in cmd:
        return True
    if cmd.startswith("make ") and " -C " not in f" {cmd} " and " --directory" not in cmd:
        return True
    if cmd.startswith("qmake ") and " -o " not in cmd and " -C " not in cmd:
        return True
    return False


def _git_changed(root: Path) -> tuple[list[str], str | None]:
    try:
        proc = subprocess.run(
            [
                "git", "-C", str(root), "-c", "core.quotepath=false",
                "status", "--porcelain", "--untracked-files=all",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return [], f"git unavailable: {e}"
    if proc.returncode != 0:
        return [], (proc.stderr or "git status failed").strip()
    files: list[str] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        raw = line[3:].strip()
        if " -> " in raw:
            raw = raw.split(" -> ", 1)[1]
        if raw.startswith('"') and raw.endswith('"'):
            raw = raw[1:-1]
        if raw:
            files.append(raw)
    return files, None


def _file_info(root: Path, rel: str) -> dict | None:
    path = (root / rel).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return None
    if _skip(rel) or not path.is_file():
        return None
    try:
        stat = path.stat()
        if stat.st_size > _MAX_FILE_BYTES:
            return None
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None
    return {
        "hash": digest,
        "mtime": int(stat.st_mtime),
        "size": stat.st_size,
    }


def state_update(
    project: str,
    *,
    vault_root: str | Path | None = None,
    read: list[str] | None = None,
    understood: list[str] | None = None,
    summary: str | None = None,
    task: str | None = None,
    stage: str | None = None,
    next_actions: list[str] | None = None,
    recipes: dict[str, str] | None = None,
    max_files: int = 200,
    dry_run: bool = False,
):
    t0 = time.monotonic()
    root = _code_root(project, vault_root)
    if root is None or not root.is_dir():
        return _failure(
            f"code_root not found for project {project!r}",
            actions=["run `aiflow onboard <project_dir>` first"],
        )
    state, err = _load(project, vault_root)
    if err:
        return _failure(err)
    notes: list[str] = []
    state_yaml_path = _project_dir(project, vault_root) / "state.yaml"
    try:
        state_yaml = yaml.safe_load(state_yaml_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        state_yaml = {}
    if not isinstance(state_yaml, dict):
        state_yaml = {}
    raw_mode = str(state_yaml.get("mode") or "")
    if raw_mode and raw_mode not in MODES:
        notes.append(
            f"invalid state.mode {raw_mode!r}; normalized to 'standard' "
            "(bootstrap.mode is separate)"
        )
        if not dry_run:
            from aiflow.tools.state import set_state

            normalized = set_state(project, mode="standard", vault_root=vault_root)
            if not normalized.ok:
                notes.append(
                    "could not normalize state.mode: "
                    + (
                        normalized.errors[0].message
                        if normalized.errors
                        else "unknown error"
                    )
                )
    state.setdefault("version", 1)
    state["project"] = project
    files = state.setdefault("files", {})
    changed, git_error = _git_changed(root)
    changed = [rel for rel in changed if not _skip(rel)][:max_files]

    added: list[str] = []
    updated: list[str] = []
    deleted: list[str] = []
    skipped: list[str] = []
    for rel in changed:
        info = _file_info(root, rel)
        if info is None:
            path = root / rel
            if not path.exists():
                files.pop(rel, None)
                deleted.append(rel)
            else:
                skipped.append(rel)
            continue
        was_present = rel in files
        previous = files.get(rel) or {}
        if previous.get("hash") == info["hash"]:
            continue
        entry = {
            **previous,
            **info,
            "summary": previous.get("summary") or "",
            "symbols": previous.get("symbols") or [],
            "last_read": previous.get("last_read"),
            "understood": False,
            "stale": True,
        }
        files[rel] = entry
        (updated if was_present else added).append(rel)

    now = _now()
    for rel in read or []:
        rel = str(rel)
        if _skip(rel):
            continue
        info = _file_info(root, rel)
        if info is None:
            continue
        entry = files.get(rel) or {
            **info,
            "summary": "",
            "symbols": [],
            "understood": False,
            "stale": True,
        }
        entry.update(info)
        entry["last_read"] = now
        files[rel] = entry
    for rel in understood or []:
        rel = str(rel)
        if rel in files:
            files[rel]["understood"] = True
            files[rel]["stale"] = False
            files[rel]["understood_at"] = now

    if summary or task or stage:
        sessions = state.setdefault("sessions", [])
        sessions.append({
            "at": now,
            "task": task or "",
            "stage": stage or "",
            "summary": summary or "",
            "changed": len(updated) + len(added),
            "deleted": len(deleted),
        })
        state["sessions"] = sessions[-20:]
    if next_actions:
        state["next"] = list(dict.fromkeys([*(state.get("next") or []), *next_actions]))
    if recipes:
        saved = state.setdefault("recipes", {})
        for name, command in recipes.items():
            name = str(name).strip()
            command = str(command).strip()
            if name and command:
                saved[name] = command
                if _recipe_looks_cwd_dependent(command):
                    notes.append(
                        f"recipe {name!r} looks cwd-dependent; record a command "
                        "runnable from the project root (use -C/-o or a script path)"
                    )
    state["updated_at"] = now

    path = _state_path(project, vault_root)
    if not dry_run:
        _save(path, state)
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "path": str(path),
            "added": added,
            "updated": updated,
            "deleted": deleted,
            "skipped": skipped,
            "files_total": len(files),
            "git_error": git_error,
            "recipes": dict(state.get("recipes") or {}),
            "dry_run": dry_run,
            "duration_ms": int((time.monotonic() - t0) * 1000),
        },
        warnings=([git_error] if git_error else []) + notes,
    )


def brief_delta(
    project: str,
    *,
    vault_root: str | Path | None = None,
    max_files: int = 5,
):
    root = _code_root(project, vault_root)
    if root is None or not root.is_dir():
        return _failure(
            f"code_root not found for project {project!r}",
            actions=["run `aiflow onboard <project_dir>` first"],
        )
    state, err = _load(project, vault_root)
    if err:
        return _failure(err)
    if not state:
        return make_success(
            TOOL_NAME,
            data={
                "project": project,
                "needs_update": True,
                "changed": [],
                "unknown": [],
                "suggested": [],
                "recipes": {},
                "unchanged_count": 0,
                "next": [],
                "next_actions": [f"aiflow state update --project {project}"],
            },
        )
    files = state.get("files") or {}
    changed_raw, git_error = _git_changed(root)
    changed: list[dict] = []
    for rel in changed_raw:
        if _skip(rel):
            continue
        info = _file_info(root, rel)
        previous = files.get(rel) or {}
        if info is None:
            continue
        if previous.get("hash") != info["hash"]:
            changed.append({
                "path": rel,
                "reason": "new" if not previous else "changed",
                "summary": previous.get("summary") or "",
                "last_read": previous.get("last_read"),
            })
    unknown = [
        {
            "path": rel,
            "reason": "not understood" if not entry.get("understood") else "stale",
            "summary": entry.get("summary") or "",
            "last_read": entry.get("last_read"),
        }
        for rel, entry in files.items()
        if not entry.get("understood") or entry.get("stale")
    ]
    suggested: list[dict] = []
    seen: set[str] = set()
    for item in changed + unknown:
        if item["path"] in seen:
            continue
        seen.add(item["path"])
        suggested.append(item)
        if len(suggested) >= max_files:
            break
    unchanged = sum(
        1 for entry in files.values()
        if entry.get("understood") and not entry.get("stale")
    )
    sessions = state.get("sessions") or []
    return make_success(
        TOOL_NAME,
        data={
            "project": project,
            "needs_update": False,
            "changed": changed,
            "unknown": unknown,
            "suggested": suggested,
            "recipes": dict(state.get("recipes") or {}),
            "unchanged_count": unchanged,
            "files_total": len(files),
            "last_session": sessions[-1] if sessions else None,
            "next": list(state.get("next") or []),
            "git_error": git_error,
            "updated_at": state.get("updated_at"),
        },
        warnings=([git_error] if git_error else []),
    )


def render_delta(data: dict) -> str:
    lines = [f"# Delta: {data.get('project')}", ""]
    if data.get("needs_update"):
        lines.append("- needs_update: run `aiflow state update` first")
        lines.append("")
        return "\n".join(lines) + "\n"
    last = data.get("last_session") or {}
    lines.append(
        f"- last session: {last.get('at') or '-'} "
        f"task={last.get('task') or '-'} stage={last.get('stage') or '-'}"
    )
    lines.append(
        f"- changed: {len(data.get('changed') or [])}; "
        f"unknown: {len(data.get('unknown') or [])}; "
        f"unchanged/understood: {data.get('unchanged_count', 0)}"
    )
    lines.append("")
    lines.append("suggested reads (max 5):")
    for item in data.get("suggested") or []:
        lines.append(
            f"  - {item.get('path')} ({item.get('reason')})"
            + (f": {item.get('summary')}" if item.get("summary") else "")
        )
    if not data.get("suggested"):
        lines.append("  (none)")
    lines.append("")
    recipes = data.get("recipes") or {}
    if recipes:
        lines.append("recipes:")
        for name, command in list(recipes.items())[:5]:
            lines.append(f"  - {name}: {command}")
        if len(recipes) > 5:
            lines.append("  - ...")
        lines.append("")
    lines.append("behavior check (when changing/inspecting code):")
    lines.append(
        "  - paired mappings: ID<->text, create<->redraw, "
        "key<->handler, state<->return"
    )
    lines.append("  - two places disagree: fix or record file:line evidence")
    lines.append(
        "  - suggested reads are a floor, not a ceiling; "
        "targeted grep/partial reads OK"
    )
    lines.append("")
    if data.get("next"):
        lines.append("next:")
        lines.extend(f"  - {item}" for item in data["next"])
        lines.append("")
    if data.get("git_error"):
        lines.append(f"git: {data['git_error']}")
        lines.append("")
    return "\n".join(lines) + "\n"