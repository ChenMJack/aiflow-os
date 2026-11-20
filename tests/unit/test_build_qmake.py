"""qmake adapter 测试：mock subprocess，验证成功/无.pro/qmake失败/make失败/qmake缺失/TARGET解析。"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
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
    assert Path(r.data["artifact"]) == root / "build" / "myapp"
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


# ---------------------------------------------------------------------------
# W1-1：Profile v2 host/target kit 参数
# ---------------------------------------------------------------------------

def _v2_profile(tmp_path, *, target_side=False):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TARGET = out.bin\n", encoding="utf-8")
    qmake = tmp_path / ("qt-target" if target_side else "qt-host") / "qmake"
    qmake.parent.mkdir(parents=True)
    qmake.write_text("", encoding="utf-8")
    build_dir = tmp_path / ("build-target" if target_side else "build-host")
    build_dir.mkdir()
    (build_dir / "out.bin").write_text("", encoding="utf-8")
    sysroot = tmp_path / "sysroot"
    sysroot.mkdir()
    toolchain = tmp_path / "tc" / "bin"
    toolchain.mkdir(parents=True)

    pp = root / "profile.yaml"
    pp.write_text(
        f"""
version: 2
project: {{name: qmake-v2, type: qt-qmake, root: {root}}}
build:
  host:
    adapter: qmake
    qmake: {qmake}
    pro_file: app.pro
    spec: linux-g++
    defines: [X86]
    qmake_args: [CONFIG+=debug]
    build_dir: {build_dir}
    target: out.bin
  target:
    adapter: qmake
    qmake: {qmake}
    pro_file: app.pro
    spec: linux-arm-gnueabi-g++
    defines: [OLD_ARM]
    qmake_args: [CONFIG+=debug]
    build_dir: {build_dir}
    sysroot: {sysroot}
    toolchain: {{path: {toolchain}, prefix: aarch64-}}
    target: out.bin
""",
        encoding="utf-8",
    )
    return str(pp), build_dir, qmake, sysroot, toolchain


def test_v2_host_kit_argv(tmp_path):
    from aiflow.tools.build import build as dispatch_build

    profile, build_dir, qmake, _, _ = _v2_profile(tmp_path)
    captured = {}

    def fake_run(argv, **kw):
        captured.setdefault("calls", []).append((argv, kw))
        return _ok()

    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=fake_run):
        try:
            r = dispatch_build(profile, side="host")
        except TypeError as e:
            pytest.fail(f"build() 未支持 side 参数（W1-1 待修）: {e}")

    assert r.ok, r.errors
    argv, kw = captured["calls"][0]
    assert argv[0] == str(qmake)
    assert argv[1].endswith("app.pro")
    assert argv[argv.index("-spec") + 1] == "linux-g++"
    assert "CONFIG+=debug" in argv
    assert "DEFINES+=X86" in argv
    assert kw["cwd"] == str(build_dir)
    assert r.data["artifact"] == str(build_dir / "out.bin")
    assert r.data["spec"] == "linux-g++"


def test_v2_target_kit_argv_and_sysroot(tmp_path):
    from aiflow.tools.build import build as dispatch_build

    profile, build_dir, qmake, sysroot, toolchain = _v2_profile(
        tmp_path, target_side=True,
    )
    captured = {}

    def fake_run(argv, **kw):
        captured.setdefault("calls", []).append((argv, kw))
        return _ok()

    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=fake_run):
        try:
            r = dispatch_build(profile, side="target")
        except TypeError as e:
            pytest.fail(f"build() 未支持 side 参数（W1-1 待修）: {e}")

    assert r.ok, r.errors
    argv, kw = captured["calls"][0]
    assert argv[argv.index("-spec") + 1] == "linux-arm-gnueabi-g++"
    assert "DEFINES+=OLD_ARM" in argv
    # sysroot 由 kit 的 mkspec/QT_SYSROOT 注入，不能作为 qmake 选项传（实测不支持）
    assert "-sysroot" not in argv
    assert r.data["sysroot"] == str(sysroot)
    assert kw["env"]["PATH"].startswith(str(toolchain) + ":")
    assert kw["cwd"] == str(build_dir)


# ---------------------------------------------------------------------------
# P2-18：多个 .pro 必须显式选择，不得静默取第一个
# ---------------------------------------------------------------------------

def test_multiple_pro_files_fail_without_explicit_choice(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = app\n")
    (root / "tool.pro").write_text("TARGET = tool\n", encoding="utf-8")
    calls: list = []

    def fake_run(argv, **kw):
        calls.append(argv)
        return _ok()

    with patch("aiflow.tools.build_qmake.subprocess.run", side_effect=fake_run):
        r = QMakeAdapter().build(prof)

    assert not r.ok
    message = r.to_dict()["errors"][0]["message"]
    assert "multiple .pro files" in message
    assert "app.pro" in message and "tool.pro" in message
    assert calls == [], "歧义时不应执行 qmake/make"
    assert any("build.pro_file" in action for action in r.next_actions)


def test_multiple_pro_files_explicit_choice_builds(tmp_path):
    root, prof = _profile(tmp_path, pro_body="TARGET = app\n")
    (root / "tool.pro").write_text("TARGET = tool\n", encoding="utf-8")
    pp = root / ".aiflow" / "profile.yaml"
    data = yaml.safe_load(pp.read_text(encoding="utf-8"))
    data["build"]["pro_file"] = "tool.pro"
    pp.write_text(yaml.safe_dump(data), encoding="utf-8")
    prof2 = load_profile(str(pp))
    (root / "build").mkdir()
    (root / "build" / "tool").write_text("", encoding="utf-8")
    seq = iter([_ok(), _ok()])
    with patch(
        "aiflow.tools.build_qmake.subprocess.run",
        side_effect=lambda a, **k: next(seq),
    ):
        r = QMakeAdapter().build(prof2)

    assert r.ok, r.errors
    assert r.data["pro"].endswith("tool.pro")
    assert r.data["target"] == "tool"
