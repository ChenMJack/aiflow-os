"""RAG add-on for the portable runtime（Phase 4 P4-10）。

位置：aiflow/tools/rag_addon.py
依赖：标准库（不 import lancedb / sentence-transformers）。
被依赖：cli.py、tests、scripts/bundle_rag_addon.py。

边界：
- 只改工具侧 runtime 目录（pylib/ + app/data/models/ + RAG.json）；
- 默认不写：CLI 必须显式 --yes，库调用必须 yes=True；
- 不联网：只从本地 add-on 归档安装；
- core runtime 不含 RAG，本模块也不在 import 时加载 RAG 依赖。

归档布局（见 docs/HISTORY/archive-2026-12-09/phases/PHASE4_RAG_ADDON_PLAN.md）：
  rag/ADDON.json
  rag/SHA256SUMS
  rag/wheels/*.whl
模型归档（可选、单独）：
  models/bge-m3/...
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from aiflow.core.proc import decode_output
from aiflow.core.result import Status, make_failure, make_success

TOOL_NAME = "rag_addon"
ADDON_SCHEMA = 1
ADDON_KIND = "rag-addon"
RUNTIME_SCHEMA = "aiflow-runtime/v1"
RAG_MANIFEST = "RAG.json"
_MAX_MANIFEST_BYTES = 1_000_000

_ARCH_ALIASES = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}


def _failure(message: str, *, actions: Iterable[str] | None = None, status: Status = Status.FAILED):
    return make_failure(
        TOOL_NAME,
        status=status,
        errors=[{"type": "env", "message": message}],
        next_actions=list(actions or []),
    )


def _normalize_arch(value: str) -> str:
    text = str(value or "").strip().lower()
    return _ARCH_ALIASES.get(text, text)


def _sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# runtime detection / manifest
# ---------------------------------------------------------------------------

def detect_runtime_root(start: str | Path | None = None) -> Path | None:
    """按 AIFLOW_RUNTIME_ROOT → 模块位置向上找 RUNTIME.json。"""
    env = os.environ.get("AIFLOW_RUNTIME_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    if start is not None:
        candidate = Path(start).expanduser().resolve()
        return candidate if (candidate / "RUNTIME.json").is_file() else None
    here = Path(__file__).resolve()
    for candidate in (here.parents[3] if len(here.parents) > 3 else here.parent, here.parents[2]):
        if (candidate / "RUNTIME.json").is_file():
            return candidate
    return None


def inspect_runtime(runtime_dir: str | Path) -> dict[str, Any]:
    """读取 P4-4 运行时清单；缺失/损坏时抛 ValueError。"""
    root = Path(runtime_dir).expanduser().resolve()
    manifest_path = root / "RUNTIME.json"
    if not manifest_path.is_file():
        raise ValueError(f"RUNTIME.json not found: {manifest_path}")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read RUNTIME.json: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("RUNTIME.json is not an object")
    if data.get("schema") != RUNTIME_SCHEMA:
        raise ValueError(f"unexpected runtime schema: {data.get('schema')!r}")
    for field in ("python_version", "os", "arch"):
        if not data.get(field):
            raise ValueError(f"RUNTIME.json missing {field}")
    return {
        "root": str(root),
        "python_version": str(data["python_version"]),
        "os": str(data["os"]).lower(),
        "arch": _normalize_arch(str(data["arch"])),
        "aiflow_version": data.get("aiflow_version"),
        "python_executable": str(
            root / ("python/python.exe" if str(data["os"]).lower() == "windows" else "python/bin/python3")
        ),
    }


# ---------------------------------------------------------------------------
# archive safety
# ---------------------------------------------------------------------------

def _safe_member(member: tarfile.TarInfo) -> bool:
    name = PurePosixPath(member.name)
    if name.is_absolute():
        return False
    parts: list[str] = []
    for part in name.parts:
        if part in ("", "."):
            continue
        if part == "..":
            return False
        parts.append(part)
    if not parts:
        return False
    # add-on 只需要普通文件和目录；拒绝链接/设备
    return member.isfile() or member.isdir()


def _extract_tar(archive: str | Path, dest: str | Path) -> None:
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        bad = [member.name for member in members if not _safe_member(member)]
        if bad:
            raise ValueError(f"unsafe archive members: {bad[:5]}")
        if sys.version_info >= (3, 12):
            tar.extractall(dest_path, filter="data")
        else:
            tar.extractall(dest_path)


def read_addon_manifest(addon_archive: str | Path) -> dict[str, Any]:
    """不整包解压，只读 rag/ADDON.json。"""
    path = Path(addon_archive).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"add-on archive not found: {path}")
    try:
        with tarfile.open(path, "r:gz") as tar:
            member = tar.getmember("rag/ADDON.json")
            if member.size > _MAX_MANIFEST_BYTES:
                raise ValueError("rag/ADDON.json is too large")
            handle = tar.extractfile(member)
            if handle is None:
                raise ValueError("rag/ADDON.json is not a regular file")
            data = json.loads(handle.read().decode("utf-8"))
    except KeyError:
        raise ValueError("archive has no rag/ADDON.json") from None
    except (tarfile.TarError, OSError) as exc:
        raise ValueError(f"cannot read add-on archive: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("rag/ADDON.json is not an object")
    return data


def validate_addon_manifest(manifest: dict[str, Any], runtime: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if manifest.get("schema") != ADDON_SCHEMA:
        errors.append(f"unsupported add-on schema: {manifest.get('schema')!r}")
    if manifest.get("kind") != ADDON_KIND:
        errors.append(f"unexpected add-on kind: {manifest.get('kind')!r}")
    for field in ("aiflow_version", "python_version", "os", "arch"):
        if not manifest.get(field):
            errors.append(f"ADDON.json missing {field}")
    packages = manifest.get("packages")
    if not isinstance(packages, list) or not packages or not all(isinstance(p, str) for p in packages):
        errors.append("ADDON.json packages must be a non-empty list of strings")
    wheel_count = manifest.get("wheel_count")
    if not isinstance(wheel_count, int) or wheel_count < 0:
        errors.append("ADDON.json wheel_count must be a non-negative integer")
    model = manifest.get("model")
    if model is not None and not isinstance(model, dict):
        errors.append("ADDON.json model must be an object or null")
    elif isinstance(model, dict) and not model.get("name"):
        errors.append("ADDON.json model.name is required")

    if manifest.get("python_version") and manifest.get("python_version") != runtime.get("python_version"):
        errors.append(
            f"python version mismatch: addon={manifest.get('python_version')} runtime={runtime.get('python_version')}"
        )
    if manifest.get("os") and str(manifest.get("os")).lower() != runtime.get("os"):
        errors.append(f"os mismatch: addon={manifest.get('os')} runtime={runtime.get('os')}")
    if manifest.get("arch") and _normalize_arch(str(manifest.get("arch"))) != runtime.get("arch"):
        errors.append(
            f"arch mismatch: addon={manifest.get('arch')} runtime={runtime.get('arch')}"
        )
    return errors


# ---------------------------------------------------------------------------
# paths
# ---------------------------------------------------------------------------

def _pylib_dir(runtime_dir: Path) -> Path:
    return runtime_dir / "pylib"


def _models_dir(runtime_dir: Path) -> Path:
    env = os.environ.get("AIFLOW_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve() / "models"
    return runtime_dir / "app" / "data" / "models"


def _rag_manifest_path(runtime_dir: Path) -> Path:
    return runtime_dir / RAG_MANIFEST


def _read_rag_manifest(runtime_dir: Path) -> dict[str, Any] | None:
    path = _rag_manifest_path(runtime_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _snapshot_files(root: Path) -> set[str]:
    if not root.is_dir():
        return set()
    found: set[str] = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        for name in filenames:
            found.add((base / name).relative_to(root).as_posix())
    return found


def _write_rag_manifest(
    root: Path,
    plan: dict[str, Any],
    *,
    installed_files: list[str],
    model_result: dict[str, Any] | None,
) -> Path:
    rag_manifest = {
        "schema": 1,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "addon": {
            key: plan["addon"].get(key)
            for key in (
                "aiflow_version", "python_version", "os", "arch",
                "cpu_torch", "packages", "wheel_count", "total_bytes",
            )
        },
        "addon_archive": Path(plan["addon_archive"]).name,
        "addon_sha256": _sha256(plan["addon_archive"]),
        "runtime": {
            "root": str(root),
            "python_version": plan["runtime"]["python_version"],
            "os": plan["runtime"]["os"],
            "arch": plan["runtime"]["arch"],
        },
        "pylib": str(_pylib_dir(root)),
        "installed_files": installed_files,
        "model": model_result,
    }
    path = _rag_manifest_path(root)
    _write_json_atomic(path, rag_manifest)
    return path


# ---------------------------------------------------------------------------
# wheel install
# ---------------------------------------------------------------------------

def _wheel_paths(wheels_dir: Path) -> list[Path]:
    return sorted(path for path in wheels_dir.glob("*.whl") if path.is_file())


def _verify_wheel_sums(wheels_dir: Path) -> str | None:
    """按 rag/SHA256SUMS 校验 wheel；缺失时返回警告，不匹配抛 ValueError。"""
    sums_path = wheels_dir.parent / "SHA256SUMS"
    if not sums_path.is_file():
        return "add-on has no SHA256SUMS; skipping wheel integrity check"
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise ValueError(f"malformed SHA256SUMS line: {line!r}")
        digest, name = parts[0], parts[1].strip().lstrip("*")
        wheel = wheels_dir / Path(name).name
        if not wheel.is_file():
            raise ValueError(f"SHA256SUMS lists missing wheel: {name}")
        if _sha256(wheel) != digest.lower():
            raise ValueError(f"wheel sha256 mismatch: {name}")
    return None


def _norm_dist(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name)).strip().lower()


def _installed_versions(pylib: Path) -> dict[str, str]:
    """读取 runtime pylib 里已安装的 (name -> version)。"""
    versions: dict[str, str] = {}
    for dist in pylib.glob("*.dist-info"):
        meta = dist / "METADATA"
        if not meta.is_file():
            continue
        name = version = ""
        try:
            for line in meta.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("Name: "):
                    name = line[6:].strip()
                elif line.startswith("Version: "):
                    version = line[9:].strip()
                if name and version:
                    break
        except OSError:
            continue
        if name and version:
            versions[_norm_dist(name)] = version
    return versions


def _wheel_name_version(wheel: Path) -> tuple[str, str] | None:
    parts = wheel.name.split("-")
    if len(parts) < 2:
        return None
    return _norm_dist(parts[0]), parts[1]


def _newer_or_equal(installed: str, candidate: str) -> bool:
    try:
        from packaging.version import Version

        return Version(installed) >= Version(candidate)
    except Exception:  # noqa: BLE001 - 非标准版本号时退化为相等判断
        return installed == candidate


def _pending_wheels(wheels: list[Path], pylib: Path) -> list[Path]:
    """跳过 runtime 已满足（同版本或更新）的 wheel，避免覆盖正在使用的 .pyd。

    Windows 上 pyyaml 等扩展模块被当前进程加载后无法覆盖；addon 里常有
    与基础 runtime 同版本的 wheel（如 pyyaml 6.0.4），必须跳过。
    """
    installed = _installed_versions(pylib)
    pending: list[Path] = []
    for wheel in wheels:
        parsed = _wheel_name_version(wheel)
        if parsed is None:
            pending.append(wheel)
            continue
        name, version = parsed
        current = installed.get(name)
        if current and _newer_or_equal(current, version):
            continue
        pending.append(wheel)
    return pending


def _install_with_pip(
    runtime: dict[str, Any], wheels: list[Path], pylib: Path, *, timeout: int
) -> str:
    python = Path(runtime["python_executable"])
    if not python.is_file():
        raise RuntimeError(f"runtime python not found: {python}")
    pending = _pending_wheels(wheels, pylib)
    if not pending:
        return "all addon wheels already satisfied"
    command = [
        str(python), "-m", "pip", "install", "--no-index", "--no-deps",
        "--disable-pip-version-check", "--no-cache-dir", "--no-warn-script-location",
        "--target", str(pylib), "--upgrade", *[str(wheel) for wheel in pending],
    ]
    result = subprocess.run(command, capture_output=True, timeout=timeout)
    if result.returncode != 0:
        tail = decode_output(result.stderr or result.stdout)[-2000:]
        raise RuntimeError(f"pip install failed: {tail}")
    return decode_output(result.stdout)[-2000:]


def _install_by_unpack(wheels: list[Path], pylib: Path) -> list[str]:
    """纯 zip 解压回退；不执行包代码，不处理 scripts/headers。"""
    installed: list[str] = []
    root = pylib.resolve()
    for wheel in _pending_wheels(wheels, pylib):
        with zipfile.ZipFile(wheel) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                name = PurePosixPath(info.filename)
                if name.is_absolute():
                    raise ValueError(f"unsafe wheel member: {info.filename}")
                parts = [part for part in name.parts if part not in ("", ".")]
                if not parts or ".." in parts:
                    raise ValueError(f"unsafe wheel member: {info.filename}")
                if len(parts) >= 3 and parts[1] == ".data":
                    if parts[2] not in ("purelib", "platlib"):
                        continue
                    parts = parts[3:]
                if not parts:
                    continue
                target = pylib.joinpath(*parts)
                if root not in target.resolve().parents and target.resolve() != root:
                    raise ValueError(f"wheel member escapes target: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                installed.append(target.relative_to(pylib).as_posix())
    return installed


# ---------------------------------------------------------------------------
# model install
# ---------------------------------------------------------------------------

def _find_model_dir(root: Path, name: str = "bge-m3") -> Path | None:
    direct = root / "models" / name
    if direct.is_dir():
        return direct
    for candidate in root.rglob(name):
        if candidate.is_dir():
            return candidate
    return None


def _install_model(
    model_archive: Path, models_dir: Path, *, force: bool, name: str = "bge-m3"
) -> dict[str, Any]:
    models_dir.mkdir(parents=True, exist_ok=True)
    target = models_dir / name
    with tempfile.TemporaryDirectory(prefix=f"aiflow-{name}-model-", dir=models_dir) as tmp:
        extracted = Path(tmp) / "extract"
        _extract_tar(model_archive, extracted)
        source = _find_model_dir(extracted, name)
        if source is None:
            raise ValueError(f"model archive does not contain {name}")
        if target.exists() and not force:
            return {"path": str(target), "status": "kept", "installed_by_addon": False}
        staged = Path(tmp) / f"staged-{name}"
        shutil.copytree(source, staged)
        backup: Path | None = None
        if target.exists():
            backup = models_dir / f".{name}.old-{int(time.time())}"
            os.replace(target, backup)
        try:
            os.replace(staged, target)
        except Exception:
            if backup is not None and not target.exists():
                os.replace(backup, target)
            raise
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
        return {"path": str(target), "status": "installed", "installed_by_addon": True}


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------

def plan_install(
    addon_archive: str | Path,
    *,
    runtime_dir: str | Path | None = None,
    model_archive: str | Path | None = None,
) -> dict[str, Any]:
    root = Path(runtime_dir).expanduser().resolve() if runtime_dir else detect_runtime_root()
    if root is None:
        raise ValueError("runtime not found; pass --runtime DIR or set AIFLOW_RUNTIME_ROOT")
    runtime = inspect_runtime(root)
    manifest = read_addon_manifest(addon_archive)
    errors = validate_addon_manifest(manifest, runtime)
    if errors:
        raise ValueError("; ".join(errors))
    return {
        "runtime": runtime,
        "addon": manifest,
        "addon_archive": str(Path(addon_archive).expanduser().resolve()),
        "pylib": str(_pylib_dir(root)),
        "models_dir": str(_models_dir(root)),
        "model_archive": str(Path(model_archive).expanduser().resolve()) if model_archive else None,
        "wheel_count": manifest.get("wheel_count", 0),
    }


def install_addon(
    addon_archive: str | Path,
    *,
    runtime_dir: str | Path | None = None,
    model_archive: str | Path | None = None,
    dry_run: bool = False,
    yes: bool = False,
    force: bool = False,
    use_pip: bool = True,
    timeout: int = 1800,
):
    try:
        plan = plan_install(addon_archive, runtime_dir=runtime_dir, model_archive=model_archive)
    except ValueError as exc:
        return _failure(str(exc), actions=["检查 add-on 包与 RUNTIME.json 是否匹配"])

    root = Path(plan["runtime"]["root"])
    if dry_run:
        return make_success(
            TOOL_NAME,
            data={"dry_run": True, **plan, "would_install": True},
            warnings=[] if plan.get("model_archive") else ["no model archive: RAG 需要 bge-m3 才能检索"],
        )
    if not yes:
        return _failure(
            "refusing to modify runtime without --yes",
            actions=["确认目标 runtime 后加 --yes；或先用 --dry-run 预览"],
        )

    warnings: list[str] = []
    pylib = _pylib_dir(root)
    pylib.mkdir(parents=True, exist_ok=True)
    before = _snapshot_files(pylib)
    previous_manifest = _read_rag_manifest(root) or {}
    previous_files = [
        str(item) for item in (previous_manifest.get("installed_files") or [])
        if isinstance(item, str)
    ]
    wheels_dir: Path | None = None
    work = Path(tempfile.mkdtemp(prefix="aiflow-rag-addon-"))
    try:
        _extract_tar(addon_archive, work)
        wheels_dir = work / "rag" / "wheels"
        wheels = _wheel_paths(wheels_dir)
        if not wheels:
            return _failure("add-on archive has no rag/wheels/*.whl")
        sums_warning = _verify_wheel_sums(wheels_dir)
        if sums_warning:
            warnings.append(sums_warning)
        try:
            if use_pip:
                try:
                    _install_with_pip(plan["runtime"], wheels, pylib, timeout=timeout)
                except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                    warnings.append(f"pip_failed_fallback_unpack: {exc}")
                    _install_by_unpack(wheels, pylib)
            else:
                _install_by_unpack(wheels, pylib)
        except (ValueError, OSError, zipfile.BadZipFile) as exc:
            partial = sorted(set(previous_files) | (_snapshot_files(pylib) - before))
            if partial:
                _write_rag_manifest(
                    root, plan, installed_files=partial,
                    model_result=previous_manifest.get("model"),
                )
            return _failure(
                f"wheel install failed: {exc}",
                actions=["用 --remove --yes 清理已安装的部分文件，或检查 wheel 完整性"],
            )

        after = _snapshot_files(pylib)
        installed_files = sorted(set(previous_files) | (after - before))

        model_info = previous_manifest.get("model") if isinstance(previous_manifest, dict) else None
        model_result: dict[str, Any] | None = None
        if model_archive:
            try:
                model_result = _install_model(
                    Path(model_archive).expanduser().resolve(),
                    _models_dir(root),
                    force=force,
                )
            except (ValueError, OSError) as exc:
                _write_rag_manifest(
                    root, plan, installed_files=installed_files,
                    model_result=previous_manifest.get("model"),
                )
                return _failure(
                    f"model install failed: {exc}",
                    actions=["依赖已安装并记录；补装模型或运行 --remove --yes 回退"],
                )
            if model_result["status"] == "kept":
                warnings.append("model already exists; kept (use --force to replace)")
            if isinstance(model_info, dict) and model_result.get("status") == "kept":
                model_result["installed_by_addon"] = bool(model_info.get("installed_by_addon"))
        elif isinstance(model_info, dict):
            model_result = model_info
            warnings.append("no model archive supplied; existing model kept")
        elif (plan["addon"].get("model") or {}).get("required"):
            warnings.append(
                "no model archive supplied; RAG retrieval will fail until bge-m3 is installed "
                "(pass --model-from or set AIFLOW_DATA_DIR with models/bge-m3)"
            )

        _write_rag_manifest(root, plan, installed_files=installed_files, model_result=model_result)
        return make_success(
            TOOL_NAME,
            data={
                "installed": True,
                "runtime": str(root),
                "pylib": str(pylib),
                "installed_files": len(installed_files),
                "model": model_result,
                "manifest": str(_rag_manifest_path(root)),
            },
            warnings=warnings,
        )
    except ValueError as exc:
        return _failure(str(exc))
    except OSError as exc:
        return _failure(f"install failed: {exc}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def install_rerank_model(
    model_archive: str | Path,
    *,
    runtime_dir: str | Path | None = None,
    force: bool = False,
):
    """安装可选的 bge-reranker-base 模型到 runtime 的 models 目录。

    与 RAG addon 解耦：模型平台无关；依赖由 RAG addon 提供（sentence-transformers/torch）。
    """
    root = Path(runtime_dir).expanduser().resolve() if runtime_dir else detect_runtime_root()
    if root is None:
        return _failure("runtime not found; pass --runtime DIR or set AIFLOW_RUNTIME_ROOT")
    archive = Path(model_archive).expanduser()
    if not archive.is_file():
        return _failure(f"rerank model archive not found: {archive}")
    try:
        data = _install_model(
            archive, _models_dir(root), force=force, name="bge-reranker-base",
        )
    except (ValueError, OSError, tarfile.TarError) as exc:
        return _failure(f"rerank model install failed: {exc}")
    return make_success("rerank_model", data=data)


def addon_status(*, runtime_dir: str | Path | None = None):
    root = Path(runtime_dir).expanduser().resolve() if runtime_dir else detect_runtime_root()
    if root is None:
        return _failure(
            "runtime not found; pass --runtime DIR or set AIFLOW_RUNTIME_ROOT"
        )
    try:
        runtime = inspect_runtime(root)
    except ValueError as exc:
        return _failure(str(exc))
    manifest = _read_rag_manifest(root)
    model_path = _models_dir(root) / "bge-m3"
    if manifest is None:
        return make_success(
            TOOL_NAME,
            data={
                "installed": False,
                "runtime": runtime,
                "model_present": model_path.is_dir(),
                "next_actions": ["aiflow runtime add-rag --from <addon.tar.gz> --yes"],
            },
        )
    return make_success(
        TOOL_NAME,
        data={
            "installed": True,
            "runtime": runtime,
            "manifest": str(_rag_manifest_path(root)),
            "manifest_data": manifest,
            "installed_files": len(manifest.get("installed_files") or []),
            "model_present": model_path.is_dir(),
        },
    )


def remove_addon(
    *,
    runtime_dir: str | Path | None = None,
    dry_run: bool = False,
    yes: bool = False,
    remove_model: bool = False,
):
    root = Path(runtime_dir).expanduser().resolve() if runtime_dir else detect_runtime_root()
    if root is None:
        return _failure("runtime not found; pass --runtime DIR or set AIFLOW_RUNTIME_ROOT")
    manifest = _read_rag_manifest(root)
    if manifest is None:
        return _failure(
            f"no {RAG_MANIFEST} in runtime: {root}",
            actions=["nothing to remove; core runtime is unchanged"],
        )
    if not dry_run and not yes:
        return _failure(
            "refusing to modify runtime without --yes",
            actions=["确认后加 --yes；或先用 --dry-run 预览"],
        )

    pylib = _pylib_dir(root)
    files = [str(item) for item in (manifest.get("installed_files") or [])]
    targets: list[Path] = []
    for rel in files:
        member = PurePosixPath(rel)
        if member.is_absolute() or ".." in member.parts:
            continue
        targets.append(pylib.joinpath(*member.parts))

    model = manifest.get("model") if isinstance(manifest.get("model"), dict) else None
    model_target = _models_dir(root) / "bge-m3"
    remove_model_now = bool(remove_model and model and model.get("installed_by_addon"))

    if dry_run:
        return make_success(
            TOOL_NAME,
            data={
                "dry_run": True,
                "would_remove_files": len(targets),
                "would_remove_model": str(model_target) if remove_model_now else None,
            },
        )

    removed = 0
    for path in targets:
        try:
            if path.is_file():
                path.unlink()
                removed += 1
        except OSError:
            pass
    # 清理空目录（不越过 pylib；bottom-up）
    for dirpath, _dirnames, _filenames in os.walk(pylib, topdown=False):
        base = Path(dirpath)
        if base == pylib:
            continue
        try:
            if not any(base.iterdir()):
                base.rmdir()
        except OSError:
            pass

    model_removed = False
    if remove_model_now and model_target.is_dir():
        shutil.rmtree(model_target)
        model_removed = True

    _rag_manifest_path(root).unlink(missing_ok=True)
    return make_success(
        TOOL_NAME,
        data={
            "removed": True,
            "removed_files": removed,
            "model_removed": model_removed,
            "runtime": str(root),
        },
    )