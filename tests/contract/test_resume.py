"""`aiflow resume` 契约：一屏恢复 state + summary + 最近记忆。"""
from __future__ import annotations

import json

import yaml

from aiflow.tools.memory_store import append_memory
from aiflow.tools.project import attach_project
from aiflow.tools.resume import resume_project


def _setup(tmp_path):
    code = tmp_path / "proj"
    code.mkdir()
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault


def _state_with_task(vault):
    path = vault / "projects" / "proj" / "state.yaml"
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    project = state["project"]
    project["phase"] = "requirement"
    project["playbook"] = "architecture_review"
    project["active_task"] = "T-1"
    project["active_stage"] = "risks"
    project["open_questions"] = ["Q1: 板卡 IP?"]
    state["role"] = "reviewer"
    path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")
    handoff = path.parent / "handoffs" / "T-1"
    handoff.mkdir(parents=True)
    (handoff / "summary.md").write_text(
        "---\nstatus: ready_for_review\n---\n# Summary\n\nR1 是最高风险。\n",
        encoding="utf-8",
    )
    (handoff / "git-notes.md").write_text(
        "---\nstatus: done\n---\n# Git\n\ncommit abc123\n", encoding="utf-8",
    )
    (path.parent / "events.jsonl").write_text(
        json.dumps({
            "ts": "2026-11-27T14:10:00+08:00",
            "task_id": "T-1", "stage": "risks", "role": "reviewer",
            "event": "stage_end", "status": "ready_for_review", "tool_calls": 7,
        }) + "\n",
        encoding="utf-8",
    )


def test_resume_returns_state_summary_and_memory(tmp_path):
    vault = _setup(tmp_path)
    _state_with_task(vault)
    r = append_memory(
        "proj", type="risk", summary="R1: length used as memcpy size",
        task="T-1", stage="risks", role="reviewer", vault_root=vault,
    )
    assert r.ok

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    data = out.data
    assert data["active_task"] == "T-1"
    assert data["active_stage"] == "risks"
    assert data["playbook"] == "architecture_review"
    assert "R1" in data["summary"]
    assert data["memory"][0]["type"] == "risk"
    assert data["open_questions"] == ["Q1: 板卡 IP?"]
    assert data["last_stage"] == "risks"
    assert data["last_stage_status"] == "ready_for_review"
    assert data["last_stage_tool_calls"] == 7
    assert "git-notes.md" in data["handoff_notes"]
    assert "resume" in data["next_action"] or "continue active stage" in data["next_action"]
    assert data["memory_health"]["ok"] is True
    text = data["text"]
    assert "aiflow resume: proj" in text
    assert "last stage: risks" in text
    assert "git-notes.md" in text
    assert "R1" in text
    assert "memory health:" in text
    assert "Q1" in text


def test_resume_marks_done_task_as_last_task(tmp_path):
    vault = _setup(tmp_path)
    _state_with_task(vault)
    handoff = vault / "projects" / "proj" / "handoffs" / "T-1"
    (handoff / "task.md").write_text(
        "---\nstatus: done\n---\n# Task\n", encoding="utf-8",
    )

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert out.data["task_done"] is True
    assert out.data["task_status"] == "done"
    assert "last task: T-1 (done)" in out.data["text"]
    assert "active task: T-1" not in out.data["text"]
    assert "new task" in out.data["next_action"]


def test_resume_parses_crlf_task_frontmatter(tmp_path):
    """Windows 上 task.md 常是 CRLF；frontmatter 解析必须与换行无关。"""
    vault = _setup(tmp_path)
    _state_with_task(vault)
    handoff = vault / "projects" / "proj" / "handoffs" / "T-1"
    (handoff / "task.md").write_text(
        "---\r\nstatus: done\r\n---\r\n# Task\r\n", encoding="utf-8", newline="",
    )

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert out.data["task_done"] is True
    assert out.data["task_status"] == "done"


def test_resume_uses_change_notes_for_quick_task(tmp_path):
    vault = _setup(tmp_path)
    path = vault / "projects" / "proj" / "state.yaml"
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    state["project"]["active_task"] = "T-2"
    state["project"]["active_stage"] = ""
    state["project"]["playbook"] = "quick_change"
    path.write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    handoff = path.parent / "handoffs" / "T-2"
    handoff.mkdir(parents=True)
    (handoff / "change-notes.md").write_text(
        "# change: macro refactor\n\n- added TREEVIEW_SetWrapBoth\n", encoding="utf-8",
    )

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert "macro refactor" in out.data["summary"]
    assert "change-notes.md" not in out.data["handoff_notes"]
    assert "macro refactor" in out.data["text"]


def test_resume_shows_known_code_and_thinking_profile(tmp_path):
    from aiflow.tools.memory_store import append_memory

    vault = _setup(tmp_path)
    _state_with_task(vault)
    assert append_memory(
        "proj", type="code-map", summary="a.c: initializes UART",
        anchors=["a.c:1", "uart_init"], vault_root=vault,
    ).ok
    personal = vault / "personal"
    personal.mkdir()
    profile = personal / "thinking-profile.md"
    profile.write_text("# Thinking profile\n", encoding="utf-8")

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert any(item["anchor"] == "a.c:1" for item in out.data["known_code"])
    assert any(
        item.get("anchors") == ["a.c:1", "uart_init"]
        for item in out.data["known_code"]
    )
    assert "known code (from memory)" in out.data["text"]
    assert "a.c:1, uart_init" in out.data["text"]
    assert out.data["pointers"]["thinking_profile"] == str(profile)


def test_resume_reads_gbk_summary(tmp_path):
    vault = _setup(tmp_path)
    _state_with_task(vault)
    summary = vault / "projects" / "proj" / "handoffs" / "T-1" / "summary.md"
    summary.write_bytes("# 摘要\n\n中文内容\n".encode("gbk"))

    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert "中文内容" in out.data["summary"]


def test_resume_without_active_task_is_ok(tmp_path):
    vault = _setup(tmp_path)
    out = resume_project("proj", vault_root=vault)
    assert out.ok, out.to_dict()
    assert out.data["next_action"].startswith("aiflow conductor start")


def test_resume_missing_project_fails(tmp_path):
    out = resume_project("missing", vault_root=tmp_path / "vault")
    assert not out.ok


def test_cli_resume_auto_resolves_project(tmp_path, monkeypatch, capsys):
    from aiflow.cli import main
    from aiflow.core.result import make_success

    called = {}

    def fake_status(**kwargs):
        return make_success("conductor", data={"project": "proj", **kwargs})

    def fake_resume(project, vault_root=None, data_root=None, limit=8):
        called["project"] = project
        return make_success("resume", data={"text": "ok"})

    monkeypatch.setattr("aiflow.tools.conductor.conductor_status", fake_status)
    monkeypatch.setattr("aiflow.tools.resume.resume_project", fake_resume)
    rc = main(["resume", "--vault-root", str(tmp_path / "vault")])
    assert rc == 0
    assert called["project"] == "proj"


def test_cli_resume_text_and_json(tmp_path, capsys):
    from aiflow.cli import main

    vault = _setup(tmp_path)
    _state_with_task(vault)

    rc = main([
        "resume", "--project", "proj", "--vault-root", str(vault),
        "--data-root", str(tmp_path / "data"),
    ])
    text = capsys.readouterr().out
    assert rc == 0
    assert "aiflow resume: proj" in text

    rc = main(["resume", "--project", "proj", "--vault-root", str(vault), "--json"])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["active_task"] == "T-1"