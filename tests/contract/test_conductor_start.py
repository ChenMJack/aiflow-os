"""P0：`aiflow conductor start` 契约。

覆盖：一键 onboarding、intent→playbook/phase、dry-run 零写入、
resume 复用 active_task、未知 playbook / --no-attach 失败。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from aiflow.core.paths import workspace_dir_for
from aiflow.tools.conductor import conductor_context, conductor_start

ROOT = Path(__file__).resolve().parents[2]
REAL_VAULT = ROOT / "vault"


def _setup(tmp_path: Path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    src = root / "src"
    src.mkdir()
    (src / "main.c").write_text(
        "int lcd_update(void) { return 0; }\n"
        "int main(void) { return lcd_update(); }\n",
        encoding="utf-8",
    )

    data = tmp_path / "data"
    ws = workspace_dir_for(root, data_root=data)
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 1\n"
        "project:\n"
        "  name: demo\n"
        f"  type: c-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  adapter: qmake\n"
        "deploy:\n"
        "  adapter: ssh\n",
        encoding="utf-8",
    )

    vault = tmp_path / "vault"
    shutil.copytree(REAL_VAULT / "playbooks", vault / "playbooks")
    shutil.copytree(REAL_VAULT / "roles", vault / "roles")
    return root, data, profile, vault


def _start(profile, data, vault, **kwargs):
    return conductor_start(
        profile=str(profile),
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
        **kwargs,
    )


def _state(vault: Path, project: str = "demo") -> dict:
    return yaml.safe_load(
        (vault / "projects" / project / "state.yaml").read_text(encoding="utf-8")
    )


def test_onboard_creates_task_state_packet_and_events(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="onboard")
    assert r.ok, r.to_dict()

    st = _state(vault)
    p = st["project"]
    assert p["playbook"] == "existing_code_onboarding"
    assert p["phase"] == "code_init"
    assert p["active_task"].startswith("T-ONBOARD-")
    assert p["roles_used"] == ["project-analyst"]

    task = p["active_task"]
    task_dir = vault / "projects" / "demo" / "handoffs" / task
    assert (task_dir / "task.md").is_file()
    packet = (task_dir / "packet.md").read_text(encoding="utf-8")
    assert "existing_code_onboarding" in packet
    assert "第一个动作" in packet
    assert "不要再手工跑 brief/doctor/analyze" in packet

    lines = (vault / "projects" / "demo" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    events = [json.loads(x) for x in lines]
    assert any(e["event"] == "conductor_start" for e in events)
    assert any(e["event"] == "route" for e in events)


def test_architecture_intent_selects_playbook_and_phase(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    st = _state(vault)["project"]
    assert st["playbook"] == "architecture_review"
    assert st["phase"] == "requirement"
    assert st["roles_used"] == ["architect", "reviewer"]


def test_packet_shows_updated_state(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    packet = r.data["packet"]
    assert "phase=`requirement`" in packet
    assert f"active_task=`{r.data['task']}`" in packet


def test_switching_playbook_creates_new_task(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, intent="onboard")
    assert first.ok, first.to_dict()
    second = _start(profile, data, vault, intent="architecture")
    assert second.ok, second.to_dict()
    assert second.data["task"] != first.data["task"]
    assert (vault / "projects" / "demo" / "handoffs" / first.data["task"] / "task.md").is_file()
    assert (vault / "projects" / "demo" / "handoffs" / second.data["task"] / "task.md").is_file()


def test_dry_run_writes_nothing(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="onboard", dry_run=True)
    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is True
    assert not (vault / "projects" / "demo" / "state.yaml").exists()
    assert not (vault / "projects" / "demo" / "handoffs").exists()


def test_resume_reuses_active_task(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, intent="onboard")
    assert first.ok, first.to_dict()
    task = first.data["task"]
    assert (vault / "projects" / "demo" / "handoffs" / task / "task.md").is_file()

    second = _start(profile, data, vault, intent="onboard")
    assert second.ok, second.to_dict()
    assert second.data["task"] == task
    assert second.data["changed"] == {}


def test_context_returns_hits_and_modules(tmp_path):
    _root, _data, profile, _vault = _setup(tmp_path)
    r = conductor_context(profile=str(profile), query="lcd_update")
    assert r.ok, r.to_dict()
    assert r.data["count"] >= 1
    assert any(h["file"].endswith("main.c") for h in r.data["results"])
    assert "Conductor context" in r.data["markdown"]
    assert "lcd_update" in r.data["markdown"]
    assert r.data["modules"], "analyze should produce module metadata"


def test_context_auto_analyzes_when_index_missing(tmp_path):
    _root, _data, profile, _vault = _setup(tmp_path)
    assert not (profile.parent / "project.yaml").exists()
    r = conductor_context(profile=str(profile), query="lcd_update")
    assert r.ok, r.to_dict()
    assert (profile.parent / "project.yaml").exists()


def test_context_empty_query_is_rejected(tmp_path):
    _root, _data, profile, _vault = _setup(tmp_path)
    r = conductor_context(profile=str(profile), query="   ")
    assert not r.ok


def test_reuses_attached_project_name(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, project="custom-name", intent="onboard")
    assert first.ok, first.to_dict()
    assert first.data["project"] == "custom-name"

    second = _start(profile, data, vault, intent="onboard")
    assert second.ok, second.to_dict()
    assert second.data["project"] == "custom-name"
    assert second.data["task"] == first.data["task"]


def test_unknown_playbook_is_rejected(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, playbook="no_such_playbook")
    assert not r.ok


def test_no_attach_requires_existing_project(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, attach=False)
    assert not r.ok