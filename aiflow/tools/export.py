"""Export a vault project（Phase 2 P2-8 / VAULT §4.8）。

位置：aiflow/tools/export.py
依赖：aiflow.core.redact、aiflow.core.paths、pyyaml。
被依赖：cli.py。

导出范围：
- vault/projects/<p>/（PROJECT.md/state.yaml/knowledge/requirements/standards/
  handoffs/cases/references/docs/events.jsonl）；
- execution.profile 的**路径引用**（不复制 profile）；
- 角色/剧本版本。
不导出公司代码；references 默认只含路径清单；文本文件按内置规则脱敏。
"""
from __future__ import annotations

import json
import os
import shutil
import tarfile
from datetime import datetime
from pathlib import Path

import yaml

from aiflow.core.audit import audit
from aiflow.core.crypto import encrypt_file
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.redact import redact
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "export"
TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".jsonl", ".txt", ".csv"}
SKIP_SUFFIXES = {".bak", ".tmp"}
SKIP_NAMES = {"state.yaml.bak"}


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _load_state(project_dir: Path) -> tuple[dict | None, str | None]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return None, f"state.yaml not found: {path}"
    try:
        state = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read state.yaml: {e}"
    return state, None


def _versions(vault: Path) -> tuple[dict, dict]:
    roles = {}
    for path in sorted((vault / "roles").glob("*/role.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            roles[path.parent.name] = data.get("version")
        except (OSError, yaml.YAMLError):
            roles[path.parent.name] = None
    playbooks = {}
    for path in sorted((vault / "playbooks").glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            playbooks[path.stem] = data.get("version")
        except (OSError, yaml.YAMLError):
            playbooks[path.stem] = None
    return roles, playbooks


def _iter_files(project_dir: Path):
    for path in sorted(project_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES:
            continue
        yield path


def export_project(
    project: str,
    *,
    vault_root=None,
    out: str | Path | None = None,
    dry_run: bool = False,
    force: bool = False,
    encrypt: bool = False,
    passphrase: str | None = None,
):
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return _failure(f"invalid project name: {project!r}")
    vault = _vault_root(vault_root)
    project_dir = vault / "projects" / project
    if not project_dir.is_dir():
        return _failure(f"vault project not found: {project_dir}",
                        actions=["run `aiflow project attach <code_root>` first"])
    state, err = _load_state(project_dir)
    if err:
        return _failure(err)

    profile_ref = ((state or {}).get("project") or {}).get("execution", {}).get("profile", "")
    roles, playbooks = _versions(vault)
    files = [p.relative_to(project_dir).as_posix() for p in _iter_files(project_dir)]

    if out is None:
        stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        out_path = vault / "exports" / f"{project}-{stamp}"
    else:
        out_path = Path(out).expanduser()
        if not out_path.is_absolute():
            out_path = (Path.cwd() / out_path).resolve()

    if encrypt:
        if out is None:
            return _failure("--encrypt requires --out <bundle.tar.gz>")
        if not out_path.name.endswith((".tar.gz", ".tgz")):
            return _failure("--encrypt requires --out ending in .tar.gz or .tgz")
        if not passphrase and not dry_run:
            return _failure(
                "--encrypt requires a passphrase (--passphrase-file or AIFLOW_PASSPHRASE)",
                actions=["put the passphrase in a file and pass --passphrase-file"],
            )

    if dry_run:
        return make_success(TOOL_NAME, data={
            "dry_run": True,
            "project": project,
            "source": str(project_dir),
            "out": str(out_path),
            "files": files,
            "profile": profile_ref,
            "roles": roles,
            "playbooks": playbooks,
            "encrypt": encrypt,
        })

    if out_path.exists() and not force:
        return _failure(f"output already exists: {out_path}",
                        actions=["pass --force to replace, or choose another --out"])

    is_tar = out_path.name.endswith((".tar.gz", ".tgz"))
    if is_tar:
        tmp_dir = out_path.with_name(out_path.name + f".tmp-{os.getpid()}")
        staging = tmp_dir / f"{project}"
    else:
        tmp_dir = out_path.with_name(out_path.name + f".tmp-{os.getpid()}")
        staging = tmp_dir
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    staging.mkdir(parents=True, exist_ok=True)

    warnings: list[str] = []
    redacted_files: list[str] = []
    try:
        for path in _iter_files(project_dir):
            rel = path.relative_to(project_dir)
            dst = staging / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix.lower() in TEXT_SUFFIXES:
                result = redact(path.read_text(encoding="utf-8", errors="replace"))
                dst.write_text(result.text, encoding="utf-8")
                if result.hits:
                    redacted_files.append(rel.as_posix())
                    warnings.append(f"redacted {rel.as_posix()}: {sorted(set(result.hits))}")
            else:
                shutil.copy2(path, dst)

        manifest = {
            "version": 1,
            "project": project,
            "company": ((state or {}).get("project") or {}).get("company"),
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "profile": profile_ref,
            "roles": roles,
            "playbooks": playbooks,
            "files": files,
            "redacted_files": redacted_files,
            "note": "references default to path list; code is never exported",
        }
        (staging / "MANIFEST.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (staging / "EXPORT.md").write_text(
            "\n".join([
                f"# EXPORT: {project}",
                "",
                f"- created_at: {manifest['created_at']}",
                f"- profile: {profile_ref or '(none)'}",
                f"- files: {len(files)}；redacted: {len(redacted_files)}",
                f"- roles: {roles}",
                f"- playbooks: {playbooks}",
                "- code: never exported",
                "- references: path list only by default",
                "",
            ]),
            encoding="utf-8",
        )

        if is_tar:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            plain_path = out_path
            if encrypt:
                plain_path = out_path.with_name(out_path.name + f".plain-{os.getpid()}")
            with tarfile.open(plain_path, "w:gz") as tar:
                tar.add(staging, arcname=f"{project}")
            shutil.rmtree(tmp_dir)
            if encrypt:
                try:
                    assert passphrase is not None
                    encrypt_file(plain_path, out_path, passphrase)
                except Exception as exc:
                    return _failure(f"encryption failed: {exc}")
                finally:
                    try:
                        plain_path.unlink()
                    except OSError:
                        pass
        else:
            if out_path.exists():
                shutil.rmtree(out_path) if out_path.is_dir() else out_path.unlink()
            os.replace(tmp_dir, out_path)
    except OSError as e:
        try:
            shutil.rmtree(tmp_dir)
        except OSError:
            pass
        return _failure(f"export failed: {e}")

    audit(
        "export",
        project=project,
        out=str(out_path),
        encrypted=bool(encrypt),
        files=len(files),
        redacted=len(redacted_files),
    )
    return make_success(TOOL_NAME, data={
        "dry_run": False,
        "project": project,
        "out": str(out_path),
        "files": len(files),
        "redacted": redacted_files,
        "profile": profile_ref,
        "encrypted": bool(encrypt),
        "manifest": str(out_path if is_tar else out_path / "MANIFEST.json"),
    }, warnings=warnings)