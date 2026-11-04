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
    p.write_text("version: 2\nproject:\n  name: test\n")
    with pytest.raises(ValueError, match="unsupported profile version"):
        load_profile(p)


def test_missing_project_name(tmp_path):
    p = tmp_path / "profile.yaml"
    p.write_text("version: 1\nproject: {}\n")
    with pytest.raises(ValueError, match="project.name is required"):
        load_profile(p)
