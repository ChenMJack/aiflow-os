"""doctor 报告渲染（纯文本，无第三方依赖；阶段 5 换 rich）。"""
from __future__ import annotations

from aiflow.doctor.checks import DoctorReport

_SYMBOLS = {"ok": "✓", "warn": "!", "fail": "✗"}


def render(report: DoctorReport) -> str:
    lines = []
    for item in report.items:
        sym = _SYMBOLS.get(item.status, "?")
        lines.append(f"  [{sym}] {item.name:<22} {item.message}")
    summary = "OK" if report.ok else "NEEDS ATTENTION"
    lines.append(f"\naiflow doctor: {summary}")
    return "\n".join(lines)
