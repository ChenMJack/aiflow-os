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
