"""init.py 单测：构建系统识别、write_paths 推断、幂等保护、gaps。"""
from pathlib import Path

import pytest

from aiflow.tools.init import init_project


@pytest.fixture
def cmake_proj(tmp_path):
    p = tmp_path / "myapp"
    p.mkdir()
    (p / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.10)\n")
    (p / "app").mkdir()
    (p / "tests").mkdir()
    (p / "kernel").mkdir()
    (p / "third_party").mkdir()
    (p / "README.md").write_text("# My Qt App\n\nA dashboard for RK3568.\n")
    return p


@pytest.fixture
def qmake_proj(tmp_path):
    p = tmp_path / "qtproj"
    p.mkdir()
    (p / "app.pro").write_text("TEMPLATE = app\n")
    (p / "src").mkdir()
    return p


def test_cmake_project_detection(cmake_proj):
    r = init_project(str(cmake_proj))
    assert r.ok
    assert r.data["build_system"] == "cmake"
    assert r.data["has_git"] is False
    assert "app/" in r.data["write_paths"]
    assert "tests/" in r.data["write_paths"]
    assert "kernel/" in r.data["readonly_paths"]
    assert "third_party/" in r.data["readonly_paths"]

    yaml_path = Path(r.data["profile_yaml"])
    md_path = Path(r.data["profile_md"])
    assert yaml_path.exists()
    assert md_path.exists()

    yaml = yaml_path.read_text()
    assert "version: 1" in yaml
    assert "name: myapp" in yaml
    assert "adapter: cmake" in yaml
    assert "- app/" in yaml
    assert "- kernel/" in yaml


def test_qmake_detection(qmake_proj):
    r = init_project(str(qmake_proj))
    assert r.ok
    assert r.data["build_system"] == "qmake"
    assert "src/" in r.data["write_paths"]


def test_refuses_overwrite_without_force(cmake_proj):
    r1 = init_project(str(cmake_proj))
    assert r1.ok
    r2 = init_project(str(cmake_proj))
    assert not r2.ok
    assert "already exists" in r2.errors[0].message


def test_force_overwrite(cmake_proj):
    init_project(str(cmake_proj))
    r = init_project(str(cmake_proj), force=True)
    assert r.ok


def test_gaps_include_manual_fields(cmake_proj):
    r = init_project(str(cmake_proj))
    gaps = r.data["gaps"]
    assert any("deploy.host" in g for g in gaps)
    assert any("deploy.target_dir" in g for g in gaps)


def test_gaps_no_build_system(tmp_path):
    p = tmp_path / "empty"
    p.mkdir()
    (p / "random.txt").write_text("hi")
    r = init_project(str(p))
    assert r.ok
    assert r.data["build_system"] == "unknown"
    assert any("no build system" in g for g in r.data["gaps"])


def test_git_detected(tmp_path):
    p = tmp_path / "withgit"
    p.mkdir()
    (p / "CMakeLists.txt").write_text("x")
    (p / ".git").mkdir()
    r = init_project(str(p))
    assert r.ok
    assert r.data["has_git"] is True


def test_nonexistent_project_dir():
    r = init_project("/nonexistent/path/xyz")
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_profile_md_contains_sections(cmake_proj):
    r = init_project(str(cmake_proj))
    md = Path(r.data["profile_md"]).read_text()
    assert "# Project: myapp" in md
    assert "## Detected" in md
    assert "## Gaps" in md
    assert "A dashboard for RK3568." in md  # README 首行被引用


def test_write_paths_inferred_from_nonstandard_source_dirs(tmp_path):
    p = tmp_path / "embedded"
    p.mkdir()
    (p / "COMMON").mkdir()
    (p / "FIRMWARE").mkdir()
    (p / "COMMON" / "util.c").write_text("int util;\n", encoding="utf-8")
    (p / "FIRMWARE" / "main.c").write_text("int main;\n", encoding="utf-8")
    (p / "FIRMWARE" / "demo.pro").write_text("TEMPLATE = app\n", encoding="utf-8")

    r = init_project(str(p))
    assert r.ok, r.to_dict()
    assert "COMMON/" in r.data["write_paths"]
    assert "FIRMWARE/" in r.data["write_paths"]
    yaml_text = Path(r.data["profile_yaml"]).read_text(encoding="utf-8")
    assert "could not infer any write_paths" not in yaml_text


def test_init_name_override(tmp_path):
    p = tmp_path / "proj"
    p.mkdir()
    (p / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    r = init_project(str(p), name="custom-name")
    assert r.ok, r.to_dict()
    yaml_text = Path(r.data["profile_yaml"]).read_text(encoding="utf-8")
    assert "name: custom-name" in yaml_text
