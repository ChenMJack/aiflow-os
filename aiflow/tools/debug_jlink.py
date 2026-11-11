"""JLink 自动调试能力。
位置：aiflow/tools/debug_jlink.py —— 自动执行 JLink Commander 脚本，抓取寄存器、内存和栈信息。
依赖：aiflow.core.profile、aiflow.core.policy、subprocess。
被依赖：aiflow/nodes/mcu_nodes.py。
"""
from __future__ import annotations
import os
import re
import subprocess
import time
from pathlib import Path
from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_success, make_failure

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


def get_default_script(profile_path: str) -> str:
    """返回 JLink Commander 脚本：profile.debug.jlink_script 优先，否则默认 connect/halt/regs/exit。"""
    if profile_path:
        try:
            prof = load_profile(profile_path)
            custom = (prof.raw.get("debug") or {}).get("jlink_script")
            if isinstance(custom, str) and custom.strip():
                return custom
        except Exception:
            pass
    return _DEFAULT_SCRIPT


def _find_jlink_exe(profile) -> str | None:
    # 1. 优先从 profile 读取
    jlink_path = profile.raw.get("debug", {}).get("jlink_path")
    if jlink_path and Path(jlink_path).exists():
        return jlink_path
    
    # 2. Windows 默认路径搜索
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

def run_jlink_script(
    profile_path: str,
    script_path: str,
    timeout: int = 30
) -> ToolResult:
    t0 = time.monotonic()
    
    # 1) policy 检查
    ctx = policy.ActionContext(action="debug_jlink", command="JLink execute script")
    decision = policy.check(ctx)
    if decision.action == "deny":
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
    cmd = [jlink_exe, "-CommanderScript", str(script_p.resolve()), "-ExitOnError", "1"]
    
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(script_p.parent),
        )
    except subprocess.TimeoutExpired:
        return make_failure(
            TOOL_NAME,
            errors=[{"type": "timeout", "message": f"JLink script timed out after {timeout}s"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except Exception as e:
        return make_failure(TOOL_NAME, errors=[{"type": "unknown", "message": f"Exec error: {e}"}])

    output = p.stdout + "\n" + p.stderr
    
    return make_success(
        TOOL_NAME,
        data={
            "exit_code": p.returncode,
            "output": output.strip(),
            "parsed": parse_jlink_regs(output),
        },
        policy_decision=decision,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
