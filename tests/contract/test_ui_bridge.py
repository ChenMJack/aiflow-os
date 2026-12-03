"""UI P3：会话请求桥（UI/CLI → 主 CC）。"""
from __future__ import annotations

import json

from aiflow.core import session_lock
from aiflow.tools import ui_bridge


def test_request_list_and_accept_dry_run(tmp_path):
    vault = tmp_path / "vault"
    req = ui_bridge.request_session(
        "proj", intent="architecture", vault_root=vault,
        profile=str(tmp_path / "profile.yaml"),
    )
    assert req.ok, req.to_dict()
    request_id = req.data["id"]
    assert "conductor start" in req.data["command"]
    assert req.data["status"] == "pending"

    listed = ui_bridge.list_requests(vault_root=vault, status="pending")
    assert listed.ok
    assert [r["id"] for r in listed.data["requests"]] == [request_id]

    dry = ui_bridge.accept_request(request_id, vault_root=vault)
    assert dry.ok
    assert dry.data["dry_run"] is True
    assert "启动" in dry.data["prompt"] or "继续" in dry.data["prompt"]


def test_accept_blocked_by_stage_lock(tmp_path):
    vault = tmp_path / "vault"
    req = ui_bridge.request_session("proj", intent="bug", vault_root=vault)
    request_id = req.data["id"]
    session_lock.acquire(vault, "proj", stage="scope", task="T-1")
    r = ui_bridge.accept_request(request_id, vault_root=vault)
    assert not r.ok
    assert "stage" in r.errors[0].message


def test_accept_yes_marks_request(tmp_path, monkeypatch):
    from aiflow.core.result import make_success

    vault = tmp_path / "vault"
    req = ui_bridge.request_session(
        "proj", intent="change", vault_root=vault,
        profile=str(tmp_path / "profile.yaml"),
    )
    request_id = req.data["id"]

    def fake_start(**kwargs):
        return make_success("conductor", data={"task": "T-X", "packet_path": "packet.md"})

    monkeypatch.setattr("aiflow.tools.conductor.conductor_start", fake_start)
    r = ui_bridge.accept_request(request_id, vault_root=vault, yes=True)
    assert r.ok, r.to_dict()
    assert r.data["status"] == "accepted"
    assert r.data["task"] == "T-X"
    assert ui_bridge.list_requests(vault_root=vault, status="accepted").data["requests"]


def test_cli_request_list_accept(tmp_path, capsys):
    from aiflow.cli import main
    vault = tmp_path / "vault"
    rc = main([
        "ui", "request", "--project", "proj", "--intent", "onboard",
        "--profile", str(tmp_path / "profile.yaml"), "--vault-root", str(vault), "--json",
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True
    request_id = out["data"]["id"]

    rc = main(["ui", "requests", "--vault-root", str(vault), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["data"]["requests"][0]["id"] == request_id

    rc = main(["ui", "accept", request_id, "--vault-root", str(vault), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["data"]["dry_run"] is True
