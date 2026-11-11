"""证据采集选择器：按项目类型/症状/日志状态返回证据请求列表。
位置：aiflow/core/evidence.py —— 阶段 16 语义调度的过渡方案。
依赖：pyyaml。被依赖：nodes/debug_crash_nodes.py。
设计原则：不再硬编码任何行业词汇，全部从 skills/symptom_keywords/ 动态加载。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml


@dataclass
class EvidenceRequest:
    """一条证据采集请求。priority 越小越优先。"""
    source: str
    reason: str
    priority: int = 0
    timeout: int = 20
    requires_context: list[str] = field(default_factory=list)
    optional: bool = True


# 全局词典缓存
_KW_CACHE: dict[str, tuple[str, ...]] = {}


def _load_keywords() -> dict[str, tuple[str, ...]]:
    """从配置文件中加载词表。"""
    if _KW_CACHE:
        return _KW_CACHE
        
    # 向上找 skills 目录
    current = Path(__file__).resolve().parent
    root = None
    for _ in range(4):
        if (current / "skills").exists():
            root = current
            break
        current = current.parent
        
    if root is None:
        root = current

    yaml_path = root / "skills" / "symptom_keywords" / "default.yaml"
    if not yaml_path.exists():
        # 如果没有配置文件，返回空，依靠 LLM 兜底
        return {}

    try:
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        for k, v in data.items():
            if isinstance(v, list):
                _KW_CACHE[k] = tuple(str(item) for item in v)
    except Exception:
        pass # 加载失败静默降级
        
    return _KW_CACHE


def _hit(text: str, category: str) -> bool:
    """检查 text 是否命中指定类别的词表。"""
    kws = _load_keywords().get(category, ())
    low = (text or "").lower()
    return any(k.lower() in low for k in kws)


def select_evidence(
    project_type: str,
    symptom: str,
    log_text: str,
    params: dict[str, Any] | None = None,
    semantic_tags: list[str] | None = None,
) -> list[EvidenceRequest]:
    """返回按 priority 排序、去重后的证据请求列表；空列表 = Fast Track 不采调试器。"""
    params = params or {}
    ptype = (project_type or "").strip()
    sym = symptom or ""
    log_empty = len((log_text or "").strip()) < 10
    tags = set(semantic_tags or [])

    # 优先使用 LLM 标签，如果没有标签才走词表兜底
    def check(cond_tag: str, cond_kw: str) -> bool:
        if tags:
            return cond_tag in tags
        return _hit(sym, cond_kw)

    if check("fast_track", "fast_track"):
        return []

    out: list[EvidenceRequest] = []

    if ptype.startswith("mcu-"):
        if log_empty or check("mcu_dead", "mcu_dead"):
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
        if check("linux_crash", "linux_crash"):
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
        elif check("linux_hang", "linux_hang"):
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

    if check("physical", "physical") or params.get("collect_physical"):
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
