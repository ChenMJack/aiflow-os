"""P4-7 契约：anchor-aware recall。

位置：tests/contract/test_recall.py
契约：
  1) 跨 vault 记忆（决策/需求/会话）、workspace knowledge/cases、references；
  2) 关键词 + anchors（anchor:xxx / @xxx）评分；
  3) 只读；缺项目/非法项目名拒绝；
  4) CLI recall 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core.paths import workspace_dir_for
from aiflow.tools.memory import remember
from aiflow.tools.memory_store import append_memory
from aiflow.tools.project import attach_project
from aiflow.tools.recall import recall


def _setup(tmp_path: Path) -> tuple[Path, Path, Path]:
    code = tmp_path / "company" / "proj"
    code.mkdir(parents=True)
    vault = tmp_path / "vault"
    data = tmp_path / "data"
    assert attach_project(code, name="proj", vault_root=vault, data_root=data).ok

    assert remember(
        "proj", type="decision", title="UART DMA fix", summary="DMA on UART",
        details="uart dma anchor", anchors=["uart", "dma"], yes=True, vault_root=vault,
    ).ok
    assert remember(
        "proj", type="requirement", title="UART timeout", summary="uart timeout",
        anchors=["uart"], yes=True, vault_root=vault,
    ).ok
    assert remember(
        "proj", type="session", title="Boot log", summary="uart boot",
        anchors=["boot"], yes=True, vault_root=vault,
    ).ok
    assert append_memory(
        "proj", type="summary", summary="UART parser handles frames",
        anchors=["parser.c"], vault_root=vault,
    ).ok

    workspace = workspace_dir_for(code, data_root=data)
    knowledge = workspace / "knowledge"
    knowledge.mkdir(parents=True)
    (knowledge / "decisions.md").write_text(
        "## DEC-ws UART ISR\n\n- anchors: [uart, isr]\n\nuart isr note\n",
        encoding="utf-8",
    )
    cases = workspace / "cases"
    cases.mkdir(parents=True)
    (cases / "uart-case.md").write_text(
        "---\n" + yaml.safe_dump({
            "id": "CASE-1", "title": "UART glitch", "tags": ["uart", "emi"],
        }, sort_keys=False) + "---\nuart case body\n",
        encoding="utf-8",
    )
    refs = workspace / "references"
    refs.mkdir(parents=True)
    (refs / "index.json").write_text(
        json.dumps({
            "schema": "aiflow-references/v1",
            "references": [{
                "title": "UART datasheet", "type": "datasheet",
                "source_path": "/opt/x.pdf", "stored_path": "",
            }],
        }),
        encoding="utf-8",
    )
    return vault, data, workspace


def test_workspace_prefers_registered_profile_dir(tmp_path):
    from aiflow.tools.recall import _workspace

    vault, data, _workspace_dir = _setup(tmp_path)
    custom = tmp_path / "custom_ws"
    custom.mkdir()
    (custom / "profile.yaml").write_text("version: 1\n", encoding="utf-8")
    state_path = vault / "projects" / "proj" / "state.yaml"
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    state.setdefault("project", {}).setdefault("execution", {})["profile"] = str(
        custom / "profile.yaml"
    )
    state_path.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8")

    assert _workspace(vault / "projects" / "proj", data) == custom


def test_recall_expand_anchors_are_opt_in(tmp_path):
    vault, data, _workspace = _setup(tmp_path)
    base = recall("proj", "uart", vault_root=vault, data_root=data)
    synonym_only = recall("proj", "uart", vault_root=vault, data_root=data, expand=True)
    anchored = recall(
        "proj", "uart", vault_root=vault, data_root=data, anchor_expand=True,
    )

    assert base.ok and synonym_only.ok and anchored.ok, anchored.to_dict()
    assert synonym_only.data["expansion"]["terms"] == []
    assert anchored.data["expansion"]["enabled"] is True
    assert "parser" in anchored.data["expansion"]["terms"]
    assert anchored.data["total"] >= base.data["total"]


def test_recall_across_sources(tmp_path):
    vault, data, _workspace = _setup(tmp_path)
    result = recall("proj", "uart", vault_root=vault, data_root=data)

    assert result.ok, result.to_dict()
    kinds = {item["kind"] for item in result.data["results"]}
    assert {"decision", "requirement", "session", "case", "reference"} <= kinds
    assert result.data["total"] >= 6
    assert all(item["score"] > 0 for item in result.data["results"])
    assert result.data["results"][0]["anchors"]


def test_anchor_filter(tmp_path):
    vault, data, _workspace = _setup(tmp_path)

    isr = recall("proj", "anchor:isr", vault_root=vault, data_root=data)
    assert isr.ok
    assert isr.data["results"]
    assert all("isr" in item["anchors"] for item in isr.data["results"])

    dma = recall("proj", "@dma", vault_root=vault, data_root=data)
    assert dma.ok
    assert dma.data["results"]
    assert all("dma" in item["anchors"] for item in dma.data["results"])


def test_limit_and_no_result(tmp_path):
    vault, data, _workspace = _setup(tmp_path)
    limited = recall("proj", "uart", vault_root=vault, data_root=data, limit=1)
    assert limited.ok
    assert limited.data["count"] == 1
    assert limited.data["total"] > 1

    empty = recall("proj", "zzz-no-such-word", vault_root=vault, data_root=data)
    assert empty.ok
    assert empty.data["count"] == 0


def test_missing_and_invalid_project(tmp_path):
    missing = recall("ghost", "uart", vault_root=tmp_path / "vault")
    assert not missing.ok
    assert "not found" in missing.errors[0].message

    invalid = recall("../evil", "uart", vault_root=tmp_path / "vault")
    assert not invalid.ok
    assert "invalid project name" in invalid.errors[0].message


def test_recall_is_read_only(tmp_path):
    vault, data, workspace = _setup(tmp_path)
    roots = [vault, workspace]
    before = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for root in roots
        for path in root.rglob("*") if path.is_file()
    }

    recall("proj", "uart", vault_root=vault, data_root=data)

    after = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for root in roots
        for path in root.rglob("*") if path.is_file()
    }
    assert before == after


def test_cli_recall(tmp_path, capsys):
    from aiflow.cli import main

    vault, data, _workspace = _setup(tmp_path)
    rc = main([
        "recall", "--project", "proj", "--query", "uart",
        "--vault-root", str(vault), "--data-root", str(data),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0
    assert payload["data"]["project"] == "proj"
    assert payload["data"]["count"] >= 1

# ---------- 记忆流（knowledge/memory.jsonl）接入 ----------

def test_recall_includes_compact_memory(tmp_path):
    from aiflow.tools.memory_store import append_memory

    vault, data, _workspace = _setup(tmp_path)
    assert append_memory(
        "proj", type="risk", summary="UART DMA overflow in tx path",
        anchors=["uart", "dma"], task="T-1", stage="risks", role="reviewer",
        evidence_refs=["uart.c:42"], vault_root=vault,
    ).ok

    r = recall("proj", "uart dma", vault_root=vault, data_root=data)
    assert r.ok, r.to_dict()
    memory = [m for m in r.data["results"] if m.get("kind") == "memory"]
    assert memory, r.data["results"]
    assert memory[0]["memory_id"]
    assert memory[0]["type"] == "risk"
    assert r.data["memory_records"] >= 1


def test_recall_memory_anchor_filter(tmp_path):
    from aiflow.tools.memory_store import append_memory

    vault, data, _workspace = _setup(tmp_path)
    assert append_memory(
        "proj", type="risk", summary="protocol length bug",
        anchors=["InPlcComm.c:132"], task="T-1", stage="risks",
        vault_root=vault,
    ).ok

    r = recall("proj", "anchor:InPlcComm.c:132", vault_root=vault, data_root=data)
    assert r.ok, r.to_dict()
    assert any(m.get("kind") == "memory" for m in r.data["results"])


def test_recall_chinese_bigrams_match_memory(tmp_path):
    from aiflow.tools.memory_store import append_memory

    vault, data, _workspace = _setup(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="入口 app_init 初始化链",
        anchors=["入口"], task="T-1", stage="architecture",
        vault_root=vault,
    ).ok

    r = recall("proj", "入口和初始化链是什么？", vault_root=vault, data_root=data)
    assert r.ok, r.to_dict()
    assert any(m.get("kind") == "memory" for m in r.data["results"])


def test_merge_memory_rag_keeps_lexical_order():
    from aiflow.tools.recall import _merge_memory_rag

    matches = [{
        "kind": "memory", "memory_id": "M1", "score": 5, "lexical_score": 5,
        "sources": ["memory"], "summary": "x",
    }]
    _merge_memory_rag(
        matches,
        [
            {"memory_id": "M1", "vector_score": 0.9},
            {"memory_id": "M2", "vector_score": 0.8, "summary": "y", "type": "risk"},
            {"memory_id": "M3", "vector_score": 0.1, "summary": "low"},
        ],
        memory_file="/memory.jsonl",
    )
    assert matches[0]["score"] == 5
    assert matches[0]["vector_score"] == 0.9
    assert "memory-rag" in matches[0]["sources"]
    added = next(m for m in matches if m.get("memory_id") == "M2")
    assert added["kind"] == "memory"
    assert added["score"] < 5
    assert added["lexical_score"] == 0
    assert not any(m.get("memory_id") == "M3" for m in matches)


def test_merge_memory_rag_vector_only_below_all_lexical():
    from aiflow.tools.recall import _merge_memory_rag

    matches = [
        {"kind": "memory", "memory_id": "M1", "score": 3, "sources": ["memory"], "summary": "a"},
        {"kind": "session", "memory_id": "M2", "score": 2, "sources": ["memory"], "summary": "b"},
    ]
    _merge_memory_rag(
        matches,
        [{"memory_id": "M9", "vector_score": 0.55, "summary": "vector only", "type": "summary"}],
        memory_file="/memory.jsonl",
    )
    added = next(m for m in matches if m.get("memory_id") == "M9")
    assert added["score"] == 1
    assert [m["memory_id"] for m in sorted(matches, key=lambda m: -m["score"])] == ["M1", "M2", "M9"]


def test_dedupe_memory_keeps_stronger_exact_duplicate():
    from aiflow.tools.recall import _dedupe_memory

    weaker = {"kind": "memory", "summary": "same  summary", "score": 2}
    stronger = {"kind": "memory", "summary": "same summary", "score": 5}
    doc = {"kind": "session", "summary": "same summary", "score": 9}
    out = _dedupe_memory([weaker, stronger, doc])
    assert stronger in out
    assert weaker not in out
    assert doc in out


def test_choose_strategy_routes_anchors_and_rag():
    from aiflow.tools.recall import choose_strategy

    assert choose_strategy("anchor:uart 的相关记录", with_rag=True)[0] == "lexical"
    assert choose_strategy("上次改的是哪个窗口？", with_rag=True)[0] == "hybrid"
    assert choose_strategy("上次改的是哪个窗口？", with_rag=False)[0] == "lexical"


def test_recall_strategy_lexical_skips_memory_vector(tmp_path, monkeypatch):
    import aiflow.cognition.rag.memory_index as memory_index

    vault, data, _workspace = _setup(tmp_path)
    calls: list[int] = []
    monkeypatch.setattr(memory_index, "search_memory_index", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(
        "aiflow.tools.recall._rag_matches",
        lambda *a, **k: ([], {"ok": False, "reason": "test"}, []),
    )

    r = recall(
        "proj", "uart", vault_root=vault, data_root=data,
        with_rag=True, strategy="lexical",
    )
    assert r.ok, r.to_dict()
    assert not calls
    assert r.data["strategy"] == {
        "requested": "lexical", "used": "lexical", "reason": "explicit",
    }


def test_recall_rerank_strategy_falls_back_to_hybrid(tmp_path, monkeypatch):
    import aiflow.cognition.rag.memory_index as memory_index
    import aiflow.cognition.rag.rerank as rerank_mod

    vault, data, _workspace = _setup(tmp_path)
    monkeypatch.setattr(rerank_mod, "available", lambda: False)
    monkeypatch.setattr(
        memory_index, "search_memory_index",
        lambda *a, **k: type("R", (), {
            "ok": False, "errors": [type("E", (), {"message": "no index"})()], "data": {},
        })(),
    )
    monkeypatch.setattr(
        "aiflow.tools.recall._rag_matches",
        lambda *a, **k: ([], {"ok": False, "reason": "test"}, []),
    )

    r = recall("proj", "uart", vault_root=vault, data_root=data, strategy="rerank")
    assert r.ok, r.to_dict()
    assert r.data["strategy"]["requested"] == "rerank"
    assert r.data["strategy"]["used"] == "hybrid"
    assert any("reranker" in w for w in r.data["warnings"])


def test_recall_rerank_reorders_fused_top(tmp_path, monkeypatch):
    import aiflow.cognition.rag.memory_index as memory_index
    import aiflow.cognition.rag.rerank as rerank_mod

    vault, data, _workspace = _setup(tmp_path)
    monkeypatch.setattr(rerank_mod, "available", lambda: True)
    monkeypatch.setattr(
        rerank_mod, "rerank",
        lambda query, candidates, top_k=None: [float(i) for i in range(len(candidates))],
    )
    monkeypatch.setattr(
        memory_index, "search_memory_index",
        lambda *a, **k: type("R", (), {
            "ok": False, "errors": [type("E", (), {"message": "no index"})()], "data": {},
        })(),
    )
    monkeypatch.setattr(
        "aiflow.tools.recall._rag_matches",
        lambda *a, **k: ([], {"ok": False, "reason": "test"}, []),
    )

    r = recall("proj", "uart", vault_root=vault, data_root=data, strategy="rerank")
    assert r.ok, r.to_dict()
    assert r.data["strategy"]["used"] == "rerank"
    assert r.data["rerank"]["ok"] is True
    results = r.data["results"]
    assert results
    assert all(item["rerank_score"] is not None for item in results)
    scores = [item["rerank_score"] for item in results]
    assert scores == sorted(scores, reverse=True)


def test_synonym_terms_are_deterministic():
    from aiflow.tools.recall import _synonym_terms

    assert "commit" in _synonym_terms("提交号是多少？")
    assert "round 4" in _synonym_terms("第四轮窗口加固")
    assert "宏" in _synonym_terms("统一写法是什么？")
    assert "宏" in _synonym_terms("这些宏怎么统一")
    assert "ip" in _synonym_terms("网络地址是多少？")
    assert _synonym_terms("普通问题") == []


def test_recall_expand_maps_commit_and_ordinal(tmp_path):
    vault, data, _workspace = _setup(tmp_path)
    assert append_memory(
        "proj", type="summary", summary="Git build: commit: `abc1234` 宏重构",
        vault_root=vault,
    ).ok
    assert append_memory(
        "proj", type="summary", summary="round 4: winFilePath.c guard",
        vault_root=vault,
    ).ok

    plain = recall("proj", "提交号是多少？", vault_root=vault, data_root=data)
    assert not any("abc1234" in str(r.get("summary")) for r in plain.data["results"])
    expanded = recall("proj", "提交号是多少？", vault_root=vault, data_root=data, expand=True)
    assert expanded.data["expansion"]["synonyms"] == ["commit"]
    assert any("abc1234" in str(r.get("summary")) for r in expanded.data["results"])

    plain_ord = recall("proj", "第四轮加固改了哪个文件？", vault_root=vault, data_root=data)
    assert not any("winFilePath.c" in str(r.get("summary")) for r in plain_ord.data["results"])
    expanded_ord = recall(
        "proj", "第四轮加固改了哪个文件？", vault_root=vault, data_root=data, expand=True,
    )
    assert expanded_ord.data["expansion"]["synonyms"] == ["round 4"]
    assert any("winFilePath.c" in str(r.get("summary")) for r in expanded_ord.data["results"])


def test_recall_rerank_runtime_failure_keeps_fused_order(tmp_path, monkeypatch):
    import aiflow.cognition.rag.memory_index as memory_index
    import aiflow.cognition.rag.rerank as rerank_mod

    vault, data, _workspace = _setup(tmp_path)
    monkeypatch.setattr(rerank_mod, "available", lambda: True)
    monkeypatch.setattr(rerank_mod, "rerank", lambda *a, **k: None)
    monkeypatch.setattr(
        memory_index, "search_memory_index",
        lambda *a, **k: type("R", (), {
            "ok": False, "errors": [type("E", (), {"message": "no index"})()], "data": {},
        })(),
    )
    monkeypatch.setattr(
        "aiflow.tools.recall._rag_matches",
        lambda *a, **k: ([], {"ok": False, "reason": "test"}, []),
    )

    r = recall("proj", "uart", vault_root=vault, data_root=data, strategy="rerank")
    assert r.ok, r.to_dict()
    assert r.data["strategy"]["used"] == "hybrid"
    assert r.data["rerank"]["ok"] is False
    assert any("rerank failed" in w for w in r.data["warnings"])
    assert all(item["rerank_score"] is None for item in r.data["results"])


def test_recall_memory_rag_boosts_and_marks_source(tmp_path, monkeypatch):
    import aiflow.cognition.rag.memory_index as memory_index
    from aiflow.tools.memory_store import append_memory

    vault, data, _workspace = _setup(tmp_path)
    record = append_memory(
        "proj", type="risk", summary="R1 malloc unchecked",
        anchors=["R1"], task="T-1", stage="risks", role="reviewer",
        vault_root=vault,
    ).data["record"]

    class Fake:
        ok = True
        data = {
            "path": "fake-memory-index",
            "results": [{
                "memory_id": record["id"], "type": "risk",
                "summary": "R1 malloc unchecked", "anchors": ["R1"],
                "evidence_refs": [], "task": "T-1", "stage": "risks",
                "role": "reviewer", "vector_score": 0.9,
                "created_at": record["created_at"], "confidence": "inferred",
            }],
        }

    monkeypatch.setattr(memory_index, "search_memory_index", lambda *a, **k: Fake())
    monkeypatch.setattr(
        "aiflow.tools.recall._rag_matches",
        lambda *a, **k: ([], {"ok": False, "reason": "test"}, []),
    )

    r = recall("proj", "R1", vault_root=vault, data_root=data, with_rag=True)
    assert r.ok, r.to_dict()
    assert r.data["memory_rag"]["ok"] is True
    memory = [
        m for m in r.data["results"]
        if m.get("kind") == "memory" and m.get("memory_id") == record["id"]
    ]
    assert memory
    assert "memory-rag" in memory[0]["sources"]
    assert memory[0]["vector_score"] == 0.9


def test_recall_skips_superseded_memory(tmp_path):
    from aiflow.tools.memory_store import append_memory, supersede_memory

    vault, data, _workspace = _setup(tmp_path)
    record = append_memory(
        "proj", type="risk", summary="UART R1", anchors=["uart"],
        vault_root=vault,
    ).data["record"]

    first = recall("proj", "uart", vault_root=vault, data_root=data)
    assert any(m.get("memory_id") == record["id"] for m in first.data["results"])

    supersede_memory("proj", record["id"], vault_root=vault, dry_run=False)
    second = recall("proj", "uart", vault_root=vault, data_root=data)
    assert not any(m.get("memory_id") == record["id"] for m in second.data["results"])
