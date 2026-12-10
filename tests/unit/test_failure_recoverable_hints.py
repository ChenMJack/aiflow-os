"""P1-14 红阶段：工具失败信息携带可恢复建议（next_actions）。

对应审计结论 K / R3-5：工具失败时只返回 errors，不告诉调用方"下一步能做什么"。
修复方向：make_failure 接受 next_actions 参数（ToolResult 已有该字段），
build / build_keil / start_workflow 的失败点填可恢复建议。

本轮边界（组 D1 第 3 条）：result.py + build.py + build_keil.py + start_workflow。
其余 ~70 处 make_failure 调用点留作 P1-14 延续，不在本轮。

对应 docs/HISTORY/TESTING_2026-11-30.md T-5.7。
"""
from __future__ import annotations

import inspect
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from aiflow.core import runner, state
from aiflow.core.result import make_failure
from aiflow.tools import build as build_mod
from aiflow.tools.build_keil import KeilAdapter


# ---------------------------------------------------------------------------
# 契约层：make_failure 必须接受 next_actions 参数
# ---------------------------------------------------------------------------

def test_make_failure_accepts_next_actions():
    """make_failure 签名必须含 next_actions 参数（ToolResult 已有该字段）。"""
    sig = inspect.signature(make_failure)
    assert "next_actions" in sig.parameters, (
        f"make_failure 应接受 next_actions 参数，实际参数={list(sig.parameters)}"
    )


# ---------------------------------------------------------------------------
# build.py：失败点带可恢复建议
# ---------------------------------------------------------------------------

def _write_build_profile(tmp_path, build_block: str) -> str:
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(
        f"""
version: 1
project:
  name: hint-test
  root: {tmp_path}/proj
build:
{build_block}
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""",
        encoding="utf-8",
    )
    return str(p)


def test_build_no_steps_has_next_actions(tmp_path):
    """无 steps/command -> next_actions 提示配置 steps 或 command。"""
    profile = _write_build_profile(tmp_path, "  adapter: cmake\n")
    r = build_mod.build_cmake(profile)
    assert not r.ok
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"
    joined = " ".join(r.next_actions).lower()
    assert "steps" in joined or "command" in joined, f"next_actions 应提示 steps/command，实际={r.next_actions}"


def test_build_shell_meta_has_next_actions(tmp_path):
    """command 含 shell 元字符 -> next_actions 提示改用 steps（P1-15 回归）。"""
    profile = _write_build_profile(tmp_path, '  adapter: cmake\n  command: "cmake --build . ; echo x"\n')
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"
    joined = " ".join(r.next_actions).lower()
    assert "steps" in joined, f"next_actions 应提示 steps，实际={r.next_actions}"


def test_build_timeout_has_next_actions(tmp_path):
    """超时 -> next_actions 非空（提示检查构建耗时/调大 timeout）。"""
    profile = _write_build_profile(
        tmp_path,
        '  adapter: cmake\n  steps:\n    - argv: ["make"]\n',
    )
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("x", 1)):
        r = build_mod.build_cmake(profile)
    assert not r.ok
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"


def test_build_success_has_empty_next_actions(tmp_path):
    """保护性：成功时 next_actions 为空（不误加）。"""
    profile = _write_build_profile(
        tmp_path,
        '  adapter: cmake\n  steps:\n    - argv: ["make"]\n',
    )
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
        r = build_mod.build_cmake(profile)
    assert r.ok
    assert r.next_actions == [], f"成功不应带 next_actions，实际={r.next_actions}"


# ---------------------------------------------------------------------------
# build_keil.py：失败点带可恢复建议
# ---------------------------------------------------------------------------

def _keil_profile(root, uv4_path: str, project: str):
    return SimpleNamespace(
        root=str(root),
        raw={"build": {"adapter": "keil", "keil": {"uv4_path": uv4_path, "project": project}}},
    )


def _make_uvprojx(tmp_path):
    p = tmp_path / "demo.uvprojx"
    p.write_text(
        '<?xml version="1.0"?>\n<Project>\n  <Targets>\n'
        "    <Target><TargetName>Gateway</TargetName></Target>\n"
        "  </Targets>\n</Project>\n",
        encoding="utf-8",
    )
    return p


def test_build_keil_uv4_missing_has_next_actions(tmp_path):
    """uv4_path 缺失 -> next_actions 提示配置 uv4_path。"""
    proj = _make_uvprojx(tmp_path)
    r = KeilAdapter().build(_keil_profile(tmp_path, uv4_path="", project=str(proj)))
    assert not r.ok
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"
    joined = " ".join(r.next_actions).lower()
    assert "uv4_path" in joined or "uv4" in joined, f"next_actions 应提 uv4_path，实际={r.next_actions}"


def test_build_keil_project_not_found_has_next_actions(tmp_path):
    """.uvprojx 不存在 -> next_actions 非空（提示检查 project 路径）。"""
    r = KeilAdapter().build(
        _keil_profile(tmp_path, uv4_path="E:/fake/UV4.exe", project="nope.uvprojx")
    )
    assert not r.ok
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"


# ---------------------------------------------------------------------------
# start_workflow：workflow 不存在 -> 立即失败 + 列可用 workflow
# ---------------------------------------------------------------------------

@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


def test_start_workflow_unknown_lists_available(db):
    """workflow 不存在 -> not ok，next_actions 列出可用 workflow。"""
    r = runner.start_workflow(db, "nonexistent_workflow_xyz", "proj")
    assert not r.ok, f"不存在的 workflow 应立即失败，实际 r={r.to_dict()}"
    assert r.next_actions, f"失败应带 next_actions，实际={r.next_actions}"
    joined = " ".join(r.next_actions)
    assert "mcu_debug_crash" in joined or "qt_debug_crash" in joined or "git_merge" in joined, (
        f"next_actions 应列可用 workflow，实际={r.next_actions}"
    )


def test_start_workflow_valid_still_works(db, tmp_path, monkeypatch):
    """保护性：真实 workflow 仍能正常创建 task。"""
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: True)
    profile = tmp_path / "profile.yaml"
    profile.write_text(
        "version: 1\nproject:\n  name: x\n  root: ..\n", encoding="utf-8"
    )
    r = runner.start_workflow(db, "git_merge", "proj", params={"profile": str(profile)})
    assert r.ok, f"真实 workflow 应成功，实际 r={r.to_dict()}"
