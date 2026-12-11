"""W0：doctor 对 Profile v2 的 ready/missing/unknown 检查。

位置：tests/unit/test_doctor_v2.py。
依赖：aiflow.core.profile、aiflow.doctor.checks。
"""
from __future__ import annotations

from pathlib import Path

import yaml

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


def _mk_v2_host_only(tmp_path, *, host_adapter: str = "qmake") -> str:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "demo.pro").write_text("TARGET = demo\n")
    qmake_host = tmp_path / "qt-host" / "qmake"
    _touch(qmake_host)
    profile = proj / "profile.yaml"
    profile.write_text(
        f"""
version: 2
project:
  name: demo
  type: qt-qmake
  root: {proj}
workspace:
  write_paths: []
  readonly_paths: []
  allow_modify_outside_write_paths: false
run:
  host:
    command: ""
build:
  host:
    adapter: {host_adapter}
    qmake: {qmake_host}
    pro_file: demo.pro
    spec: linux-g++
    build_dir: {tmp_path / "build-host"}
deploy:
  adapter: ssh
  host: 192.168.1.10
  user: root
  target_dir: /opt/demo
capabilities:
  unknown: []
""",
        encoding="utf-8",
    )
    return str(profile)


def test_v2_host_only_reports_target_unknown(tmp_path):
    p = _mk_v2_host_only(tmp_path)
    ready = run_doctor(p).ready or {}
    assert any(str(u).startswith("build.target") for u in ready.get("unknown") or [])
    assert any("write_paths is empty" in str(u) for u in ready.get("unknown") or [])
    assert any("run.host.command" in str(u) for u in ready.get("unknown") or [])
    assert any("only host build" in str(n) for n in ready.get("notes") or [])
    assert ready.get("fully_ready") is True, ready


def test_doctor_reports_profile_contract_error(tmp_path):
    p = _mk_v2_host_only(tmp_path, host_adapter="")
    report = run_doctor(p)
    failures = [i for i in report.items if i.status == "fail"]
    assert any("build.host.adapter" in i.name for i in failures), failures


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

def test_iar_ready_checks_exe_project_config(tmp_path):
    proj = tmp_path / "d500"
    (proj / "PRJ").mkdir(parents=True)
    ewp = proj / "PRJ" / "D500.ewp"
    ewp.write_text("<project/>", encoding="utf-8")
    exe = tmp_path / "IarBuild.exe"
    exe.write_text("", encoding="utf-8")
    p = proj / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: d500, type: mcu-iar, root: {proj}}}
build:
  target:
    adapter: iar
    exe: {exe}
    project: PRJ/D500.ewp
    config: Flash
deploy: {{adapter: jlink, device: LPC1765}}
""",
        encoding="utf-8",
    )
    report = run_doctor(str(p))
    ready = report.ready or {}
    assert ready.get("missing") == [], ready


def test_iar_missing_fields_reported(tmp_path):
    proj = tmp_path / "d500"
    proj.mkdir()
    p = proj / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: d500, type: mcu-iar, root: {proj}}}
build:
  target: {{adapter: iar}}
deploy: {{adapter: jlink, device: LPC1765}}
""",
        encoding="utf-8",
    )
    report = run_doctor(str(p))
    missing = (report.ready or {}).get("missing", [])
    assert any("build.exe" in m for m in missing), missing
    assert any("build.project" in m for m in missing), missing
    assert any("build.config" in m for m in missing), missing


def test_keil_v2_target_fields(tmp_path):
    proj = tmp_path / "hc32"
    proj.mkdir()
    uv4 = tmp_path / "UV4.exe"
    uv4.write_text("", encoding="utf-8")
    uvprojx = proj / "wirelessLed.uvprojx"
    uvprojx.write_text("<Project/>", encoding="utf-8")
    p = proj / "profile.yaml"
    p.write_text(
        f"""
version: 2
project: {{name: hc32, type: mcu-keil, root: {proj}}}
build:
  target:
    adapter: keil
    exe: {uv4}
    project: wirelessLed.uvprojx
    target_name: Gateway
deploy: {{adapter: jlink, device: Cortex-M0}}
""",
        encoding="utf-8",
    )
    report = run_doctor(str(p))
    assert (report.ready or {}).get("missing") == [], report.ready


def test_v2_ready_offers_host_and_target_build_and_filters_stale_unknown(tmp_path):
    p = _mk_v2_project(tmp_path)
    path = Path(p)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["capabilities"]["unknown"].extend([
        "build.target (no target kit / board)",
        "deploy.host (board IP)",
    ])
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    report = run_doctor(p)
    ready = report.ready or {}
    commands = [c["command"] for c in ready.get("can_run", []) if c["kind"] == "build"]
    assert any("--host" in c for c in commands)
    assert any("--target" in c for c in commands)
    assert not any(str(u).startswith("build.target") for u in ready.get("unknown", []))
