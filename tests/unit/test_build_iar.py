"""W2-1：IAR headless 构建 adapter（IarBuild.exe）。

位置：tests/unit/test_build_iar.py。
依赖：aiflow.tools.build（dispatcher）、aiflow.core.profile。
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from aiflow.core.profile import load_profile
from aiflow.core.result import Status
from aiflow.tools.build import build


def _mk_profile(tmp_path, *, config="Flash", artifact="Flash/Exe/D500-firmware.bin"):
    proj = tmp_path / "D500"
    (proj / "PRJ").mkdir(parents=True)
    ewp = proj / "PRJ" / "D500.ewp"
    ewp.write_text("<project/>", encoding="utf-8")
    exe = tmp_path / "IarBuild.exe"
    exe.write_text("", encoding="utf-8")
    art = proj / artifact
    art.parent.mkdir(parents=True, exist_ok=True)
    art.write_text("bin", encoding="utf-8")
    p = proj / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: D500, type: mcu-iar, root: {proj}, chip: LPC1765}}
build:
  target:
    adapter: iar
    exe: {exe}
    project: {ewp}
    config: {config}
    artifact: {artifact}
deploy:
  adapter: jlink
  device: LPC1765
""",
        encoding="utf-8",
    )
    return str(p), exe, ewp, art


def test_iar_build_argv_and_success(tmp_path):
    profile, exe, ewp, art = _mk_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(argv, 0, "Errors: 0\nWarnings: 2\n", "")

    with patch("aiflow.tools.build_iar.subprocess.run", side_effect=fake_run):
        r = build(profile, side="target")

    assert r.ok, r.errors
    assert captured["argv"] == [str(exe), str(ewp), "-build", "Flash"]
    assert captured["kwargs"]["cwd"] == str(ewp.parent)
    assert r.data["errors"] == 0
    assert r.data["warnings"] == 2
    assert r.data["artifact"] == str(art)


def test_iar_build_nonzero_is_failure(tmp_path):
    profile, _, _, _ = _mk_profile(tmp_path)
    with patch(
        "aiflow.tools.build_iar.subprocess.run",
        return_value=subprocess.CompletedProcess([], 1, "Fatal error", ""),
    ):
        r = build(profile, side="target")
    assert r.status is Status.FAILED
    assert r.exit_code == 1


def test_iar_build_reports_errors_even_if_rc_zero(tmp_path):
    profile, _, _, _ = _mk_profile(tmp_path)
    with patch(
        "aiflow.tools.build_iar.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, "Errors: 3\nWarnings: 0\n", ""),
    ):
        r = build(profile, side="target")
    assert not r.ok
    assert r.data["errors"] == 3


def test_iar_missing_exe(tmp_path):
    profile, exe, _, _ = _mk_profile(tmp_path)
    exe.unlink()
    r = build(profile, side="target")
    assert not r.ok
    assert "exe" in r.errors[0].message


def test_iar_missing_config(tmp_path):
    profile, _, _, _ = _mk_profile(tmp_path, config="")
    r = build(profile, side="target")
    assert not r.ok
    assert "config" in r.errors[0].message