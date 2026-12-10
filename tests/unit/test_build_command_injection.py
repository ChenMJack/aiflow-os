"""P1-15 红阶段：CMakeAdapter 的 command 分支禁止 shell=True。

对应审计结论 Y / R6-2：`profile.build.command` 通过 `shell=True` 执行，
policy 黑名单无法覆盖 `;` / `&&` / `|` / `$()` 等分隔符，形成命令注入面。
修复方向：去掉 `shell=True`，改用 `shlex.split` + argv 列表；
含 shell 元字符的命令直接拒绝，提示改用 `profile.build.steps`（argv 列表）。

对应 docs/HISTORY/TESTING_2026-11-30.md T-4.8。
"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from aiflow.tools import build as build_mod


def _write_profile(tmp_path, command: str) -> str:
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(
        f"""
version: 1
project:
  name: inj-test
  root: {tmp_path}/proj
build:
  adapter: cmake
  command: {json.dumps(command)}
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""",
        encoding="utf-8",
    )
    return str(p)


# ---------------------------------------------------------------------------
# 注入面：shell 元字符必须被拒绝
# ---------------------------------------------------------------------------

def test_semicolon_in_command_rejected(tmp_path):
    """`;` 分隔符 -> 拒绝执行，subprocess.run 不被调用。

    命令里不含 curl/wget|bash 等 policy 已知危险模式，确保触发的是新的
    分隔符检测（不是现有 _DANGEROUS_PATTERNS）。
    """
    profile = _write_profile(tmp_path, "cmake --build . ; echo pwned")
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()
    msg = r.errors[0].message.lower()
    assert "steps" in msg or "argv" in msg


def test_and_and_separator_rejected(tmp_path):
    """`&&` -> 拒绝执行。"""
    profile = _write_profile(tmp_path, "cmake --build . && rm -rf /tmp/dont")
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()


def test_pipe_rejected(tmp_path):
    """`|` -> 拒绝执行。"""
    profile = _write_profile(tmp_path, "cmake --build . | tee out.log")
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()


def test_dollar_paren_rejected(tmp_path):
    """`$()` 命令替换 -> 拒绝执行。"""
    profile = _write_profile(tmp_path, "cmake --build $(whoami)")
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()


# ---------------------------------------------------------------------------
# 正常单条命令：走 argv 列表 + shell=False
# ---------------------------------------------------------------------------

def test_normal_command_runs_without_shell(tmp_path):
    """正常单条命令 -> 走 shlex.split + argv 列表 + shell=False。"""
    profile = _write_profile(tmp_path, "cmake --build build --target all")
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
        r = build_mod.build_cmake(profile)
    assert r.ok
    call_args, call_kwargs = mock_run.call_args
    assert call_kwargs.get("shell") in (False, None)
    args = call_args[0] if call_args else call_kwargs.get("args")
    assert isinstance(args, list), f"expected argv list, got {type(args).__name__}: {args!r}"
    assert args == ["cmake", "--build", "build", "--target", "all"]


def test_unbalanced_quotes_fails_cleanly(tmp_path):
    """引号不配对 -> 失败并给出清晰错误（shlex.split ValueError 被捕获）。"""
    profile = _write_profile(tmp_path, 'cmake --build "unclosed')
    with patch("subprocess.run") as mock_run:
        r = build_mod.build_cmake(profile)
    assert not r.ok
    mock_run.assert_not_called()
    msg = r.errors[0].message.lower()
    assert any(kw in msg for kw in ("quote", "parse", "解析", "引号"))


# ---------------------------------------------------------------------------
# 保护性：steps 分支不受影响
# ---------------------------------------------------------------------------

def test_steps_mode_unchanged(tmp_path):
    """steps 分支（argv 列表）行为不变，不被新的元字符检查误伤。"""
    d = tmp_path / "proj" / ".aiflow"
    d.mkdir(parents=True)
    p = d / "profile.yaml"
    p.write_text(
        f"""
version: 1
project:
  name: steps-test
  root: {tmp_path}/proj
build:
  adapter: cmake
  steps:
    - argv: ["cmake", "--build", "build"]
  toolchain:
    path: /opt/fake/toolchain/bin
    prefix: aarch64-
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""",
        encoding="utf-8",
    )
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
        r = build_mod.build_cmake(str(p))
    assert r.ok
    assert mock_run.call_count == 1
    call_args, call_kwargs = mock_run.call_args
    args = call_args[0] if call_args else call_kwargs.get("args")
    assert isinstance(args, list)
    assert args == ["cmake", "--build", "build"]
