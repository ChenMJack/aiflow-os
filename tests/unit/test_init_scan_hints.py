"""P2-3：init 的硬编码启发式保留为默认，允许 profile.scan_hints 覆盖。

位置：tests/unit/test_init_scan_hints.py —— 验证目录分类、项目类型、
跳过目录可由 scan_hints 覆盖；init --force 复用已有 profile 的 scan_hints。
依赖：pytest、tmp_path、aiflow.tools.init。
"""
from __future__ import annotations

import inspect

import pytest

import aiflow.tools.init as init_mod


def _require_scan_hints():
    if "scan_hints" not in inspect.signature(init_mod.scan_project).parameters:
        pytest.fail("scan_project 未支持 scan_hints（P2-3 待修）")


def _mkproject(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "special_src").mkdir()
    (proj / "vendor").mkdir()
    return proj


def test_scan_project_accepts_scan_hints():
    assert "scan_hints" in inspect.signature(init_mod.scan_project).parameters


def test_scan_hints_override_write_and_readonly_dirs(tmp_path):
    _require_scan_hints()
    proj = _mkproject(tmp_path)
    scan = init_mod.scan_project(
        proj,
        scan_hints={"write_dirs": ["special_src"], "readonly_dirs": ["vendor"]},
    )
    assert scan.write_paths == ["special_src/"]
    assert scan.readonly_paths == ["vendor/"]


def test_scan_hints_force_project_type(tmp_path):
    _require_scan_hints()
    proj = tmp_path / "proj"
    proj.mkdir()
    scan = init_mod.scan_project(proj, scan_hints={"project_type": "mcu-keil"})
    assert scan.project_type == "mcu-keil"
    assert any("scan_hints" in gap for gap in scan.gaps)


def test_scan_hints_skip_dirs_blocks_recursive_detection(tmp_path):
    _require_scan_hints()
    proj = tmp_path / "proj"
    proj.mkdir()
    gen = proj / "generated"
    gen.mkdir()
    (gen / "CMakeLists.txt").write_text("project(x)\n", encoding="utf-8")

    default_scan = init_mod.scan_project(proj)
    assert default_scan.project_type == "linux-generic-cmake"

    hinted = init_mod.scan_project(proj, scan_hints={"skip_dirs": ["generated"]})
    assert hinted.project_type == "unknown"


def test_init_force_reuses_existing_profile_scan_hints(tmp_path):
    proj = _mkproject(tmp_path)
    out = tmp_path / "out"

    r1 = init_mod.init_project(str(proj), output_dir=str(out))
    assert r1.ok, r1.errors
    yaml_path = out / "profile.yaml"
    yaml_path.write_text(
        yaml_path.read_text(encoding="utf-8")
        + "\nscan_hints:\n  write_dirs: [special_src]\n",
        encoding="utf-8",
    )

    r2 = init_mod.init_project(str(proj), output_dir=str(out), force=True)
    assert r2.ok, r2.errors
    text = yaml_path.read_text(encoding="utf-8")
    assert "scan_hints" in text
    assert "special_src/" in text
    assert r2.data["write_paths"] == ["special_src/"]