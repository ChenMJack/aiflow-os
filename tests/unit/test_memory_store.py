"""Compact memory stream (`knowledge/memory.jsonl`)：追加/去重/最近。"""
from __future__ import annotations

import json

from aiflow.tools.memory_store import append_memory, memory_path, recent_memory
from aiflow.tools.project import attach_project


def _vault(tmp_path):
    code = tmp_path / "proj"
    code.mkdir()
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault


def test_known_code_prefers_newest_code_map(tmp_path):
    from aiflow.tools.memory_store import known_code

    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="code-map", summary="old map",
        anchors=["old.c:1"], vault_root=vault,
    ).ok
    assert append_memory(
        "proj", type="code-map", summary="new map",
        anchors=["new.c:1"], vault_root=vault,
    ).ok
    path = memory_path("proj", vault_root=vault)
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    by_summary = {r["summary"]: r for r in lines}
    by_summary["old map"]["created_at"] = "2026-01-01T00:00:00+08:00"
    by_summary["new map"]["created_at"] = "2026-12-07T00:00:00+08:00"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in lines) + "\n", encoding="utf-8")

    items = known_code("proj", vault_root=vault)
    assert items[0]["anchor"] == "new.c:1"


def test_backfill_parses_code_map_sections(tmp_path):
    from aiflow.tools.memory_store import backfill_memory, known_code

    vault = _vault(tmp_path)
    knowledge = vault / "projects" / "proj" / "knowledge"
    knowledge.mkdir(parents=True, exist_ok=True)
    (knowledge / "code-map.md").write_text(
        "## src/uart.c:42\n\nuart_init sets baud rate.\n", encoding="utf-8",
    )

    r = backfill_memory("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    items = known_code("proj", vault_root=vault)
    assert any(item["anchor"] == "src/uart.c:42" for item in items)


def test_known_code_collects_file_anchors(tmp_path):
    from aiflow.tools.memory_store import known_code

    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="code-map", summary="a.c: initializes UART",
        anchors=["a.c:1", "uart_init"], vault_root=vault,
    ).ok
    items = known_code("proj", vault_root=vault)
    assert items
    assert any(item["anchor"] == "a.c:1" for item in items)
    assert "UART" in items[0]["summary"]


def test_known_code_caps_anchor_list(tmp_path):
    from aiflow.tools.memory_store import known_code

    vault = _vault(tmp_path)
    anchors = [f"file{i}.c:{i}" for i in range(1, 7)]
    assert append_memory(
        "proj", type="code-map", summary="many anchors",
        anchors=anchors, vault_root=vault,
    ).ok
    items = known_code("proj", vault_root=vault)
    assert items[0]["anchors"] == anchors[:3]
    assert items[0]["anchor_count"] == 6


def test_known_code_caps_summary_and_default_limit(tmp_path):
    from aiflow.tools.memory_store import known_code

    vault = _vault(tmp_path)
    for i in range(10):
        assert append_memory(
            "proj", type="code-map",
            summary=f"file{i}.c: " + ("x" * 200),
            anchors=[f"file{i}.c:{i + 1}"], vault_root=vault,
        ).ok
    items = known_code("proj", vault_root=vault)
    assert len(items) == 8
    assert all(len(item["summary"]) <= 161 for item in items)


def test_lead_summary_is_title_plus_first_line(tmp_path):
    from aiflow.tools.memory_store import lead_summary

    text = (
        "---\ntask_id: T-1\n---\n"
        "# Requirement：下键回绕\n\n"
        "## 1. 用户原话\n\n"
        "“最后一项按下键选中第一项。”\n\n"
        "## 2. 背景\n\n细节不应进入摘要。\n"
    )
    summary = lead_summary(text)
    assert "\n" not in summary
    assert "---" not in summary
    assert "Requirement：下键回绕" in summary
    assert "最后一项按下键选中第一项" in summary
    assert "细节不应进入摘要" not in summary
    assert len(summary) <= 320


def test_known_code_groups_anchors_and_dedupes_summary(tmp_path):
    from aiflow.tools.memory_store import known_code

    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="code-map", summary="a.c: initializes UART",
        anchors=["a.c:1", "uart_init"], vault_root=vault,
    ).ok
    items = known_code("proj", vault_root=vault)
    assert len(items) == 1
    assert items[0]["anchor"] == "a.c:1"
    assert items[0]["anchors"] == ["a.c:1", "uart_init"]

    # 同一摘要来自另一条记录时，展示层不应重复
    assert append_memory(
        "proj", type="summary", summary="a.c: initializes UART",
        anchors=["a.c:2"], vault_root=vault,
    ).ok
    again = known_code("proj", vault_root=vault)
    assert len([i for i in again if i["summary"] == "a.c: initializes UART"]) == 1


