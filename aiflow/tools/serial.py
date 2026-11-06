"""串口通信能力。
位置：aiflow/tools/serial.py —— 提供底层串口读取，供 MCU 链路采集日志。
依赖：pyserial。被依赖：nodes/debug_crash_nodes.py 中的 collect_evidence。
"""
from __future__ import annotations

import time
from aiflow.core.result import ToolResult, make_success, make_failure

try:
    import serial
except ImportError:
    serial = None


def serial_read(
    port: str,
    baudrate: int = 115200,
    timeout_sec: float = 5.0,
    max_bytes: int = 8192,
) -> ToolResult:
    """从指定串口读取数据。
    
    注意：这是一个阻塞调用，最多阻塞 timeout_sec 秒。
    """
    if serial is None:
        return make_failure(
            "serial_read",
            errors=[{"type": "env", "message": "pyserial not installed"}]
        )

    buf = bytearray()
    start = time.time()

    try:
        with serial.Serial(port, baudrate, timeout=0.1) as ser:
            while time.time() - start < timeout_sec and len(buf) < max_bytes:
                chunk = ser.read(ser.in_waiting or 1)
                if chunk:
                    buf.extend(chunk)
                else:
                    time.sleep(0.05)
    except Exception as e:
        return make_failure(
            "serial_read",
            errors=[{"type": "env", "message": f"serial read failed: {e}"}]
        )

    text = buf.decode("utf-8", errors="replace")
    return make_success(
        "serial_read",
        data={
            "port": port,
            "baudrate": baudrate,
            "bytes_read": len(buf),
            "text": text,
        },
    )
