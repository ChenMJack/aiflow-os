"""ADR-102 Phase 4: offline transcript usage import/report."""
from __future__ import annotations

import json
import os
from pathlib import Path

from aiflow.tools.usage import (
    find_latest_transcript,
    render_report,
    usage_import,
    usage_report,
    usage_status,
)


def _project(vault: Path) -> Path:
    project_dir = vault / "projects" / "proj"
    project_dir.mkdir(parents=True)
    (project_dir / "state.yaml").write_text("version: 1\n", encoding="utf-8")
    return project_dir


def _transcript(tmp_path: Path, *, with_usage: bool = True) -> Path:
    path = tmp_path / "session.jsonl"
    rows = []
    if with_usage:
        rows.append({
            "type": "assistant",
            "session_id": "s1",
            "message": {
                "model": "deepseek-v4",
                "usage": {
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "cache_read_input_tokens": 50,
                    "cache_creation_input_tokens": 10,
                },
                "content": [
                    {"type": "tool_use", "name": "Bash"},
                    {"type": "text", "text": "secret prompt text"},
                ],
            },
        })
        rows.append({
            "type": "assistant",
            "session_id": "s1",
            "message": {
                "usage": {"input_tokens": 200, "output_tokens": 30},
                "content": [],
            },
        })
    else:
        rows.append({"type": "assistant", "message": {"content": []}})
    rows.append({"type": "user", "message": {"role": "user", "content": "hi"}})
    text = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    text += "\nnot-json\n"
    path.write_text(text, encoding="utf-8")
    return path


def _events(project_dir: Path) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_usage_import_counts_only(tmp_path):
    vault = tmp_path / "vault"
    project_dir = _project(vault)
    transcript = _transcript(tmp_path)

    result = usage_import(
        transcript=transcript,
        project="proj",
        task="T-1",
        stage="work",
        role="developer",
        vault_root=vault,
    )
    assert result.ok, result.to_dict()
    event = result.data["event"]
    assert event["input_tokens"] == 300
    assert event["output_tokens"] == 50
    assert event["cache_read_tokens"] == 50
    assert event["cache_creation_tokens"] == 10
    assert event["tool_calls"] == 1
    assert event["attribution"] == "explicit"
    assert event["found"] is True
    assert "secret prompt text" not in json.dumps(event)
    assert str(transcript) not in json.dumps(event)  # only basename
    assert event["transcript_name"] == "session.jsonl"

    report = usage_report(project="proj", vault_root=vault)
    assert report.ok, report.to_dict()
    assert report.data["source"] == "transcript"
    assert report.data["unknown"] is False
    assert report.data["totals"]["total_tokens"] == 410
    assert report.data["totals"]["tool_calls"] == 1
    assert report.data["groups"][0]["stage"] == "work"
    assert "Usage: proj" in render_report(report.data)


def test_usage_import_dry_run_writes_nothing(tmp_path):
    vault = tmp_path / "vault"
    project_dir = _project(vault)
    transcript = _transcript(tmp_path)
    result = usage_import(
        transcript=transcript,
        project="proj",
        vault_root=vault,
        dry_run=True,
    )
    assert result.ok
    assert _events(project_dir) == []


def test_usage_report_unknown_is_not_zero(tmp_path):
    vault = tmp_path / "vault"
    _project(vault)
    transcript = _transcript(tmp_path, with_usage=False)
    result = usage_import(
        transcript=transcript,
        project="proj",
        vault_root=vault,
    )
    assert result.ok
    assert result.data["found"] is False
    report = usage_report(project="proj", vault_root=vault)
    assert report.ok
    assert report.data["unknown"] is True
    assert report.data["totals"]["total_tokens"] == 0


def test_usage_status_is_read_only(tmp_path):
    vault = tmp_path / "vault"
    project_dir = _project(vault)
    before = _events(project_dir)
    status = usage_status(project="proj", vault_root=vault)
    assert status.ok
    assert status.data["source"] == "unknown"
    assert _events(project_dir) == before


def test_usage_import_rejects_missing_project(tmp_path):
    transcript = _transcript(tmp_path)
    result = usage_import(
        transcript=transcript,
        project="missing",
        vault_root=tmp_path / "vault",
    )
    assert not result.ok
    assert "vault project not found" in result.errors[0].message


