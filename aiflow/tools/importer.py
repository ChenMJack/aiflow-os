"""Import a vault project bundle（Phase 3 P3-6）。

位置：aiflow/tools/importer.py
依赖：aiflow.core.paths、aiflow.core.vault_schema、aiflow.core.result。
被依赖：cli.py。

契约：
- 只导入新项目（已有非空项目拒绝）；
- 校验 manifest version + 角色/剧本依赖；缺角色/剧本拒绝，版本不同警告；
- tar 解包防路径穿越；
- 默认 dry-run；`--yes` 才写。
"""
from __future__ import annotations

import json
import os
import shutil
import tarfile
import tempfile
from pathlib import Path

import yaml

from aiflow.core.audit import audit
from aiflow.core.crypto import decrypt_file
from aiflow.core.paths import TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "import"


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _safe_extract(tar: tarfile.TarFile, dest: Path) -> str | None:
    for member in tar.getmembers():
        name = Path(member.name)
        if name.is_absolute() or ".." in name.parts:
            return f"unsafe tar member: {member.name}"
    tar.extractall(dest)
    return None


def _find_root(base: Path) -> tuple[Path | None, str | None]:
    if (base / "MANIFEST.json").is_file():
        return base, None
    candidates = [p for p in base.iterdir() if p.is_dir() and (p / "MANIFEST.json").is_file()]
    if len(candidates) == 1:
        return candidates[0], None
    return None, f"MANIFEST.json not found under {base}"


def _check_dependencies(manifest: dict, vault: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for role, version in (manifest.get("roles") or {}).items():
        path = vault / "roles" / role / "role.yaml"
        if not path.is_file():
            errors.append(f"missing role in vault: {role}")
            continue
        try:
            current = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("version")
        except (OSError, yaml.YAMLError):
            current = None
        if version is not None and current is not None and current != version:
            warnings.append(f"role {role}: bundle v{version}, vault v{current}")
    for playbook, version in (manifest.get("playbooks") or {}).items():
        path = vault / "playbooks" / f"{playbook}.yaml"
        if not path.is_file():
            errors.append(f"missing playbook in vault: {playbook}")
            continue
        try:
            current = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("version")
        except (OSError, yaml.YAMLError):
            current = None
        if version is not None and current is not None and current != version:
            warnings.append(f"playbook {playbook}: bundle v{version}, vault v{current}")
    return errors, warnings


def import_bundle(
    bundle: str,
    *,
    vault_root=None,
    project: str | None = None,
    dry_run: bool = True,
    decrypt: bool = False,
    passphrase: str | None = None,
):
    src = Path(bundle).expanduser()
    if not src.exists():
        return _failure(f"bundle not found: {src}")
    vault = _vault_root(vault_root)
    tmp_dir = None
    decrypt_dir = None
    open_src = src
    try:
        if decrypt:
            if not src.is_file():
                return _failure("--decrypt requires a single encrypted bundle file")
            if not passphrase:
                return _failure(
                    "--decrypt requires a passphrase (--passphrase-file or AIFLOW_PASSPHRASE)"
                )
            decrypt_dir = Path(tempfile.mkdtemp(prefix="aiflow-decrypt-"))
            open_src = decrypt_dir / "bundle.tar.gz"
            try:
                decrypt_file(src, open_src, passphrase)
            except Exception as exc:
                return _failure(f"cannot decrypt bundle: {exc}")

        if open_src.is_dir():
            root, err = _find_root(open_src)
        else:
            tmp_dir = Path(tempfile.mkdtemp(prefix="aiflow-import-"))
            try:
                with tarfile.open(open_src, "r:*") as tar:
                    err = _safe_extract(tar, tmp_dir)
            except (OSError, tarfile.TarError) as e:
                err = f"cannot read bundle: {e}"
            if err:
                return _failure(err)
            root, err = _find_root(tmp_dir)
        if err:
            return _failure(err)
        assert root is not None
        try:
            manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return _failure(f"cannot read MANIFEST.json: {e}")
        if manifest.get("version") != 1:
            return _failure(f"unsupported bundle version: {manifest.get('version')!r}")
        name = project or manifest.get("project")
        if not isinstance(name, str) or not PROJECT_NAME_RE.fullmatch(name):
            return _failure(f"invalid project name: {name!r}")

        dest = vault / "projects" / name
        if dest.exists() and any(dest.iterdir()):
            return _failure(f"project already exists: {dest}",
                            actions=["import into a new project name, or remove the existing one"])

        errors, warnings = _check_dependencies(manifest, vault)
        if errors:
            return _failure("dependency check failed: " + "; ".join(errors),
                            data={"warnings": warnings})

        files = sorted(
            p.relative_to(root).as_posix()
            for p in root.rglob("*")
            if p.is_file()
        )
        if dry_run:
            return make_success(TOOL_NAME, data={
                "dry_run": True,
                "project": name,
                "dest": str(dest),
                "files": files,
                "warnings": warnings,
            })

        staging = dest.parent / f".import-{name}-{os.getpid()}"
        if staging.exists():
            shutil.rmtree(staging)
        try:
            staging.mkdir(parents=True, exist_ok=True)
            for rel in files:
                source = root / rel
                target = staging / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            # Keep the bundle manifest for auditability.
            (staging / "IMPORT.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if dest.exists():
                dest.rmdir()
            os.replace(staging, dest)
        except OSError as e:
            shutil.rmtree(staging, ignore_errors=True)
            return _failure(f"import failed: {e}")

        audit(
            "import",
            project=name,
            dest=str(dest),
            decrypted=bool(decrypt),
            files=len(files),
        )
        return make_success(TOOL_NAME, data={
            "dry_run": False,
            "project": name,
            "dest": str(dest),
            "files": files,
            "decrypted": bool(decrypt),
            "manifest": str(dest / "IMPORT.json"),
            "warnings": warnings,
        })
    finally:
        if tmp_dir is not None:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        if decrypt_dir is not None:
            shutil.rmtree(decrypt_dir, ignore_errors=True)