def test_backfill_skips_existing_compact_summary_for_same_task(tmp_path):
    from aiflow.tools.memory_store import (
        append_memory,
        backfill_memory,
        lead_summary,
        memory_path,
    )

    vault = _vault(tmp_path)
    task = vault / "projects" / "proj" / "handoffs" / "T-1"
    task.mkdir(parents=True)
    text = "---\ntask_id: T-1\n---\n# Summary\n\nR1 body\n"
    (task / "summary.md").write_text(text, encoding="utf-8")
    summary = lead_summary(text)
    assert append_memory(
        "proj", type="code-map", summary=summary, task="T-1",
        stage="code-map", anchors=["a.c:1"], vault_root=vault,
    ).ok

    r = backfill_memory("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["skipped"] >= 1
    records = [
        json.loads(line)
        for line in memory_path("proj", vault_root=vault).read_text(encoding="utf-8").splitlines()
    ]
    assert len([
        x for x in records
        if x.get("task") == "T-1" and x.get("summary") == summary
    ]) == 1


def test_backfill_dedupes_compact_summary_with_crlf_frontmatter(tmp_path):
    """CRLF frontmatter 也要能剥离；否则 summary 会混入 frontmatter 行导致去重失效。"""
    from aiflow.tools.memory_store import (
        append_memory,
        backfill_memory,
        lead_summary,
        memory_path,
    )

    vault = _vault(tmp_path)
    task = vault / "projects" / "proj" / "handoffs" / "T-crlf"
    task.mkdir(parents=True)
    text = "---\r\ntask_id: T-crlf\r\n---\r\n# Summary\r\n\r\nCRLF body\r\n"
    (task / "summary.md").write_text(text, encoding="utf-8", newline="")
    summary = lead_summary(text)
    assert summary == "Summary: CRLF body"
    assert append_memory(
        "proj", type="summary", summary=summary, task="T-crlf",
        stage="summary", vault_root=vault,
    ).ok

    r = backfill_memory("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["skipped"] >= 1
    records = [
        json.loads(line)
        for line in memory_path("proj", vault_root=vault).read_text(encoding="utf-8").splitlines()
    ]
    assert len([x for x in records if x.get("task") == "T-crlf"]) == 1


def test_import_docs_memory_sections_and_dedupe(tmp_path):
    from aiflow.tools.memory_store import import_docs_memory, load_memory, recent_memory

    vault = _vault(tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "arch.md").write_text(
        "# Arch\n\n## 1. 概述\n\n硬件平台 RK3568，Ubuntu 20.04。\n\n"
        "## 2. 资源\n\n`GpioController` 管理 GPIO28。\n",
        encoding="utf-8",
    )
    dry = import_docs_memory("proj", [str(docs)], vault_root=vault, dry_run=True)
    assert dry.ok, dry.to_dict()
    assert dry.data["dry_run"] is True
    assert dry.data["sections"] >= 2
    assert not (load_memory("proj", vault_root=vault).data.get("records") or [])

    written = import_docs_memory("proj", [str(docs)], vault_root=vault)
    assert written.ok, written.to_dict()
    assert written.data["written"] >= 2
    records = load_memory("proj", vault_root=vault).data["records"]
    summaries = " ".join(str(r.get("summary") or "") for r in records)
    assert "RK3568" in summaries and "GpioController" in summaries
    assert any("GPIO28" in (r.get("anchors") or []) for r in records)
    recent = recent_memory("proj", vault_root=vault, exclude_stages={"docs-import"})
    assert not (recent.data.get("records") or [])

    again = import_docs_memory("proj", [str(docs)], vault_root=vault)
    assert again.ok
    assert again.data["skipped"] >= 2


def test_import_docs_memory_rejects_missing_path(tmp_path):
    from aiflow.tools.memory_store import import_docs_memory

    vault = _vault(tmp_path)
    result = import_docs_memory("proj", ["/no/such/docs"], vault_root=vault)
    assert not result.ok


def test_merge_memory_dry_run_then_write(tmp_path):
    from aiflow.tools.memory_store import load_memory, merge_memory

    vault = _vault(tmp_path)
    older = append_memory(
        "proj", type="risk", summary="old conclusion", anchors=["a.c:1"],
        vault_root=vault,
    ).data["record"]
    newer = append_memory(
        "proj", type="risk", summary="new conclusion", anchors=["a.c:1"],
        vault_root=vault,
    ).data["record"]

    dry = merge_memory(
        "proj", older["id"], newer["id"], reason="superseded by newer",
        vault_root=vault,
    )
    assert dry.ok, dry.to_dict()
    assert dry.data["dry_run"] is True
    records = {r["id"]: r for r in load_memory("proj", vault_root=vault).data["records"]}
    assert records[older["id"]].get("status") != "superseded"

    written = merge_memory(
        "proj", older["id"], newer["id"], reason="superseded by newer",
        vault_root=vault, dry_run=False,
    )
    assert written.ok, written.to_dict()
    records = {r["id"]: r for r in load_memory("proj", vault_root=vault).data["records"]}
    assert records[older["id"]]["status"] == "superseded"
    assert records[older["id"]]["superseded_by"] == newer["id"]
    assert records[older["id"]]["supersede_reason"] == "superseded by newer"
    assert older["id"] in records[newer["id"]]["merged_from"]


def test_merge_memory_rejects_invalid_targets(tmp_path):
    from aiflow.tools.memory_store import merge_memory

    vault = _vault(tmp_path)
    older = append_memory("proj", type="risk", summary="old", vault_root=vault).data["record"]
    newer = append_memory("proj", type="risk", summary="new", vault_root=vault).data["record"]

    assert not merge_memory("proj", older["id"], older["id"], vault_root=vault).ok
    assert not merge_memory("proj", "missing-id", newer["id"], vault_root=vault).ok
    assert not merge_memory("proj", newer["id"], "missing-id", vault_root=vault).ok
    assert merge_memory(
        "proj", older["id"], newer["id"], vault_root=vault, dry_run=False,
    ).ok
    assert not merge_memory("proj", older["id"], newer["id"], vault_root=vault).ok


def test_doctor_memory_reports_duplicates_and_rag(tmp_path, monkeypatch):
    from aiflow.tools.memory_store import doctor_memory

    vault = _vault(tmp_path)
    first = append_memory(
        "proj", type="risk", summary="same risk", anchors=["a.c:1"],
        vault_root=vault,
    )
    assert first.ok
    path = memory_path("proj", vault_root=vault)
    lines = path.read_text(encoding="utf-8").splitlines()
    dup = json.loads(lines[-1])
    dup["id"] = "MEM-duplicate"
    dup["hash"] = "manual-duplicate"
    path.write_text("\n".join([*lines, json.dumps(dup)]) + "\n", encoding="utf-8")

    monkeypatch.setenv("AIFLOW_RAG_MIN_FREE_MB", "0")
    d = doctor_memory("proj", vault_root=vault)
    assert d.ok, d.to_dict()
    assert d.data["active"] == 2
    assert any(len(ids) == 2 for ids in d.data["duplicate_summaries"])
    assert d.data["rag"]["min_free_mb"] == 0
    assert "model_present" in d.data["rag"]


def test_memory_conflicts_suggests_supersede(tmp_path):
    from aiflow.tools.memory_store import memory_conflicts

    vault = _vault(tmp_path)
    assert append_memory(
        "proj", type="risk", summary="old conclusion",
        anchors=["a.c:1"], vault_root=vault,
    ).ok
    assert append_memory(
        "proj", type="risk", summary="new conclusion",
        anchors=["a.c:1"], vault_root=vault,
    ).ok

    r = memory_conflicts("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["count"] >= 1
    item = r.data["conflicts"][0]
    assert item["kind"] == "shared_anchor"
    assert item["anchor"] == "a.c:1"
    assert "supersede" in item["suggested"]


def test_append_and_recent(tmp_path):
    vault = _vault(tmp_path)
    r = append_memory(
        "proj",
        type="risk",
        summary="R1: protocol length used as memcpy length",
        anchors=["InPlcComm.c:132"],
        task="T-1",
        stage="risks",
        role="reviewer",
        evidence_refs=["InPlcComm.c:132"],
        vault_root=vault,
    )
    assert r.ok and r.data["skipped"] is False

    recent = recent_memory("proj", limit=5, vault_root=vault)
    assert recent.ok
    assert recent.data["count"] == 1
    rec = recent.data["records"][0]
    assert rec["type"] == "risk" and rec["stage"] == "risks"
    assert rec["summary"].startswith("R1")


def test_duplicate_hash_is_skipped(tmp_path):
    vault = _vault(tmp_path)
    kwargs = dict(
        type="summary", summary="same summary", task="T-1", stage="scope",
        vault_root=vault,
    )
    first = append_memory("proj", **kwargs)
    second = append_memory("proj", **kwargs)
    assert first.ok and first.data["skipped"] is False
    assert second.ok and second.data["skipped"] is True
    lines = memory_path("proj", vault_root=vault).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1


def test_superseded_hash_does_not_block_rebuild(tmp_path):
    from aiflow.tools.memory_store import supersede_memory

    vault = _vault(tmp_path)
    kwargs = dict(
        type="code-map", summary="uart map", anchors=["uart.c:1"],
        task="T-1", vault_root=vault,
    )
    first = append_memory("proj", **kwargs)
    assert first.ok and first.data["skipped"] is False
    sid = first.data["record"]["id"]
    assert supersede_memory(
        "proj", sid, reason="rebuild", vault_root=vault, dry_run=False,
    ).ok

    again = append_memory("proj", **kwargs)
    assert again.ok and again.data["skipped"] is False
    records = [
        json.loads(line)
        for line in memory_path("proj", vault_root=vault).read_text(encoding="utf-8").splitlines()
    ]
    assert len([
        r for r in records if str(r.get("status") or "active") != "superseded"
    ]) == 1


def test_invalid_type_and_missing_project(tmp_path):
    vault = _vault(tmp_path)
    bad = append_memory("proj", type="nope", summary="x", vault_root=vault)
    assert not bad.ok

    missing = append_memory("missing", type="summary", summary="x", vault_root=vault)
    assert not missing.ok


def test_compact_summary_strips_frontmatter_and_limits(tmp_path):
    from aiflow.tools.memory_store import compact_summary

    text = "---\ntask_id: T\n---\n# Title\n\nbody " + "x" * 1000
    out = compact_summary(text, limit=50)
    assert not out.startswith("---")
    assert len(out) <= 51  # 50 + ellipsis
    assert out.endswith("…")


def test_record_is_json_line(tmp_path):
    vault = _vault(tmp_path)
    append_memory("proj", type="decision", summary="D1", vault_root=vault)
    raw = memory_path("proj", vault_root=vault).read_text(encoding="utf-8").strip()
    rec = json.loads(raw)
    for key in ("id", "type", "summary", "created_at", "hash"):
        assert key in rec

def test_backfill_imports_existing_assets_and_is_idempotent(tmp_path):
    from aiflow.tools.memory_store import backfill_memory

    vault = _vault(tmp_path)
    project_dir = vault / "projects" / "proj"
    task = project_dir / "handoffs" / "T-1"
    task.mkdir(parents=True)
    (task / "summary.md").write_text(
        "---\ntask_id: T-1\nauthor_role: architect\nconfidence: inferred\n"
        "evidence_refs: [app.c:1]\n---\n# Summary\n\nR1 body\n",
        encoding="utf-8",
    )
    (task / "risks.md").write_text(
        "---\ntask_id: T-1\n---\n# Risks\n\nR1 memcpy length\n", encoding="utf-8",
    )
    (project_dir / "knowledge" / "decisions.md").write_text(
        "## D1\n\nuse qmake\n", encoding="utf-8",
    )

    r = backfill_memory("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["written"] >= 3
    recent = recent_memory("proj", limit=10, vault_root=vault)
    types = {rec["type"] for rec in recent.data["records"]}
    assert "risk" in types and "decision" in types

    again = backfill_memory("proj", vault_root=vault)
    assert again.ok
    assert again.data["written"] == 0
    assert again.data["skipped"] >= 3


def test_backfill_dry_run_writes_nothing(tmp_path):
    from aiflow.tools.memory_store import backfill_memory

    vault = _vault(tmp_path)
    task = vault / "projects" / "proj" / "handoffs" / "T-1"
    task.mkdir(parents=True)
    (task / "summary.md").write_text("# Summary\n\nbody\n", encoding="utf-8")

    r = backfill_memory("proj", vault_root=vault, dry_run=True)
    assert r.ok and r.data["written"] >= 1
    assert not memory_path("proj", vault_root=vault).exists()


def test_cli_project_memory_backfill(tmp_path, capsys):
    from aiflow.cli import main

    vault = _vault(tmp_path)
    task = vault / "projects" / "proj" / "handoffs" / "T-1"
    task.mkdir(parents=True)
    (task / "summary.md").write_text("# Summary\n\nbody\n", encoding="utf-8")

    rc = main([
        "project", "memory", "backfill", "--project", "proj",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["written"] >= 1
