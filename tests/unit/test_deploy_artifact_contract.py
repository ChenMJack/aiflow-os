"""P2-4：DeployAdapter 的 artifact 参数语义统一契约。

位置：tests/unit/test_deploy_artifact_contract.py —— 验证支持 artifact 的
adapter 接收覆盖；不支持的 adapter 明确失败而非静默忽略；MCP deploy 暴露并透传。
依赖：pytest、inspect、types、mcp_server、deploy_keil、deploy_platformio。
"""
from __future__ import annotations

import inspect
import types

from aiflow import mcp_server
from aiflow.core.result import Status, make_success
from aiflow.tools.deploy_jlink import JLinkFlashAdapter
from aiflow.tools.deploy_keil import KeilDeployAdapter
from aiflow.tools.deploy_platformio import PlatformIODeployAdapter


def test_artifact_supported_flags_are_declared():
    assert getattr(JLinkFlashAdapter, "artifact_supported", True) is True
    assert getattr(KeilDeployAdapter, "artifact_supported", True) is False
    assert getattr(PlatformIODeployAdapter, "artifact_supported", True) is False


def test_keil_rejects_explicit_artifact_override():
    profile = types.SimpleNamespace(raw={}, build=None, deploy=None)
    r = KeilDeployAdapter().deploy(profile, rebuild=False, artifact="/tmp/app.axf")
    assert r.status is Status.FAILED
    assert "does not support artifact override" in r.errors[0].message


def test_platformio_rejects_explicit_artifact_override():
    profile = types.SimpleNamespace(
        raw={},
        build=types.SimpleNamespace(exe=""),
        deploy=None,
    )
    r = PlatformIODeployAdapter().deploy(
        profile, rebuild=False, artifact="/tmp/firmware.bin"
    )
    assert r.status is Status.FAILED
    assert "does not support artifact override" in r.errors[0].message


def test_mcp_deploy_exposes_and_forwards_artifact(monkeypatch):
    assert "artifact" in inspect.signature(mcp_server.deploy).parameters
    seen: dict = {}

    def fake_deploy(profile, *, rebuild=True, timeout=600, artifact=None):
        seen["artifact"] = artifact
        return make_success("deploy")

    monkeypatch.setattr(mcp_server, "deploy_tool", fake_deploy)
    d = mcp_server.deploy(profile="p", artifact="/tmp/app.bin")
    assert d["ok"] is True
    assert seen["artifact"] == "/tmp/app.bin"