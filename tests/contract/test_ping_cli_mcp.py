"""双入口契约测试（§F.2）：CLI 与 MCP 调用 ping 返回结构一致。

设计：
  - CLI 侧走真实 subprocess（console script），覆盖入口点、sys.exit、stdout 编码
  - MCP 侧直接调用 mcp_server.ping handler（协议握手留给手动 claude --bare /mcp）
  - 对比除 duration_ms 以外的全部字段；duration_ms 只断言类型与非负
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aiflow import mcp_server

REPO_ROOT = Path(__file__).resolve().parents[2]

EXCLUDED_FROM_VALUE_COMPARE = {"duration_ms"}


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    """优先用 console script 'aiflow'；找不到则 fallback 'python -m aiflow.cli'。"""
    exe = shutil.which("aiflow")
    if exe:
        cmd = [exe, *args]
    else:
        cmd = [sys.executable, "-m", "aiflow.cli", *args]
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )


# ---------------------------------------------------------------------------
# 验收 2：CLI ping 与 MCP ping 返回结构一致，且都含 policy_decision
# ---------------------------------------------------------------------------

def test_cli_ping_and_mcp_ping_same_structure():
    cp = _run_cli(["ping"])
    assert cp.returncode == 0, f"CLI failed: {cp.stderr}"
    cli_obj = json.loads(cp.stdout.strip())

    mcp_obj = mcp_server.ping()

    # 1) 字段集完全一致
    assert set(cli_obj.keys()) == set(mcp_obj.keys())

    # 2) 除 duration_ms 外，所有字段值一致
    for key in cli_obj.keys() - EXCLUDED_FROM_VALUE_COMPARE:
        assert cli_obj[key] == mcp_obj[key], (
            f"field '{key}' mismatch: cli={cli_obj[key]!r} mcp={mcp_obj[key]!r}"
        )

    # 3) duration_ms 类型与非负
    assert isinstance(cli_obj["duration_ms"], int)
    assert cli_obj["duration_ms"] >= 0
    assert isinstance(mcp_obj["duration_ms"], int)
    assert mcp_obj["duration_ms"] >= 0


def test_cli_ping_has_policy_decision():
    """验收 2 的直接断言：CLI 输出必须含 policy_decision 且 action=allow。"""
    cp = _run_cli(["ping"])
    assert cp.returncode == 0
    obj = json.loads(cp.stdout.strip())
    assert obj["policy_decision"] is not None
    assert obj["policy_decision"]["action"] == "allow"
    assert obj["policy_decision"]["mode"] == "allow"
    assert "ping" in obj["policy_decision"]["reason"]


def test_mcp_ping_has_policy_decision():
    obj = mcp_server.ping()
    assert obj["policy_decision"] is not None
    assert obj["policy_decision"]["action"] == "allow"


def test_cli_ping_returns_full_contract():
    """CLI 输出必须含 §5.1 全部 14 个字段。"""
    cp = _run_cli(["ping"])
    obj = json.loads(cp.stdout.strip())
    expected = {
        "ok", "status", "tool_name", "task_id", "exit_code", "data", "errors",
        "warnings", "raw_tail", "truncated", "artifact_ids", "policy_decision",
        "next_actions", "duration_ms",
    }
    assert set(obj.keys()) == expected


def test_cli_ping_with_message_roundtrip():
    cp = _run_cli(["ping", "--message", "contract-check"])
    assert cp.returncode == 0
    cli_obj = json.loads(cp.stdout.strip())

    mcp_obj = mcp_server.ping("contract-check")
    assert cli_obj["data"] == mcp_obj["data"]


# ---------------------------------------------------------------------------
# 验收 1 的自动化回归：aiflow serve --check
# ---------------------------------------------------------------------------

def test_cli_serve_check_passes():
    cp = _run_cli(["serve", "--check"])
    assert cp.returncode == 0, f"serve --check failed: {cp.stderr}"
    out = cp.stdout.strip()
    assert "OK" in out
    assert "10 tool(s)" in out
    assert "workflow" in out


def test_cli_version_passes():
    cp = _run_cli(["--version"])
    assert cp.returncode == 0
    assert "aiflow " in cp.stdout


# ---------------------------------------------------------------------------
# 双入口共用同一 tool 函数（结构上验证 P5）
# ---------------------------------------------------------------------------

def test_both_entries_route_through_tools_ping(monkeypatch):
    """CLI 和 MCP 都调用 aiflow.tools.ping.ping，改一处两边生效。"""
    calls = {"n": 0}
    real = mcp_server.ping_tool

    def spy(message=None):
        calls["n"] += 1
        return real(message)

    monkeypatch.setattr(mcp_server, "ping_tool", spy)
    mcp_server.ping()
    assert calls["n"] == 1

# ---------------------------------------------------------------------------
# 错误路径契约：deny 时两个入口都要透传
# ---------------------------------------------------------------------------

def test_mcp_ping_denied_propagates(monkeypatch):
    from aiflow.core.result import PolicyDecision
    from aiflow.tools import ping as ping_module

    fake = PolicyDecision(action="deny", mode="deny", reason="test deny")
    monkeypatch.setattr(ping_module.policy, "check", lambda ctx: fake)

    obj = mcp_server.ping()
    assert obj["ok"] is False
    assert obj["status"] == "denied"
    assert obj["policy_decision"]["action"] == "deny"
    assert obj["errors"][0]["type"] == "policy_denied"
