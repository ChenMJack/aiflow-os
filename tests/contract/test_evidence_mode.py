"""W5-2 契约：MCP 默认 evidence 模式，autonomous 必须显式。

位置：tests/contract/test_evidence_mode.py
契约：
  1) `workflow(action="start")` 默认 evidence，不调用 runner/内部 DS；
  2) `workflow(action="start", mode="autonomous")` 才启动工作流；
  3) 其他 MCP 高层工具（brief/serial）不触碰 runner。
"""
from __future__ import annotations

import inspect

import pytest

from aiflow import mcp_server
from aiflow.core.result import make_success


def test_workflow_has_mode_parameter():
    params = inspect.signature(mcp_server.workflow).parameters
    if "mode" not in params:
        pytest.fail("MCP workflow 缺少 mode 参数（W5-2 待修）")


def test_workflow_start_defaults_to_evidence(tmp_path, monkeypatch):
    called = {"n": 0}

    def fake_start(*args, **kwargs):
        called["n"] += 1
        return make_success("start_workflow", data={"task_id": "t1"})

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    r = mcp_server.workflow(
        "start", name="mcu_debug_crash", db=str(tmp_path / "a.db"),
    )
    assert r["ok"] is False
    assert "evidence" in r["errors"][0]["message"].lower()
    assert called["n"] == 0, "默认 evidence 模式不得调用 runner.start_workflow"


def test_workflow_start_autonomous_calls_runner(tmp_path, monkeypatch):
    if "mode" not in inspect.signature(mcp_server.workflow).parameters:
        pytest.fail("MCP workflow 缺少 mode 参数（W5-2 待修）")

    called = {"n": 0}

    def fake_start(*args, **kwargs):
        called["n"] += 1
        return make_success("start_workflow", data={"task_id": "t1", "status": "running"})

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    r = mcp_server.workflow(
        "start", name="mcu_debug_crash", mode="autonomous",
        db=str(tmp_path / "a.db"),
    )
    assert r["ok"] is True
    assert called["n"] == 1


def test_evidence_tools_do_not_touch_runner(tmp_path, monkeypatch):
    called = {"n": 0}

    def fake_start(*args, **kwargs):
        called["n"] += 1
        return make_success("start_workflow", data={"task_id": "t1"})

    monkeypatch.setattr(mcp_server.runner, "start_workflow", fake_start)

    brief = mcp_server.brief(project_dir=str(tmp_path))
    serial = mcp_server.serial(list_ports=True)

    assert brief["ok"] is True
    assert serial["ok"] is True
    assert called["n"] == 0