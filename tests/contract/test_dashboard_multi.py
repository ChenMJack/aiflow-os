"""P4-8 契约：多项目只读看板。

位置：tests/contract/test_dashboard_multi.py
契约：
  1) 项目列表来自 vault/projects/index.yaml；不暴露 code_root/文件路径；
  2) 多项目模式 `/`、`/projects.json`、`/p/<name>`、`/p/<name>.json`；
  3) 未知项目/穿越 404；多项目模式无 `/data.json`；
  4) Career 只返回计数，不返回问题/反思正文；
  5) 只读：请求前后项目目录字节一致。
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow
import yaml

from aiflow.tools.dashboard import (
    career_summary,
    create_dashboard_server,
    list_projects,
    projects_payload,
)
from aiflow.tools.project import attach_project
from aiflow.tools.state import set_state

TASK = "T-20261128-101"


def _write(path: Path, name: str, fm: dict, body: str = "body\n") -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / name).write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body,
        encoding="utf-8",
    )


def _setup_project(
    tmp_path: Path,
    name: str,
    *,
    phase: str,
    updated: str,
    task: str,
    company: str = "demo",
) -> tuple[Path, Path]:
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    vault = tmp_path / "vault"
    assert attach_project(
        code, name=name, company=company, vault_root=vault, data_root=tmp_path / "data"
    ).ok
    assert set_state(name, phase="requirement", role="developer", vault_root=vault).ok
    project_dir = vault / "projects" / name
    state = yaml.safe_load((project_dir / "state.yaml").read_text(encoding="utf-8"))
    state["project"]["phase"] = phase
    state["project"]["updated_at"] = updated
    state["project"]["active_task"] = task
    (project_dir / "state.yaml").write_text(
        yaml.safe_dump(state, sort_keys=False), encoding="utf-8"
    )
    (project_dir / "events.jsonl").write_text(
        json.dumps({
            "ts": f"{updated}T10:00:00+08:00",
            "stage": phase,
            "role": "developer",
            "event": "start",
        }) + "\n",
        encoding="utf-8",
    )
    return vault, code


def _setup_two(tmp_path: Path) -> tuple[Path, Path, Path]:
    vault, code_a = _setup_project(
        tmp_path, "proj-a", phase="requirement", updated="2026-11-28", task="T-A"
    )
    _vault_b, code_b = _setup_project(
        tmp_path, "proj-b", phase="development", updated="2026-11-27", task="T-B"
    )
    handoff = vault / "projects" / "proj-a" / "handoffs" / TASK
    _write(handoff, "summary.md", {
        "task_id": TASK,
        "author_role": "developer",
        "created_at": "2026-11-28T10:00:00+08:00",
        "status": "done",
        "evidence_refs": ["x"],
        "confidence": "verified",
    })
    career = vault / "personal" / "career"
    career.mkdir(parents=True)
    (career / "career.yaml").write_text(
        yaml.safe_dump({
            "version": 1,
            "target_role": "tech_lead",
            "competency": [{"id": "c1"}],
            "learning": [],
            "reflections": [{"id": "r1", "summary": "SECRET-REFLECTION"}],
            "questions": [
                {"id": "q1", "question": "SECRET-QUESTION", "status": "open",
                 "review_at": "2026-12-01"},
            ],
        }, sort_keys=False),
        encoding="utf-8",
    )
    return vault, code_a, code_b


@pytest.fixture
def multi_server(tmp_path):
    vault, code_a, code_b = _setup_two(tmp_path)
    server, err = create_dashboard_server(None, vault_root=vault, port=0)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    try:
        yield server.server_address[1], vault, code_a, code_b
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _get(port: int, path: str):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8"), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8"), dict(exc.headers)


def test_list_projects_no_paths_and_sorted(tmp_path):
    vault, _code_a, _code_b = _setup_two(tmp_path)
    projects = list_projects(vault)
    assert [p["name"] for p in projects] == ["proj-a", "proj-b"]
    assert all("code_root" not in p and "path" not in p for p in projects)
    assert projects[0]["phase"] == "requirement"
    assert projects[0]["handoffs"] == 1
    assert projects[0]["last_event"].startswith("2026-11-28")


def test_projects_payload_career_counts_only(tmp_path):
    vault, _code_a, _code_b = _setup_two(tmp_path)
    payload = projects_payload(vault)
    assert len(payload["projects"]) == 2
    assert payload["career"]["reflections"] == 1
    assert payload["career"]["open_questions"] == 1
    assert payload["career"]["next_review_at"] == "2026-12-01"
    serialized = json.dumps(payload)
    assert "SECRET-REFLECTION" not in serialized
    assert "SECRET-QUESTION" not in serialized


def test_career_summary_missing_returns_none(tmp_path):
    assert career_summary(tmp_path / "no-vault") is None


def test_multi_front_page_and_json(multi_server):
    port, _vault, code_a, code_b = multi_server
    status, body, headers = _get(port, "/")
    assert status == 200
    assert "text/html" in headers["Content-Type"]
    assert "proj-a" in body and "proj-b" in body
    assert "Career" in body
    assert str(code_a) not in body and str(code_b) not in body

    status, body, _headers = _get(port, "/projects.json")
    assert status == 200
    payload = json.loads(body)
    assert [p["name"] for p in payload["projects"]] == ["proj-a", "proj-b"]
    assert payload["career"]["reflections"] == 1
    assert str(code_a) not in body


def test_multi_project_pages_and_unknown(multi_server):
    port, _vault, _code_a, _code_b = multi_server

    status, body, _headers = _get(port, "/p/proj-a")
    assert status == 200
    assert "proj-a" in body

    status, body, _headers = _get(port, "/p/proj-a.json")
    assert status == 200
    assert json.loads(body)["project"] == "proj-a"

    for path in ("/p/ghost", "/p/ghost.json", "/p/../proj-a", "/data.json"):
        status, _body, _headers = _get(port, path)
        assert status == 404, path


def test_multi_healthz(multi_server):
    port, _vault, _code_a, _code_b = multi_server
    status, body, _headers = _get(port, "/healthz")
    assert status == 200
    assert json.loads(body) == {"ok": True, "mode": "multi", "projects": 2}


def test_multi_is_read_only(multi_server):
    port, vault, _code_a, _code_b = multi_server
    project_dirs = list((vault / "projects").glob("*"))
    before = {
        path.relative_to(vault).as_posix(): path.read_bytes()
        for project in project_dirs
        for path in project.rglob("*") if path.is_file()
    }
    for path in ("/", "/projects.json", "/p/proj-a", "/p/proj-a.json", "/healthz"):
        _get(port, path)
    after = {
        path.relative_to(vault).as_posix(): path.read_bytes()
        for project in project_dirs
        for path in project.rglob("*") if path.is_file()
    }
    assert before == after


def test_multi_requires_existing_vault(tmp_path):
    server, err = create_dashboard_server(None, vault_root=tmp_path / "no-vault")
    assert server is None
    assert "vault not found" in err


def test_cli_dashboard_requires_project_unless_serve(capsys):
    from aiflow.cli import main

    rc = main(["dashboard"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "--project is required" in captured.err