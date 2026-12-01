"""init 对 qt-qmake 生成 v2 host 骨架的契约测试。
位置：tests/unit/test_init_qmake_v2.py —— 验证 init 输出与 doctor 就绪判断。
依赖：aiflow.tools.init、aiflow.doctor.checks、pyyaml。
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

from aiflow.doctor.checks import run_doctor
from aiflow.tools.init import init_project


def _qmake_project(tmp_path: Path) -> Path:
    proj = tmp_path / "qtproj"
    proj.mkdir()
    (proj / "app.pro").write_text("TEMPLATE = app\nTARGET = app\n")
    return proj


def _fake_qmake_on_path(tmp_path: Path, monkeypatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    qmake = bin_dir / ("qmake.cmd" if os.name == "nt" else "qmake")
    qmake.write_text("@echo off\n" if os.name == "nt" else "#!/bin/sh\n")
    qmake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    return qmake


def test_qmake_init_generates_v2_host_profile(tmp_path, monkeypatch):
    """qt-qmake 的 init 输出应是 v2 + build.host，而不是只有扁平 build.adapter。"""
    proj = _qmake_project(tmp_path)
    qmake = _fake_qmake_on_path(tmp_path, monkeypatch)
    out = tmp_path / "ws"

    r = init_project(str(proj), output_dir=str(out))

    assert r.ok
    data = yaml.safe_load(Path(r.data["profile_yaml"]).read_text())
    assert data["version"] == 2
    host = data["build"]["host"]
    assert host["adapter"] == "qmake"
    assert Path(host["qmake"]).resolve() == qmake.resolve()
    assert host["pro_file"] == "app.pro"
    assert host["build_dir"] == str(out / "build-host")
    assert not (proj / "build").exists()


def test_qmake_init_profile_doctor_has_no_cross_toolchain_missing(tmp_path, monkeypatch):
    """host-only 的 qmake profile 不应被 doctor 要求交叉编译器路径。"""
    proj = _qmake_project(tmp_path)
    _fake_qmake_on_path(tmp_path, monkeypatch)
    out = tmp_path / "ws"
    r = init_project(str(proj), output_dir=str(out))

    report = run_doctor(r.data["profile_yaml"])
    ready = report.to_dict()["ready"]

    assert not any("build.toolchain.path" in m for m in ready["missing"])
    assert any("deploy.host" in m for m in ready["missing"])

def test_init_rejects_yaml_output_path(tmp_path):
    proj = _qmake_project(tmp_path)
    out_file = tmp_path / "d8007.profile.yaml"
    r = init_project(str(proj), output_dir=str(out_file))
    assert not r.ok
    assert "output must be a directory" in r.to_dict()["errors"][0]["message"]


def test_c_qmake_init_uses_c_type_and_v2_host(tmp_path, monkeypatch):
    """CONFIG -= qt 的 qmake 项目：type=c-qmake，仍生成 v2 host 骨架。"""
    proj = tmp_path / "cproj"
    proj.mkdir()
    (proj / "app.pro").write_text(
        "TEMPLATE = app\n"
        "CONFIG += console\n"
        "CONFIG -= qt\n"
        "if(contains(DEFINES, X86)) { LIBS += -lSDL2 }\n"
    )
    _fake_qmake_on_path(tmp_path, monkeypatch)
    out = tmp_path / "ws"

    r = init_project(str(proj), output_dir=str(out))

    assert r.ok, r.to_dict()
    data = yaml.safe_load(Path(r.data["profile_yaml"]).read_text())
    assert data["version"] == 2
    assert data["project"]["type"] == "c-qmake"
    host = data["build"]["host"]
    assert host["adapter"] == "qmake"
    assert host["pro_file"] == "app.pro"
    assert host["defines"] == ["X86"]


def test_c_qmake_doctor_uses_v2_side_checks(tmp_path, monkeypatch):
    """c-qmake 应与 qt-qmake 一样按 build.host 逐字段检查，而非要求交叉工具链目录。"""
    proj = tmp_path / "cproj2"
    proj.mkdir()
    (proj / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n")
    _fake_qmake_on_path(tmp_path, monkeypatch)
    out = tmp_path / "ws2"

    r = init_project(str(proj), output_dir=str(out))
    report = run_doctor(r.data["profile_yaml"])
    missing = report.to_dict()["ready"]["missing"]

    assert not any("build.toolchain.path" in m for m in missing)
    assert any("deploy.host" in m for m in missing)


def test_qmake_init_detects_nested_pro_and_x86_define(tmp_path, monkeypatch):
    proj = tmp_path / "nested"
    app = proj / "FIRMWARE" / "APP"
    app.mkdir(parents=True)
    (app / "APP.pro").write_text(
        "TEMPLATE = app\n"
        "TARGET = app\n"
        "if(contains(DEFINES, X86)) {\n"
        "  LIBS += -lSDL2\n"
        "} else {\n"
        "  error(\"No valid DEFINES set\")\n"
        "}\n"
    )
    _fake_qmake_on_path(tmp_path, monkeypatch)
    out = tmp_path / "ws"

    r = init_project(str(proj), output_dir=str(out))

    assert r.ok, r.to_dict()
    data = yaml.safe_load(Path(r.data["profile_yaml"]).read_text())
    host = data["build"]["host"]
    assert host["pro_file"] == "FIRMWARE/APP/APP.pro"
    assert host["defines"] == ["X86"]
    assert data["build"]["host"]["adapter"] == "qmake"
