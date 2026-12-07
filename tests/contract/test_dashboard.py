"""P2-9 契约：只读看板 aiflow dashboard。

位置：tests/contract/test_dashboard.py
契约：
  1) 读 state/events/handoffs，不改项目；
  2) 文本/JSON/HTML 三种输出；
  3) HTML 对事件内容转义（防注入）；
  4) 缺失项目拒绝；
  5) CLI 文本/JSON/HTML 走通。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from aiflow.tools.dashboard import build_dashboard, dashboard, render_html, render_text
from aiflow.tools.project import attach_project
from aiflow.tools.state import set_state

TASK = "T-20261127-009"
ROOT = Path(__file__).resolve().parents[2]


def _write(directory: Path, name: str, fm: dict, body: str = "body\n") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body,
        encoding="utf-8",
    )


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    assert set_state(name, phase="requirement", role="requirement", vault_root=vault).ok
    project_dir = vault / "projects" / name
    (project_dir / "events.jsonl").write_text(
        "\n".join([
            json.dumps({"ts": "2026-11-27T10:00:00+08:00", "stage": "requirement",
                        "role": "requirement", "event": "start"}),
            json.dumps({"ts": "2026-11-27T10:01:00+08:00",
                        "stage": "<script>alert(1)</script>", "role": "requirement",
                        "event": "artifact", "status": "approved"}),
        ]) + "\n",
        encoding="utf-8",
    )
    handoff = project_dir / "handoffs" / TASK
    fm = {
        "task_id": TASK, "author_role": "requirement",
        "created_at": "2026-11-27T10:00:00+08:00",
        "status": "approved", "evidence_refs": ["x"], "confidence": "verified",
    }
    _write(handoff, "requirement.md", fm)
    _write(handoff, "summary.md", fm)
    return vault, project_dir


def test_build_dashboard_reads_state_events_handoffs(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data is not None
    assert data["phase"] == "requirement"
    assert data["role"] == "requirement"
    assert len(data["events"]) == 2
    assert data["handoffs"][0]["task"] == TASK
    assert data["handoffs"][0]["statuses"]["requirement.md"] == "approved"


def test_stage_tokens_are_summarized(tmp_path):
    vault, project_dir = _setup(tmp_path)
    rows = [
        {"ts": "2026-11-27T10:00:00+08:00", "task_id": TASK, "stage": "requirement",
         "role": "requirement", "event": "stage_start"},
        {"ts": "2026-11-27T10:01:00+08:00", "task_id": TASK, "stage": "requirement",
         "role": "requirement", "event": "role_end", "tool_calls": 3},
        {"ts": "2026-11-27T10:02:00+08:00", "task_id": TASK, "stage": "requirement",
         "role": "requirement", "event": "stage_end", "status": "done",
         "tool_calls": 3, "tokens": 1200},
    ]
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    assert set_state(
        "proj", active_task=TASK, active_stage="requirement", vault_root=vault,
    ).ok

    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data["stage_tool_calls"] == 3
    assert data["stage_tokens"] == 1200
    assert data["last_stage"] == "requirement"
    assert data["last_stage_tool_calls"] == 3
    assert data["last_stage_tokens"] == 1200
    assert data["task_tokens"] == 1200
    stage = next(s for s in data["review"]["stages"] if s["stage"] == "requirement")
    assert stage["tokens"] == 1200
    text = render_text(data)
    assert "tokens: 1200" in text


def test_text_render_contains_sections(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    data, _ = build_dashboard("proj", vault_root=vault)
    text = render_text(data)
    assert "Project: proj" in text
    assert "Phase:" in text and "requirement" in text
    assert "Code root:" in text
    assert "Profile:" in text
    assert "Recent events:" in text
    assert "Handoffs:" in text and TASK in text
    assert "Candidates:" in text


def test_workbench_fields_and_candidates(tmp_path):
    vault, project_dir = _setup(tmp_path)
    (project_dir / "knowledge").mkdir(parents=True, exist_ok=True)
    (project_dir / "knowledge" / "decisions.md").write_text("# decisions\n", encoding="utf-8")
    candidate = project_dir / "knowledge" / "candidates" / "T-20261127-009-adr.yaml"
    candidate.parent.mkdir(parents=True)
    candidate.write_text(
        yaml.safe_dump({
            "version": 1,
            "project": "proj",
            "task": TASK,
            "stage": "adr",
            "status": "ready_for_review",
            "candidates": [{
                "id": "CAND-1",
                "type": "session",
                "title": "t",
                "summary": "s",
                "details": "",
                "source": "handoffs/x/adr.md",
                "anchors": [],
                "confidence": "inferred",
                "task": TASK,
                "status": "pending",
            }],
        }, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data["active_stage"] == ""
    assert data["code_root"]
    assert data["profile"]
    assert data["memory"]["total"] >= 1
    assert data["pending_candidates"] == 1
    assert data["candidates"][0]["file"] == candidate.name

    text = render_text(data)
    assert "candidates_pending=1" in text
    page = render_html(data)
    assert "Memory candidates" in page
    assert candidate.name in page


def test_html_escapes_event_content(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    data, _ = build_dashboard("proj", vault_root=vault)
    page = render_html(data)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_dashboard_is_read_only(tmp_path):
    vault, project_dir = _setup(tmp_path)
    before = {p.relative_to(project_dir).as_posix(): p.read_bytes()
              for p in project_dir.rglob("*") if p.is_file()}
    r = dashboard("proj", vault_root=vault)
    assert r.ok
    after = {p.relative_to(project_dir).as_posix(): p.read_bytes()
             for p in project_dir.rglob("*") if p.is_file()}
    assert before == after


def test_html_output_written(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    out = tmp_path / "board.html"
    r = dashboard("proj", vault_root=vault, html_out=out)
    assert r.ok
    assert out.is_file()
    assert "<!doctype html>" in out.read_text(encoding="utf-8")


def test_missing_project_rejected(tmp_path):
    r = dashboard("ghost", vault_root=tmp_path / "vault")
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_cli_dashboard_text_json_html(tmp_path, capsys):
    from aiflow.cli import main
    vault, _project_dir = _setup(tmp_path)

    rc = main(["dashboard", "--project", "proj", "--vault-root", str(vault)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Project: proj" in out and "requirement" in out

    rc = main(["dashboard", "--project", "proj", "--vault-root", str(vault), "--json"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["phase"] == "requirement"

    html_path = tmp_path / "board.html"
    rc = main(["dashboard", "--project", "proj", "--vault-root", str(vault),
               "--html", str(html_path)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and Path(payload["data"]["html"]).is_file()

def test_role_timeline_and_next_stage(tmp_path):
    vault, project_dir = _setup(tmp_path)
    (vault / "playbooks").mkdir(parents=True, exist_ok=True)
    shutil.copy(
        ROOT / "vault_seed" / "playbooks" / "architecture_review.yaml",
        vault / "playbooks" / "architecture_review.yaml",
    )
    assert set_state(
        "proj", playbook="architecture_review", active_task=TASK,
        active_stage="scope", vault_root=vault,
    ).ok
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": "2026-12-02T10:00:00+08:00", "task_id": TASK,
            "stage": "scope", "role": "architect", "event": "role_start",
            "playbook": "architecture_review",
        }) + "\n")

    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data["current_role"] == "architect"
    assert data["active_stage_done"] is False
    assert data["next_stage"] == "scope"
    assert data["next_role"] == "architect"

    text = render_text(data)
    assert "Current role: architect" in text
    assert "Next: scope / architect" in text
    assert "Role timeline:" in text and "role_start" in text

    page = render_html(data)
    assert "Role timeline" in page
    assert "role_start" in page


def test_rules_inspector_text_and_html(tmp_path):
    vault, _ = _setup(tmp_path)
    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data["rules"]["precedence"][0] == "safety"
    assert data["rules"]["project_rules"]["constraints"] == ["no-trace"]

    text = render_text(data)
    assert "Rules:" in text
    assert "precedence: safety > task > project > company > personal > packs" in text
    assert "project: standards=" in text

    page = render_html(data)
    assert "<h2>Rules</h2>" in page
    assert "Precedence:" in page
    assert "personal" in page


def test_session_review_roles_tools_blockers_suggestions(tmp_path):
    vault, project_dir = _setup(tmp_path)
    assert set_state(
        "proj", active_task=TASK, active_stage="scope", vault_root=vault,
    ).ok
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        rows = [
            {"ts": "2026-12-03T10:00:00+08:00", "task_id": TASK, "stage": "scope",
             "role": "architect", "event": "role_start"},
            {"ts": "2026-12-03T10:01:00+08:00", "task_id": TASK, "stage": "scope",
             "role": "architect", "event": "role_end", "status": "done", "tool_calls": 99},
            {"ts": "2026-12-03T10:02:00+08:00", "task_id": TASK, "stage": "scope",
             "event": "stage_end", "status": "changes_requested"},
        ]
        for row in rows:
            f.write(json.dumps(row) + "\n")

    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    review = data["review"]
    assert review["task"] == TASK
    scope = next(s for s in review["stages"] if s["stage"] == "scope")
    assert scope["tool_calls"] == 99
    assert review["blockers"]
    assert any("预算" in s or "复审" in s for s in review["suggestions"])

    text = render_text(data)
    assert "Session review:" in text
    assert "suggestion:" in text

    page = render_html(data)
    assert "<h2>Session review</h2>" in page
    assert "Suggestions" in page


def test_next_stage_advances_after_stage_end(tmp_path):
    vault, project_dir = _setup(tmp_path)
    (vault / "playbooks").mkdir(parents=True, exist_ok=True)
    shutil.copy(
        ROOT / "vault_seed" / "playbooks" / "architecture_review.yaml",
        vault / "playbooks" / "architecture_review.yaml",
    )
    assert set_state(
        "proj", playbook="architecture_review", active_task=TASK,
        active_stage="scope", vault_root=vault,
    ).ok
    with (project_dir / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": "2026-12-03T10:02:00+08:00", "task_id": TASK,
            "stage": "scope", "event": "stage_end", "status": "ready_for_review",
        }) + "\n")
    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None
    assert data["active_stage_done"] is True
    assert data["next_stage"] == "architecture"


def test_stage_timing_uses_start_end_and_role_calls():
    from aiflow.tools.dashboard import _stage_timing

    events = [
        {"task_id": "T-1", "stage": "scope", "event": "stage_start",
         "ts": "2026-11-27T10:00:00+08:00"},
        {"task_id": "T-1", "stage": "scope", "event": "role_end",
         "ts": "2026-11-27T10:01:00+08:00", "tool_calls": 3},
        {"task_id": "T-1", "stage": "scope", "event": "role_end",
         "ts": "2026-11-27T10:01:30+08:00", "tool_calls": 4},
        {"task_id": "T-1", "stage": "scope", "event": "stage_end",
         "ts": "2026-11-27T10:02:00+08:00", "tokens": 500},
    ]
    started, elapsed, calls, tokens = _stage_timing(events, "T-1", "scope")
    assert started == "2026-11-27T10:00:00+08:00"
    assert elapsed == 120
    assert calls == 7
    assert tokens == 500
