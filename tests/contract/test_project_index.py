"""项目记忆索引：handoffs/events → knowledge/index.json。"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.tools.project import attach_project
from aiflow.tools.project_index import build_index, show_index


def _setup(tmp_path: Path):
    code = tmp_path / "company" / "proj"
    code.mkdir(parents=True)
    (code / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    vault = tmp_path / "vault"
    assert attach_project(code, name="proj", vault_root=vault, data_root=tmp_path / "data").ok
    project_dir = vault / "projects" / "proj"
    task_dir = project_dir / "handoffs" / "T-1"
    task_dir.mkdir(parents=True)
    fm = {
        "task_id": "T-1", "author_role": "architect", "created_at": "2026-12-03",
        "status": "approved",
        "evidence_refs": ["company/proj/main.c:12-20", "knowledge/decisions.md"],
        "confidence": "verified",
    }
    (task_dir / "architecture.md").write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n# Architecture\n",
        encoding="utf-8",
    )
    (task_dir / "doctor.json").write_text("{}", encoding="utf-8")
    (project_dir / "events.jsonl").write_text(
        "\n".join([
            json.dumps({"ts": "2026-12-03T10:00:00+08:00", "task_id": "T-1",
                        "stage": "architecture", "role": "architect", "event": "stage_start"}),
            json.dumps({"ts": "2026-12-03T10:01:00+08:00", "task_id": "T-1",
                        "stage": "architecture", "role": "architect", "event": "stage_end",
                        "artifacts": ["handoffs/T-1/architecture.md"]}),
        ]) + "\n",
        encoding="utf-8",
    )
    (project_dir / "references").mkdir(exist_ok=True)
    (project_dir / "references" / "index.json").write_text(
        json.dumps({"references": [{"path": "/docs/spec.pdf"}]}), encoding="utf-8",
    )
    return code, vault, project_dir


def test_build_index_tasks_files_and_evidence(tmp_path):
    code, vault, project_dir = _setup(tmp_path)
    r = build_index("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    path = Path(r.data["path"])
    assert path == project_dir / "knowledge" / "index.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["tasks"]["T-1"]["stages"] == ["architecture"]
    assert "architect" in data["tasks"]["T-1"]["roles"]
    assert "handoffs/T-1/architecture.md" in data["tasks"]["T-1"]["artifacts"]
    assert any("main.c" in ref for ref in data["files"])
    assert "handoffs/T-1/doctor.json" in data["files"]
    assert not any(ref.endswith("doctor.js") for ref in data["files"])
    assert data["references"] == ["/docs/spec.pdf"]
    assert sorted(p.name for p in code.iterdir()) == ["main.c"]

    s = show_index("proj", vault_root=vault)
    assert s.ok and s.data["index"]["counts"]["tasks"] == 1

    from aiflow.tools.recall import recall

    by_file = recall("proj", "main.c", vault_root=vault, data_root=tmp_path / "data")
    assert by_file.ok
    assert any(
        r["kind"] == "index-file" and "main.c" in r["title"]
        for r in by_file.data["results"]
    )
    by_task = recall("proj", "T-1", vault_root=vault, data_root=tmp_path / "data")
    assert by_task.ok
    assert any(
        r["kind"] == "index-task" and r["title"] == "T-1"
        for r in by_task.data["results"]
    )


def _add_second_project(tmp_path: Path, vault: Path):
    code = tmp_path / "company" / "proj2"
    code.mkdir(parents=True)
    (code / "uart.c").write_text("void uart_init(void){}\n", encoding="utf-8")
    assert attach_project(code, name="proj2", vault_root=vault, data_root=tmp_path / "data").ok
    project_dir = vault / "projects" / "proj2"
    task_dir = project_dir / "handoffs" / "T-2"
    task_dir.mkdir(parents=True)
    fm = {
        "task_id": "T-2", "author_role": "developer", "created_at": "2026-12-04",
        "status": "approved", "evidence_refs": ["company/proj2/uart.c:1-5"],
        "confidence": "verified",
    }
    (task_dir / "debug.md").write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n# UART\n",
        encoding="utf-8",
    )
    (project_dir / "events.jsonl").write_text(
        json.dumps({"ts": "2026-12-04T10:00:00+08:00", "task_id": "T-2",
                    "stage": "debug", "role": "developer", "event": "stage_end"}) + "\n",
        encoding="utf-8",
    )


def test_project_graph_json_and_mermaid(tmp_path):
    from aiflow.tools.project_index import build_graph

    _code, vault, _project_dir = _setup(tmp_path)
    assert build_index("proj", vault_root=vault).ok

    result = build_graph("proj", vault_root=vault)
    assert result.ok, result.to_dict()
    graph = result.data["graph"]
    node_ids = {node["id"] for node in graph["nodes"]}
    assert {"task:T-1", "role:architect", "stage:architecture"} <= node_ids
    assert any(node_id.startswith("file:") and "main.c" in node_id for node_id in node_ids)
    edge_pairs = {(edge["source"], edge["target"], edge["type"]) for edge in graph["edges"]}
    assert ("task:T-1", "role:architect", "role") in edge_pairs
    assert ("task:T-1", "stage:architecture", "stage") in edge_pairs
    assert any(
        source == "task:T-1" and kind == "file" and "main.c" in target
        for source, target, kind in edge_pairs
    )

    mermaid = build_graph("proj", vault_root=vault, fmt="mermaid")
    assert mermaid.ok
    text = mermaid.data["mermaid"]
    assert text.startswith("graph LR")
    assert 'task T-1' in text and "-->|file|" in text


def test_build_global_index_and_cross_project_recall(tmp_path):
    from aiflow.tools.project_index import build_global_index, show_global_index
    from aiflow.tools.recall import recall

    _code, vault, _project_dir = _setup(tmp_path)
    _add_second_project(tmp_path, vault)

    built = build_global_index(vault_root=vault)
    assert built.ok, built.to_dict()
    data = built.data["index"]
    assert data["counts"]["projects"] == 2
    assert "proj/T-1" in data["tasks"]
    assert "proj2/T-2" in data["tasks"]
    assert any("main.c" in ref for ref in data["files"])
    assert any("uart.c" in ref for ref in data["files"])

    shown = show_global_index(vault_root=vault)
    assert shown.ok and shown.data["index"]["counts"]["projects"] == 2

    by_file = recall("", "uart.c", vault_root=vault, all_projects=True)
    assert by_file.ok, by_file.to_dict()
    hit = next(r for r in by_file.data["results"] if r["kind"] == "global-index-file")
    assert hit["project"] == "proj2"

    by_task = recall("", "T-1", vault_root=vault, all_projects=True)
    assert by_task.ok
    assert any(
        r["kind"] == "global-index-task" and r["title"] == "proj/T-1"
        for r in by_task.data["results"]
    )


def test_global_recall_requires_built_index(tmp_path):
    from aiflow.tools.recall import recall

    _code, vault, _project_dir = _setup(tmp_path)
    r = recall("", "main.c", vault_root=vault, all_projects=True)
    assert not r.ok
    assert "global index not found" in r.errors[0].message


def test_recall_merges_rag_hits_and_marks_sources(tmp_path, monkeypatch):
    from aiflow.cognition.rag import retriever
    from aiflow.core.result import make_success
    from aiflow.tools.recall import recall

    _code, vault, _project_dir = _setup(tmp_path)
    assert build_index("proj", vault_root=vault).ok
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "profile.yaml").write_text("version: 1\nproject:\n  name: proj\n", encoding="utf-8")
    monkeypatch.setattr("aiflow.tools.recall._workspace", lambda *args: workspace)

    def fake_search(profile, query, top_k=5):
        assert "profile.yaml" in profile
        return make_success("rag_search", data={"results": [
            {"file": "company/proj/main.c", "score": 0.2, "snippet": "main.c"},
            {"file": "company/proj/uart.c", "score": 0.4, "snippet": "uart"},
        ]})

    monkeypatch.setattr(retriever, "search_code", fake_search)

    result = recall("proj", "main.c", vault_root=vault, data_root=tmp_path / "data", with_rag=True)
    assert result.ok, result.to_dict()
    assert result.data["rag"]["ok"] is True
    merged = next(r for r in result.data["results"] if r["title"] == "company/proj/main.c")
    assert "rag" in merged["sources"]
    assert any(r["kind"] == "rag-code" and r["title"] == "company/proj/uart.c" for r in result.data["results"])


def test_recall_with_rag_failure_keeps_lexical_results(tmp_path, monkeypatch):
    from aiflow.cognition.rag import retriever
    from aiflow.core.result import make_failure
    from aiflow.tools.recall import recall

    _code, vault, _project_dir = _setup(tmp_path)
    assert build_index("proj", vault_root=vault).ok
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "profile.yaml").write_text("version: 1\n", encoding="utf-8")
    monkeypatch.setattr("aiflow.tools.recall._workspace", lambda *args: workspace)
    monkeypatch.setattr(
        retriever, "search_code",
        lambda *args, **kwargs: make_failure("rag_search", errors=[{"type": "env", "message": "no index"}]),
    )

    result = recall("proj", "main.c", vault_root=vault, with_rag=True)
    assert result.ok
    assert result.data["rag"]["ok"] is False
    assert any("RAG skipped" in warning for warning in result.data["warnings"])
    assert any(r["kind"] == "index-file" for r in result.data["results"])


def test_show_index_missing(tmp_path):
    _code, vault, _project_dir = _setup(tmp_path)
    (vault / "projects" / "proj" / "knowledge" / "index.json").unlink(missing_ok=True)
    r = show_index("proj", vault_root=vault)
    assert not r.ok
    assert "index not found" in r.errors[0].message


def test_cli_project_index_build_show(tmp_path, capsys):
    from aiflow.cli import main

    _code, vault, _project_dir = _setup(tmp_path)
    rc = main(["project", "index", "build", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert payload["data"]["index"]["counts"]["tasks"] == 1

    rc = main(["project", "index", "show", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["index"]["project"] == "proj"


def test_cli_project_graph(tmp_path, capsys):
    from aiflow.cli import main

    _code, vault, _project_dir = _setup(tmp_path)
    assert build_index("proj", vault_root=vault).ok

    rc = main(["project", "index", "graph", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["format"] == "json"
    assert payload["data"]["graph"]["counts"]["nodes"] >= 3

    rc = main([
        "project", "index", "graph", "--project", "proj",
        "--format", "mermaid", "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["mermaid"].startswith("graph LR")


def test_cli_global_index_and_recall(tmp_path, capsys):
    from aiflow.cli import main

    _code, vault, _project_dir = _setup(tmp_path)
    _add_second_project(tmp_path, vault)

    rc = main(["project", "index", "build", "--all", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["index"]["counts"]["projects"] == 2

    rc = main([
        "recall", "--all-projects", "--query", "T-1", "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["all_projects"] is True
    assert any(r["title"] == "proj/T-1" for r in payload["data"]["results"])
