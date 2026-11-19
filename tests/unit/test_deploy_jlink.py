"""W2-2：JLink flash deploy adapter。

位置：tests/unit/test_deploy_jlink.py。
依赖：aiflow.tools.deploy_jlink、aiflow.core.profile、aiflow.core.policy。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.policy import PolicyDecision
from aiflow.core.profile import load_profile
from aiflow.core.result import Status
from aiflow.tools import deploy_jlink as dj


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _mk_profile(tmp_path, *, device="LPC1765", speed=4000):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = root / "Flash" / "Exe" / "fw.bin"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("bin", encoding="utf-8")
    exe = tmp_path / "JLink.exe"
    exe.write_text("", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: D500, type: mcu-iar, root: {root}}}
deploy:
  adapter: jlink
  artifact: Flash/Exe/fw.bin
  device: {device}
  interface: SWD
  speed: {speed}
probe:
  adapter: jlink
  exe: {exe}
""",
        encoding="utf-8",
    )
    return str(p), artifact


def test_jlink_script_and_success(tmp_path, monkeypatch):
    profile, artifact = _mk_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        script_path = Path(argv[argv.index("-CommanderScript") + 1])
        captured["script"] = script_path.read_text(encoding="utf-8")
        return subprocess.CompletedProcess(
            argv, 0,
            "Erase Done.\nProgramming Done.\nVerify OK.\n",
            "",
        )

    monkeypatch.setattr(dj.subprocess, "run", fake_run)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())

    prof = load_profile(profile)
    r = dj.JLinkFlashAdapter().deploy(prof)

    assert r.ok, r.errors
    script = captured["script"]
    assert "device LPC1765" in script
    assert "si SWD" in script
    assert "speed 4000" in script
    assert f"loadfile {artifact}" in script
    assert f"VerifyBin {artifact}, 0" in script
    assert "connect" in script and "halt" in script and "exit" in script
    assert r.data["verify_ok"] is True
    assert r.data["verify_marker"] == "Verify OK"


def test_jlink_nonzero_is_failure(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        dj.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "Cannot connect", ""),
    )
    prof = load_profile(profile)
    r = dj.JLinkFlashAdapter().deploy(prof)
    assert r.status is Status.FAILED
    assert r.exit_code == 1


def test_jlink_requires_verify_marker(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        dj.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(
            argv, 0, "Downloading file [fw.bin]... O.K.\n", "",
        ),
    )
    prof = load_profile(profile)
    r = dj.JLinkFlashAdapter().deploy(prof)
    assert not r.ok
    assert "verification marker" in r.errors[0].message


def _mk_axf_profile(tmp_path, *, extra_deploy="", artifact_suffix=".axf"):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = root / "Objects" / f"fw{artifact_suffix}"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"\x00\x01\x02\x03")
    exe = tmp_path / "JLink.exe"
    exe.write_text("", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: HC32, type: mcu-keil, root: {root}}}
deploy:
  adapter: jlink
  artifact: Objects/fw{artifact_suffix}
  device: Cortex-M0
  interface: SWD
  speed: 4000
{extra_deploy}
probe:
  adapter: jlink
  exe: {exe}
""",
        encoding="utf-8",
    )
    return str(p), artifact, root


def test_jlink_axf_uses_fromelf_and_verify_successful(tmp_path, monkeypatch):
    fromelf = tmp_path / "fromelf.exe"
    fromelf.write_text("", encoding="utf-8")
    profile, artifact, _ = _mk_axf_profile(
        tmp_path,
        extra_deploy=(
            f"  fromelf: {fromelf}\n  base_address: 0x0\n"
        ),
    )
    captured = {}

    def fake_run(argv, **kwargs):
        if "--bin" in argv:
            out = Path(argv[argv.index("--output") + 1])
            out.write_bytes(b"\x00\x01\x02\x03")
            return subprocess.CompletedProcess(argv, 0, "", "")
        script_path = Path(argv[argv.index("-CommanderScript") + 1])
        captured["script"] = script_path.read_text(encoding="utf-8")
        return subprocess.CompletedProcess(
            argv, 0,
            "Downloading file [fw.axf]... O.K.\n"
            "Reading 4 bytes data from target memory @ 0x00000000.\n"
            "Verify successful.\n",
            "",
        )

    monkeypatch.setattr(dj.subprocess, "run", fake_run)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())

    prof = load_profile(profile)
    r = dj.JLinkFlashAdapter().deploy(prof)

    assert r.ok, r.errors
    assert f"loadfile {artifact}" in captured["script"]
    assert "VerifyBin" in captured["script"]
    assert ", 0x0" in captured["script"]
    assert r.data["verify_marker"] == "Verify successful"
    assert r.data["verify_bin"].endswith("fw-verify.bin")


def test_jlink_axf_without_fromelf_fails_closed(tmp_path, monkeypatch):
    profile, _, _ = _mk_axf_profile(tmp_path)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())
    with patch.object(dj.subprocess, "run") as mock_run:
        prof = load_profile(profile)
        r = dj.JLinkFlashAdapter().deploy(prof)
    assert not r.ok
    assert "deploy.fromelf" in r.errors[0].message
    mock_run.assert_not_called()


def test_jlink_uses_verify_bin_override(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = root / "fw.hex"
    artifact.write_text(":00000001FF\n", encoding="utf-8")
    prebuilt = root / "prebuilt.bin"
    prebuilt.write_bytes(b"\x00")
    exe = tmp_path / "JLink.exe"
    exe.write_text("", encoding="utf-8")
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: X, type: mcu-keil, root: {root}}}
deploy:
  adapter: jlink
  artifact: fw.hex
  device: Cortex-M0
  verify_bin: prebuilt.bin
  base_address: 0x08000000
probe: {{adapter: jlink, exe: {exe}}}
""",
        encoding="utf-8",
    )
    captured = {}

    def fake_run(argv, **kwargs):
        script_path = Path(argv[argv.index("-CommanderScript") + 1])
        captured["script"] = script_path.read_text(encoding="utf-8")
        return subprocess.CompletedProcess(
            argv, 0, "Verify successful.\n", "",
        )

    monkeypatch.setattr(dj.subprocess, "run", fake_run)
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())

    prof = load_profile(p)
    r = dj.JLinkFlashAdapter().deploy(prof)
    assert r.ok, r.errors
    assert f"VerifyBin {prebuilt}, 0x8000000" in captured["script"]


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_jlink_policy_blocks(tmp_path, monkeypatch, action):
    profile, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        dj.policy, "check",
        lambda ctx: PolicyDecision(action=action, mode=action, reason="test"),
    )
    with patch.object(dj.subprocess, "run") as mock_run:
        prof = load_profile(profile)
        r = dj.JLinkFlashAdapter().deploy(prof)
    assert r.status is Status.DENIED
    mock_run.assert_not_called()


def test_jlink_missing_device(tmp_path, monkeypatch):
    profile, _ = _mk_profile(tmp_path, device="")
    monkeypatch.setattr(dj.policy, "check", lambda ctx: _allow())
    prof = load_profile(profile)
    r = dj.JLinkFlashAdapter().deploy(prof)
    assert not r.ok
    assert "device" in r.errors[0].message