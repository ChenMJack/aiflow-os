"""证据采集选择器：按项目类型/症状/日志状态返回证据请求列表。
位置：aiflow/core/evidence.py —— 阶段 15 证据矩阵的规则核心。
依赖：仅标准库。被依赖：nodes/debug_crash_nodes.py（第二批接入）。
设计原则：纯规则、0 token、不读 profile、不调工具，只决定“该采什么”。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class EvidenceRequest:
    """一条证据采集请求。priority 越小越优先。"""
    source: str
    reason: str
    priority: int = 0
    timeout: int = 20
    requires_context: list[str] = field(default_factory=list)
    optional: bool = True


_FAST_TRACK_KW = (
    "编译报错", "语法错误", "syntax error", "compile error",
    "error c", "error:", "undefined reference", "cannot find",
)
_MCU_DEAD_KW = (
    "死机", "卡死", "hardfault", "hard fault", "不动", "挂住",
    "无响应", "死循环", "跑飞",
)
_LINUX_CRASH_KW = (
    "闪退", "段错误", "segfault", "segmentation fault", "core dumped",
    "崩溃", "crash", "sigsegv", "sigabrt",
)
_LINUX_HANG_KW = (
    "卡死", "无响应", "挂起", "hang", "deadlock", "死锁", "不响应",
)
_PHYSICAL_KW = (
    "波形", "示波器", "万用表", "逻辑分析仪", "电压", "电流",
    "不通", "读数", "时序", "毛刺",
)


def _hit(text: str, keywords: tuple[str, ...]) -> bool:
    low = (text or "").lower()
    return any(k.lower() in low for k in keywords)


def select_evidence(
    project_type: str,
    symptom: str,
    log_text: str,
    params: dict[str, Any] | None = None,
) -> list[EvidenceRequest]:
    """返回按 priority 排序、去重后的证据请求列表；空列表 = Fast Track 不采调试器。"""
    params = params or {}
    ptype = (project_type or "").strip()
    sym = symptom or ""
    log_empty = not (log_text or "").strip()

    if _hit(sym, _FAST_TRACK_KW):
        return []

    out: list[EvidenceRequest] = []

    if ptype.startswith("mcu-"):
        if log_empty or _hit(sym, _MCU_DEAD_KW):
            out.append(EvidenceRequest(
                source="jlink",
                reason="MCU 日志为空或症状为死机/卡死，抓寄存器与栈现场",
                priority=0,
                timeout=20,
                requires_context=["chip_model"],
                optional=True,
            ))
        if params.get("serial_port"):
            out.append(EvidenceRequest(
                source="serial_tail",
                reason="补充串口最后输出，判断是否有启动打印",
                priority=1,
                timeout=5,
                optional=True,
            ))

    elif ptype.startswith(("linux-", "qt-")):
        if _hit(sym, _LINUX_CRASH_KW):
            out.append(EvidenceRequest(
                source="core_dump",
                reason="Linux 进程崩溃，优先抓 core dump 与栈回溯",
                priority=0,
                timeout=30,
                optional=True,
            ))
            out.append(EvidenceRequest(
                source="journalctl",
                reason="服务日志/系统日志，定位崩溃前后上下文",
                priority=1,
                timeout=20,
                requires_context=["service_name"],
                optional=True,
            ))
            out.append(EvidenceRequest(
                source="gdb",
                reason="若进程尚存，attach 抓全线程栈",
                priority=2,
                timeout=20,
                requires_context=["process_name"],
                optional=True,
            ))
        elif _hit(sym, _LINUX_HANG_KW):
            out.append(EvidenceRequest(
                source="gdb",
                reason="进程无响应/卡死，attach 抓全线程栈查死锁",
                priority=0,
                timeout=20,
                requires_context=["process_name"],
                optional=True,
            ))
            out.append(EvidenceRequest(
                source="journalctl",
                reason="补充服务日志尾部",
                priority=1,
                timeout=20,
                requires_context=["service_name"],
                optional=True,
            ))

    if _hit(sym, _PHYSICAL_KW) or params.get("collect_physical"):
        out.append(EvidenceRequest(
            source="vision",
            reason="症状涉及物理量/仪器读数，需用户提供图片",
            priority=5,
            optional=True,
        ))

    seen: set[str] = set()
    uniq: list[EvidenceRequest] = []
    for req in sorted(out, key=lambda r: r.priority):
        if req.source in seen:
            continue
        seen.add(req.source)
        uniq.append(req)
    return uniq
