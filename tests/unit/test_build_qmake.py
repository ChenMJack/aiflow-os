"""qmake adapter 测试：mock subprocess，验证成功/无.pro/qmake失败/make失败/qmake缺失/TARGET解析。"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import yaml

from aiflow.core.profile import load_profile
from aiflow.tools.build_qmake import QMakeAdapter


def _profile(tmp_path, pro_body=None, pro_name="app.pro", toolchain_path=""):
    root = tmp_path / "proj"
    root.mkdir()
    if pro_body is not None:
        (root / pro_name).write_text(pro_body, encoding="utf-8")
    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "qt-qmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "build": {"adapter": "qmake", "toolchain": {"path": toolchain_path, "prefix": ""}},
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return root, load_profile(str(pp))


def _ok(rc=0, out="", err=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)


def test_no_pro_file(tmp_path):
    root, prof = _profile(tmp_path, pro_body=None)
    r = QMakeAdapter().build(prof)
    assert not r.ok
    assert "no .pro" in r.to_dict()["errors"][0]["message"]


def test_success_with_target(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = myapp\nSOURCES += main.cpp\n")
    # 让产物存在于 build/
    (root / "build").mkdir()
    (root / "build" / "myapp").write_text("", encoding="utf-8")

    seq = iter([_ok(), _ok(out="compiled")])

    def fake_run(argv, **kw):
        # 第一次 qmake，第二次 make
        return next(seq)

    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=fake_run):
        r = QMakeAdapter().build(prof)

    assert r.ok
    assert r.data["target"] == "myapp"
    assert r.data["artifact"].endswith("/build/myapp")
    assert r.data["pro"].endswith("app.pro")


def test_target_defaults_to_pro_stem(tmp_path):
    root, prof = _profile(tmp_path, pro_body="SOURCES += main.cpp\n", pro_name="demo.pro")
    (root / "build").mkdir()
    (root / "build" / "demo").write_text("", encoding="utf-8")
    seq = iter([_ok(), _ok()])
    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=lambda a, **k: next(seq)):
        r = QMakeAdapter().build(prof)
    assert r.ok
    assert r.data["target"] == "demo"


def test_qmake_failure(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = x\n")
    with patch("aiflow.tools.build_qmake.subprocess.run", return_value=_ok(rc=2, err="qmake err")):
        r = QMakeAdapter().build(prof)
    assert not r.ok
    assert r.exit_code == 2
    assert "qmake failed" in r.to_dict()["errors"][0]["message"]


def test_make_failure(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = x\n")
    seq = iter([_ok(), _ok(rc=1, err="make err")])
    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=lambda a, **k: next(seq)):
        r = QMakeAdapter().build(prof)
    assert not r.ok
    assert r.exit_code == 1
    assert "make failed" in r.to_dict()["errors"][0]["message"]


def test_qmake_not_found(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = x\n")
    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=FileNotFoundError()):
        r = QMakeAdapter().build(prof)
    assert not r.ok
    assert "qmake not found" in r.to_dict()["errors"][0]["message"]


def test_toolchain_path_injected(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = x\n", toolchain_path="/opt/tc/bin")
    (root / "build").mkdir()
    (root / "build" / "x").write_text("", encoding="utf-8")
    captured = {}

    def fake_run(argv, **kw):
        captured.setdefault("envs", []).append(kw.get("env", {}))
        return _ok()

    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=fake_run):
        QMakeAdapter().build(prof)
    assert captured["envs"][0]["PATH"].startswith("/opt/tc/bin:")


def test_pro_file_from_profile(tmp_path):
    root, prof = _profile(tmp_path, pro_body=None)
    (root / "custom.pro").write_text("TARGET = c\n", encoding="utf-8")
    # 改 profile 加 build.pro_file
    import yaml as _y
    pp = root / ".aiflow" / "profile.yaml"
    data = _y.safe_load(pp.read_text(encoding="utf-8"))
    data["build"]["pro_file"] = "custom.pro"
    pp.write_text(_y.safe_dump(data), encoding="utf-8")
    prof2 = load_profile(str(pp))
    (root / "build").mkdir()
    (root / "build" / "c").write_text("", encoding="utf-8")
    seq = iter([_ok(), _ok()])
    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=lambda a, **k: next(seq)):
        r = QMakeAdapter().build(prof2)
    assert r.ok
    assert r.data["target"] == "c"
