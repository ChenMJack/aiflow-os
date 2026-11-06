"""Linux core dump 采集工具。
位置：aiflow/tools/core_dump.py —— VISION A 类（闪退/空指针/野指针）的高精度证据源。
依赖：aiflow.tools.ssh (ssh_run)。
被依赖：nodes/debug_crash_nodes.py 的 collect_evidence（params.collect_core_dump=True 时）。
"""
from __future__ import annotations

import re

from aiflow.core.result import ToolResult, make_success, make_failure
from aiflow.tools.ssh import ssh_run

# core_pattern 常见形式：/var/crash/core.%e.%p，或 core，或 |/usr/share/apport/apport ...
_CORE_PATTERN_RE = re.compile(r"^[0-9A-Za-z:._/%{}!@#+*?\- ]+$")


def core_dump_info(profile_path: str) -> ToolResult:
    """查板子的 core dump 配置 + 最近 core 文件路径（不复制文件）。"""
    # 1. ulimit -c
    r1 = ssh_run(profile_path, "ulimit -c")
    if not r1.ok:
        return r1
    ulimit_out = (r1.data.get("stdout", "") or "").strip()

    # 2. core_pattern
    r2 = ssh_run(profile_path, "cat /proc/sys/kernel/core_pattern")
    core_pattern = (r2.data.get("stdout", "") or "").strip() if r2.ok else ""

    # 3. 找最近的 core 文件（常见位置：cwd、/var/crash、/tmp）
    find_cmd = (
        "find /var/crash /tmp /root /home -maxdepth 3 "
        "-type f \\( -name 'core.*' -o -name 'core' \\) "
        "-printf '%T@ %p\\n' 2>/dev/null | sort -rn | head -5"
    )
    r3 = ssh_run(profile_path, find_cmd)
    candidates: list[dict] = []
    if r3.ok:
        for line in (r3.data.get("stdout", "") or "").splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2:
                try:
                    ts = float(parts[0])
                except ValueError:
                    ts = 0.0
                candidates.append({"mtime": ts, "path": parts[1]})

    ulimit_disabled = ulimit_out == "0"
    return make_success(
        "core_dump_info",
        data={
            "ulimit_c": ulimit_out,
            "core_pattern": core_pattern,
            "core_dump_disabled": ulimit_disabled,
            "candidates": candidates,
            "candidate_count": len(candidates),
        },
        policy_decision=r1.policy_decision,
    )


def core_dump_backtrace(profile_path: str, core_path: str) -> ToolResult:
    """对指定 core 文件提取 backtrace。

    优先 gdb（需要可执行文件路径 → 从 profile.build 推断），
    回退 readelf（不需要可执行文件，能看崩溃信号和 fault address）。
    """
    # 防注入：core_path 只允许常规路径字符
    if not _CORE_PATTERN_RE.match(core_path):
        return make_failure(
            "core_dump_backtrace",
            errors=[{"type": "env", "message": f"invalid core_path: {core_path!r}"}],
        )

    # 1. 尝试 gdb（如果有可执行文件）
    from aiflow.core.profile import load_profile
    try:
        prof = load_profile(profile_path)
        exe = (prof.raw or {}).get("project", {}).get("executable", "")
    except Exception:
        exe = ""

    if exe:
        gdb_cmd = f'gdb -batch -ex "bt" -ex "info registers" -ex "quit" {exe} {core_path} 2>&1 | head -200'
        rg = ssh_run(profile_path, gdb_cmd)
        if rg.ok and "No such file" not in (rg.data.get("stdout", "") or ""):
            return make_success(
                "core_dump_backtrace",
                data={
                    "core_path": core_path,
                    "method": "gdb",
                    "backtrace": rg.data.get("stdout", ""),
                },
                policy_decision=rg.policy_decision,
            )

    # 2. 回退 readelf（看 NT_PRSTATUS 里的信号和 PC）
    re_cmd = f"readelf -n {core_path} 2>&1 | head -120"
    rr = ssh_run(profile_path, re_cmd)
    if not rr.ok:
        return rr

    return make_success(
        "core_dump_backtrace",
        data={
            "core_path": core_path,
            "method": "readelf",
            "backtrace": rr.data.get("stdout", ""),
        },
        policy_decision=rr.policy_decision,
    )
