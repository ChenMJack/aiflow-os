"""JLink 自动调试能力。
位置：aiflow/tools/debug_jlink.py —— 自动执行 JLink Commander 脚本，抓取寄存器、内存和栈信息。
依赖：aiflow.core.profile、aiflow.core.policy、subprocess。
被依赖：aiflow/nodes/mcu_nodes.py。
"""
from __future__ import annotations
import os
import re
import shutil
import signal
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, Status, make_denied, make_success, make_failure

TOOL_NAME = "debug_jlink"

_DEFAULT_SCRIPT = "connect\nhalt\nregs\nexit\n"

_REG_PATTERNS = {
    "PC": re.compile(r"(?:R15\s*\(PC\)|\bPC\b)\s*=\s*(0x[0-9A-Fa-f]+)"),
    "LR": re.compile(r"(?:R14\s*\(LR\)|\bLR\b)\s*=\s*(0x[0-9A-Fa-f]+)"),
    "SP": re.compile(r"(?:R13\s*\(SP\)|\bSP\b)\s*=\s*(0x[0-9A-Fa-f]+)"),
}


def parse_jlink_regs(output: str) -> dict[str, str]:
    """从 JLink 输出中尽力提取 PC/LR/SP；失败返回空 dict。"""
    result: dict[str, str] = {}
    text = output or ""
    for name, rx in _REG_PATTERNS.items():
        m = rx.search(text)
        if m:
            result[name] = m.group(1)
    return result


def _read_device_from_uvprojx(uvprojx: Path) -> str | None:
    """从 Keil .uvprojx 提取 <Device> 标签内容。"""
    if not uvprojx.exists():
        return None
    raw = uvprojx.read_bytes()
    text = None
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        return None
    try:
        tree = ET.fromstring(text)
        for el in tree.iter("Device"):
            if el.text and el.text.strip():
                return el.text.strip()
    except Exception:
        pass
    return None


def get_default_script(profile_path: str) -> str:
    """返回 JLink Commander 脚本：优先读工程文件 Device 自动拼装。"""
    if not profile_path:
        return _DEFAULT_SCRIPT
    try:
        prof = load_profile(profile_path)
    except Exception:
        return _DEFAULT_SCRIPT
        
    raw_debug = prof.raw.get("debug") or {}
    custom = raw_debug.get("jlink_script")
    if isinstance(custom, str) and custom.strip():
        return custom

    # 优先使用用户在 profile 中显式指定的 jlink_device。
    # 如果没有指定，尝试从工程文件读取，但如果 JLink 不认，用户需在 init 时补填。
    # P1-13：不再静默从 .uvprojx 的 <Device> 读 device 名。
    # 理由：Keil 的 device 名 != JLink 能认的 device 名，且这是 Keil 专用知识。
    # 正确做法：用户在 profile.yaml 的 debug.jlink_device 显式配置。
    # 未配置时，JLink 会通过 SWD 自动扫内核（见下方 dev_line 空串分支）。
    device = raw_debug.get("jlink_device")

    dev_line = ""
    if device:
        dev_line = f"device {device.strip()}\n"

    si = raw_debug.get("interface", "SWD")
    speed = raw_debug.get("speed", 4000)
    # 如果没有 device，JLink 会自动通过 SWD 扫内核
    return f"{dev_line}si {si}\nspeed {speed}\nconnect\nhalt\nregs\nexit\n"


