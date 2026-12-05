"""qt_debug 节点：build.native.command 不得经由 shell 执行。

对应 2026-12-05 中立复盘的 P0：`qt_debug_nodes.py` 曾对
`profile.build.native.command` 使用 `shell=True`，与 tools/build.py 已修的
argv 方案冲突。现在应：拒绝 shell 元字符、shlex.split 后 shell=False。
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from aiflow.nodes.qt_debug_nodes import _run_native_build


def _profile(root, *, command=None, steps=None):
    native = {}
    if command is not None:
        native["command"] = command
    if steps is not None:
        native["steps"] = steps
    return SimpleNamespace(root=str(root), raw={"build": {"native": native}})


def test_native_command_rejects_shell_metacharacters(tmp_path):
    """`&&` 等分隔符直接拒绝，run_capture 不被调用。"""
    prof = _profile(tmp_path, command="cmake --build . && echo pwned")
    with patch("aiflow.nodes.qt_debug_nodes.run_capture") as mock_run:
        out = _run_native_build(prof, timeout=5)
    assert out["ok"] is False
    assert "metacharacter" in out["reason"]
    mock_run.assert_not_called()


def test_native_command_runs_argv_without_shell(tmp_path):
    prof = _profile(tmp_path, command="cmake --build .")
    fake = SimpleNamespace(returncode=0, stdout="", stderr="")
    with patch(
        "aiflow.nodes.qt_debug_nodes.run_capture", return_value=fake
    ) as mock_run:
        out = _run_native_build(prof, timeout=5)
    assert out["ok"] is True
    args, kwargs = mock_run.call_args
    assert args[0] == ["cmake", "--build", "."]
    assert kwargs.get("shell") is False