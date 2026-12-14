"""P0：`aiflow conductor start` 契约。

覆盖：一键 onboarding、intent→playbook/phase、dry-run 零写入、
resume 复用 active_task、未知 playbook / --no-attach 失败。
"""
from __future__ import annotations

import io
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import yaml

from aiflow.core.paths import workspace_dir_for
from aiflow.tools.conductor import (
    conductor_context,
    conductor_gate_approve,
    conductor_gate_status,
    conductor_stage_finish as _stage_finish_raw,
    conductor_stage_start,
    conductor_start,
)

ROOT = Path(__file__).resolve().parents[2]
SEED_VAULT = ROOT / "vault_seed"


def _finish_stage(project: str, stage_id: str, vault, task: str, outputs: list[str]):
    """Complete a stage with filled outputs + role lifecycle."""
    assert conductor_stage_start(
        project=project, stage_id=stage_id, vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / project / "handoffs" / task
    for name in outputs:
        _fill_template(hdir / name)
    f = _finish_with_roles(project=project, stage_id=stage_id, vault_root=str(vault))
    assert f.ok, f.to_dict()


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
    shutil.copytree(SEED_VAULT / "playbooks", vault / "playbooks")
    shutil.copytree(SEED_VAULT / "roles", vault / "roles")
    return root, data, profile, vault


_DEFAULT_PLAYBOOK = {
    "architecture": "architecture_review",
    "change": "feature_development",
    "bug": "debug_crash",
    "test": "test_run",
}


def _start(profile, data, vault, **kwargs):
    # Non-onboard intents now require an explicit playbook (ADR-125).
    if "playbook" not in kwargs and kwargs.get("intent") in _DEFAULT_PLAYBOOK:
        kwargs["playbook"] = _DEFAULT_PLAYBOOK[kwargs["intent"]]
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


def _fill_template(path: Path) -> None:
    """把 stage start 生成的占位正文替换成真实内容。"""
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        data["note"] = "verified findings"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "Created by `aiflow conductor stage start`.",
        "## Findings\n\n- verified: real content",
    )
    path.write_text(text, encoding="utf-8")


def test_start_prefers_project_state_profile_over_cwd(tmp_path, monkeypatch):
    root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, intent="onboard")
    assert first.ok, first.to_dict()

    weird = tmp_path / "weird.yaml"
    weird.write_text(
        "version: 1\n"
        "project:\n"
        "  name: weird\n"
        "  type: c-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  adapter: qmake\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "aiflow.tools.conductor.resolve_profile_path", lambda *a, **k: str(weird)
    )

    out = conductor_start(
        project="demo",
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
        dry_run=True,
    )
    assert out.ok, out.to_dict()
    assert Path(out.data["profile"]).resolve() == profile.resolve()


def test_packet_surfaces_missing_build_target(tmp_path: Path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "demo.pro").write_text("TEMPLATE = app\nTARGET = demo\n", encoding="utf-8")
    qmake = tmp_path / "qt-host" / "qmake"
    qmake.parent.mkdir(parents=True)
    qmake.write_text("", encoding="utf-8")

    data = tmp_path / "data"
    ws = workspace_dir_for(root, data_root=data)
    ws.mkdir(parents=True)
    profile = ws / "profile.yaml"
    profile.write_text(
        "version: 2\n"
        "project:\n"
        "  name: demo\n"
        "  type: c-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  host:\n"
        "    adapter: qmake\n"
        f"    qmake: {qmake}\n"
        "    pro_file: demo.pro\n"
        "deploy:\n"
        "  adapter: ssh\n"
        "  host: 192.168.1.10\n"
        "  user: root\n"
        "  target_dir: /opt/demo\n"
        "capabilities:\n"
        "  unknown: []\n",
        encoding="utf-8",
    )
    vault = tmp_path / "vault"
    shutil.copytree(SEED_VAULT / "playbooks", vault / "playbooks")
    shutil.copytree(SEED_VAULT / "roles", vault / "roles")

    started = _start(profile, data, vault)
    assert started.ok, started.to_dict()
    packet = started.data["packet"]
    assert "unknown: build.target" in packet, packet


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
    assert "下一个动作" in packet
    assert "不要再手工跑 brief/doctor/analyze" in packet
    assert "conductor stage start" in packet
    assert "conductor stage finish" in packet
    assert "handoff add" in packet
    assert "规则来源" in packet and "built-in" in packet
    assert "role=conductor" in packet
    assert "state.role 保留上一个 worker 角色" in packet
    assert "role show conductor" not in packet
    assert "conductor 由主 CC 执行" in packet
    # packet 里的命令要自带 vault-root，避免新会话漏掉环境变量时找不到 state
    assert f'--vault-root "{vault}"' in packet
    # retrieve 是位置参数（profile query），不是 --profile
    assert 'aiflow retrieve "' in packet
    assert "aiflow retrieve --profile" not in packet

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
    assert st["phase"] == "code_init"       # 生命周期 phase 不被剧本 stage 覆盖
    assert st["active_stage"] == "scope"
    assert st["roles_used"] == ["architect"]  # 只记实际用过的角色，不含尚未开始的 reviewer


def test_test_intent_selects_test_run_and_tester(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="test")
    assert r.ok, r.to_dict()
    st = _state(vault)["project"]
    assert st["playbook"] == "test_run"
    assert st["active_stage"] == "plan"
    assert st["roles_used"] == ["tester"]
    assert r.data["role"] == "tester"


def test_stage_finish_imports_usage_for_stage_window(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, intent="test")
    assert first.ok, first.to_dict()
    task = first.data["task"]
    assert conductor_stage_start(
        project="demo", stage_id="plan", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task
    _fill_template(hdir / "test-plan.md")

    transcript = tmp_path / "session.jsonl"
    transcript.write_text(
        json.dumps({
            "type": "assistant",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": {
                "usage": {"input_tokens": 123, "output_tokens": 7},
                "content": [],
            },
        }) + "\n",
        encoding="utf-8",
    )
    finished = _finish_with_roles(
        project="demo", stage_id="plan", vault_root=str(vault),
        allow_placeholder=True, usage_transcript=str(transcript),
    )
    assert finished.ok, finished.to_dict()
    assert finished.data["usage"]["event"]["total_tokens"] == 130
    assert finished.data["usage"]["event"]["role"] == "tester"
    assert finished.data["usage"]["event"]["stage"] == "plan"


