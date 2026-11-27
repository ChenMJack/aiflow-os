"""Read-only dashboard（Phase 2 P2-9）。

位置：aiflow/tools/dashboard.py
依赖：aiflow.core.paths、aiflow.core.handoff_gate、aiflow.core.result。
被依赖：cli.py。

只读：读取 state.yaml / events.jsonl / handoffs；不控制 CC、不改项目。
可选 --html 写一个静态文件（用户指定路径），默认只打印文本。
"""
from __future__ import annotations

import html
import json
import os
from pathlib import Path

import yaml

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.paths import TOOL_ROOT
from aiflow.core.result import make_failure, make_success
from aiflow.core.vault_schema import PROJECT_NAME_RE

TOOL_NAME = "dashboard"


def _failure(message: str, *, actions: list[str] | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else (TOOL_ROOT / "vault")


def _read_state(project_dir: Path) -> tuple[dict | None, str | None]:
    path = project_dir / "state.yaml"
    if not path.is_file():
        return None, f"state.yaml not found: {path}"
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}, None
    except (OSError, yaml.YAMLError) as e:
        return None, f"cannot read state.yaml: {e}"


def _read_events(project_dir: Path, limit: int = 20) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows[-limit:]


def _read_handoffs(project_dir: Path) -> list[dict]:
    base = project_dir / "handoffs"
    if not base.is_dir():
        return []
    out = []
    for task_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        files = sorted(p.name for p in task_dir.iterdir() if p.is_file())
        statuses = {}
        for name in files:
            if name.endswith(".md"):
                fm = read_frontmatter(task_dir / name)
                if fm and isinstance(fm.get("status"), str):
                    statuses[name] = fm["status"]
        out.append({"task": task_dir.name, "files": files, "statuses": statuses})
    return out


def build_dashboard(project: str, *, vault_root=None, event_limit: int = 20) -> tuple[dict | None, str | None]:
    if not PROJECT_NAME_RE.fullmatch(project or "") or project in {".", ".."}:
        return None, f"invalid project name: {project!r}"
    project_dir = _vault_root(vault_root) / "projects" / project
    if not project_dir.is_dir():
        return None, f"vault project not found: {project_dir}"
    state, err = _read_state(project_dir)
    if err:
        return None, err
    proj = (state or {}).get("project") or {}
    return {
        "project": project,
        "phase": proj.get("phase"),
        "role": (state or {}).get("role"),
        "mode": (state or {}).get("mode"),
        "industry": (state or {}).get("industry"),
        "playbook": proj.get("playbook"),
        "active_task": proj.get("active_task"),
        "updated_at": proj.get("updated_at"),
        "events": _read_events(project_dir, limit=event_limit),
        "handoffs": _read_handoffs(project_dir),
        "path": str(project_dir),
    }, None


def render_text(data: dict) -> str:
    lines = [
        f"Project: {data['project']}",
        f"Phase:   {data.get('phase') or '-'}    Role: {data.get('role') or '-'}"
        f"    Mode: {data.get('mode') or '-'}/{data.get('industry') or '-'}",
        f"Playbook:{data.get('playbook') or '-'}    Task: {data.get('active_task') or '-'}",
        f"Updated: {data.get('updated_at') or '-'}",
        "",
        "Recent events:",
    ]
    if data["events"]:
        for e in data["events"]:
            lines.append(
                f"  {e.get('ts', '-')}  {e.get('stage', '-'):<10} "
                f"{e.get('role', '-'):<12} {e.get('event', '-')} {e.get('status', '')}"
            )
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("Handoffs:")
    if data["handoffs"]:
        for h in data["handoffs"]:
            lines.append(f"  {h['task']}: files={len(h['files'])} statuses={h['statuses']}")
    else:
        lines.append("  (none)")
    return "\n".join(lines)


def render_html(data: dict) -> str:
    def esc(value) -> str:
        return html.escape(str(value if value is not None else ""))

    rows = "\n".join(
        f"<tr><td>{esc(e.get('ts'))}</td><td>{esc(e.get('stage'))}</td>"
        f"<td>{esc(e.get('role'))}</td><td>{esc(e.get('event'))}</td>"
        f"<td>{esc(e.get('status'))}</td></tr>"
        for e in data["events"]
    ) or "<tr><td colspan='5'>(none)</td></tr>"
    handoffs = "\n".join(
        f"<tr><td>{esc(h['task'])}</td><td>{len(h['files'])}</td>"
        f"<td>{esc(h['statuses'])}</td></tr>"
        for h in data["handoffs"]
    ) or "<tr><td colspan='3'>(none)</td></tr>"
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>aiflow dashboard - {esc(data['project'])}</title>
<style>body{{font-family:sans-serif;margin:2em}}table{{border-collapse:collapse}}
td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}</style></head>
<body>
<h1>{esc(data['project'])}</h1>
<p>Phase: <b>{esc(data.get('phase'))}</b> | Role: {esc(data.get('role'))} |
Mode: {esc(data.get('mode'))}/{esc(data.get('industry'))} |
Playbook: {esc(data.get('playbook'))} | Task: {esc(data.get('active_task'))} |
Updated: {esc(data.get('updated_at'))}</p>
<h2>Recent events</h2>
<table><tr><th>ts</th><th>stage</th><th>role</th><th>event</th><th>status</th></tr>
{rows}</table>
<h2>Handoffs</h2>
<table><tr><th>task</th><th>files</th><th>statuses</th></tr>
{handoffs}</table>
<p><small>Read-only dashboard. It does not control Claude Code.</small></p>
</body></html>
"""


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def dashboard(
    project: str,
    *,
    vault_root=None,
    html_out: str | Path | None = None,
    as_json: bool = False,
    event_limit: int = 20,
):
    data, err = build_dashboard(project, vault_root=vault_root, event_limit=event_limit)
    if err:
        return _failure(err)
    assert data is not None
    if html_out:
        path = Path(html_out).expanduser()
        _atomic_write_text(path, render_html(data))
        return make_success(TOOL_NAME, data={"project": project, "html": str(path), "path": data["path"]})
    if as_json:
        return make_success(TOOL_NAME, data=data)
    return make_success(TOOL_NAME, data={"text": render_text(data), "path": data["path"]})