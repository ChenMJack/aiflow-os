"""测试 collect_evidence 对 serial 配置的分流。"""
from pathlib import Path
import pytest
from aiflow.nodes import debug_crash_nodes
from aiflow.core import state
from aiflow.core.result import make_success


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


def test_collect_evidence_uses_serial_when_profile_configured(tmp_path, monkeypatch):
    # 1. 构造一个假的 profile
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

    # 2. mock 掉真正的 serial_read
    called = {}
    def fake_serial_read(port, baudrate, timeout_sec):
        called["port"] = port
        called["baudrate"] = baudrate
        return make_success("serial_read", data={"text": "hello mcu\nline 2"})

    monkeypatch.setattr(debug_crash_nodes, "serial_read", fake_serial_read)

    # 3. 创建任务并调用节点
    db_path = str(tmp_path / "test.db")
    state.init_db(db_path)
    tid = state.create_task(db_path, "mcu_debug_crash", "p").data["task_id"]
    st = {
        "db_path": db_path,
        "task_id": tid,
        "params": {"profile": str(profile_path)},
    }
    delta = debug_crash_nodes.node_collect_evidence(st)

    # 4. 验证
    assert called["port"] == "/dev/ttyUSB_TEST"
    assert called["baudrate"] == 115200
    assert delta["collect"]["service"] == "serial:/dev/ttyUSB_TEST"
    assert delta["collect"]["line_count"] == 2
    assert Path(delta["collect"]["log_path"]).exists()
