"""子进程输出解码：UTF-8 优先，失败回退 GBK / Latin-1。

位置：aiflow/core/proc.py —— 生产代码统一解码策略，避免依赖平台默认编码。
依赖：subprocess。被依赖：core/host、tools/*、doctor/checks、nodes/qt_debug_nodes。
契约：见 tests/contract/test_proc_decode.py（T-5.41）。

为什么不用 `text=True, encoding="utf-8"`：中文 Windows 上 Keil/UV4/IAR 等工具
输出 GBK，硬解 UTF-8 会把日志打成乱码；反过来用平台默认编码，Git Bash / Linux
工具的 UTF-8 输出会在 GBK 环境抛 UnicodeDecodeError。字节捕获 + 严格回退两者都保。
"""
from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

_ENCODINGS = ("utf-8", "gbk", "latin-1")
_READ_ENCODINGS = ("utf-8-sig", "utf-8", "gbk", "latin-1")


def decode_output(data: bytes | str | None) -> str:
    """把子进程输出解成文本：bytes 按 UTF-8 → GBK → Latin-1 严格回退。

    - `None` → 空串；
    - `str` 原样返回（测试替身可能直接给 str）；
    - Latin-1 是单字节映射，作为最终兜底，永不抛异常。
    """
    if data is None:
        return ""
    if isinstance(data, str):
        return data
    for enc in _ENCODINGS:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def split_command(command: str) -> list[str]:
    """按平台语义拆分命令：POSIX 用 shlex，Windows 保留反斜杠路径。"""
    return shlex.split(command, posix=(os.name != "nt"))


def read_text_fallback(path: str | Path) -> str:
    """读取文本文件，按 UTF-8 → GBK → Latin-1 回退（工具日志常用 GBK）。"""
    data = Path(path).read_bytes()
    for enc in _READ_ENCODINGS:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace")


def run_capture(cmd, **kwargs) -> subprocess.CompletedProcess:
    """`subprocess.run` 的薄封装：bytes 捕获，输出替换为已解码文本。

    保留 `subprocess.run` 的其余关键字（timeout/cwd/env/shell/input/start_new_session…）。
    `input=<str>` 会编码为 UTF-8 字节；调用方不应再传 `text`/`encoding`/`errors`。
    """
    kwargs.pop("text", None)
    kwargs.pop("encoding", None)
    kwargs.pop("errors", None)
    stdin_text = kwargs.get("input")
    if isinstance(stdin_text, str):
        kwargs["input"] = stdin_text.encode("utf-8")
    kwargs.setdefault("capture_output", True)
    proc = subprocess.run(cmd, **kwargs)
    proc.stdout = decode_output(proc.stdout)
    proc.stderr = decode_output(proc.stderr)
    return proc