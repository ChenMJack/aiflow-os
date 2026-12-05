"""init.py 阶段 8 项目类型识别单测。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.tools.init import _detect_project_type, _find_build_markers, init_project


def _p(tmp_path, name="p"):
    d = tmp_path / name
    d.mkdir()
    return d


# ---------- _detect_project_type 纯函数 ----------

def test_detect_keil(tmp_path):
    root = _p(tmp_path)
    (root / "demo.uvprojx").write_text("<Project/>")
    t, hints, det = _detect_project_type(root)
    assert t == "mcu-keil"
    assert hints["project"] == "demo.uvprojx"
    assert "demo.uvprojx" in det


def test_detect_iar(tmp_path):
    root = _p(tmp_path)
    (root / "app.ewp").write_text("<x/>")
    t, hints, det = _detect_project_type(root)
    assert t == "mcu-iar"
    assert "app.ewp" in det


def test_detect_platformio(tmp_path):
    root = _p(tmp_path)
    (root / "platformio.ini").write_text("[env:stm32]\n")
    t, _, det = _detect_project_type(root)
    assert t == "mcu-platformio"
    assert "platformio.ini" in det


def test_detect_cmake_mcu_gcc(tmp_path):
    root = _p(tmp_path)
    (root / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.20)\n")
    (root / "toolchain-arm.cmake").write_text(
        "set(CMAKE_C_COMPILER arm-none-eabi-gcc)\n"
    )
    t, hints, det = _detect_project_type(root)
    assert t == "mcu-gcc"
    assert hints["prefix"] == "arm-none-eabi-"
    assert "toolchain-arm.cmake" in hints["toolchain_file"]


def test_detect_cmake_aarch64_linux(tmp_path):
    root = _p(tmp_path)
    (root / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.20)\n")
    (root / "toolchain.cmake").write_text(
        "set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)\n"
    )
    t, hints, _ = _detect_project_type(root)
    assert t == "linux-arm"
    assert hints["prefix"] == "aarch64-linux-gnu-"


def test_detect_cmake_qt_coexist(tmp_path):
    root = _p(tmp_path)
    (root / "CMakeLists.txt").write_text("x")
    (root / "app.pro").write_text("TEMPLATE = app\n")
    t, _, _ = _detect_project_type(root)
    assert t == "qt-cmake"


def test_detect_cmake_generic(tmp_path):
    root = _p(tmp_path)
    (root / "CMakeLists.txt").write_text("x")
    t, _, _ = _detect_project_type(root)
    assert t == "linux-generic-cmake"


def test_detect_qmake(tmp_path):
    root = _p(tmp_path)
    (root / "app.pro").write_text("TEMPLATE = app\n")
    t, _, det = _detect_project_type(root)
    assert t == "qt-qmake"
    assert "app.pro" in det


def test_detect_c_qmake_when_config_disables_qt(tmp_path):
    """CONFIG -= qt 的 C/SDL 项目不应被当成 Qt。"""
    root = _p(tmp_path)
    (root / "app.pro").write_text(
        "TEMPLATE = app\n"
        "CONFIG += console\n"
        "CONFIG -= app_bundle\n"
        "CONFIG -= qt   # no Qt at all\n"
    )
    t, _, det = _detect_project_type(root)
    assert t == "c-qmake"
    assert "app.pro" in det


def test_detect_c_qmake_tolerates_spacing_and_case(tmp_path):
    root = _p(tmp_path)
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG-=QT\n")
    t, _, _ = _detect_project_type(root)
    assert t == "c-qmake"


def test_detect_qmake_qt_minus_gui_still_qt(tmp_path):
    """QT -= gui 仍链接 QtCore，不能判成 c-qmake。"""
    root = _p(tmp_path)
    (root / "app.pro").write_text("TEMPLATE = app\nQT -= gui\n")
    t, _, _ = _detect_project_type(root)
    assert t == "qt-qmake"


def test_detect_make_aarch64(tmp_path):
    root = _p(tmp_path)
    (root / "Makefile").write_text("CROSS_COMPILE = aarch64-linux-gnu-\n")
    t, hints, _ = _detect_project_type(root)
    assert t == "linux-arm-make"
    assert hints["prefix"] == "aarch64-linux-gnu-"


def test_detect_make_generic(tmp_path):
    root = _p(tmp_path)
    (root / "Makefile").write_text("all:\n\techo hi\n")
    t, _, _ = _detect_project_type(root)
    assert t == "generic-make"


def test_detect_python(tmp_path):
    root = _p(tmp_path)
    (root / "pyproject.toml").write_text("[project]\nname='x'\n")
    t, _, _ = _detect_project_type(root)
    assert t == "python"


def test_detect_node(tmp_path):
    root = _p(tmp_path)
    (root / "package.json").write_text("{}")
    t, _, _ = _detect_project_type(root)
    assert t == "node"


def test_detect_rust(tmp_path):
    root = _p(tmp_path)
    (root / "Cargo.toml").write_text("[package]\nname='x'\n")
    t, _, _ = _detect_project_type(root)
    assert t == "rust"


# ---------- 子目录构建文件识别（通用分层布局）----------

def test_subdir_qmake_detected(tmp_path):
    root = _p(tmp_path)
    sub = root / "FIRMWARE" / "D8013"
    sub.mkdir(parents=True)
    (sub / "D8013.pro").write_text("SOURCES += main.cpp\n")
    r = init_project(str(root))
    assert r.ok
    assert r.data["project_type"] == "qt-qmake"
    assert any("FIRMWARE/D8013" in g for g in r.data["gaps"])


def test_subdir_mixed_types_not_auto_selected(tmp_path):
    root = _p(tmp_path)
    a = root / "fw_a"
    a.mkdir()
    (a / "a.pro").write_text("SOURCES += x.cpp\n")
    b = root / "fw_b"
    b.mkdir()
    (b / "CMakeLists.txt").write_text("project(b)\n")
    r = init_project(str(root))
    assert r.ok
    assert r.data["project_type"] == "unknown"
    assert any("多种类型" in g for g in r.data["gaps"])


def test_root_build_file_still_wins(tmp_path):
    root = _p(tmp_path)
    (root / "top.uvprojx").write_text("<Project/>")
    sub = root / "fw"
    sub.mkdir()
    (sub / "x.pro").write_text("SOURCES += m.cpp\n")
    r = init_project(str(root))
    assert r.ok
    assert r.data["project_type"] == "mcu-keil"


def test_find_build_markers_depth_limit(tmp_path):
    root = _p(tmp_path)
    (root / "top.pro").write_text("x\n")
    a = root / "a"
    a.mkdir()
    (a / "CMakeLists.txt").write_text("project(a)\n")
    deep = root / "a" / "b" / "c"
    deep.mkdir(parents=True)
    (deep / "deep.pro").write_text("x\n")
    hits = _find_build_markers(root, max_depth=3)
    names = {p.name for _d, p in hits}
    assert "top.pro" in names
    assert "CMakeLists.txt" in names
    assert "deep.pro" not in names


def test_find_build_markers_skips_build_artifact_dirs(tmp_path):
    """影子构建目录里的 Makefile 不能盖过源码树里的 .pro。"""
    root = _p(tmp_path)
    fw = root / "FIRMWARE"
    fw.mkdir()
    proj = fw / "D8007"
    proj.mkdir()
    (proj / "D8007.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n")
    for name in ("build-D8007-Debug", "build-D8007-Release"):
        b = fw / name
        b.mkdir()
        (b / "Makefile").write_text("all:\n")

    hits = _find_build_markers(root, max_depth=3)
    rels = [p.relative_to(root).as_posix() for _d, p in hits]
    assert "FIRMWARE/D8007/D8007.pro" in rels
    assert all("build-" not in name for name in rels)

    r = init_project(str(root), output_dir=str(tmp_path / "ws"))
    assert r.ok, r.to_dict()
    assert r.data["project_type"] == "c-qmake"


def test_init_promotes_root_for_parent_sources(tmp_path):
    """根级 .pro 引用 ../SRC 时，项目根提升到共同父目录，analyze 覆盖完整。"""
    import yaml as _yaml

    from aiflow.cognition.analyze import analyze_project

    proj = tmp_path / "proj"
    fw = proj / "fw"
    src = proj / "SRC"
    fw.mkdir(parents=True)
    src.mkdir()
    (src / "main.c").write_text("int main(void) { return 0; }\n")
    (fw / "app.pro").write_text("SOURCES += ../SRC/main.c\nCONFIG -= qt\n")

    r = init_project(str(fw), output_dir=str(tmp_path / "ws"))
    assert r.ok, r.to_dict()
    assert r.data["project_type"] == "c-qmake"
    assert r.data["project_name"] == "proj"
    assert any("profile root promoted" in g for g in r.data["gaps"])
    data = _yaml.safe_load(Path(r.data["profile_yaml"]).read_text())
    assert data["project"]["root"] == proj.resolve().as_posix()

    a = analyze_project(r.data["profile_yaml"], force=True)
    assert a.ok, a.to_dict()
    assert a.data["files_scanned"] >= 1
    index_entries = [
        json.loads(line)
        for line in Path(a.data["index_path"]).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(Path(e["file"]).as_posix() == "SRC/main.c" for e in index_entries)


def test_detect_unknown(tmp_path):
    root = _p(tmp_path)
    (root / "readme.txt").write_text("hi")
    t, _, _ = _detect_project_type(root)
    assert t == "unknown"


# ---------- 渲染 / data 落地 ----------

def test_keil_render_yaml_has_keil_block(tmp_path):
    root = _p(tmp_path, "mykeil")
    (root / "demo.uvprojx").write_text("<Project/>")
    r = init_project(str(root))
    assert r.ok
    assert r.data["project_type"] == "mcu-keil"
    yaml = Path(r.data["profile_yaml"]).read_text()
    assert "type: mcu-keil" in yaml
    assert "adapter: keil" in yaml
    assert 'project: "demo.uvprojx"' in yaml
    assert "uv4_path" in yaml


def test_linux_arm_render_yaml_has_prefix(tmp_path):
    root = _p(tmp_path, "myarm")
    (root / "CMakeLists.txt").write_text("x")
    (root / "toolchain.cmake").write_text("set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)\n")
    r = init_project(str(root))
    assert r.ok
    assert r.data["project_type"] == "linux-arm"
    yaml = Path(r.data["profile_yaml"]).read_text()
    assert "type: linux-arm" in yaml
    assert "prefix: aarch64-linux-gnu-" in yaml


def test_backward_compat_build_system_still_set(tmp_path):
    """现有测试依赖 build_system，必须保留。"""
    root = _p(tmp_path, "legacy")
    (root / "CMakeLists.txt").write_text("x")
    (root / "src").mkdir()
    r = init_project(str(root))
    assert r.ok
    assert r.data["build_system"] == "cmake"   # 向后兼容
    assert r.data["project_type"] == "linux-generic-cmake"
    yaml = Path(r.data["profile_yaml"]).read_text()
    assert "adapter: cmake" in yaml