def _timed_transcript(path: Path, rows: list[tuple[str, int]]) -> Path:
    payload = []
    for timestamp, input_tokens in rows:
        payload.append({
            "type": "assistant",
            "timestamp": timestamp,
            "message": {
                "usage": {"input_tokens": input_tokens, "output_tokens": 0},
                "content": [],
            },
        })
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in payload) + "\n",
        encoding="utf-8",
    )
    return path


def test_usage_import_window_filters_by_timestamp(tmp_path):
    vault = tmp_path / "vault"
    _project(vault)
    transcript = _timed_transcript(
        tmp_path / "session.jsonl",
        [
            ("2026-01-01T00:00:00Z", 100),
            ("2026-01-01T01:00:00Z", 200),
        ],
    )
    result = usage_import(
        transcript=transcript,
        project="proj",
        task="T-1",
        stage="plan",
        role="tester",
        since="2026-01-01T00:30:00Z",
        vault_root=vault,
    )
    assert result.ok, result.to_dict()
    event = result.data["event"]
    assert event["rows"] == 2
    assert event["rows_in_window"] == 1
    assert event["total_tokens"] == 200
    assert event["since"] == "2026-01-01T00:30:00Z"


def test_usage_import_dedupes_same_attribution(tmp_path):
    vault = tmp_path / "vault"
    project_dir = _project(vault)
    transcript = _timed_transcript(
        tmp_path / "session.jsonl", [("2026-01-01T00:00:00Z", 100)]
    )
    first = usage_import(
        transcript=transcript, project="proj", task="T-1", stage="plan",
        role="tester", vault_root=vault,
    )
    assert first.ok
    second = usage_import(
        transcript=transcript, project="proj", task="T-1", stage="plan",
        role="tester", vault_root=vault,
    )
    assert second.ok
    assert second.data["skipped"] == "duplicate"
    assert len([e for e in _events(project_dir) if e.get("event") == "usage"]) == 1

    forced = usage_import(
        transcript=transcript, project="proj", task="T-1", stage="plan",
        role="tester", vault_root=vault, force=True,
    )
    assert forced.ok
    assert "skipped" not in forced.data
    # --force replaces the matching event instead of double-counting it.
    assert len([e for e in _events(project_dir) if e.get("event") == "usage"]) == 1


def test_usage_import_includes_subagent_transcripts(tmp_path):
    vault = tmp_path / "vault"
    _project(vault)
    main = _timed_transcript(
        tmp_path / "session.jsonl", [("2026-01-01T00:00:00Z", 100)]
    )
    sub_dir = tmp_path / "session" / "subagents"
    sub_dir.mkdir(parents=True)
    _timed_transcript(
        sub_dir / "agent-a.jsonl", [("2026-01-01T00:00:01Z", 25)]
    )
    result = usage_import(
        transcript=main, project="proj", task="T-1", stage="plan",
        role="tester", vault_root=vault,
    )
    assert result.ok, result.to_dict()
    event = result.data["event"]
    assert event["total_tokens"] == 125
    assert event["transcript_files"] == 2
    assert event["subagent_files"] == 1

    without = usage_import(
        transcript=main, project="proj", task="T-1", stage="plan",
        role="tester", vault_root=vault, include_subagents=False, force=True,
    )
    assert without.ok
    assert without.data["event"]["total_tokens"] == 100


def test_find_latest_transcript_and_import(tmp_path):
    vault = tmp_path / "vault"
    _project(vault)
    cc_home = tmp_path / "cc-home"
    root = tmp_path / "workspace"
    root.mkdir()
    key = str(root.resolve()).replace(":", "-").replace("/", "-").replace("\\", "-")
    project_dir = cc_home / "projects" / key
    project_dir.mkdir(parents=True)
    older = _timed_transcript(
        project_dir / "older.jsonl", [("2026-01-01T00:00:00Z", 10)]
    )
    newer = _timed_transcript(
        project_dir / "newer.jsonl", [("2026-01-01T00:00:00Z", 20)]
    )
    os.utime(older, (1, 1))
    os.utime(newer, (2, 2))

    found, err = find_latest_transcript(root, claude_projects=cc_home / "projects")
    assert err is None
    assert found == newer

    result = usage_import(
        project="proj", latest=True, cc_project_root=root,
        claude_projects=cc_home / "projects", task="T-1", stage="plan",
        role="tester", vault_root=vault,
    )
    assert result.ok, result.to_dict()
    assert result.data["event"]["transcript_name"] == "newer.jsonl"
    assert result.data["event"]["total_tokens"] == 20