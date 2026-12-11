"""Phase B: stage finish → memory candidates → user confirm."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core.paths import workspace_dir_for
from aiflow.tools.conductor import (
    conductor_stage_finish as _stage_finish_raw,
    conductor_stage_start,
    conductor_start,
)
from aiflow.tools.memory_candidates import (
    confirm_candidates,
    discard_candidates,
    list_candidates,
)


def _finish_with_roles(*, project, stage_id, vault_root, **kwargs):
    """Finish a stage with the role lifecycle it now requires (ADR-118)."""
    from aiflow.tools.conductor import conductor_role_end, conductor_role_start

    vault = Path(vault_root)
    state = yaml.safe_load(
        (vault / "projects" / project / "state.yaml").read_text(encoding="utf-8")
    )
    pb_name = (state.get("project") or {}).get("playbook")
    pb = yaml.safe_load(
        (vault / "playbooks" / f"{pb_name}.yaml").read_text(encoding="utf-8")
    )
    stage = next(
        s for s in pb.get("stages") or [] if s.get("id") == stage_id
    )
    role = str(stage.get("role") or "conductor")
    if role != "conductor" and not kwargs.get("dry_run"):
        execution = str(
            stage.get("execution") or ("hat" if role == "developer" else "agent")
        )
        rs = conductor_role_start(
            project=project, stage_id=stage_id, role=role,
            execution=execution, vault_root=vault_root,
        )
        assert rs.ok, rs.to_dict()
        re_ = conductor_role_end(
            project=project, stage_id=stage_id, role=role,
            status="done", vault_root=vault_root,
        )
        assert re_.ok, re_.to_dict()
    return _stage_finish_raw(
        project=project, stage_id=stage_id, vault_root=vault_root, **kwargs,
    )


def _setup(tmp_path: Path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    src = root / "src"
    src.mkdir()
    (src / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")

    data = tmp_path / "data"
    ws = workspace_dir_for(root, data_root=data)
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        "  name: demo\n"
        "  type: c-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  adapter: qmake\n"
        "deploy:\n"
        "  adapter: ssh\n",
        encoding="utf-8",
    )
    vault = tmp_path / "vault"
    return root, data, profile, vault


def _finish_scope(profile, data, vault):
    r = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="architecture", playbook="architecture_review",
    )
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    scope = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    text = scope.read_text(encoding="utf-8")
    text = text.replace(
        "Created by `aiflow conductor stage start`.",
        "## Findings\n\n- verified: scope is ready",
    )
    scope.write_text(text, encoding="utf-8")
    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    return task, f


def test_stage_finish_writes_pending_candidates(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    task, f = _finish_scope(profile, data, vault)

    assert f.data["candidates"]["written"] is True
    path = Path(f.data["candidates"]["path"])
    assert path.is_file()
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert payload["task"] == task
    assert payload["stage"] == "scope"
    assert payload["candidates"][0]["status"] == "pending"
    assert payload["candidates"][0]["source"].endswith("architecture-scope.md")

    listing = list_candidates("demo", vault_root=vault)
    assert listing.ok, listing.to_dict()
    assert listing.data["items"][0]["pending"] == 1


def test_confirm_dry_run_does_not_write_memory(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    task, _f = _finish_scope(profile, data, vault)
    file_name = f"{task}-scope.yaml"

    r = confirm_candidates("demo", file_name, vault_root=vault, yes=False)

    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is True
    assert r.data["results"][0]["ok"] is True
    assert not list((vault / "projects" / "demo" / "knowledge" / "sessions").glob("*.md"))
    payload = yaml.safe_load(
        (vault / "projects" / "demo" / "knowledge" / "candidates" / file_name)
        .read_text(encoding="utf-8")
    )
    assert payload["candidates"][0]["status"] == "pending"


def test_confirm_yes_writes_memory_and_marks_confirmed(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    task, _f = _finish_scope(profile, data, vault)
    file_name = f"{task}-scope.yaml"

    r = confirm_candidates("demo", file_name, vault_root=vault, yes=True)

    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is False
    assert r.data["results"][0]["ok"] is True
    sessions = list((vault / "projects" / "demo" / "knowledge" / "sessions").glob("*.md"))
    assert sessions
    payload = yaml.safe_load(
        (vault / "projects" / "demo" / "knowledge" / "candidates" / file_name)
        .read_text(encoding="utf-8")
    )
    assert payload["candidates"][0]["status"] == "confirmed"


def test_truncate_details_stops_at_line_boundary():
    from aiflow.tools.memory_candidates import _truncate_details

    body = "\n".join(f"line {i} " + "x" * 20 for i in range(200))
    out = _truncate_details(body, "handoffs/x.md", limit=200)
    prefix, marker, _ = out.partition("\n\n[truncated at 200 chars; full text: handoffs/x.md]")
    assert marker
    assert prefix.splitlines()[-1].startswith("line ")
    assert len(prefix) <= 200


def test_discard_candidates_dry_run_and_yes(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    task, _f = _finish_scope(profile, data, vault)
    file_name = f"{task}-scope.yaml"

    dry = discard_candidates("demo", file_name, reason="superseded", vault_root=vault)
    assert dry.ok, dry.to_dict()
    assert dry.data["dry_run"] is True
    listed = list_candidates("demo", vault_root=vault)
    assert listed.data["items"][0]["pending"] == 1

    done = discard_candidates(
        "demo", file_name, reason="superseded", vault_root=vault, yes=True,
    )
    assert done.ok, done.to_dict()
    assert done.data["dry_run"] is False
    listed = list_candidates("demo", vault_root=vault)
    assert listed.data["items"][0]["pending"] == 0

    payload = yaml.safe_load(
        (vault / "projects" / "demo" / "knowledge" / "candidates" / file_name)
        .read_text(encoding="utf-8")
    )
    candidate = payload["candidates"][0]
    assert candidate["status"] == "discarded"
    assert candidate["discard_reason"] == "superseded"
    assert candidate["discarded_at"]


def test_cli_discard_candidates(tmp_path, capsys):
    from aiflow.cli import main

    _root, data, profile, vault = _setup(tmp_path)
    task, _f = _finish_scope(profile, data, vault)
    file_name = f"{task}-scope.yaml"
    rc = main([
        "project", "candidates", "discard",
        "--project", "demo", "--file", file_name,
        "--reason", "superseded", "--vault-root", str(vault), "--yes",
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert payload["data"]["discarded"]
    assert payload["data"]["dry_run"] is False
