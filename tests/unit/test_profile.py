"""profile.py 单测：加载、root 解析、workspace 路径绝对化。"""
import pytest
from pathlib import Path

from aiflow.core.profile import load_profile


@pytest.fixture
def valid_profile(tmp_path):
    d = tmp_path / "myproj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: rk3568-qt
  type: linux-qt
  root: .
workspace:
  write_paths:
    - app/
    - tests/
  readonly_paths:
    - kernel/
build:
  adapter: cmake
  toolchain:
    path: "${HOME}/toolchain/bin"
    prefix: "aarch64-linux-gnu-"
deploy:
  host: 192.168.31.172
  user: root
  target_dir: /opt/app
""")
    return p


def test_relative_root_resolves_against_profile_dir(tmp_path, monkeypatch):
    """相对 project.root 必须按 profile 目录解析，与 load_profile 一致。"""
    from aiflow.core.profile import _profile_root

    proj = tmp_path / "proj"
    proj.mkdir()
    wsdir = tmp_path / "ws" / "proj_1"
    wsdir.mkdir(parents=True)
    profile = wsdir / "profile.yaml"
    profile.write_text(
        "version: 1\nproject:\n  name: p\n  root: ../../proj\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path / "ws")  # cwd 与 profile 目录不同

    indexed = _profile_root(profile)
    loaded = load_profile(profile).root
    assert indexed == proj.resolve()
    assert loaded == indexed


def test_load_valid(valid_profile):
    p = load_profile(valid_profile)
    assert p.version == 1
    assert p.name == "rk3568-qt"
    assert p.type == "linux-qt"
    assert p.build.toolchain.prefix == "aarch64-linux-gnu-"
    assert "${HOME}" not in p.build.toolchain.path
    assert p.deploy.host == "192.168.31.172"
    assert p.deploy.user == "root"
    assert p.get_target_host() == "root@192.168.31.172"


def test_workspace_paths_resolved_to_absolute(valid_profile):
    """workspace.write_paths / readonly_paths 加载时解析为相对 root 的绝对路径。"""
    p = load_profile(valid_profile)
    expected_root = valid_profile.parent.resolve()
    assert p.workspace.write_paths == [
        str((expected_root / "app/").resolve()),
        str((expected_root / "tests/").resolve()),
    ]
    assert p.workspace.readonly_paths == [
        str((expected_root / "kernel/").resolve()),
    ]


def test_root_defaults_to_profile_dir(valid_profile):
    p = load_profile(valid_profile)
    assert p.root == valid_profile.parent.resolve()


def test_root_explicit_relative(tmp_path):
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text("""
version: 1
project:
  name: x
  root: ..
""")
    prof = load_profile(p)
    assert prof.root == (d / "..").resolve()


def test_root_absolute(tmp_path):
    d = tmp_path / ".aiflow"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: x
  root: {tmp_path}
""")
    prof = load_profile(p)
    assert prof.root == tmp_path.resolve()


def test_missing_file():
    with pytest.raises(ValueError, match="not found"):
        load_profile("/nonexistent/profile.yaml")


