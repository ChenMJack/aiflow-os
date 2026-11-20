"""W6-2：OpenOCD flash deploy adapter。

位置：tests/unit/test_deploy_openocd.py。
依赖：aiflow.tools.deploy_openocd、aiflow.core.profile、aiflow.core.policy。
契约：probe.exe/interface/target 必填；.bin 必须给 base_address；
policy ask/deny 阻断；必须见 Verified OK，不只看 returncode。
"""
from __future__ import annotations

import importlib
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.core.result import Status


def _mod():
    try:
        return importlib.import_module("aiflow.tools.deploy_openocd")
    except ModuleNotFoundError:
        pytest.fail("deploy_openocd 未实现（W6-2 待实现）")


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _mk_profile(
    tmp_path, *, artifact_name="fw.elf", base_address=None,
    interface="interface/stlink.cfg", target="target/stm32f1x.cfg",
    extra_deploy="", verify_marker=None,
):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = root / "build" / artifact_name
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"\x7fELF")
    openocd = tmp_path / "openocd.exe"
    openocd.write_text("", encoding="utf-8")
    addr_block = f"  base_address: {base_address}\n" if base_address else ""
    marker_block = f"  verify_marker: {verify_marker}\n" if verify_marker else ""
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: OC, type: mcu-gcc, root: {root}}}
build: {{adapter: cmake}}
deploy:
  adapter: openocd
  artifact: build/{artifact_name}
{addr_block}{marker_block}{extra_deploy}probe:
  adapter: openocd
  exe: {openocd}
  interface: {interface}
  target: {target}
""",
        encoding="utf-8",
    )
    return str(p), artifact, openocd


def _fake_success(argv, **kwargs):
    return subprocess.CompletedProcess(
        argv, 0,
        "** Programming Started **\n** Programming Finished **\n** Verified OK **\n",
        "",
    )


def test_openocd_elf_argv_and_success(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, openocd = _mk_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return _fake_success(argv, **kwargs)

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))

    assert r.ok, r.errors
    argv = captured["argv"]
    assert argv[0] == str(openocd)
    assert argv[1:5] == ["-f", "interface/stlink.cfg", "-f", "target/stm32f1x.cfg"]
    assert argv[5] == "-c"
    assert argv[6] == f"program {artifact} verify reset exit"
    assert r.data["verify_ok"] is True


def test_openocd_bin_requires_base_address(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, artifact_name="fw.bin")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "base_address" in r.errors[0].message
    mock_run.assert_not_called()


def test_openocd_bin_with_base_address(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, _ = _mk_profile(
        tmp_path, artifact_name="fw.bin", base_address="0x08000000",
    )
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return _fake_success(argv, **kwargs)

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))

    assert r.ok, r.errors
    # profile._parse_address 把 0x08000000 规范化为 0x8000000（数值不变）
    assert captured["argv"][6] == (
        f"program {artifact} 0x8000000 verify reset exit"
    )


def test_openocd_nonzero_is_failure(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(
            argv, 1, "Error: unable to open ftdi device\n", "",
        ),
    )
    r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert r.exit_code == 1


def test_openocd_requires_verify_marker(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(
            argv, 0, "** Programming Started **\n** Programming Finished **\n", "",
        ),
    )
    r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "Verified OK" in r.errors[0].message


def test_openocd_verify_marker_override(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, verify_marker="VERIFIED-CUSTOM")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "VERIFIED-CUSTOM\n", ""),
    )
    r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert r.ok, r.errors


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_openocd_policy_blocks(tmp_path, monkeypatch, action):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        mod.policy, "check",
        lambda ctx: PolicyDecision(action=action, mode=action, reason="test"),
    )
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert r.status is Status.DENIED
    mock_run.assert_not_called()


def test_openocd_missing_target_cfg(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, target="")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "probe.target" in r.errors[0].message
    mock_run.assert_not_called()


def test_openocd_missing_artifact(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, _ = _mk_profile(tmp_path)
    artifact.unlink()
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.OpenOCDFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "artifact" in r.errors[0].message
    mock_run.assert_not_called()