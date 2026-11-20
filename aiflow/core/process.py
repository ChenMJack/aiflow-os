"""跨平台进程探活。

位置：aiflow/core/process.py
被依赖：aiflow/daemon.py、aiflow/mcp_server.py。

**Windows 上不能用 `os.kill(pid, 0)` 探活**：它不是 POSIX 的"发 0 号信号"，
而是 `TerminateProcess`，会把目标进程（包括 pytest / MCP server 自己）杀掉。
Windows 必须走 `OpenProcess + GetExitCodeProcess`。所有新增探活代码只调用
`pid_alive()`，不要自己写 `os.kill`。
"""
from __future__ import annotations

import os


def pid_alive_windows(pid: int, kernel32=None) -> bool:
    """Windows 安全探活：OpenProcess + GetExitCodeProcess。"""
    import ctypes

    if kernel32 is None:
        kernel32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong(0)
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def pid_alive(pid: int) -> bool:
    if os.name == "nt":
        return pid_alive_windows(int(pid))
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True