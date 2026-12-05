"""doctor 报告渲染（纯文本，无第三方依赖）。

阶段 8 变更：
  - 有 project_recognition 时头部前插 "=== Project Recognition ===" 段
  - 有 ready 时 summary 前插 "=== Ready ===" 段
  - 现有 items 渲染格式 100% 不变（向后兼容）
"""
from __future__ import annotations

from aiflow.doctor.checks import DoctorReport

_SYMBOLS = {"ok": "✓", "info": "i", "warn": "!", "fail": "✗"}


def _render_recognition(pr: dict) -> list[str]:
    lines = ["=== Project Recognition ==="]
    lines.append(f"  Type: {pr.get('type', 'unknown')}")
    if pr.get("root"):
        lines.append(f"  Root: {pr['root']}")
    if pr.get("detected_files"):
        lines.append(f"  Detected: {', '.join(pr['detected_files'])}")
    if pr.get("targets"):
        lines.append(f"  Targets: {', '.join(pr['targets'])}")
    lines.append("")
    return lines


def _render_ready(rd: dict) -> list[str]:
    lines = ["", "=== Ready ==="]
    lines.append("  Can run:")
    for c in rd.get("can_run", []):
        lines.append(f"    {c['command']}")
    missing = rd.get("missing", [])
    if missing:
        lines.append("  Missing:")
        for m in missing:
            lines.append(f"    - {m}")
    else:
        lines.append("  Missing: (none)")
    optional = rd.get("optional", [])
    if optional:
        lines.append("  Optional:")
        for o in optional:
            lines.append(f"    - {o}")
    unknown = rd.get("unknown", [])
    if unknown:
        lines.append("  Unknown:")
        for u in unknown:
            lines.append(f"    - {u}")
    blocked = rd.get("blocked_by", [])
    if blocked:
        lines.append("  Blocked by (warn/fail):")
        for name in blocked:
            lines.append(f"    - {name}")
    return lines


def _render_adapters(adapters: dict) -> list[str]:
    lines = ["", "=== Adapters ==="]
    for category in ("build", "deploy", "debug", "telemetry", "vcs"):
        items = adapters.get(category) or []
        if not items:
            continue
        names = ", ".join(
            f"{i.get('name')}[{','.join(i.get('actions') or [])}]" for i in items
        )
        lines.append(f"  {category}: {names}")
    return lines


def render(report: DoctorReport) -> str:
    lines: list[str] = []

    if report.project_recognition:
        lines.extend(_render_recognition(report.project_recognition))

    for item in report.items:
        sym = _SYMBOLS.get(item.status, "?")
        lines.append(f"  [{sym}] {item.name:<22} {item.message}")

    if report.adapters:
        lines.extend(_render_adapters(report.adapters))

    if report.ready:
        lines.extend(_render_ready(report.ready))

    summary = "OK" if report.ready_ok else "NEEDS ATTENTION"
    lines.append(f"\naiflow doctor: {summary}")
    return "\n".join(lines)