def test_packet_shows_updated_state(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    packet = r.data["packet"]
    assert "phase=`code_init`" in packet
    assert "active_stage=`scope`" in packet
    assert "phase` 只表示项目生命周期" in packet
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


def test_done_task_is_not_reused(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    (vault / "playbooks" / "one_stage.yaml").write_text(
        "name: one_stage\n"
        "version: 1\n"
        "description: test one-stage playbook\n"
        "stages:\n"
        "  - id: s1\n"
        "    role: conductor\n"
        "    entry: always\n"
        "    outputs:\n"
        "      - vault/projects/<p>/handoffs/<task>/one-stage.md\n"
        "budgets:\n"
        "  max_review_loops: 3\n"
        "  max_questions_per_role: 8\n",
        encoding="utf-8",
    )
    first = _start(profile, data, vault, playbook="one_stage", intent="onboard")
    assert first.ok, first.to_dict()
    task = first.data["task"]
    assert conductor_stage_start(project="demo", stage_id="s1", vault_root=str(vault)).ok
    out = vault / "projects" / "demo" / "handoffs" / task / "one-stage.md"
    _fill_template(out)
    finished = _finish_with_roles(project="demo", stage_id="s1", vault_root=str(vault))
    assert finished.ok, finished.to_dict()

    second = _start(profile, data, vault, playbook="one_stage", intent="onboard")
    assert second.ok, second.to_dict()
    assert second.data["task"] != task


def test_stage_finish_records_token_usage(tmp_path):
    root, data, profile, vault = _setup(tmp_path)
    (vault / "playbooks" / "one_stage.yaml").write_text(
        "name: one_stage\n"
        "version: 1\n"
        "description: test one-stage playbook\n"
        "stages:\n"
        "  - id: s1\n"
        "    role: conductor\n"
        "    entry: always\n"
        "    outputs:\n"
        "      - vault/projects/<p>/handoffs/<task>/one-stage.md\n"
        "budgets:\n"
        "  max_review_loops: 3\n"
        "  max_questions_per_role: 8\n",
        encoding="utf-8",
    )
    first = _start(profile, data, vault, playbook="one_stage", intent="onboard")
    assert first.ok, first.to_dict()
    task = first.data["task"]
    assert conductor_stage_start(project="demo", stage_id="s1", vault_root=str(vault)).ok
    out = vault / "projects" / "demo" / "handoffs" / task / "one-stage.md"
    _fill_template(out)

    finished = _finish_with_roles(
        project="demo", stage_id="s1", vault_root=str(vault),
        tool_calls=4, tokens=1234,
    )
    assert finished.ok, finished.to_dict()
    assert finished.data["tokens"] == 1234
    rows = [
        json.loads(line)
        for line in (vault / "projects" / "demo" / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    stage_end = next(r for r in rows if r.get("event") == "stage_end" and r.get("task_id") == task)
    assert stage_end["tokens"] == 1234

    bad = _finish_with_roles(
        project="demo", stage_id="s1", vault_root=str(vault), tokens=-1,
    )
    assert bad.ok is False


def test_stage_start_creates_handoff_and_role(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    s = conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault))
    assert s.ok, s.to_dict()
    task = r.data["task"]
    path = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    assert path.is_file()
    fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["task_id"] == task
    assert fm["author_role"] == "architect"
    assert fm["status"] == "draft"
    st = _state(vault)
    assert st["role"] == "architect"
    events = [json.loads(x) for x in (
        vault / "projects" / "demo" / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()]
    assert any(e["event"] == "stage_start" and e["stage"] == "scope" for e in events)


def test_stage_finish_updates_status_and_next_stage(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    path = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(path)
    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        evidence=["docs/architecture.md:1-10"], tool_calls=5, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["next_stage"] == "architecture"
    fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["status"] == "ready_for_review"
    assert fm["evidence_refs"] == ["stage-start", "docs/architecture.md:1-10"]
    events = [json.loads(x) for x in (
        vault / "projects" / "demo" / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()]
    assert any(e["event"] == "stage_end" and e["stage"] == "scope" for e in events)


def test_project_md_updates_after_start(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()

    md = (vault / "projects" / "demo" / "PROJECT.md").read_text(encoding="utf-8")
    assert "- role: architect" in md
    assert "- playbook: architecture_review" in md
    assert "- phase: code_init" in md
    assert f"- active_task: {r.data['task']}" in md
    assert "- active_stage: scope" in md


def test_active_stage_advances_after_finish(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert _state(vault)["project"]["active_stage"] == "scope"

    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    scope = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(scope)
    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["next_stage"] == "architecture"
    assert _state(vault)["project"]["active_stage"] == "architecture"
    md = (vault / "projects" / "demo" / "PROJECT.md").read_text(encoding="utf-8")
    assert "- active_stage: architecture" in md


def test_task_md_status_updates_after_finish(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    task_md = vault / "projects" / "demo" / "handoffs" / task / "task.md"
    assert yaml.safe_load(task_md.read_text(encoding="utf-8").split("---\n", 2)[1])["status"] == "draft"

    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    scope = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(scope)
    assert _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    ).ok

    fm = yaml.safe_load(task_md.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["status"] == "draft"  # 任务级仍是进行中，stage 完成不等于 task 完成
    body = task_md.read_text(encoding="utf-8").split("---\n", 2)[2]
    assert "Status: draft." in body
    assert "Fill `requirement.md`" not in body
    assert "Follow the active playbook stages" in body


def test_resume_packet_skips_completed_stage(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    scope = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(scope)
    assert _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    ).ok

    # stage finish 应把磁盘上的 packet.md 一并刷新，不只在 resume 时更新
    disk_packet = (
        vault / "projects" / "demo" / "handoffs" / task / "packet.md"
    ).read_text(encoding="utf-8")
    assert "active_stage=`architecture`" in disk_packet
    assert "conductor stage start --project demo --stage architecture" in disk_packet
    assert "conductor stage start --project demo --stage scope" not in disk_packet

    resumed = _start(profile, data, vault)  # intent 默认 onboard → 复用 state.playbook
    assert resumed.ok, resumed.to_dict()
    packet = resumed.data["packet"]
    assert "✅" in packet
    assert "← next" in packet
    assert "需要用户确认" in packet
    assert "conductor stage start --project demo --stage architecture" in packet
    assert "conductor stage start --project demo --stage scope" not in packet


def test_project_name_differs_from_profile_warns(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, project="other", intent="onboard")
    assert r.ok, r.to_dict()
    assert any("differs from profile.name" in w for w in r.data["warnings"])


def test_resume_does_not_duplicate_conductor_start(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    events_path = vault / "projects" / "demo" / "events.jsonl"

    def starts() -> int:
        rows = [json.loads(x) for x in events_path.read_text(encoding="utf-8").splitlines()]
        return sum(1 for row in rows if row.get("event") == "conductor_start")

    assert starts() == 1
    resumed = _start(profile, data, vault)
    assert resumed.ok, resumed.to_dict()
    assert starts() == 1


def test_docs_paths_include_vault_docs(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()

    docs = _state(vault)["workspace"]["docs_paths"]
    assert any(Path(p).as_posix().endswith("/projects/demo/docs") for p in docs)
    md = (vault / "projects" / "demo" / "PROJECT.md").read_text(encoding="utf-8")
    assert md.count("（你手动放置的文档）") == 1


def test_resume_repairs_stale_task_status(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    scope = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(scope)
    assert _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    ).ok

    # 模拟修复前留下的旧 task.md：stage 已完成，但 task 仍是 draft + 旧模板。
    task_md = vault / "projects" / "demo" / "handoffs" / task / "task.md"
    fm, _body = task_md.read_text(encoding="utf-8").split("---\n", 2)[1:]
    data_fm = yaml.safe_load(fm)
    data_fm["status"] = "draft"
    old_body = (
        f"# Task {task}\n\n"
        "Status: draft (created by `aiflow handoff init`).\n\n"
        "Fill `requirement.md`, then `impact.md`/`diff.patch`/`code-notes.md`/`verify.md`/\n"
        "`review.md`/`summary.md` as the playbook advances.\n"
    )
    task_md.write_text(
        "---\n" + yaml.safe_dump(data_fm, allow_unicode=True, sort_keys=False) + "---\n" + old_body,
        encoding="utf-8",
    )

    resumed = _start(profile, data, vault)
    assert resumed.ok, resumed.to_dict()
    fm2 = yaml.safe_load(task_md.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm2["status"] == "draft"
    body2 = task_md.read_text(encoding="utf-8").split("---\n", 2)[2]
    assert "Status: draft." in body2
    assert "Fill `requirement.md`" not in body2
    assert "Follow the active playbook stages" in body2


def test_task_md_done_when_all_stages_complete(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    (vault / "playbooks" / "one_stage.yaml").write_text(
        "name: one_stage\n"
        "version: 1\n"
        "stages:\n"
        "  - id: only\n"
        "    role: project-analyst\n"
        "    entry: start\n"
        "    outputs:\n"
        "      - vault/projects/<p>/handoffs/<task>/only.md\n",
        encoding="utf-8",
    )
    r = _start(profile, data, vault, intent="onboard", playbook="one_stage")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    assert conductor_stage_start(project="demo", stage_id="only", vault_root=str(vault)).ok
    only = vault / "projects" / "demo" / "handoffs" / task / "only.md"
    _fill_template(only)
    f = _finish_with_roles(
        project="demo", stage_id="only", status="ready_for_review",
        tool_calls=1, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["next_stage"] is None
    task_md = vault / "projects" / "demo" / "handoffs" / task / "task.md"
    fm = yaml.safe_load(task_md.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["status"] == "done"


def test_stage_start_json_output_is_valid_json(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="onboard")
    assert r.ok, r.to_dict()
    s = conductor_stage_start(project="demo", stage_id="brief_doctor", vault_root=str(vault))
    assert s.ok, s.to_dict()
    task = r.data["task"]
    task_dir = vault / "projects" / "demo" / "handoffs" / task
    doctor = json.loads((task_dir / "doctor.json").read_text(encoding="utf-8"))
    assert doctor["task_id"] == task
    assert doctor["status"] == "draft"
    assert (task_dir / "brief.md").read_text(encoding="utf-8").startswith("---\n")

    _fill_template(task_dir / "doctor.json")
    _fill_template(task_dir / "brief.md")
    f = _finish_with_roles(
        project="demo", stage_id="brief_doctor",
        evidence=["doctor.json"], tool_calls=3, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    doctor = json.loads((task_dir / "doctor.json").read_text(encoding="utf-8"))
    assert doctor["status"] == "ready_for_review"
    assert "doctor.json" in doctor["evidence_refs"]


def test_stage_finish_normalizes_confidence(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    path = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "confidence: unknown", "confidence: mixed (verified/inferred)", 1
    )
    text = text.replace(
        "Created by `aiflow conductor stage start`.",
        "## Findings\n\n- verified + inferred",
    )
    path.write_text(text, encoding="utf-8")

    f = _finish_with_roles(project="demo", stage_id="scope", vault_root=str(vault))
    assert f.ok, f.to_dict()
    assert any("confidence mixed (verified/inferred) -> inferred" in w for w in f.data["warnings"])
    fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---\n", 2)[1])
    assert fm["confidence"] == "inferred"


def test_stage_finish_rejects_placeholder_output(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok

    f = _finish_with_roles(project="demo", stage_id="scope", vault_root=str(vault))
    assert not f.ok
    assert any("placeholder" in e.message for e in f.errors)

    ok = _finish_with_roles(
        project="demo", stage_id="scope", vault_root=str(vault), allow_placeholder=True,
    )
    assert ok.ok, ok.to_dict()
    assert ok.data["placeholder_accepted"] is True
    assert any("placeholder accepted" in w for w in ok.data["warnings"])


def test_stage_finish_missing_output_fails(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    f = _finish_with_roles(project="demo", stage_id="scope", vault_root=str(vault))
    assert not f.ok


def test_stage_over_budget_rejected_without_allow(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    out = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(out)
    before = out.read_text(encoding="utf-8")

    f = _finish_with_roles(
        project="demo", stage_id="scope", tool_calls=999, vault_root=str(vault),
    )
    assert not f.ok, "over-budget tool_calls must be rejected by default"
    assert f.data["max_tool_calls"] == 25
    assert f.data["tool_calls"] == 999
    assert any("--allow-budget" in a for a in f.next_actions)
    # 被拒绝时不应写文件
    assert out.read_text(encoding="utf-8") == before


def test_stage_over_budget_allowed_with_flag(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    _fill_template(
        vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    )
    f = _finish_with_roles(
        project="demo", stage_id="scope", tool_calls=999,
        allow_budget=True, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert any("allow-budget" in w for w in f.data["warnings"])


def _scope_stage(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    out = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    return vault, task, out


def test_review_loop_budget_blocks_extra_changes_requested(tmp_path):
    vault, task, out = _scope_stage(tmp_path)
    _fill_template(out)
    for i in range(3):
        f = _finish_with_roles(
            project="demo", stage_id="scope", status="changes_requested",
            vault_root=str(vault),
        )
        assert f.ok, (i, f.to_dict())
        assert f.data["review_loops"] == i + 1

    over = _finish_with_roles(
        project="demo", stage_id="scope", status="changes_requested",
        vault_root=str(vault),
    )
    assert not over.ok
    assert over.data["review_loops"] == 4
    assert over.data["max_review_loops"] == 3
    assert any("--allow-loop" in a for a in over.next_actions)

    ok = _finish_with_roles(
        project="demo", stage_id="scope", status="changes_requested",
        allow_loop=True, vault_root=str(vault),
    )
    assert ok.ok, ok.to_dict()
    assert any("allow-loop" in w for w in ok.data["warnings"])
    assert ok.data["review_loops"] == 4

    # blocked 是超预算后的正路，不受复审轮次门禁影响
    blocked = _finish_with_roles(
        project="demo", stage_id="scope", status="blocked", vault_root=str(vault),
    )
    assert blocked.ok, blocked.to_dict()


def test_review_loop_count_is_per_task_stage(tmp_path):
    vault, task, out = _scope_stage(tmp_path)
    _fill_template(out)
    f = _finish_with_roles(
        project="demo", stage_id="scope", status="changes_requested",
        vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    events = [
        json.loads(line)
        for line in (vault / "projects" / "demo" / "events.jsonl")
        .read_text(encoding="utf-8").splitlines()
    ]
    assert events[-1]["review_loops"] == 1


def test_stage_finish_report_writes_body_and_keeps_frontmatter(tmp_path):
    vault, task, out = _scope_stage(tmp_path)
    report = tmp_path / "report.md"
    report.write_text("## Findings\n\n- verified: report content\n", encoding="utf-8")

    f = _finish_with_roles(
        project="demo", stage_id="scope", report=str(report), vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    text = out.read_text(encoding="utf-8")
    assert text.startswith("---\n")  # frontmatter 保留
    assert "report content" in text
    assert "Created by `aiflow conductor stage start`" not in text
    assert f.data["report_written"] == str(out)
    assert f"handoffs/{task}/architecture-scope.md" in f.data["artifacts"]

    lines = (
        vault / "projects" / "demo" / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    assert last["event"] == "stage_end"
    assert f"handoffs/{task}/architecture-scope.md" in last["artifacts"]


def test_stage_finish_writes_compact_memory(tmp_path):
    vault, task, out = _scope_stage(tmp_path)
    _fill_template(out)
    assert conductor_gate_approve(
        project="demo", gate="memory_confirmation",
        reason="test approval", vault_root=str(vault),
    ).ok

    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["memory"]["ok"] is True
    memory_file = vault / "projects" / "demo" / "knowledge" / "memory.jsonl"
    assert memory_file.is_file()
    record = json.loads(memory_file.read_text(encoding="utf-8").splitlines()[-1])
    assert record["task"] == task
    assert record["stage"] == "scope"
    assert record["type"] == "summary"
    assert record["summary"]
    assert "\n" not in record["summary"]
    assert len(record["summary"]) <= 320
    assert any("architecture-scope.md" in a for a in record["anchors"])


def test_stage_finish_report_with_frontmatter_does_not_duplicate(tmp_path):
    """角色报告自带的 frontmatter 不应与 stage-start 的叠加成两份。"""
    vault, _task, out = _scope_stage(tmp_path)
    report = tmp_path / "report.md"
    report.write_text(
        "---\n"
        "author_role: architect\n"
        "status: ready_for_review\n"
        "report_marker: remove-me\n"
        "---\n"
        "# real report\n\nbody\n",
        encoding="utf-8",
    )

    f = _finish_with_roles(
        project="demo", stage_id="scope", report=str(report), vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    text = out.read_text(encoding="utf-8")
    assert text.count("---\n") == 2  # 只有一组 frontmatter
    assert text.startswith("---\n")
    assert "report_marker" not in text  # 报告自己的 frontmatter 被剥离
    assert "# real report" in text


def test_stage_finish_report_replaces_placeholder_without_flag(tmp_path):
    vault, _task, out = _scope_stage(tmp_path)
    report = tmp_path / "report.md"
    report.write_text("# real report\n", encoding="utf-8")
    f = _finish_with_roles(
        project="demo", stage_id="scope", report=str(report), vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert "real report" in out.read_text(encoding="utf-8")


def test_stage_finish_report_from_stdin(tmp_path, monkeypatch):
    vault, _task, out = _scope_stage(tmp_path)
    monkeypatch.setattr(
        "aiflow.tools.conductor.sys.stdin", io.StringIO("# via stdin\n"), raising=False
    )
    f = _finish_with_roles(
        project="demo", stage_id="scope", report="-", vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert "via stdin" in out.read_text(encoding="utf-8")


def test_stage_finish_report_missing_or_empty_fails(tmp_path):
    vault, _task, out = _scope_stage(tmp_path)
    before = out.read_text(encoding="utf-8")

    f = _finish_with_roles(
        project="demo", stage_id="scope",
        report=str(tmp_path / "nope.md"), vault_root=str(vault),
    )
    assert not f.ok
    assert out.read_text(encoding="utf-8") == before

    empty = tmp_path / "empty.md"
    empty.write_text("   \n", encoding="utf-8")
    f = _finish_with_roles(
        project="demo", stage_id="scope", report=str(empty), vault_root=str(vault),
    )
    assert not f.ok
    assert out.read_text(encoding="utf-8") == before


def test_stage_budget_is_cumulative_per_role(tmp_path):
    vault, task, scope = _scope_stage(tmp_path)
    _fill_template(scope)
    first = _finish_with_roles(
        project="demo", stage_id="scope", tool_calls=20, vault_root=str(vault),
    )
    assert first.ok, first.to_dict()
    assert first.data["cumulative_tool_calls"] == 20

    assert conductor_stage_start(
        project="demo", stage_id="architecture", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task
    for name in ("architecture.md", "interfaces.md"):
        _fill_template(hdir / name)

    over = _finish_with_roles(
        project="demo", stage_id="architecture", tool_calls=10, vault_root=str(vault),
    )
    assert not over.ok, "20 + 10 must exceed architect budget 25"
    assert over.data["prior_tool_calls"] == 20
    assert over.data["cumulative_tool_calls"] == 30
    assert over.data["max_tool_calls"] == 25

    ok = _finish_with_roles(
        project="demo", stage_id="architecture", tool_calls=10,
        allow_budget=True, vault_root=str(vault),
    )
    assert ok.ok, ok.to_dict()
    assert ok.data["cumulative_tool_calls"] == 30
    assert any("cumulative" in w for w in ok.data["warnings"])


def test_mode_budget_blocks_tokens(tmp_path):
    from aiflow.tools.state import set_state

    vault, _task, out = _scope_stage(tmp_path)
    _fill_template(out)
    assert set_state("demo", mode="lite", vault_root=vault).ok

    over = _finish_with_roles(
        project="demo", stage_id="scope", tokens=90_000, vault_root=str(vault),
    )
    assert not over.ok
    assert over.data["max_tokens"] == 80_000
    assert "cumulative tokens" in over.errors[0].message

    accepted = _finish_with_roles(
        project="demo", stage_id="scope", tokens=90_000,
        allow_budget=True, vault_root=str(vault),
    )
    assert accepted.ok, accepted.to_dict()
    assert accepted.data["token_budget_enforced"] is True
    assert any("cumulative tokens" in w for w in accepted.data["warnings"])


def test_stage_finish_without_tool_calls_warns(tmp_path):
    vault, _task, out = _scope_stage(tmp_path)
    _fill_template(out)
    f = _finish_with_roles(
        project="demo", stage_id="scope", vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert any("not enforced" in w for w in f.data["warnings"])
    assert f.data["cumulative_tool_calls"] is None
    last = json.loads(
        (vault / "projects" / "demo" / "events.jsonl")
        .read_text(encoding="utf-8").splitlines()[-1]
    )
    assert "not enforced" in last["budget_warning"]
    assert last["tool_calls_cumulative"] is None
    assert last["placeholder_accepted"] is False


def test_stage_finish_repairs_missing_frontmatter(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    _finish_stage("demo", "scope", vault, task, ["architecture-scope.md"])
    assert conductor_stage_start(
        project="demo", stage_id="architecture", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task
    _fill_template(hdir / "architecture.md")
    (hdir / "interfaces.md").write_text(
        "# Interfaces\n\n- real body, no frontmatter\n", encoding="utf-8"
    )

    f = _finish_with_roles(
        project="demo", stage_id="architecture", vault_root=str(vault),
    )
    assert not f.ok
    assert any("missing frontmatter" in e.message for e in f.errors)

    ok = _finish_with_roles(
        project="demo", stage_id="architecture",
        repair_frontmatter=True, vault_root=str(vault),
    )
    assert ok.ok, ok.to_dict()
    text = (hdir / "interfaces.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    assert "task_id:" in text and "status: ready_for_review" in text
    assert "real body, no frontmatter" in text
    assert ok.data["frontmatter_repaired"] is True
    assert any("repaired" in w for w in ok.data["warnings"])
    last = json.loads(
        (vault / "projects" / "demo" / "events.jsonl")
        .read_text(encoding="utf-8").splitlines()[-1]
    )
    assert last["frontmatter_repaired"] is True


def test_start_reuses_approved_requirement_and_skips_stage(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="change", playbook="small_change", task="T-round-1",
    )
    assert first.ok, first.to_dict()
    task1 = first.data["task"]
    assert conductor_stage_start(
        project="demo", stage_id="requirement", vault_root=str(vault)
    ).ok
    req1 = vault / "projects" / "demo" / "handoffs" / task1 / "requirement.md"
    _fill_template(req1)
    fin = _finish_with_roles(
        project="demo", stage_id="requirement", status="approved",
        vault_root=str(vault),
    )
    assert fin.ok, fin.to_dict()

    second = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="change", playbook="small_change", task="T-round-2",
        reuse_requirement_from=task1,
    )
    assert second.ok, second.to_dict()
    task2 = second.data["task"]
    assert second.data["next_stage"] == "development"
    assert "- stage: `development`" in second.data["packet"]
    req2 = vault / "projects" / "demo" / "handoffs" / task2 / "requirement.md"
    text = req2.read_text(encoding="utf-8")
    assert f"task_id: {task2}" in text
    assert "status: approved" in text
    assert f"reused-from:{task1}" in text
    assert "verified: real content" in text


def test_start_reuse_requirement_dry_run_previews_without_copy(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="change", playbook="small_change", task="T-round-1",
    )
    assert first.ok, first.to_dict()
    task1 = first.data["task"]
    assert conductor_stage_start(
        project="demo", stage_id="requirement", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task1
    _fill_template(hdir / "requirement.md")
    assert _finish_with_roles(
        project="demo", stage_id="requirement", status="approved",
        vault_root=str(vault),
    ).ok

    dry = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="change", playbook="small_change", task="T-round-3",
        reuse_requirement_from=task1, dry_run=True,
    )
    assert dry.ok, dry.to_dict()
    assert dry.data["next_stage"] == "development"
    assert "- stage: `development`" in dry.data["packet"]
    assert not (
        vault / "projects" / "demo" / "handoffs" / "T-round-3" / "requirement.md"
    ).exists()
    assert any("would reuse" in w for w in dry.data.get("warnings") or [])


def test_stage_finish_allows_raw_diff_without_frontmatter(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    pb_path = vault / "playbooks" / "architecture_review.yaml"
    pb = yaml.safe_load(pb_path.read_text(encoding="utf-8"))
    for stage in pb["stages"]:
        if stage["id"] == "architecture":
            stage["outputs"].append(
                "vault/projects/<p>/handoffs/<task>/architecture.diff"
            )
    pb_path.write_text(
        yaml.safe_dump(pb, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    task = r.data["task"]
    _finish_stage("demo", "scope", vault, task, ["architecture-scope.md"])
    assert conductor_stage_start(
        project="demo", stage_id="architecture", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task
    # .diff 是原始 patch：stage start 不应写入 YAML frontmatter
    assert (hdir / "architecture.diff").read_text(encoding="utf-8") == ""
    _fill_template(hdir / "architecture.md")
    _fill_template(hdir / "interfaces.md")
    diff_text = (
        "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"
    )
    (hdir / "architecture.diff").write_text(diff_text, encoding="utf-8")

    f = _finish_with_roles(
        project="demo", stage_id="architecture", vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert (hdir / "architecture.diff").read_text(encoding="utf-8") == diff_text


def test_stage_within_budget_passes(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    _fill_template(
        vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    )
    f = _finish_with_roles(
        project="demo", stage_id="scope", tool_calls=25, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["warnings"] == [] or not any("budget" in w for w in f.data["warnings"])


def test_stage_start_dry_run_writes_nothing(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    s = conductor_stage_start(
        project="demo", stage_id="scope", vault_root=str(vault), dry_run=True,
    )
    assert s.ok, s.to_dict()
    task = r.data["task"]
    assert not (vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md").exists()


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


def test_explicit_industry_and_mode_override_existing_state(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    first = _start(profile, data, vault, intent="onboard")
    assert first.ok, first.to_dict()
    assert _state(vault)["industry"] == "linux"

    second = _start(profile, data, vault, intent="onboard", industry="industrial", mode="field")
    assert second.ok, second.to_dict()
    st = _state(vault)
    assert st["industry"] == "industrial"
    assert st["mode"] == "field"

    # 省略参数时保留原值，不被默认值覆盖
    third = _start(profile, data, vault, intent="onboard")
    assert third.ok, third.to_dict()
    assert _state(vault)["industry"] == "industrial"


def test_profile_outside_default_workspace_is_accepted(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    custom = tmp_path / "custom" / "profile.yaml"
    custom.parent.mkdir(parents=True)
    custom.write_text(profile.read_text(encoding="utf-8"), encoding="utf-8")

    r = conductor_start(
        profile=str(custom), data_root=str(data), vault_root=str(vault), analyze=False,
    )
    assert r.ok, r.to_dict()
    st = _state(vault)
    assert st["project"]["execution"]["profile"] == str(custom.resolve())


def test_autoresolves_profile_from_explicit_data_root(tmp_path, monkeypatch):
    root, data, profile, vault = _setup(tmp_path)
    monkeypatch.chdir(root)
    r = conductor_start(
        profile=None, data_root=str(data), vault_root=str(vault), analyze=False,
    )
    assert r.ok, r.to_dict()
    assert r.data["profile"] == str(profile.resolve())


def test_unknown_playbook_is_rejected(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, playbook="no_such_playbook")
    assert not r.ok


def test_no_attach_requires_existing_project(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, attach=False)
    assert not r.ok

def test_conductor_start_autostarts_ui_when_enabled(tmp_path, monkeypatch):
    _root, data, profile, vault = _setup(tmp_path)
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    from aiflow.core.defaults import set_ui_autostart

    set_ui_autostart(True, port=8777)
    calls = {}

    def fake_ensure(**kwargs):
        calls.update(kwargs)
        return {"url": "http://127.0.0.1:8777/", "open_url": "http://127.0.0.1:8777/session/demo"}, None

    monkeypatch.setattr("aiflow.tools.ui_daemon.ensure_ui", fake_ensure)
    r = _start(profile, data, vault, intent="onboard")
    assert r.ok, r.to_dict()
    assert calls["project"] == "demo"
    assert calls["open_browser"] is True
    assert calls["port"] == 8777
    assert r.data["ui"]["open_url"].endswith("/session/demo")


def test_dry_run_on_fresh_vault_uses_seed_template(tmp_path):
    """空 vault + --dry-run：不落盘，但能读到 seed 模板并产出 packet。"""
    _root, data, profile, _vault = _setup(tmp_path)
    fresh = tmp_path / "fresh_vault"
    fresh.mkdir()

    r = _start(profile, data, fresh, dry_run=True)

    assert r.ok, r.to_dict()
    assert r.data["playbook"] == "existing_code_onboarding"
    assert "existing_code_onboarding" in r.data["packet"]
    assert not (fresh / "playbooks" / "existing_code_onboarding.yaml").exists()


def test_conductor_start_auto_creates_profile(tmp_path, monkeypatch):
    """没有 profile 时，conductor start 以 cwd 自动 init，而不是直接失败。"""
    root, data, profile, vault = _setup(tmp_path)
    profile.unlink()
    monkeypatch.chdir(root)

    r = conductor_start(vault_root=str(vault), data_root=str(data), analyze=False)

    assert r.ok, r.to_dict()
    assert any("auto-created" in w for w in r.data["warnings"])
    assert profile.is_file()


def test_conductor_start_dry_run_previews_without_profile(tmp_path, monkeypatch):
    """dry-run 缺 profile 时返回预览，且不写 profile/vault。"""
    root, data, profile, vault = _setup(tmp_path)
    profile.unlink()
    monkeypatch.chdir(root)

    r = conductor_start(
        vault_root=str(vault), data_root=str(data), analyze=False, dry_run=True,
    )

    assert r.ok, r.to_dict()
    assert r.data["dry_run"] is True
    assert r.data["profile_missing"] is True
    assert not profile.exists()
    assert not (vault / "projects").exists()


def test_conductor_start_quick_uses_quick_change(tmp_path):
    root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, quick=True)
    assert r.ok, r.to_dict()
    assert r.data["playbook"] == "quick_change"
    assert r.data["quick"] is True
    assert r.data["brief"] == {}
    assert r.data["doctor"] is None
    assert "quick_change" in (r.data.get("packet") or "")


def test_conductor_start_accepts_user_task_id(tmp_path):
    """用户给普通 task 名时自动补 T- 前缀，而不是拒绝。"""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, task="session1-onboarding")
    assert r.ok, r.to_dict()
    assert r.data["task"] == "T-session1-onboarding"


def test_conductor_start_rejects_empty_task_id(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, task="!!!")
    assert not r.ok
    assert "invalid task id" in r.errors[0].message


def test_conductor_start_does_not_auto_init_unknown_dir(tmp_path, monkeypatch):
    """cwd 识别不出项目类型时，不静默创建 profile。"""
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    data = tmp_path / "data"
    vault = tmp_path / "vault"

    r = conductor_start(
        vault_root=str(vault), data_root=str(data), analyze=False, dry_run=True,
    )

    assert not r.ok
    assert "no project type detected" in r.errors[0].message
    assert not list((data / "workspaces").glob("*/profile.yaml"))


def test_task_done_accepts_done_task_md(tmp_path):
    """旧任务即使共享输出缺失，task.md done 也视为完成，避免复用时回退。"""
    from aiflow.tools.conductor import _task_done

    project = tmp_path / "proj"
    task_dir = project / "handoffs" / "T-X"
    task_dir.mkdir(parents=True)
    (task_dir / "task.md").write_text(
        "---\nstatus: done\n---\nbody\n", encoding="utf-8",
    )
    pb = {"stages": [{
        "id": "git",
        "outputs": ["vault/projects/p/handoffs/T-X/git-notes.md"],
    }]}
    assert _task_done(project, "T-X", pb) is True


def test_conductor_start_auto_aligns_autogenerated_profile_name(tmp_path):
    """profile.name 只是目录名时，显式 --project 自动对齐，免手工 sync-profile。"""
    root, data, profile, vault = _setup(tmp_path)
    profile.write_text(
        profile.read_text(encoding="utf-8").replace("name: demo", f"name: {root.name}"),
        encoding="utf-8",
    )

    r = _start(profile, data, vault, project="renamed")

    assert r.ok, r.to_dict()
    assert any("auto-aligned" in w for w in r.data["warnings"])
    assert yaml.safe_load(profile.read_text(encoding="utf-8"))["project"]["name"] == "renamed"


def test_stage_finish_resolves_relative_report_from_handoff_dir(tmp_path):
    vault, _task, out = _scope_stage(tmp_path)
    _fill_template(out)
    report = out.parent / "review-note.md"
    report.write_text("# note\n\nresolved body\n", encoding="utf-8")

    r = _finish_with_roles(
        project="demo", stage_id="scope",
        report="review-note.md", vault_root=str(vault),
    )
    assert r.ok, r.to_dict()
    assert "resolved body" in out.read_text(encoding="utf-8")


def test_stage_budget_acceptance_is_inherited_for_same_task_role(tmp_path):
    """首次超限要 --allow-budget；接受后同 task+role 的后续 stage 继承。"""
    vault, task, scope = _scope_stage(tmp_path)
    _fill_template(scope)
    first = _finish_with_roles(
        project="demo", stage_id="scope", tool_calls=24, vault_root=str(vault),
    )
    assert first.ok, first.to_dict()

    events = vault / "projects" / "demo" / "events.jsonl"
    accepted = {
        "ts": "2026-12-05T00:00:00+08:00",
        "task_id": task,
        "stage": "scope-extra",
        "role": "architect",
        "event": "stage_end",
        "tool_calls": 0,
        "budget_accepted": True,
    }
    events.write_text(
        events.read_text(encoding="utf-8") + json.dumps(accepted) + "\n",
        encoding="utf-8",
    )

    assert conductor_stage_start(
        project="demo", stage_id="architecture", vault_root=str(vault)
    ).ok
    hdir = vault / "projects" / "demo" / "handoffs" / task
    for name in ("architecture.md", "interfaces.md"):
        _fill_template(hdir / name)

    r = _finish_with_roles(
        project="demo", stage_id="architecture", tool_calls=5,
        vault_root=str(vault),
    )
    assert r.ok, r.to_dict()
    assert r.data["budget_inherited"] is True
    assert any("inherited" in w for w in r.data["warnings"])


def test_start_records_route_choice(tmp_path):
    """ADR-102: the main CC/user choice is recorded; aiflow does not route."""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(
        profile,
        data,
        vault,
        intent="change",
        playbook="single_change",
        quick=True,
        route_reason="1 file, clear boundary",
        route_candidates=["single_change", "small_change"],
        chosen_by="user",
    )
    assert r.ok, r.to_dict()
    assert r.data["route_choice"]["playbook"] == "single_change"
    assert r.data["route_choice"]["chosen_by"] == "user"
    assert r.data["route_choice"]["candidates"] == ["single_change", "small_change"]

    lines = (
        vault / "projects" / "demo" / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    choices = [e for e in events if e["event"] == "route_choice"]
    assert choices, "route_choice event missing"
    last = choices[-1]
    assert last["playbook"] == "single_change"
    assert last["chosen_by"] == "user"
    assert last["candidates"] == ["single_change", "small_change"]
    assert last["reason"] == "1 file, clear boundary"


def test_reuse_failure_leaves_no_empty_task(tmp_path):
    """init_handoff creates the target before the reuse source is validated."""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(
        profile,
        data,
        vault,
        intent="change",
        playbook="small_change",
        task="T-REUSE-BAD",
        reuse_requirement_from="T-DOES-NOT-EXIST",
    )
    assert not r.ok
    assert not (
        vault / "projects" / "demo" / "handoffs" / "T-REUSE-BAD"
    ).exists()


def test_reuse_requirement_ignored_when_playbook_has_no_requirement_stage(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = conductor_start(
        profile=str(profile),
        vault_root=str(vault),
        data_root=str(data),
        analyze=False,
        intent="change",
        playbook="single_change",
        task="T-SINGLE-REUSE",
        reuse_requirement_from="T-DOES-NOT-EXIST",
    )
    assert r.ok, r.to_dict()
    assert any(
        "has no requirement stage" in w for w in r.data.get("warnings") or []
    )
    assert not (
        vault / "projects" / "demo" / "handoffs" / "T-SINGLE-REUSE"
        / "requirement.md"
    ).exists()


def _lock_file(vault: Path, project: str = "demo") -> Path:
    return vault / "projects" / project / ".locks" / "stage.lock"


def test_stage_finish_failure_releases_lock(tmp_path):
    """finish 失败（placeholder 未填）必须释放锁，便于立即修复后重试。"""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    assert _lock_file(vault).is_file()

    f = _finish_with_roles(project="demo", stage_id="scope", vault_root=str(vault))
    assert not f.ok
    assert not _lock_file(vault).exists(), "failed finish must release its own stage lock"


def test_stage_finish_success_releases_lock(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok
    task = r.data["task"]
    path = vault / "projects" / "demo" / "handoffs" / task / "architecture-scope.md"
    _fill_template(path)
    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        tool_calls=5, vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert not _lock_file(vault).exists()


def test_lock_status_and_release_helpers(tmp_path):
    from aiflow.tools.conductor import conductor_lock_release, conductor_lock_status

    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok

    st = conductor_lock_status(project="demo", vault_root=str(vault))
    assert st.ok and st.data["present"] is True and st.data["fresh"] is True
    assert st.data["lock"]["stage"] == "scope"

    rel = conductor_lock_release(project="demo", vault_root=str(vault))
    assert rel.ok and rel.data["released"] is True
    assert not _lock_file(vault).exists()

    after = conductor_lock_status(project="demo", vault_root=str(vault))
    assert after.ok and after.data["present"] is False


def test_cli_conductor_lock_status_json(tmp_path, capsys):
    from aiflow import cli

    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    assert conductor_stage_start(project="demo", stage_id="scope", vault_root=str(vault)).ok

    rc = cli.main([
        "conductor", "lock", "status", "--project", "demo",
        "--vault-root", str(vault), "--json",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["data"]["lock"]["stage"] == "scope"


def test_packet_includes_role_brief_material(tmp_path):
    """Packet should carry SKILL/inputs/budget/forbidden/evidence for the next role."""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    packet = r.data["packet"]
    assert "## 角色包（role brief 素材）" in packet
    assert "role.yaml" in packet
    assert "SKILL:" in packet
    assert "execution=" in packet and "agent_type=" in packet
    assert "inputs (bounded):" in packet
    assert "prior artifacts:" in packet
    assert "budget:" in packet
    assert "forbidden_actions:" in packet
    assert "evidence:" in packet
    assert "gap:" in packet
    assert "note:" in packet


def test_blocking_user_gate_blocks_stage_start(tmp_path):
    """feature_development 的 requirement_clarification 是 blocking gate。"""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="change")
    assert r.ok, r.to_dict()

    blocked = conductor_stage_start(
        project="demo", stage_id="requirement", vault_root=str(vault)
    )
    assert not blocked.ok
    assert "blocking user gate" in blocked.errors[0].message
    assert "requirement_clarification" in blocked.errors[0].message

    st = conductor_gate_status(project="demo", vault_root=str(vault))
    assert st.ok
    gates = {g["id"]: g for g in st.data["gates"]}
    assert gates["requirement_clarification"]["approved"] is False
    assert gates["requirement_clarification"]["blocking"] is True

    approved = conductor_gate_approve(
        project="demo", gate="requirement_clarification",
        reason="scope confirmed by user", vault_root=str(vault),
    )
    assert approved.ok, approved.to_dict()

    started = conductor_stage_start(
        project="demo", stage_id="requirement", vault_root=str(vault)
    )
    assert started.ok, started.to_dict()
    st2 = conductor_gate_status(project="demo", vault_root=str(vault))
    gates2 = {g["id"]: g for g in st2.data["gates"]}
    assert gates2["requirement_clarification"]["approved"] is True


def test_nonblocking_gate_does_not_block(tmp_path):
    """architecture_review 的 gates 都是 blocking=false。"""
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="architecture")
    assert r.ok, r.to_dict()
    started = conductor_stage_start(
        project="demo", stage_id="scope", vault_root=str(vault)
    )
    assert started.ok, started.to_dict()


def test_gate_approve_rejects_unknown_gate(tmp_path):
    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="change")
    assert r.ok, r.to_dict()
    bad = conductor_gate_approve(
        project="demo", gate="no_such_gate", vault_root=str(vault),
    )
    assert not bad.ok
    assert "not declared" in bad.errors[0].message


def test_cli_gate_status_and_approve(tmp_path, capsys):
    from aiflow import cli

    _root, data, profile, vault = _setup(tmp_path)
    r = _start(profile, data, vault, intent="change")
    assert r.ok, r.to_dict()

    rc = cli.main([
        "conductor", "gate", "status", "--project", "demo",
        "--vault-root", str(vault), "--json",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert any(
        g["id"] == "requirement_clarification" and not g["approved"]
        for g in payload["data"]["gates"]
    )

    rc = cli.main([
        "conductor", "gate", "approve", "--project", "demo",
        "--gate", "requirement_clarification", "--reason", "ok",
        "--vault-root", str(vault), "--json",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["data"]["approved"] is True


def test_memory_confirmation_gate_skips_auto_memory(tmp_path):
    """Unapproved memory_confirmation: finish still succeeds, but memory is not written."""
    vault, _task, out = _scope_stage(tmp_path)
    _fill_template(out)

    f = _finish_with_roles(
        project="demo", stage_id="scope", status="ready_for_review",
        vault_root=str(vault),
    )
    assert f.ok, f.to_dict()
    assert f.data["memory_confirmation_pending"] is True
    assert f.data["memory"] is None
    memory_file = vault / "projects" / "demo" / "knowledge" / "memory.jsonl"
    assert not memory_file.exists()
    candidates = sorted(
        (vault / "projects" / "demo" / "knowledge" / "candidates").glob("*.yaml")
    )
    assert candidates, "pending candidates should still be written"
    assert any(
        "memory_confirmation gate pending" in w for w in f.data["warnings"]
    )


def test_non_onboard_requires_explicit_playbook(tmp_path):
    """ADR-125: change/bug/architecture no longer auto-route."""
    _root, data, profile, vault = _setup(tmp_path)
    r = conductor_start(
        profile=str(profile), vault_root=str(vault), data_root=str(data),
        analyze=False, intent="change",
    )
    assert not r.ok
    assert "explicit --playbook" in r.errors[0].message
    assert r.data.get("suggested") == "feature_development"
