"""W5-3 / P1-19：JLink 自动执行失败降级人工前，必须记录 warnings。"""
from __future__ import annotations

import pytest

from aiflow.core.result import make_failure, make_success
from aiflow.nodes.mcu_nodes import node_user_execute_script


def _state():
    return {
        "gates": {},
        "breakpoint_script": {
            "ok": True,
            "script": "connect\nhalt\nregs\nexit\n",
            "path": "/tmp/missing.jlink",
            "expected_observations": ["PC/LR/SP"],
        },
        "params": {"profile": "/tmp/profile.yaml"},
        "warnings": [],
    }


def test_auto_execute_failure_is_recorded_in_warnings(monkeypatch):
    import aiflow.tools.debug_jlink as dj

    monkeypatch.setattr(
        dj, "run_jlink_script",
        lambda *a, **k: make_failure(
            "debug_jlink",
            errors=[{"type": "env", "message": "JLink executable not found"}],
        ),
    )

    out = node_user_execute_script(_state())
    assert "_gate" in out, "失败后应降级到人工 gate"
    warnings = out.get("warnings") or []
    assert any("JLink executable not found" in w for w in warnings), warnings


def test_auto_execute_error_output_is_recorded_in_warnings(monkeypatch):
    import aiflow.tools.debug_jlink as dj

    monkeypatch.setattr(
        dj, "run_jlink_script",
        lambda *a, **k: make_success(
            "debug_jlink", data={"output": "Error: Cannot connect to target"},
        ),
    )

    out = node_user_execute_script(_state())
    assert "_gate" in out
    warnings = out.get("warnings") or []
    assert any("Error: Cannot connect" in w for w in warnings), warnings


def test_auto_execute_success_skips_gate_without_warnings(monkeypatch):
    import aiflow.tools.debug_jlink as dj

    monkeypatch.setattr(
        dj, "run_jlink_script",
        lambda *a, **k: make_success(
            "debug_jlink", data={"output": "PC = 0x1E90"},
        ),
    )

    out = node_user_execute_script(_state())
    assert out["user_execute_script"]["auto_executed"] is True
    assert not out.get("warnings")