"""CC skills 安装/卸载与全局 MCP 注册（C2）。

位置：aiflow/tools/cc_skills.py —— 把 cc_skills/manifest.yaml 安装到
~/.claude/skills/，并安全地增/改 ~/.claude.json 的 aiflow 条目。
依赖：pyyaml、hashlib、json、shutil、pathlib、aiflow.core.result。
被依赖：cli.py。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from aiflow.core.result import ToolResult, make_failure, make_success

INSTALL_MANIFEST_NAME = ".aiflow-cc-skills.json"
_INSTALL_MANIFEST_VERSION = 1
_INSTALL_NAME_RE = re.compile(r"aiflow-[a-z0-9-]+")


def default_source_dir() -> Path:
    """定位仓库/分发目录里的 cc_skills/；支持 AIFLOW_CC_SKILLS_DIR 覆盖。"""
    env = os.environ.get("AIFLOW_CC_SKILLS_DIR")
    if env:
        return Path(env).expanduser().resolve()
    # editable 仓库：aiflow/tools/cc_skills.py -> 仓库根/cc_skills
    repo_root = Path(__file__).resolve().parents[2]
    candidate = repo_root / "cc_skills"
    if (candidate / "manifest.yaml").is_file():
        return candidate
    # 打包后的候选位置（C3 可把 cc_skills/ 放到 aiflow/ 下）
    return Path(__file__).resolve().parents[1] / "cc_skills"


def _failure(tool: str, message: str, actions: list[str] | None = None) -> ToolResult:
    return make_failure(
        tool,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def load_manifest(source_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """读取并校验 cc_skills/manifest.yaml；返回带 dir 的条目列表。"""
    src = Path(source_dir) if source_dir else default_source_dir()
    manifest_file = src / "manifest.yaml"
    if not manifest_file.is_file():
        raise ValueError(f"manifest not found: {manifest_file}")
    try:
        data = yaml.safe_load(manifest_file.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise ValueError(f"cannot read manifest: {e}") from e

    raw_entries = data.get("skills") if isinstance(data, dict) else None
    if not isinstance(raw_entries, list) or not raw_entries:
        raise ValueError("manifest.skills must be a non-empty list")

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in raw_entries:
        if not isinstance(raw, dict):
            raise ValueError(f"manifest entry must be a mapping: {raw!r}")
        source_rel = str(raw.get("source") or "").strip()
        name = str(raw.get("install_name") or "").strip()
        if not source_rel or not name:
            raise ValueError(f"manifest entry missing source/install_name: {raw!r}")
        rel_path = Path(source_rel)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            raise ValueError(f"manifest source must stay inside cc_skills/: {source_rel!r}")
        if not _INSTALL_NAME_RE.fullmatch(name):
            raise ValueError(f"invalid install_name (expected aiflow-*): {name!r}")
        if name in seen:
            raise ValueError(f"duplicate install_name: {name!r}")
        seen.add(name)
        skill_dir = src / rel_path
        if not (skill_dir / "SKILL.md").is_file():
            raise ValueError(f"missing SKILL.md: {skill_dir}")
        out.append({
            "source": source_rel,
            "install_name": name,
            "kind": str(raw.get("kind") or ""),
            "role": str(raw.get("role") or ""),
            "dir": skill_dir,
        })
    return out


def _source_files(skill_dir: Path) -> list[tuple[str, Path]]:
    files: list[tuple[str, Path]] = []
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        files.append((path.relative_to(skill_dir).as_posix(), path))
    return files


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _installed_manifest_path(skills_root: Path) -> Path:
    return skills_root / INSTALL_MANIFEST_NAME


def _read_installed(skills_root: Path) -> dict[str, Any]:
    path = _installed_manifest_path(skills_root)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"installed manifest is corrupt ({path}): {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("skills", {}), dict):
        raise ValueError(f"installed manifest has invalid shape: {path}")
    return data


def _modified_files(target: Path, recorded: dict[str, str]) -> list[str]:
    out: list[str] = []
    for rel, digest in recorded.items():
        path = target / rel
        if path.is_file() and _sha256_file(path) != digest:
            out.append(rel)
    return sorted(out)


def _unknown_files(target: Path, recorded: dict[str, str]) -> list[str]:
    if not target.exists():
        return []
    known = set(recorded)
    out: list[str] = []
    for path in sorted(target.rglob("*")):
        if path.is_file():
            rel = path.relative_to(target).as_posix()
            if rel not in known:
                out.append(rel)
    return out


def _plan_install(
    entries: list[dict[str, Any]],
    skills_root: Path,
    installed: dict[str, Any],
    force: bool,
) -> tuple[list[dict[str, Any]], list[str]]:
    installed_skills = installed.get("skills", {}) if installed else {}
    actions: list[dict[str, Any]] = []
    conflicts: list[str] = []

    for entry in entries:
        name = entry["install_name"]
        src = entry["dir"]
        target = skills_root / name
        record = installed_skills.get(name)
        files = _source_files(src)
        rel_files = [rel for rel, _ in files]

        if target.exists() and not target.is_dir():
            conflicts.append(f"{name}: target exists and is not a directory")
            continue
        if target.exists() and record is None and not force:
            conflicts.append(f"{name}: target exists but is not owned by aiflow (use --force)")
            continue
        if target.exists() and record is not None and not force:
            modified = _modified_files(target, record.get("files") or {})
            if modified:
                conflicts.append(f"{name}: modified by user: {', '.join(modified)} (use --force)")
                continue
            known = set(record.get("files") or {})
            colliding = [rel for rel in rel_files if rel not in known and (target / rel).exists()]
            if colliding:
                conflicts.append(f"{name}: source collides with unowned files: {', '.join(colliding)} (use --force)")
                continue

        same = target.exists() and all(
            (target / rel).is_file()
            and _sha256_file(target / rel) == _sha256_file(path)
            for rel, path in files
        )
        action = "skip" if same else ("update" if target.exists() else "create")
        actions.append({
            "name": name,
            "action": action,
            "source": entry["source"],
            "target": str(target),
            "files": rel_files,
            "_files": files,
        })
    return actions, conflicts


def _public_actions(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {key: value for key, value in action.items() if key != "_files"}
        for action in actions
    ]


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        mode: int | None = None
        try:
            if path.exists():
                mode = path.stat().st_mode & 0o777
        except OSError:
            mode = None
        tmp.write_bytes(data)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    _atomic_write_bytes(
        path,
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
    )


def install_cc_skills(
    *,
    home: str | Path | None = None,
    source_dir: str | Path | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> ToolResult:
    """按 manifest 安装 CC skills；默认 dry_run=False，但只写 ~/.claude/skills。"""
    try:
        entries = load_manifest(source_dir)
    except ValueError as e:
        return _failure("setup_cc_skills", str(e), ["fix cc_skills/manifest.yaml"])

    src = Path(source_dir) if source_dir else default_source_dir()
    home_path = Path(home) if home else Path.home()
    skills_root = home_path / ".claude" / "skills"
    try:
        installed = _read_installed(skills_root)
    except ValueError as e:
        return _failure(
            "setup_cc_skills", str(e),
            [f"inspect or remove {skills_root / INSTALL_MANIFEST_NAME} manually"],
        )

    actions, conflicts = _plan_install(entries, skills_root, installed, force)
    if conflicts:
        return _failure(
            "setup_cc_skills",
            "conflict(s): " + "; ".join(conflicts),
            ["use --force only after confirming the conflicting files are safe to replace"],
        )

    public = _public_actions(actions)
    if dry_run:
        return make_success(
            "setup_cc_skills",
            data={
                "dry_run": True,
                "skills_root": str(skills_root),
                "actions": public,
            },
        )

    new_skills = dict(installed.get("skills", {}))
    try:
        skills_root.mkdir(parents=True, exist_ok=True)
        for action in actions:
            target = Path(action["target"])
            if action["action"] == "skip":
                recorded = {
                    rel: _sha256_file(path) for rel, path in action["_files"]
                }
                new_skills[action["name"]] = {
                    "source": action["source"],
                    "files": recorded,
                }
                continue
            target.mkdir(parents=True, exist_ok=True)
            recorded: dict[str, str] = {}
            for rel, source_file in action["_files"]:
                data = source_file.read_bytes()
                dst = target / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                _atomic_write_bytes(dst, data)
                recorded[rel] = _sha256_bytes(data)
            old = new_skills.get(action["name"], {}).get("files", {})
            for rel in old:
                if rel not in recorded:
                    stale = target / rel
                    if stale.is_file() and _sha256_file(stale) == old[rel]:
                        stale.unlink()
            new_skills[action["name"]] = {
                "source": action["source"],
                "files": recorded,
            }

        manifest = {
            "version": _INSTALL_MANIFEST_VERSION,
            "source": str(src),
            "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "skills": new_skills,
        }
        manifest_path = _installed_manifest_path(skills_root)
        _write_json_atomic(manifest_path, manifest)
    except OSError as e:
        return _failure(
            "setup_cc_skills",
            f"install failed: {e}",
            ["re-run with --force after checking ~/.claude/skills"],
        )

    return make_success(
        "setup_cc_skills",
        data={
            "dry_run": False,
            "skills_root": str(skills_root),
            "manifest": str(manifest_path),
            "actions": public,
        },
    )


def _plan_uninstall(
    installed: dict[str, Any], skills_root: Path, force: bool
) -> tuple[list[dict[str, Any]], list[str]]:
    actions: list[dict[str, Any]] = []
    conflicts: list[str] = []
    for name, record in installed.get("skills", {}).items():
        target = skills_root / name
        if not target.exists():
            actions.append({"name": name, "action": "missing", "target": str(target)})
            continue
        recorded = record.get("files") or {}
        modified = _modified_files(target, recorded)
        unknown = _unknown_files(target, recorded)
        if (modified or unknown) and not force:
            conflicts.append(
                f"{name}: modified={modified or []} unknown={unknown or []} (use --force)"
            )
            continue
        actions.append({"name": name, "action": "remove", "target": str(target)})
    return actions, conflicts


def uninstall_cc_skills(
    *,
    home: str | Path | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> ToolResult:
    """移除 aiflow 安装的 CC skills；保留用户技能与未知文件。"""
    home_path = Path(home) if home else Path.home()
    skills_root = home_path / ".claude" / "skills"
    try:
        installed = _read_installed(skills_root)
    except ValueError as e:
        return _failure(
            "setup_cc_skills", str(e),
            [f"inspect or remove {skills_root / INSTALL_MANIFEST_NAME} manually"],
        )
    if not installed:
        return make_success(
            "setup_cc_skills",
            data={"dry_run": dry_run, "removed": [], "message": "nothing to remove"},
        )

    actions, conflicts = _plan_uninstall(installed, skills_root, force)
    if conflicts:
        return _failure(
            "setup_cc_skills",
            "conflict(s): " + "; ".join(conflicts),
            ["use --force only after confirming the modified files can be deleted"],
        )

    if dry_run:
        return make_success(
            "setup_cc_skills",
            data={"dry_run": True, "skills_root": str(skills_root), "actions": actions},
        )

    removed: list[str] = []
    try:
        for action in actions:
            target = Path(action["target"])
            if action["action"] == "remove" and target.exists():
                shutil.rmtree(target)
                removed.append(action["name"])
        manifest_path = _installed_manifest_path(skills_root)
        if manifest_path.exists():
            manifest_path.unlink()
    except OSError as e:
        return _failure(
            "setup_cc_skills",
            f"uninstall failed: {e}",
            ["check permissions under ~/.claude/skills"],
        )

    return make_success(
        "setup_cc_skills",
        data={"dry_run": False, "skills_root": str(skills_root), "removed": removed},
    )


def _runtime_launcher() -> Path | None:
    """绿色纯净版：启动器在 runtime 根，不在 python/bin。"""
    here = Path(__file__).resolve()
    candidates: list[Path] = []
    env = os.environ.get("AIFLOW_RUNTIME_ROOT")
    if env:
        candidates.append(Path(env).expanduser())
    if len(here.parents) > 3:
        candidates.append(here.parents[3])
    candidates.append(here.parents[2])
    # 开发模式：从仓库源码运行（APP=<repo>）时，runtime 在 <repo>/runtime。
    candidates.append(here.parents[2] / "runtime")
    name = "aiflow.cmd" if sys.platform == "win32" else "aiflow"
    for root in candidates:
        if not (root / "RUNTIME.json").is_file():
            continue
        launcher = root / name
        if launcher.is_file():
            return launcher
    return None


def register_mcp(
    *,
    home: str | Path | None = None,
    dry_run: bool = False,
) -> ToolResult:
    """把 aiflow MCP 条目写入 ~/.claude.json；保留其他配置，坏 JSON 不覆盖。"""
    home_path = Path(home) if home else Path.home()
    config_path = home_path / ".claude.json"
    runtime = _runtime_launcher()
    # 开发模式：runtime 在仓库内、或根安装器显式设置时，把仓库根写进 MCP env。
    # 这样即使 runtime 包里的启动器较旧，MCP 也会跑仓库源码。
    dev_repo = os.environ.get("AIFLOW_DEV_REPO", "").strip()
    if not dev_repo and runtime is not None:
        candidate = runtime.parent.parent
        if (candidate / "pyproject.toml").is_file() and (candidate / "aiflow" / "cli.py").is_file():
            dev_repo = str(candidate)
    command = str(
        runtime
        if runtime is not None
        else Path(sys.executable).parent
        / ("aiflow.exe" if sys.platform == "win32" else "aiflow")
    )
    entry = {"command": command, "args": ["serve"]}
    if dev_repo:
        entry["env"] = {"AIFLOW_DEV_REPO": str(Path(dev_repo).expanduser().resolve())}

    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return _failure(
                "setup",
                f"cannot parse {config_path}: {e}; file left unchanged",
                ["fix or remove ~/.claude.json manually, then re-run `aiflow setup`"],
            )
        if not isinstance(data, dict):
            return _failure(
                "setup",
                f"{config_path} must contain a JSON object; file left unchanged",
            )
    else:
        data = {}

    servers = data.get("mcpServers", {})
    if not isinstance(servers, dict):
        return _failure(
            "setup",
            f"{config_path} has non-object mcpServers; file left unchanged",
        )

    updated = dict(data)
    updated_servers = dict(servers)
    updated_servers["aiflow"] = entry
    updated["mcpServers"] = updated_servers

    if dry_run:
        return make_success(
            "setup",
            data={
                "dry_run": True,
                "config": str(config_path),
                "aiflow": entry,
            },
        )

    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        _write_json_atomic(config_path, updated)
    except OSError as e:
        return _failure("setup", f"cannot write {config_path}: {e}")

    return make_success(
        "setup",
        data={"dry_run": False, "config": str(config_path), "aiflow": entry},
    )


def setup_status(*, home: str | Path | None = None) -> ToolResult:
    """只读报告 aiflow 的运行时/MCP/skills/RAG 状态与下一步动作。"""
    home_path = Path(home) if home else Path.home()
    config_path = home_path / ".claude.json"
    skills_root = home_path / ".claude" / "skills"

    from aiflow import __version__

    runtime = _runtime_launcher()
    expected = (
        runtime
        if runtime is not None
        else Path(sys.executable).parent / ("aiflow.exe" if sys.platform == "win32" else "aiflow")
    )

    # MCP config
    entry: dict[str, Any] = {}
    config_error: str | None = None
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            servers = data.get("mcpServers") if isinstance(data, dict) else None
            if isinstance(servers, dict) and isinstance(servers.get("aiflow"), dict):
                entry = servers["aiflow"]
        except (OSError, ValueError) as e:
            config_error = str(e)

    command = str(entry.get("command") or "")
    command_path = Path(command).expanduser()
    command_exists = command_path.is_file() if command else False
    if command and not command_exists and not os.path.isabs(command):
        command_exists = shutil.which(command) is not None
    try:
        matches_expected = bool(command) and command_path.resolve() == expected.resolve()
    except (OSError, ValueError):
        matches_expected = False

    mcp_status: dict[str, Any] = {}
    stale: bool | None = None
    try:
        from aiflow import mcp_server

        status = mcp_server.read_serve_status()
        if status:
            current = mcp_server.compute_code_fingerprint()
            alive = bool(mcp_server.pid_alive(status.get("pid")))
            stale = mcp_server.status_is_stale(status, current) if alive else None
            mcp_status = {
                "pid": status.get("pid"),
                "started_at": status.get("started_at"),
                "fingerprint": status.get("fingerprint"),
                "current": current,
                "alive": alive,
                "stale": stale,
            }
    except Exception as e:  # noqa: BLE001
        mcp_status = {"error": str(e)}

    # skills
    installed: dict[str, Any] = {}
    skills_error: str | None = None
    try:
        installed = _read_installed(skills_root)
    except ValueError as e:
        skills_error = str(e)
    missing: list[str] = []
    outdated: list[str] = []
    try:
        entries = load_manifest()
    except ValueError as e:
        entries = []
        skills_error = skills_error or str(e)
    for item in entries:
        name = item["install_name"]
        target = skills_root / name
        if not target.is_dir():
            missing.append(name)
            continue
        files = _source_files(item["dir"])
        if any(
            not (target / rel).is_file()
            or _sha256_file(target / rel) != _sha256_file(src)
            for rel, src in files
        ):
            outdated.append(name)

    rag_missing = [
        mod for mod in ("lancedb", "sentence_transformers")
        if importlib.util.find_spec(mod) is None
    ]

    actions: list[str] = []
    if config_error:
        actions.append(f"fix {config_path}: {config_error}")
    elif not entry:
        actions.append("MCP not registered: run `aiflow setup`")
    elif not command_exists:
        actions.append(f"MCP command missing: {command or '(empty)'}; run `aiflow setup`")
    elif not matches_expected:
        actions.append(
            f"MCP points to {command}, current runtime is {expected}; run `aiflow setup`"
        )
    if stale:
        actions.append("MCP server stale: reload VS Code window / start a new CC session")
    if missing:
        actions.append("skills missing: run `aiflow setup --install-cc-skills`")
    if outdated:
        actions.append("skills outdated: run `aiflow setup --install-cc-skills --force` after checking local edits")
    if skills_error:
        actions.append(f"skills error: {skills_error}")
    if rag_missing:
        actions.append(
            f"RAG optional; missing {rag_missing}; use `<runtime>/aiflow runtime add-rag` if needed"
        )

    return make_success(
        "setup_status",
        data={
            "aiflow_version": __version__,
            "python": {
                "executable": sys.executable,
                "version": sys.version.split()[0],
            },
            "runtime": {
                "launcher": str(runtime) if runtime else None,
                "expected_command": str(expected),
                "is_green": runtime is not None,
            },
            "mcp": {
                "config": str(config_path),
                "registered": bool(entry),
                "entry": entry,
                "command": command,
                "command_exists": command_exists,
                "matches_expected": matches_expected,
                "status": mcp_status,
                "stale": stale,
            },
            "skills": {
                "root": str(skills_root),
                "installed": sorted((installed.get("skills") or {}).keys()),
                "missing": missing,
                "outdated": outdated,
                "error": skills_error,
            },
            "rag": {"missing": rag_missing, "available": not rag_missing},
            "actions": actions,
            "issues": len(actions),
        },
    )


def unregister_mcp(
    *,
    home: str | Path | None = None,
    dry_run: bool = False,
) -> ToolResult:
    """从 ~/.claude.json 移除 aiflow MCP 条目；保留其他配置，坏 JSON 不覆盖。"""
    home_path = Path(home) if home else Path.home()
    config_path = home_path / ".claude.json"

    if not config_path.exists():
        return make_success(
            "setup",
            data={"dry_run": dry_run, "config": str(config_path), "removed": False},
        )

    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return _failure(
            "setup",
            f"cannot parse {config_path}: {e}; file left unchanged",
            ["fix or remove ~/.claude.json manually, then re-run `aiflow setup --uninstall-mcp`"],
        )
    if not isinstance(data, dict):
        return _failure(
            "setup",
            f"{config_path} must contain a JSON object; file left unchanged",
        )

    servers = data.get("mcpServers", {})
    if not isinstance(servers, dict):
        return _failure(
            "setup",
            f"{config_path} has non-object mcpServers; file left unchanged",
        )
    if "aiflow" not in servers:
        return make_success(
            "setup",
            data={"dry_run": dry_run, "config": str(config_path), "removed": False},
        )
    if dry_run:
        return make_success(
            "setup",
            data={"dry_run": True, "config": str(config_path), "removed": True},
        )

    updated = dict(data)
    updated_servers = dict(servers)
    del updated_servers["aiflow"]
    updated["mcpServers"] = updated_servers

    try:
        _write_json_atomic(config_path, updated)
    except OSError as e:
        return _failure("setup", f"cannot write {config_path}: {e}")

    return make_success(
        "setup",
        data={"dry_run": False, "config": str(config_path), "removed": True},
    )
