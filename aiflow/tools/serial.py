"""串口通信能力。
位置：aiflow/tools/serial.py —— 提供底层串口读取，供 MCU 链路采集日志。
依赖：pyserial。被依赖：nodes/debug_crash_nodes.py 中的 collect_evidence。
"""
from __future__ import annotations

import queue
import threading
import time
from serial.tools import list_ports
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
    """从指定串口读取数据，主线程最多等待 timeout_sec 秒（P2-19）。

    实现：独立 reader 线程把串口数据放进 queue.Queue，主线程按截止时间取，
    不再让底层 read 的阻塞时间拖长 timeout_sec；关闭串口可唤醒阻塞的 read。
    """
    if serial is None:
        return make_failure(
            "serial_read",
            errors=[{"type": "env", "message": "pyserial not installed"}]
        )

    try:
        ser = serial.Serial(port, baudrate, timeout=0.1)
    except Exception as e:
        return make_failure(
            "serial_read",
            errors=[{"type": "env", "message": f"serial read failed: {e}"}]
        )

    chunks: queue.Queue = queue.Queue()
    stop = threading.Event()
    read_errors: list[str] = []

    def _reader() -> None:
        try:
            while not stop.is_set():
                chunk = ser.read(ser.in_waiting or 1)
                if chunk:
                    chunks.put(chunk)
        except Exception as e:
            if not stop.is_set():
                read_errors.append(str(e))
        finally:
            chunks.put(None)

    start = time.monotonic()
    deadline = start + max(0.0, timeout_sec)
    reader = threading.Thread(target=_reader, name="serial-reader", daemon=True)
    reader.start()

    buf = bytearray()
    timed_out = False
    try:
        while len(buf) < max_bytes:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            try:
                item = chunks.get(timeout=remaining)
            except queue.Empty:
                timed_out = True
                break
            if item is None:
                break
            buf.extend(item)
    finally:
        stop.set()
        try:
            ser.close()
        except Exception as e:
            read_errors.append(str(e))
        reader.join(timeout=1.0)

    truncated = len(buf) >= max_bytes
    if truncated:
        buf = buf[:max_bytes]

    if read_errors and not buf:
        return make_failure(
            "serial_read",
            errors=[{"type": "env", "message": f"serial read failed: {read_errors[0]}"}]
        )

    text = buf.decode("utf-8", errors="replace")
    return make_success(
        "serial_read",
        data={
            "port": port,
            "baudrate": baudrate,
            "bytes_read": len(buf),
            "text": text,
            "elapsed_sec": round(time.monotonic() - start, 3),
            "timed_out": timed_out,
            "truncated": truncated,
        },
        warnings=[f"reader thread: {e}" for e in read_errors] or None,
    )


def list_serial_ports() -> list[str]:
    """返回本机所有可用的串口名，如 ['COM1', 'COM3', '/dev/ttyUSB0']。"""
    if serial is None:
        return []
    return [p.device for p in list_ports.comports()]


def sniff_serial_ports(
    baudrate: int = 115200,
    timeout_sec: float = 1.0,
) -> ToolResult:
    """盲扫本机所有串口，找出有数据输出的那一个。
    返回结构包含：有数据的端口列表、端口名、读取到的数据片段。
    """
    if serial is None:
        return make_failure("sniff_serial_ports", errors=[{"type": "env", "message": "pyserial not installed"}])

    ports = list_serial_ports()
    if not ports:
        return make_success("sniff_serial_ports", data={"ports": [], "active_port": None, "text": "", "reason": "no ports found"})

    active_port = None
    active_text = ""
    details = []

    for port in ports:
        try:
            with serial.Serial(port, baudrate, timeout=0.1) as ser:
                # 清空可能的历史缓冲区
                ser.reset_input_buffer()
                buf = bytearray()
                deadline = time.monotonic() + max(0.0, timeout_sec)
                while time.monotonic() < deadline and len(buf) < 1024:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    # 单次 read 的阻塞时间不得超过剩余预算（P2-19 同类问题）
                    ser.timeout = min(0.1, remaining)
                    chunk = ser.read(ser.in_waiting or 1)
                    if chunk:
                        buf.extend(chunk)
                    else:
                        pause = min(0.05, max(0.0, deadline - time.monotonic()))
                        if pause > 0:
                            time.sleep(pause)
                
                if len(buf) > 0:
                    text = buf.decode("utf-8", errors="replace")
                    details.append({"port": port, "bytes": len(buf), "text_preview": text[:50]})
                    if not active_port:
                        active_port = port
                        active_text = text
        except Exception:
            pass

    return make_success(
        "sniff_serial_ports",
        data={
            "ports": ports,
            "active_port": active_port,
            "text": active_text,
            "details": details
        },
    )
