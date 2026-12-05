"""记忆生命周期：review_at / supersede / due（不加载模型）。"""
from __future__ import annotations

from datetime import date, timedelta

from aiflow.tools.memory_store import (
    append_memory,
    due_memory,
    load_memory,
    recent_memory,
    supersede_memory,
)
from aiflow.tools.project import attach_project


def _vault(tmp_path):
    code = tmp_path / "proj"
    code.mkdir()
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault


def test_append_sets_status_and_review_at(tmp_path):
    vault = _vault(tmp_path)
    r = append_memory("proj", type="risk", summary="R1", vault_root=vault)
    assert r.ok
    rec = r.data["record"]
    assert rec["status"] == "active"
    expected = (date.today() + timedelta(days=90)).isoformat()
    assert rec["review_at"] == expected


def test_supersede_dry_run_then_write(tmp_path):
    vault = _vault(tmp_path)
    old = append_memory(
        "proj", type="risk", summary="old conclusion", vault_root=vault,
    ).data["record"]
    new = append_memory(
        "proj", type="risk", summary="new conclusion", vault_root=vault,
    ).data["record"]

    dry = supersede_memory(
        "proj", old["id"], by=new["id"], reason="replaced",
        vault_root=vault, dry_run=True,
    )
    assert dry.ok and dry.data["dry_run"] is True
    assert load_memory("proj", vault_root=vault).data["records"][0]["status"] == "active"

    done = supersede_memory(
        "proj", old["id"], by=new["id"], reason="replaced",
        vault_root=vault, dry_run=False,
    )
    assert done.ok and done.data["dry_run"] is False
    records = load_memory("proj", vault_root=vault).data["records"]
    assert records[0]["status"] == "superseded"
    assert records[0]["superseded_by"] == new["id"]

    recent = recent_memory("proj", limit=10, vault_root=vault)
    assert recent.data["count"] == 1
    assert recent.data["total"] == 2
    assert recent.data["records"][0]["id"] == new["id"]


def test_due_memory_lists_due_only(tmp_path):
    vault = _vault(tmp_path)
    append_memory(
        "proj", type="decision", summary="old due", review_at="2020-01-01",
        vault_root=vault,
    )
    append_memory(
        "proj", type="decision", summary="future", review_at="2099-01-01",
        vault_root=vault,
    )
    due = due_memory("proj", today="2026-12-05", vault_root=vault)
    assert due.ok
    assert due.data["count"] == 1
    assert due.data["records"][0]["summary"] == "old due"


def test_missing_id_and_bad_review_date(tmp_path):
    vault = _vault(tmp_path)
    assert not supersede_memory("proj", "MEM-nope", vault_root=vault).ok
    assert not due_memory("proj", today="not-a-date", vault_root=vault).ok


def test_cli_memory_supersede_and_due(tmp_path, capsys):
    import json

    from aiflow.cli import main

    vault = _vault(tmp_path)
    record = append_memory(
        "proj", type="risk", summary="due by review", review_at="2020-01-01",
        vault_root=vault,
    ).data["record"]

    rc = main([
        "project", "memory", "due", "--project", "proj",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["count"] == 1

    rc = main([
        "project", "memory", "supersede", "--project", "proj",
        "--id", record["id"], "--reason", "reviewed", "--yes",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["record"]["status"] == "superseded"
