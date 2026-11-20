"""T-5.27（P2-11）：collect_evidence 的串口自动救场信息进结构化字段。

结论 AO：`[Aiflow 自动救场: ...]` 被拼进 `logs_text`，污染
`service_logs.txt` 和后续 LLM 输入。救场事实应写入
`collect.serial_fallback`，硬件日志保持原样。
"""
from pathlib import Path

import pytest

from aiflow.core import state
from aiflow.core.result import make_success
from aiflow.nodes import debug_crash_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


def _profile(tmp_path: Path) -> Path:
    profile_path = tmp_path / "profile.yaml"
    profile_path.write_text("""
version: 1
project:
  name: t
  type: mcu-keil
  root: .
telemetry:
  - type: serial
    port: /dev/ttyUSB_TEST
    baudrate: 115200
""", encoding="utf-8")
    return profile_path


def _run_collect(db_path: str, profile_path: Path) -> dict:
    tid = state.create_task(db_path, "mcu_debug_crash", "p").data["task_id"]
    return debug_crash_nodes.node_collect_evidence({
        "db_path": db_path,
        "task_id": tid,
        "params": {"profile": str(profile_path)},
    })


def test_fallback_writes_structured_field_not_log_text(db, tmp_path, monkeypatch):
    profile_path = _profile(tmp_path)

    monkeypatch.setattr(
        debug_crash_nodes,
        "serial_read",
        lambda port, baudrate, timeout_sec: make_success(
            "serial_read", data={"text": ""}
        ),
    )

    import aiflow.tools.serial as serial_mod

    monkeypatch.setattr(
        serial_mod,
        "sniff_serial_ports",
        lambda baudrate, timeout_sec: make_success(
            "sniff_serial_ports",
            data={"active_port": "/dev/ttyUSB_AUTO", "text": "auto log line"},
        ),
    )

    delta = _run_collect(db, profile_path)

    collect = delta["collect"]
    assert collect["service"] == "serial:/dev/ttyUSB_AUTO (auto-detected)"
    assert collect["serial_fallback"] == {
        "configured_port": "/dev/ttyUSB_TEST",
        "active_port": "/dev/ttyUSB_AUTO",
        "reason": "configured port returned no data",
    }

    log_text = Path(collect["log_path"]).read_text(encoding="utf-8")
    assert log_text == "auto log line"
    assert "自动救场" not in log_text


def test_no_fallback_field_without_auto_switch(db, tmp_path, monkeypatch):
    profile_path = _profile(tmp_path)

    monkeypatch.setattr(
        debug_crash_nodes,
        "serial_read",
        lambda port, baudrate, timeout_sec: make_success(
            "serial_read", data={"text": "configured port log"}
        ),
    )

    delta = _run_collect(db, profile_path)

    assert delta["collect"]["serial_fallback"] is None
    assert (
        Path(delta["collect"]["log_path"]).read_text(encoding="utf-8")
        == "configured port log"
    )