def _find_jlink_exe(profile) -> str | None:
    # 1. 优先从 profile 读取
    jlink_path = profile.raw.get("debug", {}).get("jlink_path")
    if jlink_path and Path(jlink_path).exists():
        return jlink_path
    
    # 2. 从 uv4_path 推导 (例如 .../Keil5/CORE/UV4/UV4.exe -> .../Keil5/CORE/ARM/Segger/JLink.exe)
    uv4_path = (profile.raw.get("build", {}).get("keil", {}) or {}).get("uv4_path")
    if uv4_path:
        sibling = Path(uv4_path).parent.parent / "ARM" / "Segger" / "JLink.exe"
        if sibling.exists():
            return str(sibling)

    # 3. 从 PATH 查找
    which_jlink = shutil.which("JLink.exe") or shutil.which("JLinkExe")
    if which_jlink:
        return which_jlink

    # 4. Windows 默认路径搜索
    common_paths = [
        r"C:\Program Files\SEGGER\JLink\JLink.exe",
        r"C:\Program Files (x86)\SEGGER\JLink\JLink.exe",
    ]
    for p in common_paths:
        if Path(p).exists():
            return p
            
    # 3. Linux 默认路径 (JLinkExe)
    linux_path = "/opt/SEGGER/JLink/JLinkExe"
    if Path(linux_path).exists():
        return linux_path
        
    return None

def _kill_process_tree(proc: subprocess.Popen) -> None:
    """超时后清理 JLink 及其派生子进程（P2-20）。

    POSIX：子进程以 start_new_session=True 启动，killpg 杀整个进程组；
    其他平台或 killpg 失败（进程已退出）时回退到 proc.kill()。
    """
    if hasattr(os, "killpg"):
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


def run_jlink_script(
    profile_path: str,
    script_path: str,
    timeout: int = 30
) -> ToolResult:
    t0 = time.monotonic()
    
    # 1) policy 检查
    ctx = policy.ActionContext(action="debug_jlink", command="JLink execute script")
    decision = policy.check(ctx)
    # W0：ask 与 deny 都必须阻断（与 ssh_run / deploy_ssh 一致）
    if decision.action in ("deny", "ask"):
        return make_denied(TOOL_NAME, message=decision.reason, policy_decision=decision)

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"Profile load failed: {e}"}])

    jlink_exe = _find_jlink_exe(prof)
    if not jlink_exe:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "env", "message": "JLink executable not found. Set debug.jlink_path in profile."}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    script_p = Path(script_path)
    if not script_p.exists():
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": f"Script not found: {script_path}"}])

    # 2) 执行 JLink Commander 脚本
    # 使用 -CommanderScript 和 -ExitOnError 保证它可以静默跑完退出
    cmd = [jlink_exe, "-CommanderScript", str(script_p.resolve()), "-ExitOnError", "1", "-NoGui", "1"]
    
    popen_kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "cwd": str(script_p.parent),
    }
    if os.name == "posix":
        # P2-20：独立进程组，超时可整组清理
        popen_kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except Exception as e:
        return make_failure(TOOL_NAME, errors=[{"type": "unknown", "message": f"Exec error: {e}"}])

    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_process_tree(proc)
        try:
            stdout, stderr = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "timeout", "message": f"JLink script timed out after {timeout}s"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except Exception as e:
        _kill_process_tree(proc)
        return make_failure(TOOL_NAME, errors=[{"type": "unknown", "message": f"Exec error: {e}"}])

    output = (stdout or "") + "\n" + (stderr or "")
    returncode = proc.returncode

    # P1-13：returncode 非零 = 失败。JLink 连不上 / 脚本错误时 returncode != 0，
    # 必须返回 failure，不能把"成功但无输出"当证据交给上层。
    if returncode != 0:
        err_summary = (stderr or stdout or "").strip()[:500]
        return make_failure(
            TOOL_NAME,
            status=Status.FAILED,
            exit_code=returncode,
            errors=[{
                "type": "exec_failed",
                "message": f"JLink exited with returncode {returncode}: {err_summary}",
            }],
            data={
                "exit_code": returncode,
                "output": output.strip(),
                "parsed": parse_jlink_regs(output),
            },
            policy_decision=decision,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    return make_success(
        TOOL_NAME,
        data={
            "exit_code": returncode,
            "output": output.strip(),
            "parsed": parse_jlink_regs(output),
        },
        policy_decision=decision,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
