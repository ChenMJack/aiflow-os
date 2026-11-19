"""W0：doctor 对 Profile v2 的 ready/missing/unknown 检查。

位置：tests/unit/test_doctor_v2.py。
依赖：aiflow.core.profile、aiflow.doctor.checks。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.doctor.checks import run_doctor
from aiflow.doctor.report import render


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def _mk_v2_project(tmp_path, *, with_sysroot: bool = True) -> str:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "D8013.pro").write_text("TARGET = D8013.bin\n")
    qmake_host = tmp_path / "qt-host" / "qmake"
    qmake_target = tmp_path / "qt-target" / "qmake"
    _touch(qmake_host)
    _touch(qmake_target)
    sysroot = tmp_path / "sysroot"
    if with_sysroot:
        sysroot.mkdir()

    profile = proj / "profile.yaml"
    profile.write_text(
        f"""
version: 2
project:
  name: d8013
  type: qt-qmake
  root: {proj}
build:
  host:
    adapter: qmake
    qmake: {qmake_host}
    pro_file: D8013.pro
    spec: linux-g++
    defines: [X86]
    build_dir: {tmp_path / "build-host"}
  target:
    adapter: qmake
    qmake: {qmake_target}
    pro_file: D8013.pro
    spec: linux-arm-gnueabi-g++
    defines: [OLD_ARM]
    build_dir: {tmp_path / "build-target"}
    sysroot: {sysroot}
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  target_dir: /userdata/D8013/Firmware
  service: main_application
capabilities:
  unknown: [serial_port]
""",
        encoding="utf-8",
    )
    return str(profile)


def test_v2_ready_checks_qmake_and_sysroot(tmp_path):
    p = _mk_v2_project(tmp_path)
    report = run_doctor(p)
    ready = report.ready or {}

    assert ready.get("missing") == [], ready
    assert ready.get("unknown") == ["serial_port"], ready
    assert ready.get("fully_ready") is True, ready


def test_v2_missing_sysroot_is_reported(tmp_path):
    p = _mk_v2_project(tmp_path, with_sysroot=False)
    report = run_doctor(p)
    ready = report.ready or {}
    missing = ready.get("missing", [])
    assert any("build.target.sysroot" in m for m in missing), missing
    assert ready.get("fully_ready") is False, ready


def test_v2_ready_dict_and_render_include_unknown(tmp_path):
    p = _mk_v2_project(tmp_path)
    report = run_doctor(p)
    assert "unknown" in report.to_dict().get("ready", {})
    text = render(report)
    assert "Unknown:" in text
    assert "serial_port" in text