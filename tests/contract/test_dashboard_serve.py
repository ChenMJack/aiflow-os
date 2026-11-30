"""P4-1 契约：本地只读 Web 看板 `aiflow dashboard --serve`。

位置：tests/contract/test_dashboard_serve.py
契约：
  1) 只绑 loopback；非 loopback/坏端口/缺项目拒绝；
  2) 只有 GET / /index.html /data.json /healthz；其他 404，写方法 405；
  3) 每次请求重读 state/events/handoffs，且不写项目；
  4) HTML 自动刷新可配置，内容仍转义。
"""
from __future__ import annotations

import http.client
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow
import yaml

from aiflow.tools.dashboard import (
    build_dashboard,
    create_dashboard_server,
    render_html,
)
from aiflow.tools.project import attach_project
from aiflow.tools.state import set_state

TASK = "T-20261128-001"


def _write(path: Path, name: str, fm: dict, body: str = "body\n") -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / name).write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body,
        encoding="utf-8",
    )


def _setup(tmp_path: Path, name: str = "proj") -> tuple[Path, Path]:
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    vault = tmp_path / "vault"
    assert attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data").ok
    assert set_state(name, phase="requirement", role="requirement", vault_root=vault).ok
    project_dir = vault / "projects" / name
    (project_dir / "events.jsonl").write_text(
        json.dumps({
            "ts": "2026-11-28T10:00:00+08:00",
            "stage": "<script>alert(1)</script>",
            "role": "requirement",
            "event": "artifact",
        }) + "\n",
        encoding="utf-8",
    )
    fm = {
        "task_id": TASK,
        "author_role": "requirement",
        "created_at": "2026-11-28T10:00:00+08:00",
        "status": "approved",
        "evidence_refs": ["x"],
        "confidence": "verified",
    }
    _write(project_dir / "handoffs" / TASK, "requirement.md", fm)
    return vault, project_dir


@pytest.fixture
def live_server(tmp_path):
    vault, project_dir = _setup(tmp_path)
    server, err = create_dashboard_server("proj", vault_root=vault, port=0)
    assert err is None and server is not None
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.05), daemon=True)
    thread.start()
    try:
        yield server.server_address[1], vault, project_dir
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _get(port: int, path: str, method: str = "GET"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8"), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8"), dict(exc.headers)


def test_serve_index_and_json(live_server):
    port, _vault, _project_dir = live_server

    status, body, headers = _get(port, "/")
    assert status == 200
    assert "text/html" in headers["Content-Type"]
    assert "proj" in body and "Read-only dashboard" in body
    assert "<script>alert(1)</script>" not in body

    status, body, headers = _get(port, "/data.json")
    assert status == 200
    assert "application/json" in headers["Content-Type"]
    payload = json.loads(body)
    assert payload["project"] == "proj"
    assert payload["phase"] == "requirement"
    assert payload["handoffs"][0]["task"] == TASK


def test_serve_healthz(live_server):
    port, _vault, _project_dir = live_server
    status, body, _headers = _get(port, "/healthz")
    assert status == 200
    assert json.loads(body) == {"ok": True, "mode": "single", "project": "proj"}


def test_serve_unknown_path_404_and_writes_405(live_server):
    port, _vault, _project_dir = live_server

    status, _body, _headers = _get(port, "/nope")
    assert status == 404
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        status, body, _headers = _get(port, "/", method=method)
        assert status == 405, method
        assert "read-only" in body


def test_serve_path_traversal_is_404(live_server):
    port, _vault, _project_dir = live_server
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", "/../state.yaml")
        response = connection.getresponse()
        assert response.status == 404
    finally:
        connection.close()


def test_serve_is_read_only(live_server):
    port, _vault, project_dir = live_server
    before = {
        path.relative_to(project_dir).as_posix(): path.read_bytes()
        for path in project_dir.rglob("*") if path.is_file()
    }
    for path in ("/", "/data.json", "/healthz"):
        _get(port, path)
    after = {
        path.relative_to(project_dir).as_posix(): path.read_bytes()
        for path in project_dir.rglob("*") if path.is_file()
    }
    assert before == after


def test_refresh_meta_is_configurable(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    data, err = build_dashboard("proj", vault_root=vault)
    assert err is None and data is not None
    assert "http-equiv=\"refresh\"" not in render_html(data)
    assert "http-equiv=\"refresh\" content=\"10\"" in render_html(data, refresh_seconds=10)
    assert "http-equiv=\"refresh\"" not in render_html(data, refresh_seconds=0)


def test_server_rejects_non_loopback(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    server, err = create_dashboard_server("proj", vault_root=vault, host="0.0.0.0")
    assert server is None
    assert "non-loopback" in err


def test_server_rejects_bad_port(tmp_path):
    vault, _project_dir = _setup(tmp_path)
    server, err = create_dashboard_server("proj", vault_root=vault, port=70000)
    assert server is None
    assert "invalid port" in err


def test_server_rejects_missing_project(tmp_path):
    server, err = create_dashboard_server("ghost", vault_root=tmp_path / "vault")
    assert server is None
    assert "not found" in err


def test_cli_serve_rejects_remote_host(tmp_path, capsys):
    from aiflow.cli import main

    vault, _project_dir = _setup(tmp_path)
    rc = main([
        "dashboard", "--project", "proj", "--vault-root", str(vault),
        "--serve", "--host", "0.0.0.0",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 1
    assert not payload["ok"]
    assert "non-loopback" in payload["errors"][0]["message"]