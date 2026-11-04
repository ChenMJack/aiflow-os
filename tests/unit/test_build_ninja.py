"""build_ninja.py 单测：adapter 自动注册 + 默认 ninja -C build + steps 模式。"""
from unittest.mock import patch, MagicMock

import pytest

from aiflow.core import registry


@pytest.fixture(autouse=True)
def import_ninja_adapter():
    """确保 ninja adapter 已被 import 注册。"""
    import aiflow.tools.build_ninja  # noqa: F401
    yield


def test_ninja_registered():
    names = registry.list_adapters("build")
    assert "ninja" in names
    assert "cmake" in names


def test_ninja_adapter_meta():
    meta = registry.get_meta("build", "ninja")
    assert meta is not None
    assert meta.name == "ninja"
    assert "Ninja" in meta.description


def test_ninja_resolve():
    cls = registry.resolve_adapter("build", "ninja")
    inst = cls()
    assert hasattr(inst, "build")


def test_ninja_default_command(tmp_path):
    """profile 无 steps 时默认跑 ninja -C build。"""
    from aiflow.tools.build import build
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: x
  root: {tmp_path}/proj
build:
  adapter: ninja
  steps: []
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="ninja built", stderr="")
        r = build(str(p))
    assert r.ok, r.to_dict()
    assert r.data.get("adapter") == "ninja"

    # 验证默认命令是 ninja -C build
    args, kwargs = mock_run.call_args
    assert args[0] == ["ninja", "-C", "build"]
    assert "ninja built" in r.raw_tail


def test_ninja_with_steps(tmp_path):
    """profile 有 steps 时按 steps 跑（与 cmake 一致）。"""
    from aiflow.tools.build import build
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: x
  root: {tmp_path}/proj
build:
  adapter: ninja
  steps:
    - argv: ["ninja", "-C", "out"]
    - argv: ["ninja", "-C", "out", "install"]
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="step ok", stderr="")
        r = build(str(p))
    assert r.ok
    assert mock_run.call_count == 2


def test_ninja_missing_binary(tmp_path):
    """ninja 不在 PATH 时返回 env 错误。"""
    from aiflow.tools.build import build
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: x
  root: {tmp_path}/proj
build:
  adapter: ninja
  steps: []
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    with patch("subprocess.run", side_effect=FileNotFoundError("ninja")):
        r = build(str(p))
    assert not r.ok
    assert r.errors[0].type == "env"


def test_ninja_failure_propagates(tmp_path):
    """ninja 非 0 退出码 → failed。"""
    from aiflow.tools.build import build
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(f"""
version: 1
project:
  name: x
  root: {tmp_path}/proj
build:
  adapter: ninja
  steps: []
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=2, stdout="", stderr="compile error")
        r = build(str(p))
    assert not r.ok
    assert r.exit_code == 2
