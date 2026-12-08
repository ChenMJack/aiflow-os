"""P4-10 契约：绿色纯净版 RAG 外挂包（离线，不联网）。

覆盖：
1) ADDON.json schema/平台/版本匹配；
2) 归档拒绝 ../、绝对路径、链接；
3) dry-run 不写；无 --yes 拒绝；
4) fake wheel + 模型安装、幂等、force；
5) 卸载只删记录文件，core 文件保留；
6) status / CLI 路由；
7) import 不加载 RAG 依赖；
8) 构建 dry-run 与 from-dir 真实打包（不下载）。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from aiflow.cli import main as cli_main
from aiflow.tools import rag_addon
from aiflow.tools.rag_addon import (
    addon_status,
    install_addon,
    read_addon_manifest,
    remove_addon,
    validate_addon_manifest,
)
from aiflow.tools.rag_addon_build import (
    _cross_args,
    _missing_marker_requirements,
    _target_marker_environment,
    build,
    plan_build,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------

def _runtime(base: Path, *, py: str = "3.11", os_name: str = "linux", arch: str = "x86_64") -> Path:
    root = base / "runtime"
    (root / "app").mkdir(parents=True)
    (root / "pylib").mkdir()
    (root / "python" / "bin").mkdir(parents=True)
    (root / "python" / "bin" / "python3").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (root / "RUNTIME.json").write_text(
        json.dumps({
            "schema": "aiflow-runtime/v1",
            "aiflow_version": "0.1.0",
            "python_version": py,
            "os": os_name,
            "arch": arch,
        }),
        encoding="utf-8",
    )
    return root


def _wheel(dest: Path, pkg: str = "fakepkg", requires: list[str] | None = None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    metadata = f"Metadata-Version: 2.1\nName: {pkg}\nVersion: 1.0\n"
    for line in requires or []:
        metadata += f"Requires-Dist: {line}\n"
    with zipfile.ZipFile(dest, "w") as archive:
        archive.writestr(f"{pkg}/__init__.py", f"VALUE = {pkg!r}\n")
        dist = f"{pkg}-1.0.dist-info"
        archive.writestr(f"{dist}/METADATA", metadata)
        archive.writestr(f"{dist}/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        archive.writestr(f"{dist}/RECORD", "")
    return dest


def _addon(
    tmp_path: Path,
    runtime: Path,
    *,
    py: str | None = None,
    os_name: str | None = None,
    arch: str | None = None,
    wheels: list[Path] | None = None,
    model_archive: str | None = None,
    evil: bool = False,
    sums: str = "ok",
) -> Path:
    runtime_data = json.loads((runtime / "RUNTIME.json").read_text(encoding="utf-8"))
    work = tmp_path / "addon-work"
    (work / "rag" / "wheels").mkdir(parents=True, exist_ok=True)
    wheels = wheels or [_wheel(work / "rag" / "wheels" / "fakepkg-1.0-py3-none-any.whl")]
    for wheel in wheels:
        target = work / "rag" / "wheels" / wheel.name
        if wheel != target:
            target.write_bytes(wheel.read_bytes())
    manifest = {
        "schema": 1,
        "kind": "rag-addon",
        "aiflow_version": "0.1.0",
        "python_version": py or runtime_data["python_version"],
        "implementation": "cp",
        "os": os_name or runtime_data["os"],
        "arch": arch or runtime_data["arch"],
        "cpu_torch": True,
        "packages": ["fakepkg"],
        "wheel_count": len(wheels),
        "total_bytes": sum((work / "rag" / "wheels" / w.name).stat().st_size for w in wheels),
        "model": {"required": True, "name": "bge-m3", "archive": model_archive},
    }
    (work / "rag" / "ADDON.json").write_text(json.dumps(manifest), encoding="utf-8")
    if sums != "none":
        lines = []
        for wheel in (work / "rag" / "wheels").glob("*.whl"):
            digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
            if sums == "bad":
                digest = "0" * 64
            lines.append(f"{digest}  {wheel.name}")
        (work / "rag" / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    archive = tmp_path / "addon.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(work / "rag" / "ADDON.json", arcname="rag/ADDON.json")
        if sums != "none":
            tar.add(work / "rag" / "SHA256SUMS", arcname="rag/SHA256SUMS")
        for wheel in (work / "rag" / "wheels").glob("*.whl"):
            tar.add(wheel, arcname=f"rag/wheels/{wheel.name}")
        if evil:
            info = tarfile.TarInfo("../evil.txt")
            payload = b"nope"
            info.size = len(payload)
            tar.addfile(info, __import__("io").BytesIO(payload))
    return archive


def _model(tmp_path: Path, name: str = "model-a", text: str = "A") -> tuple[Path, Path]:
    model_dir = tmp_path / name / "bge-m3"
    model_dir.mkdir(parents=True)
    (model_dir / "config.json").write_text(json.dumps({"hidden_size": 1024, "text": text}), encoding="utf-8")
    archive = tmp_path / f"{name}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(model_dir, arcname="models/bge-m3")
    return archive, model_dir


# ---------------------------------------------------------------------------
# 1) manifest validation
# ---------------------------------------------------------------------------

def test_manifest_validation_rejects_mismatch(tmp_path: Path):
    runtime = _runtime(tmp_path)
    addon = _addon(tmp_path, runtime, py="3.10")
    result = install_addon(addon, runtime_dir=runtime, use_pip=False, yes=True)
    assert not result.ok
    assert "python version mismatch" in result.errors[0].message

    runtime_data = json.loads((runtime / "RUNTIME.json").read_text(encoding="utf-8"))
    manifest = read_addon_manifest(addon)
    errors = validate_addon_manifest(manifest, {
        "python_version": runtime_data["python_version"],
        "os": runtime_data["os"],
        "arch": runtime_data["arch"],
    })
    assert any("python version mismatch" in error for error in errors)


def test_missing_manifest_rejected(tmp_path: Path):
    runtime = _runtime(tmp_path)
    archive = tmp_path / "bad.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("rag/wheels/x.whl")
        info.size = 0
        tar.addfile(info, __import__("io").BytesIO(b""))
    with pytest.raises(ValueError, match="ADDON.json"):
        read_addon_manifest(archive)


# ---------------------------------------------------------------------------
# 2) archive safety
# ---------------------------------------------------------------------------

def test_archive_traversal_rejected(tmp_path: Path):
    runtime = _runtime(tmp_path)
    addon = _addon(tmp_path, runtime, evil=True)
    result = install_addon(addon, runtime_dir=runtime, use_pip=False, yes=True)
    assert not result.ok
    assert "unsafe archive members" in result.errors[0].message
    assert not (tmp_path / "evil.txt").exists()


def test_wheel_sha_mismatch_rejected(tmp_path: Path):
    runtime = _runtime(tmp_path)
    addon = _addon(tmp_path, runtime, sums="bad")
    result = install_addon(addon, runtime_dir=runtime, use_pip=False, yes=True)
    assert not result.ok
    assert "sha256 mismatch" in result.errors[0].message


# ---------------------------------------------------------------------------
# 3) dry-run / confirmation
# ---------------------------------------------------------------------------

def test_dry_run_and_yes_guard(tmp_path: Path):
    runtime = _runtime(tmp_path)
    addon = _addon(tmp_path, runtime)

    dry = install_addon(addon, runtime_dir=runtime, use_pip=False, dry_run=True)
    assert dry.ok and dry.data["dry_run"] is True
    assert not (runtime / "RAG.json").exists()
    assert not any((runtime / "pylib").iterdir())

    refused = install_addon(addon, runtime_dir=runtime, use_pip=False)
    assert not refused.ok
    assert "without --yes" in refused.errors[0].message
    assert not (runtime / "RAG.json").exists()


# ---------------------------------------------------------------------------
# 4) install / idempotency / force
# ---------------------------------------------------------------------------

def test_install_fake_wheel_and_model(tmp_path: Path):
    runtime = _runtime(tmp_path)
    model_archive, _model_dir = _model(tmp_path)
    addon = _addon(tmp_path, runtime, model_archive=model_archive.name)

    result = install_addon(
        addon, runtime_dir=runtime, model_archive=model_archive, use_pip=False, yes=True,
    )
    assert result.ok, result.to_json()
    assert (runtime / "pylib" / "fakepkg" / "__init__.py").is_file()
    manifest = json.loads((runtime / "RAG.json").read_text(encoding="utf-8"))
    assert "fakepkg/__init__.py" in manifest["installed_files"]
    assert manifest["model"]["installed_by_addon"] is True
    model_file = rag_addon._models_dir(runtime) / "bge-m3" / "config.json"
    assert json.loads(model_file.read_text(encoding="utf-8"))["text"] == "A"

    status = addon_status(runtime_dir=runtime)
    assert status.ok and status.data["installed"] is True
    assert status.data["model_present"] is True


def test_install_rerank_model(tmp_path: Path):
    model_dir = tmp_path / "rr" / "bge-reranker-base"
    model_dir.mkdir(parents=True)
    (model_dir / "config.json").write_text('{"hidden_size": 768}', encoding="utf-8")
    archive = tmp_path / "rerank.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(model_dir, arcname="bge-reranker-base")

    runtime = _runtime(tmp_path)
    result = rag_addon.install_rerank_model(archive, runtime_dir=runtime)
    assert result.ok, result.to_dict()
    target = rag_addon._models_dir(runtime) / "bge-reranker-base" / "config.json"
    assert target.is_file()

    again = rag_addon.install_rerank_model(archive, runtime_dir=runtime)
    assert again.ok
    assert again.data["status"] == "kept"


def test_reinstall_keeps_files_and_force_replaces_model(tmp_path: Path):
    runtime = _runtime(tmp_path)
    model_a, _ = _model(tmp_path, "model-a", "A")
    model_b, _ = _model(tmp_path, "model-b", "B")
    addon = _addon(tmp_path, runtime, model_archive=model_a.name)

    assert install_addon(addon, runtime_dir=runtime, model_archive=model_a, use_pip=False, yes=True).ok
    kept = install_addon(addon, runtime_dir=runtime, model_archive=model_b, use_pip=False, yes=True)
    assert kept.ok
    model_file = rag_addon._models_dir(runtime) / "bge-m3" / "config.json"
    assert json.loads(model_file.read_text(encoding="utf-8"))["text"] == "A"
    # 重装后仍保留第一次的安装记录，卸载才能删干净
    manifest = json.loads((runtime / "RAG.json").read_text(encoding="utf-8"))
    assert "fakepkg/__init__.py" in manifest["installed_files"]

    forced = install_addon(
        addon, runtime_dir=runtime, model_archive=model_b, use_pip=False, yes=True, force=True,
    )
    assert forced.ok
    assert json.loads(model_file.read_text(encoding="utf-8"))["text"] == "B"


def test_pip_failure_falls_back_to_unpack(tmp_path: Path, monkeypatch):
    runtime = _runtime(tmp_path)
    addon = _addon(tmp_path, runtime)

    def boom(*_args, **_kwargs):
        raise RuntimeError("no pip in runtime")

    monkeypatch.setattr(rag_addon, "_install_with_pip", boom)
    result = install_addon(addon, runtime_dir=runtime, use_pip=True, yes=True)
    assert result.ok
    assert any("pip_failed_fallback_unpack" in warning for warning in result.warnings)
    assert (runtime / "pylib" / "fakepkg" / "__init__.py").is_file()


# ---------------------------------------------------------------------------
# 5) uninstall
# ---------------------------------------------------------------------------

def test_uninstall_only_removes_recorded_files(tmp_path: Path):
    runtime = _runtime(tmp_path)
    core_file = runtime / "pylib" / "corepkg" / "__init__.py"
    core_file.parent.mkdir(parents=True)
    core_file.write_text("CORE = True\n", encoding="utf-8")
    addon = _addon(tmp_path, runtime)
    assert install_addon(addon, runtime_dir=runtime, use_pip=False, yes=True).ok

    removed = remove_addon(runtime_dir=runtime, yes=True)
    assert removed.ok, removed.to_json()
    assert core_file.is_file()
    assert not (runtime / "pylib" / "fakepkg").exists()
    assert not (runtime / "RAG.json").exists()


def test_remove_model_is_explicit(tmp_path: Path, monkeypatch):
    # 场景 1：只卸依赖，模型保留
    monkeypatch.setenv("AIFLOW_DATA_DIR", str(tmp_path / "data-a"))
    runtime_a = _runtime(tmp_path / "keep-model")
    model_a, _ = _model(tmp_path / "keep-model", "model-keep")
    addon_a = _addon(tmp_path / "keep-model", runtime_a, model_archive=model_a.name)
    assert install_addon(addon_a, runtime_dir=runtime_a, model_archive=model_a, use_pip=False, yes=True).ok
    model_dir_a = rag_addon._models_dir(runtime_a) / "bge-m3"
    assert remove_addon(runtime_dir=runtime_a, yes=True).ok
    assert model_dir_a.is_dir()

    # 场景 2：显式 --remove-model 才删
    monkeypatch.setenv("AIFLOW_DATA_DIR", str(tmp_path / "data-b"))
    runtime_b = _runtime(tmp_path / "drop-model")
    model_b, _ = _model(tmp_path / "drop-model", "model-drop")
    addon_b = _addon(tmp_path / "drop-model", runtime_b, model_archive=model_b.name)
    assert install_addon(addon_b, runtime_dir=runtime_b, model_archive=model_b, use_pip=False, yes=True).ok
    model_dir_b = rag_addon._models_dir(runtime_b) / "bge-m3"
    assert remove_addon(runtime_dir=runtime_b, yes=True, remove_model=True).ok
    assert not model_dir_b.exists()


# ---------------------------------------------------------------------------
# 6) status / CLI
# ---------------------------------------------------------------------------

def test_status_not_installed_and_cli_route(tmp_path: Path, capsys):
    runtime = _runtime(tmp_path)
    status = addon_status(runtime_dir=runtime)
    assert status.ok and status.data["installed"] is False

    rc = cli_main(["runtime", "add-rag", "--status", "--runtime", str(runtime)])
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert rc == 0
    assert payload["data"]["installed"] is False


# ---------------------------------------------------------------------------
# 7) no RAG imports at module load
# ---------------------------------------------------------------------------

def test_import_does_not_load_rag_dependencies():
    code = (
        "import sys; "
        f"sys.path.insert(0, {str(REPO_ROOT)!r}); "
        "import aiflow.tools.rag_addon; "
        "print('lancedb' in sys.modules or 'sentence_transformers' in sys.modules)"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_cli_import_does_not_load_yaml():
    """Windows 绿色启动器：add-rag 前不能锁住 pylib/yaml 的 .pyd。"""
    code = (
        "import sys; "
        f"sys.path.insert(0, {str(REPO_ROOT)!r}); "
        "import aiflow.cli; "
        "print('yaml' in sys.modules)"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


# ---------------------------------------------------------------------------
# 8) builder (offline)
# ---------------------------------------------------------------------------

def test_cross_args_target_cp311_on_linux_and_windows():
    linux = _cross_args("linux", "3.11", "x86_64")
    assert "--python-version" in linux and linux[linux.index("--python-version") + 1] == "311"
    assert "--abi" in linux and linux[linux.index("--abi") + 1] == "cp311"
    assert "--platform" not in linux

    windows_cross = _cross_args("windows", "3.11", "x86_64", current_os="linux")
    assert windows_cross[:2] == ["--platform", "win_amd64"]
    assert "--abi" in windows_cross and "cp311" in windows_cross

    windows_native = _cross_args("windows", "3.11", "AMD64", current_os="windows")
    assert "--platform" not in windows_native
    assert "--abi" in windows_native and "cp311" in windows_native


def test_target_marker_environment_uses_target_python_and_platform():
    linux311 = _target_marker_environment("linux", "3.11", "x86_64")
    assert linux311["python_version"] == "3.11"
    assert linux311["python_full_version"] == "3.11.0"
    assert linux311["sys_platform"] == "linux"

    windows311 = _target_marker_environment("windows", "3.11", "AMD64")
    assert windows311["sys_platform"] == "win32"
    assert windows311["platform_system"] == "Windows"
    assert windows311["platform_machine"] == "AMD64"


def test_missing_marker_requirements_are_completed_for_target_python(tmp_path: Path):
    wheel = _wheel(
        tmp_path / "lancedb-0.41.0-py3-none-any.whl",
        pkg="lancedb",
        requires=[
            "overrides>=0.7 ; python_full_version < '3.12'",
            "pywin32 ; sys_platform == 'win32'",
            "devtool ; extra == 'dev'",
        ],
    )
    linux311 = _target_marker_environment("linux", "3.11", "x86_64")
    missing = _missing_marker_requirements([wheel], linux311)
    assert "overrides>=0.7" in missing
    assert not any(item.startswith("pywin32") for item in missing)
    assert not any(item.startswith("devtool") for item in missing)

    windows311 = _target_marker_environment("windows", "3.11", "x86_64")
    assert any(
        item.startswith("pywin32")
        for item in _missing_marker_requirements([wheel], windows311)
    )

    linux312 = _target_marker_environment("linux", "3.12", "x86_64")
    assert _missing_marker_requirements([wheel], linux312) == []


def test_missing_marker_requirements_respects_present_wheels(tmp_path: Path):
    wheel = _wheel(
        tmp_path / "lancedb-0.41.0-py3-none-any.whl",
        pkg="lancedb",
        requires=["overrides>=0.7 ; python_full_version < '3.12'"],
    )
    present = _wheel(tmp_path / "overrides-7.7.0-py3-none-any.whl", pkg="overrides")
    environment = _target_marker_environment("linux", "3.11", "x86_64")
    assert _missing_marker_requirements([wheel, present], environment) == []


def test_build_dry_run_and_from_dir(tmp_path: Path):
    wheels_dir = tmp_path / "wheels-src"
    wheels_dir.mkdir()
    _wheel(wheels_dir / "fakepkg-1.0-py3-none-any.whl")
    _wheel(wheels_dir / "otherpkg-1.0-py3-none-any.whl", pkg="otherpkg")

    plan = plan_build(
        repo_root=REPO_ROOT, out_dir=tmp_path / "dist", python_version="3.11",
        from_dir=wheels_dir, include_model=False,
    )
    assert plan["dry_run"] is True
    assert plan["addon_archive"].endswith("-rag-addon-linux-x86_64-cp311-cpu.tar.gz")

    result = build(
        repo_root=REPO_ROOT, out_dir=tmp_path / "dist", python_version="3.11",
        from_dir=wheels_dir, include_model=False,
    )
    archive = Path(result["addon_archive"])
    assert archive.is_file()
    assert Path(result["addon_archive"] + ".sha256").is_file()
    with tarfile.open(archive, "r:gz") as tar:
        names = set(tar.getnames())
        assert "rag/ADDON.json" in names
        assert "rag/SHA256SUMS" in names
        manifest = json.loads(tar.extractfile("rag/ADDON.json").read().decode("utf-8"))
    assert manifest["wheel_count"] == 2
    assert manifest["kind"] == "rag-addon"
    assert manifest["model"]["archive"] is None


def test_build_packs_model_separately(tmp_path: Path):
    wheels_dir = tmp_path / "wheels-src"
    wheels_dir.mkdir()
    _wheel(wheels_dir / "fakepkg-1.0-py3-none-any.whl")
    model_dir = tmp_path / "models" / "bge-m3"
    model_dir.mkdir(parents=True)
    (model_dir / "config.json").write_text("{}", encoding="utf-8")

    result = build(
        repo_root=REPO_ROOT, out_dir=tmp_path / "dist", python_version="3.11",
        from_dir=wheels_dir, model_from=model_dir, include_model=True,
    )
    model_archive = Path(result["model_archive"])
    assert model_archive.is_file()
    with tarfile.open(model_archive, "r:gz") as tar:
        assert "models/bge-m3/config.json" in set(tar.getnames())

def test_pending_wheels_skips_satisfied_and_keeps_newer(tmp_path):
    """避免覆盖正在使用的 .pyd：已满足的 wheel 不重装，缺的/更新的才装。"""
    pylib = tmp_path / "pylib"
    pyyaml_dist = pylib / "pyyaml-6.0.4.dist-info"
    pyyaml_dist.mkdir(parents=True)
    (pyyaml_dist / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: PyYAML\nVersion: 6.0.4\n", encoding="utf-8"
    )
    crypto_dist = pylib / "cryptography-51.0.1.dist-info"
    crypto_dist.mkdir()
    (crypto_dist / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: cryptography\nVersion: 51.0.1\n", encoding="utf-8"
    )

    same = tmp_path / "pyyaml-6.0.4-cp311-cp311-win_amd64.whl"
    older = tmp_path / "cryptography-50.0.2-cp311-abi3-win_amd64.whl"
    newer = tmp_path / "cryptography-52.0.0-cp311-abi3-win_amd64.whl"
    missing = tmp_path / "lancedb-0.20.0-py3-none-any.whl"
    for path in (same, older, newer, missing):
        path.write_bytes(b"x")

    pending = rag_addon._pending_wheels([same, older, newer, missing], pylib)

    assert {path.name for path in pending} == {newer.name, missing.name}
