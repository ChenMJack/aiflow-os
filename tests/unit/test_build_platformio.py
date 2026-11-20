"""W6-2：PlatformIO build adapter（`pio run`）。

位置：tests/unit/test_build_platformio.py。
依赖：aiflow.tools.build_platformio、aiflow.core.profile。
契约：pio 绝对路径必填；env 可选；returncode==0 且输出含 SUCCESS 才算成功；
产物从 .pio/build/<env>/firmware.{elf,bin,hex} 解析。
"""
from __future__ import annotations

import importlib
import subprocess
from pathlib import Path

import pytest

from aiflow.core.profile import load_profile


def _mod():
    try:
        return importlib.import_module("aiflow.tools.build_platformio")
    except ModuleNotFoundError:
        pytest.fail("build_platformio 未实现（W6-2 待实现）")


def _mk_profile(tmp_path, *, env="stm32", exe_name="pio.exe", exe="__default__"):
    root = tmp_path / "proj"
    root.mkdir()
    if exe == "__default__":
        exe_path = tmp_path / exe_name
        exe_path.write_text("", encoding="utf-8")
    else:
        exe_path = exe
    env_block = f"  platformio:\n    env: {env}\n" if env else ""
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: PIO, type: mcu-platformio, root: {root}}}
build:
  adapter: platformio
  exe: {exe_path}
{env_block}""",
        encoding="utf-8",
    )
    return str(p), root, exe_path


def test_pio_run_argv_and_artifact(tmp_path, monkeypatch):
    mod = _mod()
    profile, root, exe = _mk_profile(tmp_path)
    artifact = root / ".pio" / "build" / "stm32" / "firmware.elf"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"\x7fELF")
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["cwd"] = kwargs.get("cwd")
        return subprocess.CompletedProcess(
            argv, 0, "=== [SUCCESS] Took 1.23 seconds ===\n", "",
        )

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))

    assert r.ok, r.errors
    assert captured["argv"] == [str(exe), "run", "-e", "stm32"]
    assert Path(captured["cwd"]) == root
    assert r.data["env"] == "stm32"
    assert str(artifact) in r.data["artifacts"]


def test_pio_without_env_omits_dash_e(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, exe = _mk_profile(tmp_path, env="")
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, "SUCCESS\n", "")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))

    assert r.ok, r.errors
    assert captured["argv"] == [str(exe), "run"]
    assert r.data["env"] == ""


def test_pio_success_marker_required(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "[FAILED] Took 1s\n", ""),
    )
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))
    assert not r.ok
    assert "SUCCESS" in r.errors[0].message


def test_pio_nonzero_is_failure(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 2, "SUCCESS\n", "boom"),
    )
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))
    assert not r.ok
    assert r.exit_code == 2


def test_pio_missing_exe(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, exe="")
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: pytest.fail("不应执行"))
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))
    assert not r.ok
    assert "build.exe" in r.errors[0].message


def test_pio_exe_not_found(tmp_path, monkeypatch):
    mod = _mod()
    missing = tmp_path / "nope" / "pio.exe"
    profile, _, _ = _mk_profile(tmp_path, exe=missing)
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: pytest.fail("不应执行"))
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_pio_timeout(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)

    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs.get("timeout", 1))

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    r = mod.PlatformIOBuildAdapter().build(load_profile(profile))
    assert not r.ok
    assert r.status.value == "timeout"