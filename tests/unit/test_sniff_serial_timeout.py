"""T-5.34（小缺陷 S3）：sniff_serial_ports 的单次 read 不拖长 timeout。

P2-19 只修了 serial_read；sniff 仍是固定 timeout=0.1 的轮询，短超时
（如 0.02s）会被单次 read 拖长。修复：按单调 deadline 设置每次 read 的
timeout，使其不超过剩余时间。
"""
from __future__ import annotations

import time
from types import SimpleNamespace

from aiflow.tools import serial as serial_mod


class _FakeSerial:
    instances: list["_FakeSerial"] = []

    def __init__(self, port, baudrate, timeout=0.1):
        self.port = port
        self.timeout = timeout
        self.in_waiting = 0
        self.read_timeouts: list[float] = []
        self._reads = 0
        _FakeSerial.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def reset_input_buffer(self):
        pass

    def read(self, n):
        self.read_timeouts.append(self.timeout)
        time.sleep(min(max(self.timeout, 0.0), 0.005))
        self._reads += 1
        if self._reads == 1:
            return b"hello"
        return b""


def test_read_timeout_never_exceeds_remaining(monkeypatch):
    _FakeSerial.instances = []
    monkeypatch.setattr(
        serial_mod, "serial", SimpleNamespace(Serial=_FakeSerial)
    )
    monkeypatch.setattr(serial_mod, "list_serial_ports", lambda: ["/dev/ttyA"])

    timeout = 0.02
    r = serial_mod.sniff_serial_ports(baudrate=115200, timeout_sec=timeout)

    assert r.ok, r.to_dict()
    assert _FakeSerial.instances
    timeouts = _FakeSerial.instances[0].read_timeouts
    assert timeouts
    assert max(timeouts) <= timeout + 1e-6


def test_sniff_still_returns_active_port_and_text(monkeypatch):
    _FakeSerial.instances = []
    monkeypatch.setattr(
        serial_mod, "serial", SimpleNamespace(Serial=_FakeSerial)
    )
    monkeypatch.setattr(serial_mod, "list_serial_ports", lambda: ["/dev/ttyA"])

    r = serial_mod.sniff_serial_ports(baudrate=115200, timeout_sec=0.02)

    assert r.ok
    assert r.data["active_port"] == "/dev/ttyA"
    assert r.data["text"] == "hello"
    assert r.data["details"][0]["bytes"] == 5