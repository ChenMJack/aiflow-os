"""物理测量记录工具（阶段 7 扩展）。

MCU 调试场景：CC 在对话中发现需要物理测量（示波器波形、万用表电压、
逻辑分析仪时序、频谱仪频率等），向用户发起请求并记录结果。

设计（关键决定）：
  - 无状态归档，不是阻塞式。CC 在对话里问，用户去测，用户答完后 CC 调本
    工具记录。图节点真要阻塞等用户时用 gate（hardware_anomaly 或新增
    physical_measurement gate type），不走本工具。
  - 支持"请求"（observed=""）和"结果"（observed 填）两种记录状态。
  - 附件（图片/CSV/日志）只记录路径，不复制不编码，留给后续 LLM 输入侧
    处理。这是"埋钩子不实现"原则（README §9）。
  - task_id 可选：有 → 落 artifacts 目录 + DB artifact 表（进审计）；
    无 → 落全局 measurements 目录，只落文件不入 DB（临时测量）。

命名说明：
  README §8 阶段 7 原文写的是 ask_user_for_reading（文本读数）。
  实测需求覆盖示波器/逻辑分析仪/频谱仪等多种物理仪器，本实现命名为
  record_physical_measurement，语义是它的严格扩展。README 原名在阶段
  7 收尾时归档到 PROGRESS 文档缺口。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiflow.core import paths, state
from aiflow.core.result import ToolResult, make_failure, make_success


INSTRUMENTS: tuple[str, ...] = (
    "oscilloscope",
    "multimeter",
    "logic_analyzer",
    "spectrum_analyzer",
    "power_supply",
    "current_probe",
    "temperature",
    "other",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", s)
    return (s.strip("-") or "m")[:40]


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        f"# Physical Measurement: {payload['label']}",
        "",
        f"- Instrument: **{payload['instrument']}**",
        f"- Target: `{payload['target']}`",
    ]
    if payload["location"]:
        lines.append(f"- Location: `{payload['location']}`")
    if payload["expected"]:
        lines.append(f"- Expected: `{payload['expected']}`")
    if payload["observed"]:
        unit = payload["unit"]
        val = f"{payload['observed']} {unit}".rstrip()
        lines.append(f"- Observed: **{val}**")
    else:
        lines.append("- Observed: *(待用户测量)*")
    if payload["notes"]:
        lines.append(f"- Notes: {payload['notes']}")
    if payload["attachment_path"]:
        lines.append(f"- Attachment: `{payload['attachment_path']}`")
    lines.append(f"- Recorded at: {payload['recorded_at']}")
    if payload["task_id"]:
        lines.append(f"- Task: `{payload['task_id']}`")
    return "\n".join(lines) + "\n"


def record_physical_measurement(
    instrument: str,
    target: str,
    observed: str = "",
    *,
    location: str = "",
    expected: str = "",
    unit: str = "",
    notes: str = "",
    label: str = "",
    attachment_path: str = "",
    task_id: str | None = None,
    db: str | None = None,
) -> ToolResult:
    """记录一次物理测量（请求态或结果态）。"""
    tool_name = "record_physical_measurement"

    instrument = (instrument or "").strip().lower()
    if instrument not in INSTRUMENTS:
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": (
                    f"unknown instrument: {instrument!r}. "
                    f"Valid: {', '.join(INSTRUMENTS)}"
                ),
            }],
        )
    if not (target or "").strip():
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": "target is required"}],
        )

    kind = "result" if observed.strip() else "request"
    label_final = (label or "").strip() or target.strip()
    recorded_at = _now_iso()

    payload: dict[str, Any] = {
        "instrument": instrument,
        "target": target.strip(),
        "location": location.strip(),
        "expected": expected.strip(),
        "observed": observed.strip(),
        "unit": unit.strip(),
        "notes": notes.strip(),
        "label": label_final,
        "attachment_path": attachment_path.strip(),
        "recorded_at": recorded_at,
        "task_id": task_id,
    }
    md = _render_markdown(payload)

    if task_id:
        if not db:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "env",
                    "message": "db is required when task_id is provided",
                }],
                task_id=task_id,
            )
        art_dir = Path(db).parent / "artifacts" / task_id
        art_dir.mkdir(parents=True, exist_ok=True)
        existing = sorted(art_dir.glob("measurement-*.md"))
        seq = len(existing) + 1
        path = art_dir / f"measurement-{seq:03d}-{kind}.md"
        path.write_text(md, encoding="utf-8")
        size = len(md.encode("utf-8"))
        r = state.write_artifact(
            db, task_id, node="measurement",
            type="measurement", path=str(path), size_bytes=size,
        )
        if not r.ok:
            return r
        return make_success(
            tool_name,
            data={
                "recorded": True,
                "kind": kind,
                "path": str(path),
                "bytes": size,
                "task_id": task_id,
                "instrument": instrument,
                "target": target.strip(),
                "sequence": seq,
            },
            task_id=task_id,
        )

    if db:
        base = Path(db).parent / "measurements"
    else:
        # 无痕（W0）：无 db 时也必须落工具侧 workspace，不写 CWD/.aiflow
        base = paths.default_workspace_dir() / "measurements"
    base.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = base / f"{ts}-{kind}-{_slug(label_final)}.md"
    path.write_text(md, encoding="utf-8")
    size = len(md.encode("utf-8"))
    return make_success(
        tool_name,
        data={
            "recorded": True,
            "kind": kind,
            "path": str(path),
            "bytes": size,
            "task_id": None,
            "instrument": instrument,
            "target": target.strip(),
            "warning": "no task_id: file only, not logged in DB",
        },
    )