def test_wrong_version(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("version: 3\nproject:\n  name: test\n")
    with pytest.raises(ValueError, match="unsupported profile version"):
        load_profile(p)


def test_v2_host_target_parsed(tmp_path):
    """W0：Profile v2 的 build.host / build.target 必须被解析（v1 不变）。"""
    d = tmp_path / "proj"
    d.mkdir()
    p = d / "profile.yaml"
    p.write_text("""
version: 2
project:
  name: d8013
  type: qt-qmake
  root: .
  board: TQ3568
  chip: RK3568
build:
  host:
    adapter: qmake
    qmake: /opt/Qt/bin/qmake
    pro_file: D8013.pro
    spec: linux-g++
    defines: [X86]
    qmake_args: [CONFIG+=debug]
    build_dir: /tmp/build-host
    target: D8013.bin
  target:
    adapter: qmake
    qmake: /opt/TQ/qmake
    pro_file: D8013.pro
    spec: linux-arm-gnueabi-g++
    defines: [OLD_ARM]
    qmake_args: [CONFIG+=debug]
    build_dir: /tmp/build-target
    sysroot: /opt/sysroot
    target: D8013.bin
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  port: 22
  target_dir: /userdata/D8013/Firmware
  artifact: D8013.bin
  service: main_application
  settle_seconds: 2
run:
  host: {command: ./D8013.bin, args: [a, b]}
debug:
  target: {adapter: gdbserver, port: 10000}
telemetry:
  - {type: dmesg}
capabilities:
  unknown: [serial_port]
""")

    try:
        prof = load_profile(p)
    except ValueError as e:
        pytest.fail(f"Profile v2 未实现: {e}")

    assert prof.version == 2
    assert prof.board == "TQ3568"
    assert prof.chip == "RK3568"

    assert prof.build_host is not None
    assert prof.build_host.qmake == "/opt/Qt/bin/qmake"
    assert prof.build_host.spec == "linux-g++"
    assert prof.build_host.defines == ["X86"]
    assert prof.build_host.qmake_args == ["CONFIG+=debug"]
    assert prof.build_host.build_dir == "/tmp/build-host"
    assert prof.build_host.target == "D8013.bin"

    assert prof.build_target is not None
    assert prof.build_target.qmake == "/opt/TQ/qmake"
    assert prof.build_target.sysroot == "/opt/sysroot"
    assert prof.build_target.defines == ["OLD_ARM"]

    # 兼容映射：v2 的扁平 build 指向 target，旧 adapter/doctor 不崩
    assert prof.build.adapter == "qmake"
    assert prof.build.sysroot == "/opt/sysroot"

    assert prof.deploy.port == 22
    assert prof.deploy.service == "main_application"
    assert prof.deploy.settle_seconds == 2
    assert prof.deploy.artifact == "D8013.bin"
    assert prof.run["host"]["args"] == ["a", "b"]
    assert prof.debug["target"]["port"] == 10000
    assert prof.telemetry == [{"type": "dmesg"}]
    assert prof.capabilities == {"unknown": ["serial_port"]}


def test_v2_select_build_side(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("""
version: 2
project: {name: x, type: qt-qmake, root: .}
build:
  host: {adapter: qmake, qmake: /opt/host/qmake}
  target: {adapter: qmake, qmake: /opt/target/qmake}
""")
    prof = load_profile(p)
    select = getattr(prof, "select_build", None)
    if select is None:
        pytest.fail("Profile.select_build 未实现（W1-1 待修）")
    assert select("host").qmake == "/opt/host/qmake"
    assert select("target").qmake == "/opt/target/qmake"
    with pytest.raises(ValueError, match="host"):
        select("nope")


def test_v1_select_build_side_rejected(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("version: 1\nproject: {name: x}\nbuild: {adapter: qmake}\n")
    prof = load_profile(p)
    select = getattr(prof, "select_build", None)
    if select is None:
        pytest.fail("Profile.select_build 未实现（W1-1 待修）")
    with pytest.raises(ValueError, match="version 1"):
        select("host")


def test_v2_only_host_falls_back_to_host(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("""
version: 2
project: {name: hostonly, type: qt-qmake, root: .}
build:
  host:
    adapter: qmake
    qmake: /opt/Qt/bin/qmake
""")
    try:
        prof = load_profile(p)
    except ValueError as e:
        pytest.fail(f"Profile v2 未实现: {e}")

    assert prof.build_host is not None
    assert prof.build_target is None
    assert prof.build.adapter == "qmake"
    assert prof.build.qmake == "/opt/Qt/bin/qmake"


def test_missing_project_name(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("version: 1\nproject: {}\n")
    with pytest.raises(ValueError, match="project.name is required"):
        load_profile(p)
