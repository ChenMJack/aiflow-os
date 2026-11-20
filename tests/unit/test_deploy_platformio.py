"""W6-2：PlatformIO deploy adapter（`pio run -t upload`）。

位置：tests/unit/test_deploy_platformio.py。
依赖：aiflow.tools.deploy_platformio、aiflow.core.profile、aiflow.core.policy。
契约：烧写前过 policy（ask/deny 阻断）；rebuild=True 先 build，失败不 upload；
upload 成功要求 returncode==0 且输出含 SUCCESS。
"""
from __future__ import annotations

import importlib
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.core.result import Status, make_failure, make_success


def _mod():
    try:
        return importlib.import_module("aiflow.tools.deploy_platformio")
    except ModuleNotFoundError:
        pytest.fail("deploy_platformio 未实现（W6-2 待实现）")


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _mk_profile(tmp_path, *, env="stm32", exe="__default__"):
    root = tmp_path / "proj"
    root.mkdir()
    if exe == "__default__":
        exe_path = tmp_path / "pio.exe"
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
{env_block}deploy:
  adapter: platformio
""",
        encoding="utf-8",
    )
    return str(p), root, exe_path


def test_upload_argv_and_success(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, exe = _mk_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(
            argv, 0, "Uploading .pio/build/stm32/firmware.bin\n=== [SUCCESS] Took 2s ===\n", "",
        )

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=False)

    assert r.ok, r.errors
    assert captured["argv"] == [str(exe), "run", "-e", "stm32", "-t", "upload"]
    assert r.data["upload_ok"] is True
    assert r.data["env"] == "stm32"


def test_rebuild_runs_build_before_upload(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, exe = _mk_profile(tmp_path)
    calls: list[str] = []

    def fake_build(self, profile, timeout=600):
        calls.append("build")
        return make_success("build_platformio", data={"adapter": "platformio"})

    def fake_run(argv, **kwargs):
        calls.append("upload")
        return subprocess.CompletedProcess(argv, 0, "SUCCESS\n", "")

    monkeypatch.setattr(mod.PlatformIOBuildAdapter, "build", fake_build)
    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=True)

    assert r.ok, r.errors
    assert calls == ["build", "upload"]


def test_rebuild_failure_does_not_upload(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)

    def fake_build(self, profile, timeout=600):
        return make_failure("build_platformio", errors=[{"type": "build", "message": "boom"}])

    monkeypatch.setattr(mod.PlatformIOBuildAdapter, "build", fake_build)
    with patch.object(mod.subprocess, "run") as mock_run:
        monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
        r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=True)

    assert not r.ok
    assert "build" in r.errors[0].message.lower()
    mock_run.assert_not_called()


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_policy_blocks_before_any_command(tmp_path, monkeypatch, action):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        mod.policy, "check",
        lambda ctx: PolicyDecision(action=action, mode=action, reason="test"),
    )
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=False)

    assert r.status is Status.DENIED
    mock_run.assert_not_called()


def test_upload_nonzero_is_failure(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "SUCCESS\n", "upload error"),
    )
    r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=False)
    assert not r.ok
    assert r.exit_code == 1


def test_upload_requires_success_marker(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "Uploading...\n", ""),
    )
    r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=False)
    assert not r.ok
    assert "SUCCESS" in r.errors[0].message


def test_missing_pio_exe(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, exe="")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: pytest.fail("不应执行"))
    r = mod.PlatformIODeployAdapter().deploy(load_profile(profile), rebuild=False)
    assert not r.ok
    assert "build.exe" in r.errors[0].message