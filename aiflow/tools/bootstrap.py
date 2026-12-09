"""ADR-102 Phase 3: implicit, bounded, phase-neutral project bootstrap.

Called by `conductor start` before the selected playbook. It turns the
existing profile/brief/doctor/analyze facts into a compact project model and
records `state.project.bootstrap`. It does not choose a playbook, force a
phase, or invent requirements.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from aiflow.core.result import make_failure, make_success
from aiflow.core.textio import write_text_lf
from aiflow.doctor.checks import run_doctor
from aiflow.tools.brief import brief
from aiflow.tools.state import set_state

TOOL_NAME = "bootstrap"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _brief_data(profile_path: Path) -> dict:
    result = brief(profile_path=str(profile_path))
    return _as_dict(result.data) if result.ok else {}


def _doctor_data(profile_path: Path) -> dict:
    return run_doctor(str(profile_path)).to_dict()


def _mode(brief_data: dict, analyze_data: dict) -> str:
    project = _as_dict(brief_data.get("project"))
    project_type = str(project.get("type") or "")
    docs = brief_data.get("project_docs") or []
    files_scanned = int(_as_dict(analyze_data).get("files_scanned") or 0)
    has_code = files_scanned > 0 or project_type not in {"", "unknown", "docs", "docs_only"}
    has_docs = bool(docs)
    if has_code and has_docs:
        return "mixed"
    if has_code:
        return "code"
    if has_docs:
        return "docs"
    return "unknown"


def _open_questions(brief_data: dict) -> list[str]:
    items: list[str] = []
    for entry in list(brief_data.get("unknown") or []) + list(brief_data.get("gaps") or []):
        if isinstance(entry, dict):
            text = str(
                entry.get("item")
                or entry.get("value")
                or entry.get("text")
                or entry.get("why")
                or ""
            ).strip()
        else:
            text = str(entry).strip()
        if text and text not in items:
            items.append(text)
    return items


def _render_model(
    *,
    project: str,
    brief_data: dict,
    doctor_data: dict,
    analyze_data: dict,
    mode: str,
    open_questions: list[str],
    role: str,
    role_execution: str,
    now: str,
) -> str:
    info = _as_dict(brief_data.get("project"))
    lines = [
        f"# Project model: {project}",
        "",
        f"- generated_at: `{now}`",
        f"- mode: `{mode}`",
        f"- code_root: `{info.get('root') or ''}`",
        f"- project_type: `{info.get('type') or 'unknown'}`",
        f"- board/chip: `{info.get('board') or ''}` / `{info.get('chip') or ''}`",
        "",
        "## Entry points",
    ]
    entries = brief_data.get("entry") or []
    lines.extend(f"- {entry}" for entry in entries[:10])
    if not entries:
        lines.append("- (none detected; ask the user only if needed)")

    lines.extend(["", "## Modules"])
    modules = brief_data.get("modules") or []
    for module in modules[:15]:
        if isinstance(module, dict):
            lines.append(
                f"- `{module.get('path') or module.get('name') or '?'}` "
                f"files={module.get('files', '?')} "
                f"symbols={module.get('symbols_count', '?')}"
            )
        else:
            lines.append(f"- {module}")
    if not modules:
        lines.append("- (none detected)")

    lines.extend(["", "## Doctor"])
    lines.append(f"- ok: `{doctor_data.get('ok')}`")
    ready = doctor_data.get("ready")
    if isinstance(ready, dict):
        lines.append(
            f"- ready: `{ready.get('ready')}` "
            f"blocked_by={ready.get('blocked_by') or []}"
        )
    else:
        lines.append(f"- ready: `{ready}`")
    checks = doctor_data.get("checks") or []
    if isinstance(checks, list):
        failing = [
            c for c in checks
            if isinstance(c, dict) and str(c.get("status") or "") in {"fail", "error"}
        ]
        lines.append(f"- checks: {len(checks)}; failing: {len(failing)}")

    lines.extend(["", "## Analyze"])
    lines.append(
        f"- files_scanned: `{analyze_data.get('files_scanned', 'unknown')}`; "
        f"symbols: `{analyze_data.get('symbols_count', 'unknown')}`"
    )
    for module in (analyze_data.get("modules") or [])[:15]:
        if isinstance(module, dict):
            lines.append(
                f"- `{module.get('path')}` files={module.get('files')} "
                f"symbols={module.get('symbols_count')}"
            )
    for gap in analyze_data.get("gaps") or []:
        lines.append(f"- gap: {gap}")

    lines.extend(["", "## Open questions"])
    for question in open_questions[:20]:
        lines.append(f"- {question}")
    if not open_questions:
        lines.append("- (none detected; do not invent requirements)")

    lines.extend([
        "",
        "## Role recommendation",
        f"- role: `{role}`",
        f"- execution: `{role_execution}`",
        "- next: read this file + brief/doctor/analyze; ask only missing physical facts.",
        "",
    ])
    return "\n".join(lines)


def bootstrap_project(
    project: str,
    *,
    project_dir: Path,
    profile_path: Path,
    state: dict,
    vault: Path,
    brief_data: dict | None = None,
    doctor_data: dict | None = None,
    analyze_data: dict | None = None,
    dry_run: bool = False,
):
    """Ensure a bounded project model exists; idempotent and phase-neutral."""
    existing = _as_dict(_as_dict(state.get("project")).get("bootstrap"))
    if existing.get("status") == "done":
        artifacts = existing.get("artifacts") or []
        if artifacts and all((project_dir / item).is_file() for item in artifacts):
            return make_success(
                TOOL_NAME,
                data={"status": "done", "skipped": True, **existing},
            )

    brief_facts = brief_data if isinstance(brief_data, dict) else _brief_data(profile_path)
    doctor_facts = doctor_data if isinstance(doctor_data, dict) else _doctor_data(profile_path)
    analyze_facts = _as_dict(analyze_data)
    mode = _mode(brief_facts, analyze_facts)
    open_questions = _open_questions(brief_facts)
    role = "project-analyst"
    role_execution = (
        "agent"
        if mode in {"docs", "unknown"} or len(open_questions) >= 5
        else "hat"
    )
    now = _now()
    relative = "knowledge/project-model.md"
    target = project_dir / relative
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        write_text_lf(
            target,
            _render_model(
                project=project,
                brief_data=brief_facts,
                doctor_data=doctor_facts,
                analyze_data=analyze_facts,
                mode=mode,
                open_questions=open_questions,
                role=role,
                role_execution=role_execution,
                now=now,
            ),
        )
        updated = set_state(
            project,
            vault_root=vault,
            bootstrap={
                "status": "done",
                "mode": mode,
                "at": now,
                "artifacts": [relative],
                "open_questions": len(open_questions),
            },
        )
        if not updated.ok:
            return make_failure(
                TOOL_NAME,
                errors=[
                    {
                        "type": "env",
                        "message": (
                            updated.errors[0].message
                            if updated.errors
                            else "could not record bootstrap state"
                        ),
                    }
                ],
                data={"artifact": str(target)},
            )
    return make_success(
        TOOL_NAME,
        data={
            "status": "done",
            "skipped": False,
            "mode": mode,
            "at": now,
            "artifacts": [relative],
            "open_questions": len(open_questions),
            "role": role,
            "role_execution": role_execution,
            "artifact": str(target),
            "dry_run": dry_run,
        },
    )