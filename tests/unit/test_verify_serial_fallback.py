"""T-5.32（小缺陷 S1）：verify 串口救场信息结构化。

与 P2-11 的 collect_evidence 同类：救场提示不得写进 verify_logs.txt，
应进 `verify.serial_fallback`。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import state
from aiflow.core.result import make_success
from aiflow.nodes import debug_crash_nodes


def test_verify_fallback_is_structured_not_in_log(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    state.init_db(db_path)
    tid = state.create_task(db_path, "mcu_debug_crash", "p").data["task_id"]

    import aiflow.tools.serial as serial_mod

    monkeypatch.setattr(
        serial_mod,
        "serial_read",
        lambda port, baudrate, timeout_sec: make_success(
            "serial_read", data={"text": ""}
        ),
    )
    monkeypatch.setattr(
        serial_mod,
        "sniff_serial_ports",
        lambda baudrate, timeout_sec: make_success(
            "sniff_serial_ports",
            data={"active_port": "/dev/ttyUSB_AUTO", "text": "clean boot log"},
        ),
    )

    delta = debug_crash_nodes.node_verify({
        "db_path": db_path,
        "task_id": tid,
        "params": {
            "profile": str(tmp_path / "profile.yaml"),
            "serial_port": "/dev/ttyUSB_TEST",
            "baudrate": 115200,
            "symptom": "UART 无输出",
        },
        "analyze": {},
    })

    verify = delta["verify"]
    assert verify["serial_fallback"] == {
        "configured_port": "/dev/ttyUSB_TEST",
        "active_port": "/dev/ttyUSB_AUTO",
        "reason": "configured port returned no data",
    }
    assert verify["service"] == "serial:/dev/ttyUSB_AUTO (auto-detected)"
    assert verify["ok"] is True

    log_text = Path(verify["log_path"]).read_text(encoding="utf-8")
    assert log_text == "clean boot log"
    assert "自动救场" not in log_text