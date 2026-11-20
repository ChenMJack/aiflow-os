"""P2-19：serial_read 用 reader thread + queue，让 timeout_sec 语义精确。

位置：tests/unit/test_serial_reader_thread.py。
依赖：aiflow.tools.serial.serial_read（pyserial 可被替换为 fake）。
契约：
  1) 底层 read 阻塞时，serial_read 仍在 timeout_sec 附近返回（不跟着 read 超时）；
  2) 数据由 reader thread 收进 queue，主线程按截止时间取；
  3) max_bytes 是精确上限；
  4) 打开串口失败返回 failure。
"""
from __future__ import annotations

import threading
import time
import types

import pytest

from aiflow.tools import serial as smod


class _SlowSerial:
    """read 每次阻塞 0.5s；close 立即唤醒。模拟慢驱动。"""

    def __init__(self, *args, **kwargs):
        self._closed = threading.Event()
        self.closed = False

    @property
    def in_waiting(self):
        return 1

    def read(self, n):
        self._closed.wait(0.5)
        return b""

    def close(self):
        self.closed = True
        self._closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _BufferSerial:
    def __init__(self, chunks):
        self._chunks = list(chunks)
        self._closed = threading.Event()
        self.closed = False

    @property
    def in_waiting(self):
        return len(self._chunks[0]) if self._chunks else 1

    def read(self, n):
        if self._chunks:
            chunk = self._chunks.pop(0)
            return chunk[:n]
        self._closed.wait(0.5)
        return b""

    def close(self):
        self.closed = True
        self._closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _EndlessSerial:
    def __init__(self, *args, **kwargs):
        self._closed = threading.Event()
        self.closed = False

    @property
    def in_waiting(self):
        return 8

    def read(self, n):
        time.sleep(0.001)
        return b"12345678"[:n]

    def close(self):
        self.closed = True
        self._closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def _install(monkeypatch, factory):
    monkeypatch.setattr(
        smod, "serial", types.SimpleNamespace(Serial=factory),
    )


def test_timeout_is_precise_when_read_blocks(monkeypatch):
    _install(monkeypatch, lambda *a, **k: _SlowSerial())
    t0 = time.monotonic()
    r = smod.serial_read("/dev/fake", timeout_sec=0.1)
    elapsed = time.monotonic() - t0

    assert r.ok, r.errors
    assert elapsed < 0.35, f"timeout_sec=0.1 却阻塞了 {elapsed:.3f}s（跟随 read 超时）"
    assert r.data.get("timed_out") is True
    assert r.data.get("elapsed_sec", 999) < 0.35


def test_reader_thread_collects_data_then_times_out(monkeypatch):
    _install(monkeypatch, lambda *a, **k: _BufferSerial([b"hello ", b"world"]))
    r = smod.serial_read("/dev/fake", timeout_sec=0.3, max_bytes=8192)

    assert r.ok, r.errors
    assert r.data["text"] == "hello world"
    assert r.data["bytes_read"] == 11
    assert r.data.get("timed_out") is True


def test_max_bytes_is_exact_cap(monkeypatch):
    _install(monkeypatch, lambda *a, **k: _EndlessSerial())
    r = smod.serial_read("/dev/fake", timeout_sec=1.0, max_bytes=10)

    assert r.ok, r.errors
    assert r.data["bytes_read"] <= 10
    assert len(r.data["text"].encode("utf-8")) <= 10
    assert r.data.get("truncated") is True


def test_serial_open_error_is_failure(monkeypatch):
    def _raise(*args, **kwargs):
        raise OSError("cannot open port")

    _install(monkeypatch, _raise)
    r = smod.serial_read("/dev/fake", timeout_sec=0.1)

    assert not r.ok
    assert "serial read failed" in r.errors[0].message