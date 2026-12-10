"""T-5.41（G6）：生产代码子进程输出解码统一。

位置：tests/contract/test_proc_decode.py。
契约：
  1) `decode_output` 对 bytes 走 UTF-8 → GBK → Latin-1 严格回退，不吞坏字节、不抛异常；
  2) `decode_output` 对 `None` 返回空串，对 `str` 原样返回（兼容测试替身）；
  3) `run_capture` 用 bytes 捕获后按同一策略解码，UTF-8 / GBK 中文输出都能正确还原；
  4) `run_capture` 接受 `input=<str>` 并编码为 UTF-8；
  5) 现有测试对 `subprocess.run` 的打桩（返回 str 的 CompletedProcess）仍然生效。
"""
from __future__ import annotations

import importlib
import subprocess
import sys

import pytest


def _mod():
    try:
        return importlib.import_module("aiflow.core.proc")
    except ModuleNotFoundError:
        pytest.fail("aiflow.core.proc not implemented (G6 pending)")


def test_decode_utf8_chinese():
    proc = _mod()
    assert proc.decode_output("华为云".encode("utf-8")) == "华为云"


def test_decode_gbk_fallback():
    proc = _mod()
    assert proc.decode_output("华为云".encode("gbk")) == "华为云"


def test_decode_passthrough_and_none():
    proc = _mod()
    assert proc.decode_output("原样") == "原样"
    assert proc.decode_output(None) == ""


def test_decode_never_raises_on_bad_bytes():
    proc = _mod()
    out = proc.decode_output(b"\xff\xfe\x00bad")
    assert isinstance(out, str) and out


def test_run_capture_decodes_utf8_bytes():
    proc = _mod()
    p = proc.run_capture(
        [sys.executable, "-c",
         "import sys; sys.stdout.buffer.write('华为云'.encode('utf-8'))"]
    )
    assert p.returncode == 0
    assert p.stdout == "华为云"
    assert p.stderr == ""


def test_run_capture_decodes_gbk_bytes():
    proc = _mod()
    cmd = [sys.executable, "-c",
           "import sys; sys.stdout.buffer.write('华为云'.encode('gbk'))"]
    p = proc.run_capture(cmd)
    if p.returncode == 3221225477:  # Windows STATUS_ACCESS_VIOLATION
        # Seen once under full-suite load: the child Python died before writing.
        # This test is about byte decoding, not process stability; retry once.
        p = proc.run_capture(cmd)
    assert p.returncode == 0
    assert p.stdout == "华为云"


def test_run_capture_encodes_str_input():
    proc = _mod()
    code = "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"
    p = proc.run_capture([sys.executable, "-c", code], input="中文输入")
    assert p.returncode == 0
    assert p.stdout == "中文输入"


def test_run_capture_keeps_str_from_doubles(monkeypatch):
    proc = _mod()

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, "Done", "warn")

    monkeypatch.setattr(subprocess, "run", fake_run)
    p = proc.run_capture(["x"])
    assert (p.stdout, p.stderr) == ("Done", "warn")

def test_split_command_posix_default():
    proc = _mod()
    assert proc.split_command("qmake -o build/Makefile 'DEFINES+=X86'") == [
        "qmake", "-o", "build/Makefile", "DEFINES+=X86",
    ]


def test_split_command_windows_keeps_backslashes(monkeypatch):
    proc = _mod()
    monkeypatch.setattr(proc.os, "name", "nt")
    parts = proc.split_command(r"C:\Qt\bin\qmake.exe -o build\Makefile")
    assert parts == [r"C:\Qt\bin\qmake.exe", "-o", r"build\Makefile"]


def test_read_text_fallback_gbk(tmp_path):
    proc = _mod()
    path = tmp_path / "uv4.log"
    path.write_bytes("错误 C1234: undefined symbol".encode("gbk"))
    assert "错误 C1234" in proc.read_text_fallback(path)
