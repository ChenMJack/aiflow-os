"""C2：MCP 工具按 cwd 自动解析 profile 的契约。

位置：tests/contract/test_mcp_auto_profile.py
依赖：pytest、aiflow.mcp_server、aiflow.core.profile、aiflow.core.result。
被依赖：无。

契约：
  - 显式 profile 永远优先，不触发 cwd 解析；
  - 省略 profile 时，执行类工具用 cwd 解析结果；解析不到返回清晰失败 + next_actions；
  - brief/doctor 在解析不到时保持 fallback（不强行失败）；
  - serial 只在缺 port 时用 profile.telemetry；
  - workflow(action=start) 在 params 缺 profile 时注入解析结果。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from aiflow import mcp_server
from aiflow.core import profile as profile_mod
from aiflow.core.result import make_success


def _patch_resolve(monkeypatch, result):
    calls: list[object] = []

    def fake(cwd=None):
        calls.append(cwd)
        return result

    monkeypatch.setattr(profile_mod, "resolve_profile_path", fake)
    return calls


def _ok(tool: str):
    return make_success(tool, data={})


def _tool_fn(name: str):
    """取 MCP 注册表中的工具函数。

    `mcp_server.run` 名称在模块末尾被“启动 server”函数覆盖，因此 run 工具
    必须从注册表取，不能直接 getattr(mcp_server, "run")。
    """
    return mcp_server.server._tool_manager._tools[name].fn


def test_build_auto_resolves_cwd_profile(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    seen: dict[str, object] = {}

    def fake_build(profile_path, **kwargs):
        seen["profile"] = profile_path
        return _ok("build")

    monkeypatch.setattr(mcp_server, "build_tool", fake_build)

    r = mcp_server.build()

    assert r["ok"] is True
    assert seen["profile"] == str(prof)


def test_explicit_profile_wins(monkeypatch):
    def boom(cwd=None):
        raise AssertionError("显式 profile 不应触发 cwd 解析")

    monkeypatch.setattr(profile_mod, "resolve_profile_path", boom)
    seen: dict[str, object] = {}

    def fake_build(profile_path, **kwargs):
        seen["profile"] = profile_path
        return _ok("build")

    monkeypatch.setattr(mcp_server, "build_tool", fake_build)

    r = mcp_server.build(profile="/explicit/profile.yaml")

    assert r["ok"] is True
    assert seen["profile"] == "/explicit/profile.yaml"


@pytest.mark.parametrize("call", [
    lambda: mcp_server.build(),
    lambda: _tool_fn("run")(),
    lambda: mcp_server.deploy(),
    lambda: mcp_server.logs("svc"),
    lambda: mcp_server.collect(),
    lambda: mcp_server.debug(),
])
def test_required_tools_fail_clearly_without_profile(monkeypatch, call):
    _patch_resolve(monkeypatch, None)

    r = call()

    assert r["ok"] is False
    assert "profile" in r["errors"][0]["message"]
    assert r["next_actions"]


def test_brief_auto_resolves_profile(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    seen: dict[str, object] = {}

    def fake_brief(**kwargs):
        seen.update(kwargs)
        return _ok("brief")

    monkeypatch.setattr(mcp_server, "brief_tool", fake_brief)

    r = mcp_server.brief()

    assert r["ok"] is True
    assert seen["profile_path"] == str(prof)


def test_brief_falls_back_without_profile(monkeypatch):
    _patch_resolve(monkeypatch, None)
    seen: dict[str, object] = {}

    def fake_brief(**kwargs):
        seen.update(kwargs)
        return _ok("brief")

    monkeypatch.setattr(mcp_server, "brief_tool", fake_brief)

    r = mcp_server.brief(project_dir="/some/project")

    assert r["ok"] is True
    assert seen["profile_path"] is None
    assert seen["project_dir"] == "/some/project"


def test_doctor_auto_resolves_profile(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    seen: dict[str, object] = {}

    def fake_doctor(profile, **kwargs):
        seen["profile"] = profile
        return _ok("doctor")

    monkeypatch.setattr(mcp_server, "run_doctor", fake_doctor)

    r = mcp_server.doctor()

    assert r["ok"] is True
    assert seen["profile"] == str(prof)


def test_serial_auto_resolves_telemetry(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    monkeypatch.setattr(
        mcp_server,
        "load_profile",
        lambda path: SimpleNamespace(
            telemetry=[{"type": "serial", "port": "COM9", "baudrate": 9600}]
        ),
    )
    seen: dict[str, object] = {}

    def fake_read(port, **kwargs):
        seen["port"] = port
        seen.update(kwargs)
        return _ok("serial")

    monkeypatch.setattr(mcp_server, "serial_read", fake_read)

    r = mcp_server.serial()

    assert r["ok"] is True
    assert seen["port"] == "COM9"
    assert seen["baudrate"] == 9600


def test_serial_without_profile_or_port_fails(monkeypatch):
    _patch_resolve(monkeypatch, None)

    r = mcp_server.serial()

    assert r["ok"] is False
    assert "port" in r["errors"][0]["message"]


@pytest.mark.parametrize("tool_name,attr,call", [
    ("run", "run_tool", lambda: _tool_fn("run")()),
    ("deploy", "deploy_tool", lambda: mcp_server.deploy()),
    ("logs", "service_logs_tool", lambda: mcp_server.logs("svc")),
    ("collect", "collect_tool", lambda: mcp_server.collect()),
])
def test_tools_pass_resolved_profile(monkeypatch, tmp_path, tool_name, attr, call):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    seen: dict[str, object] = {}

    def fake(profile_path, *args, **kwargs):
        seen["profile"] = profile_path
        return _ok(tool_name)

    monkeypatch.setattr(mcp_server, attr, fake)

    r = call()

    assert r["ok"] is True
    assert seen["profile"] == str(prof)


def test_debug_uses_resolved_profile(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    monkeypatch.setattr(
        mcp_server,
        "load_profile",
        lambda path: SimpleNamespace(debug_target={}, probe={}, root=str(tmp_path)),
    )
    seen: dict[str, object] = {}

    def fake_attach(profile_path, **kwargs):
        seen["profile"] = profile_path
        return _ok("debug")

    monkeypatch.setattr(mcp_server, "gdbserver_attach", fake_attach)

    r = mcp_server.debug()

    assert r["ok"] is True
    assert seen["profile"] == str(prof)


def test_workflow_start_injects_resolved_profile(monkeypatch, tmp_path):
    prof = tmp_path / "profile.yaml"
    _patch_resolve(monkeypatch, prof)
    seen: dict[str, object] = {}

    def fake_start(db, name, project, params, intent=None):
        seen["params"] = params
        return _ok("workflow")

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    r = mcp_server.workflow(
        action="start",
        mode="autonomous",
        name="auto",
        params={"symptom": "板子跑一会儿就卡住"},
    )

    assert r["ok"] is True
    assert seen["params"]["profile"] == str(prof)
    assert seen["params"]["symptom"] == "板子跑一会儿就卡住"


def test_workflow_start_keeps_explicit_profile(monkeypatch):
    def boom(cwd=None):
        raise AssertionError("params 已有 profile 时不应触发 cwd 解析")

    monkeypatch.setattr(profile_mod, "resolve_profile_path", boom)
    seen: dict[str, object] = {}

    def fake_start(db, name, project, params, intent=None):
        seen["params"] = params
        return _ok("workflow")

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    r = mcp_server.workflow(
        action="start",
        mode="autonomous",
        params={"symptom": "x", "profile": "/explicit/profile.yaml"},
    )

    assert r["ok"] is True
    assert seen["params"]["profile"] == "/explicit/profile.yaml"


def test_workflow_start_without_resolution_does_not_fabricate_profile(monkeypatch):
    _patch_resolve(monkeypatch, None)
    seen: dict[str, object] = {}

    def fake_start(db, name, project, params, intent=None):
        seen["params"] = params
        return _ok("workflow")

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    r = mcp_server.workflow(
        action="start",
        mode="autonomous",
        params={"symptom": "x"},
    )

    assert r["ok"] is True
    assert "profile" not in seen["params"]