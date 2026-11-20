"""W6-2：ST-Link flash deploy adapter（st-flash / ST-LINK_CLI）。

位置：tests/unit/test_deploy_stlink.py。
依赖：aiflow.tools.deploy_stlink、aiflow.core.profile、aiflow.core.policy。
契约：probe.exe + deploy.base_address 必填；CLI 由 probe.cli 选择、
缺省按 exe 名推断；policy ask/deny 阻断；必须见工具校验标记。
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
        return importlib.import_module("aiflow.tools.deploy_stlink")
    except ModuleNotFoundError:
        pytest.fail("deploy_stlink 未实现（W6-2 待实现）")


def _allow():
    return PolicyDecision(action="allow", mode="allow", reason="test-allow")


def _mk_profile(
    tmp_path, *, exe_name="st-flash", cli=None,
    base_address="0x08000000", artifact_name="fw.bin",
):
    root = tmp_path / "proj"
    root.mkdir()
    artifact = root / "build" / artifact_name
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"\x00\x01")
    exe = tmp_path / exe_name
    exe.write_text("", encoding="utf-8")
    cli_block = f"  cli: {cli}\n" if cli else ""
    addr_block = f"  base_address: {base_address}\n" if base_address else ""
    p = root / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: STL, type: mcu-gcc, root: {root}}}
build: {{adapter: cmake}}
deploy:
  adapter: stlink
  artifact: build/{artifact_name}
{addr_block}probe:
  adapter: stlink
  exe: {exe}
{cli_block}""",
        encoding="utf-8",
    )
    return str(p), artifact, exe


def test_stflash_inferred_argv_and_success(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, exe = _mk_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(
            argv, 0, "Flash written and verified! jolly good!\n", "",
        )

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.StLinkFlashAdapter().deploy(load_profile(profile))

    assert r.ok, r.errors
    assert captured["argv"] == [
        str(exe), "--reset", "write", str(artifact), "0x8000000",
    ]
    assert r.data["cli"] == "st-flash"
    assert r.data["verify_ok"] is True


def test_stlink_cli_inferred_from_exe_name(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, exe = _mk_profile(tmp_path, exe_name="ST-LINK_CLI.exe")
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, "Verification OK\n", "")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.StLinkFlashAdapter().deploy(load_profile(profile))

    assert r.ok, r.errors
    assert captured["argv"] == [
        str(exe), "-c", "SWD", "-P", str(artifact), "0x8000000", "-V", "-Rst",
    ]
    assert r.data["cli"] == "stlink-cli"


def test_explicit_cli_overrides_exe_name(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, exe = _mk_profile(
        tmp_path, exe_name="weird-programmer.exe", cli="stlink-cli",
    )
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return subprocess.CompletedProcess(argv, 0, "Verification OK\n", "")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    r = mod.StLinkFlashAdapter().deploy(load_profile(profile))

    assert r.ok, r.errors
    assert captured["argv"][1:4] == ["-c", "SWD", "-P"]
    assert r.data["cli"] == "stlink-cli"


def test_unknown_cli_without_hint_fails(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, exe_name="programmer.exe")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "probe.cli" in r.errors[0].message
    mock_run.assert_not_called()


def test_missing_base_address(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path, base_address="")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "base_address" in r.errors[0].message
    mock_run.assert_not_called()


def test_nonzero_is_failure(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "Could not connect", ""),
    )
    r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert r.exit_code == 1


def test_requires_verify_marker(tmp_path, monkeypatch):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "Writing...\n", ""),
    )
    r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "verification" in r.errors[0].message.lower()


@pytest.mark.parametrize("action", ["ask", "deny"])
def test_policy_blocks(tmp_path, monkeypatch, action):
    mod = _mod()
    profile, _, _ = _mk_profile(tmp_path)
    monkeypatch.setattr(
        mod.policy, "check",
        lambda ctx: PolicyDecision(action=action, mode=action, reason="test"),
    )
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert r.status is Status.DENIED
    mock_run.assert_not_called()


def test_missing_artifact(tmp_path, monkeypatch):
    mod = _mod()
    profile, artifact, _ = _mk_profile(tmp_path)
    artifact.unlink()
    monkeypatch.setattr(mod.policy, "check", lambda ctx: _allow())
    with patch.object(mod.subprocess, "run") as mock_run:
        r = mod.StLinkFlashAdapter().deploy(load_profile(profile))
    assert not r.ok
    assert "artifact" in r.errors[0].message
    mock_run.assert_not_called()