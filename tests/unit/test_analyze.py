"""analyze_project 的单元测试：符号提取、扫描过滤、端到端、增量与 force。"""
from __future__ import annotations

from pathlib import Path

import yaml

from aiflow.cognition.analyze import (
    _extract_c,
    _extract_python,
    _fingerprint,
    _iter_source_files,
    analyze_project,
)
from aiflow.core.project_knowledge import load_project


def _mk_project(tmp_path, files: dict[str, str], ptype: str = "linux-arm") -> Path:
    """建一个带 .aiflow/profile.yaml 的临时项目，返回 profile 路径。"""
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    af = tmp_path / ".aiflow"
    af.mkdir(exist_ok=True)
    prof = {
        "version": 1,
        "project": {"name": "demo", "type": ptype, "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return pp


# ---------- 指纹 ----------

def test_fingerprint_includes_nested_qmake_project(tmp_path):
    pro = tmp_path / "FIRMWARE" / "D8007" / "D8007.pro"
    pro.parent.mkdir(parents=True)
    pro.write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")

    fp1 = _fingerprint(tmp_path)
    assert fp1 != "e3b0c44298fc1c14", "nested .pro must contribute to fingerprint"

    pro.write_text("TEMPLATE = app\nCONFIG += console\n", encoding="utf-8")
    assert _fingerprint(tmp_path) != fp1


# ---------- 符号提取 ----------

def test_extract_python_functions_and_class():
    src = "def foo():\n    pass\n\nclass Bar:\n    def method(self):\n        pass\n"
    names = {n for n, _l, _k in _extract_python(src)}
    assert {"foo", "Bar", "method"} <= names


def test_extract_python_syntax_error_returns_empty():
    assert _extract_python("def broken(:\n") == []


def test_extract_c_constructor_with_init_list():
    src = "Foo::Foo() : a_(1), b_(2) {\n}\n"
    names = {n for n, _l, _k in _extract_c(src)}
    assert "Foo" in names


def test_extract_c_method_declarations():
    src = "    bool launchApp(const QString &p);\n    virtual void onEnter() override;\n"
    names = {n for n, _l, _k in _extract_c(src)}
    assert "launchApp" in names
    assert "onEnter" in names


def test_extract_c_enum_values_with_trailing_comments():
    src = (
        "    enum PageState {\n"
        "        STATE_IDLE,           // 空闲\n"
        "        STATE_RUNNING,        // 运行\n"
        "        STATE_STOPPING        // 停止\n"
        "    };\n"
    )
    rows = _extract_c(src)
    values = {n for n, _l, k in rows if k == "enum_value"}
    assert values == {"STATE_IDLE", "STATE_RUNNING", "STATE_STOPPING"}


def test_extract_c_enum_class():
    src = "enum class Color { Red, Green, Blue };\n"
    values = {n for n, _l, k in _extract_c(src) if k == "enum_value"}
    assert values == {"Red", "Green", "Blue"}


def test_extract_c_skips_short_names():
    src = "    int a(int x);\n"
    rows = _extract_c(src)
    assert all(len(n) >= 2 for n, _l, _k in rows)


def test_extract_c_function_and_class():
    src = "class Foo {\n};\n\nint main(void) {\n    return 0;\n}\n"
    names = {n for n, _l, _k in _extract_c(src)}
    assert "Foo" in names
    assert "main" in names
    assert "if" not in names


# ---------- 扫描过滤 ----------

def test_iter_source_files_skips_build_dirs_and_non_source(tmp_path):
    _mk_project(tmp_path, {
        "app/main.py": "def a():\n    pass\n",
        "build/gen.c": "int g(void) { return 0; }\n",
        "node_modules/x.js": "var a = 1;\n",
        "README.md": "# hi\n",
    })
    found = {p.name for p in _iter_source_files(tmp_path)}
    assert "main.py" in found
    assert "gen.c" not in found
    assert "x.js" not in found


def test_fingerprint_stable_without_build_file_changes(tmp_path):
    _mk_project(tmp_path, {"CMakeLists.txt": "project(x)\n", "app/main.py": "def a():\n    pass\n"})
    assert _fingerprint(tmp_path) == _fingerprint(tmp_path)


# ---------- 端到端 ----------

def test_analyze_project_end_to_end(tmp_path):
    pp = _mk_project(tmp_path, {
        "app/main.py": "def foo():\n    pass\n\nclass Bar:\n    pass\n",
    })
    r = analyze_project(str(pp))
    assert r.ok
    assert r.data["symbols_count"] == 2
    assert r.data["files_scanned"] == 1
    assert r.data["project_type"] == "linux-arm"

    proj_yaml = tmp_path / ".aiflow" / "project.yaml"
    idx = tmp_path / ".aiflow" / "index" / "symbols.jsonl"
    assert proj_yaml.exists()
    assert idx.exists()
    assert len(idx.read_text(encoding="utf-8").strip().splitlines()) == 2

    k = load_project(proj_yaml)
    assert k.project.type == "linux-arm"
    assert k.symbols_count == 2
    assert k.modules[0].path == "app/"
    assert k.modules[0].files == 1


def test_analyze_project_missing_profile(tmp_path):
    r = analyze_project(str(tmp_path / "nope" / "profile.yaml"))
    assert not r.ok
    assert r.status.value == "failed"
    assert r.to_dict()["errors"][0]["type"] == "env"


def test_analyze_project_incremental_skip(tmp_path):
    pp = _mk_project(tmp_path, {"app/main.py": "def foo():\n    pass\n"})
    r1 = analyze_project(str(pp))
    assert r1.ok and not r1.data.get("skipped", False)
    r2 = analyze_project(str(pp))
    assert r2.ok
    assert r2.data["skipped"] is True
    assert r2.data["symbols_count"] == r1.data["symbols_count"]


def test_analyze_project_force_rescans(tmp_path):
    pp = _mk_project(tmp_path, {"app/main.py": "def foo():\n    pass\n"})
    analyze_project(str(pp))
    (tmp_path / "app" / "extra.py").write_text("def bar():\n    pass\n", encoding="utf-8")
    r = analyze_project(str(pp), force=True)
    assert r.ok
    assert not r.data.get("skipped", False)
    assert r.data["symbols_count"] == 2
