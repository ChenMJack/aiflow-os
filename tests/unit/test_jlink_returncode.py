"""P1-13 红阶段：debug_jlink 检查 returncode；get_default_script 不静默回退 .uvprojx 的 <Device>。

对应 docs/HISTORY/TESTING_2026-11-30.md T-5.4 和 ARCHITECTURE.md §8 P1-13。
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from aiflow.core.result import Status
from aiflow.tools import debug_jlink


class _Proc:
    """P2-20 后 run_jlink_script 用 Popen + communicate，不再是 subprocess.run。"""

    def __init__(self, returncode: int, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    def communicate(self, timeout=None):
        return self._stdout, self._stderr

    def kill(self):
        pass


def _make_profile_mock(project_path=None, jlink_device=None):
    """构造一个最小 profile mock，供 debug_jlink 使用。"""
    raw = {"debug": {"interface": "SWD", "speed": 4000}}
    if jlink_device:
        raw["debug"]["jlink_device"] = jlink_device
    if project_path:
        raw["build"] = {"keil": {"project": project_path}}
    prof = MagicMock()
    prof.raw = raw
    prof.root = "/fake/root"
    return prof


def _fake_decision(action="allow"):
    d = MagicMock()
    d.action = action
    d.mode = "allow"
    d.reason = "test-mocked"
    return d


# ---------------------------------------------------------------------------
# T-5.4: returncode 非零必须返回 failure
# ---------------------------------------------------------------------------

class TestJlinkReturncode:
    def test_nonzero_returncode_returns_failure(self, tmp_path, monkeypatch):
        """returncode != 0 时必须返回 failure，而不是 success。"""
        script = tmp_path / "test.jlink"
        script.write_text("connect\nhalt\nregs\nexit\n")

        monkeypatch.setattr(debug_jlink, "load_profile", lambda p: _make_profile_mock())
        monkeypatch.setattr(debug_jlink, "_find_jlink_exe", lambda prof: "/fake/JLink.exe")
        monkeypatch.setattr(debug_jlink.policy, "check", lambda ctx: _fake_decision())

        monkeypatch.setattr(
            debug_jlink.subprocess, "Popen",
            lambda cmd, **kwargs: _Proc(1, "Cannot connect to target.", ""),
        )

        r = debug_jlink.run_jlink_script(
            profile_path="/fake/profile.yaml",
            script_path=str(script),
        )

        assert r.status == Status.FAILED, (
            "expected FAILED, got %r; JLink returncode=1 (Cannot connect) "
            "必须被识别为失败，而不是成功透传" % r.status
        )
        assert r.exit_code != 0, "failure 的 exit_code 应保留非零"
        assert len(r.errors) >= 1, "failure 必须携带至少一条 error"
        err_text = " ".join(
            e.message if hasattr(e, "message") else str(e) for e in r.errors
        )
        assert (
            "1" in err_text
            or "returncode" in err_text.lower()
            or "exit" in err_text.lower()
            or "jlink" in err_text.lower()
        ), "error 消息应提及 returncode/exit/jlink 让用户知道失败原因，实际: %r" % err_text

    def test_zero_returncode_still_returns_success(self, tmp_path, monkeypatch):
        """保护性：returncode=0 时不能误报失败。"""
        script = tmp_path / "test.jlink"
        script.write_text("connect\nhalt\nregs\nexit\n")

        monkeypatch.setattr(debug_jlink, "load_profile", lambda p: _make_profile_mock())
        monkeypatch.setattr(debug_jlink, "_find_jlink_exe", lambda prof: "/fake/JLink.exe")
        monkeypatch.setattr(debug_jlink.policy, "check", lambda ctx: _fake_decision())

        monkeypatch.setattr(
            debug_jlink.subprocess, "Popen",
            lambda cmd, **kwargs: _Proc(0, "PC = 0x08001234\n", ""),
        )

        r = debug_jlink.run_jlink_script(
            profile_path="/fake/profile.yaml",
            script_path=str(script),
        )

        assert r.status == Status.SUCCESS
        assert r.data["parsed"].get("PC") == "0x08001234"


# ---------------------------------------------------------------------------
# P1-13 副动作: get_default_script 不静默回退 .uvprojx 的 <Device>
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W0：policy.action == "ask" 必须阻断，不能只判 deny
# ---------------------------------------------------------------------------

class TestJlinkPolicyAsk:
    def test_ask_blocks_before_exec(self, tmp_path, monkeypatch):
        script = tmp_path / "test.jlink"
        script.write_text("connect\nhalt\nexit\n")

        monkeypatch.setattr(
            debug_jlink.policy, "check", lambda ctx: _fake_decision("ask")
        )
        monkeypatch.setattr(
            debug_jlink.subprocess, "Popen",
            lambda *a, **k: pytest.fail("ask 必须阻断，不能执行 JLink"),
        )

        r = debug_jlink.run_jlink_script(
            profile_path="/fake/profile.yaml", script_path=str(script),
        )

        assert r.status == Status.DENIED
        assert r.errors[0].type == "policy_denied"


class TestNoSilentUvprojxFallback:
    def test_missing_jlink_device_does_not_read_uvprojx(self, tmp_path, monkeypatch):
        """jlink_device 未配时，不能静默读 .uvprojx 的 <Device> 当 device 名。"""
        uvprojx = tmp_path / "proj.uvprojx"
        uvprojx.write_text("<Project><Device>STM32F103C8</Device></Project>")

        prof = _make_profile_mock(project_path=str(uvprojx))
        monkeypatch.setattr(debug_jlink, "load_profile", lambda p: prof)

        script = debug_jlink.get_default_script("/fake/profile.yaml")

        assert "device STM32F103C8" not in script, (
            "get_default_script 不应把 .uvprojx 的 <Device> 静默当 JLink device 名；"
            "实际 script:\n%s" % script
        )
        assert "si SWD" in script
        assert "connect" in script
        assert "halt" in script
        assert "exit" in script

    def test_explicit_jlink_device_still_used(self, tmp_path, monkeypatch):
        """保护性：显式配置 debug.jlink_device 时必须使用。"""
        prof = _make_profile_mock(jlink_device="Cortex-M0")
        monkeypatch.setattr(debug_jlink, "load_profile", lambda p: prof)

        script = debug_jlink.get_default_script("/fake/profile.yaml")

        assert "device Cortex-M0" in script, (
            "显式 jlink_device 必须被使用；实际 script:\n%s" % script
        )
