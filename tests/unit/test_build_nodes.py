"""build_x86 / build_cross 节点测试：native 配置、失败抛异常、无 profile skipped。"""
from __future__ import annotations

import sys

import pytest
import yaml

from aiflow.core.result import make_failure, make_success
from aiflow.nodes import qt_debug_nodes as qn


def _profile(tmp_path, native=None):
    root = tmp_path / "proj"
    root.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "linux-generic-cmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
        "build": {"adapter": "cmake", "steps": [], "command": None},
    }
    if native is not None:
        prof["build"]["native"] = native
    af = root / ".aiflow"
    af.mkdir()
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return str(pp)


# ---------- build_x86 ----------

def test_build_x86_no_profile_skipped():
    out = qn.node_build_x86({"params": {}})
    assert out["build_x86"]["skipped"] is True


def test_build_x86_no_native_skipped(tmp_path):
    pp = _profile(tmp_path)
    out = qn.node_build_x86({"params": {"profile": pp}})
    assert out["build_x86"]["skipped"] is True
    assert "build.native" in out["build_x86"]["reason"]


def test_build_x86_native_steps_success(tmp_path):
    pp = _profile(tmp_path, native={"steps": [{"argv": [sys.executable, "-c", "print(1)"]}]})
    out = qn.node_build_x86({"params": {"profile": pp}})
    assert out["build_x86"]["ok"] is True
    assert out["build_x86"]["steps"] == 1


def test_build_x86_native_steps_fail_raises(tmp_path):
    pp = _profile(tmp_path, native={"steps": [{"argv": [sys.executable, "-c", "raise SystemExit(1)"]}]})
    with pytest.raises(RuntimeError, match="build_x86 failed"):
        qn.node_build_x86({"params": {"profile": pp}})


def test_build_x86_native_command_success(tmp_path):
    pp = _profile(tmp_path, native={"command": f'"{sys.executable}" -c "print(1)"'})
    out = qn.node_build_x86({"params": {"profile": pp}})
    assert out["build_x86"]["ok"] is True


def test_build_x86_native_command_fail_raises(tmp_path):
    pp = _profile(tmp_path, native={"command": f'"{sys.executable}" -c "raise SystemExit(1)"'})
    with pytest.raises(RuntimeError):
        qn.node_build_x86({"params": {"profile": pp}})


def test_build_x86_invalid_step_raises(tmp_path):
    pp = _profile(tmp_path, native={"steps": [{"not_argv": 1}]})
    with pytest.raises(RuntimeError, match="invalid native step"):
        qn.node_build_x86({"params": {"profile": pp}})


# ---------- build_cross ----------

def test_build_cross_no_profile_skipped():
    out = qn.node_build_cross({"params": {}})
    assert out["build_cross"]["skipped"] is True


def test_build_cross_success(tmp_path, monkeypatch):
    pp = _profile(tmp_path)
    monkeypatch.setattr(qn, "_build_tool", lambda p, timeout=600: make_success("build", exit_code=0))
    out = qn.node_build_cross({"params": {"profile": pp}})
    assert out["build_cross"]["ok"] is True


def test_build_cross_failure_returns_retry(tmp_path, monkeypatch):
    """编译失败返回 _retry_from 回退信号（B3），不抛异常、不部署坏构建。"""
    pp = _profile(tmp_path)
    monkeypatch.setattr(
        qn, "_build_tool",
        lambda p, timeout=600: make_failure("build", errors=[{"type": "build", "message": "boom"}]),
    )
    out = qn.node_build_cross({"params": {"profile": pp}})
    assert out["_retry_from"] == "propose_fix"
    assert out["max_retries"] == 3
    assert out["build_cross"]["ok"] is False
    assert "boom" in out["build_cross"]["reason"]


def test_build_cross_failure_custom_max_retries(tmp_path, monkeypatch):
    pp = _profile(tmp_path)
    monkeypatch.setattr(
        qn, "_build_tool",
        lambda p, timeout=600: make_failure("build", errors=[{"type": "build", "message": "x"}]),
    )
    out = qn.node_build_cross({"params": {"profile": pp, "build_max_retries": 5}})
    assert out["max_retries"] == 5
