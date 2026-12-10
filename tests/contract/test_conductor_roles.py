"""Conductor role lifecycle events（UI 工作台 P0）。"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

from aiflow.tools.conductor import (
    conductor_role_end,
    conductor_role_start,
    conductor_stage_finish,
    conductor_stage_start,
)

ROOT = Path(__file__).resolve().parents[2]


def _setup(tmp_path: Path):
    vault = tmp_path / "vault"
    shutil.copytree(ROOT / "vault_seed" / "playbooks", vault / "playbooks")
    shutil.copytree(ROOT / "vault_seed" / "roles", vault / "roles")
    shutil.copytree(ROOT / "vault_seed" / "skills", vault / "skills")
    project_dir = vault / "projects" / "proj"
    project_dir.mkdir(parents=True)
    state = {
        "version": 1,
        "project": {
            "name": "proj",
            "company": "personal",
            "root": str(tmp_path / "code"),
            "phase": "code_init",
            "goals": [],
            "stack": [],
            "constraints": [],
            "open_questions": [],
            "active_task": "T-1",
            "active_stage": "scope",
            "roles_used": [],
            "playbook": "architecture_review",
            "route_overrides": [],
            "git_profile": "default",
            "model_policy": "default",
            "execution": {"profile": str(tmp_path / "profile.yaml")},
            "updated_at": "2026-12-02",
        },
        "workspace": {
            "code_root": str(tmp_path / "code"),
            "docs_mode": "readonly",
            "docs_paths": [],
            "copy_policy": "never_auto",
        },
        "mode": "standard",
        "industry": "linux",
        "role": "architect",
    }
    (project_dir / "state.yaml").write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8",
    )
    return vault, project_dir


def _events(project_dir: Path) -> list[dict]:
    path = project_dir / "events.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _set_stage(project_dir: Path, playbook: str, stage: str, role: str) -> None:
    path = project_dir / "state.yaml"
    state = yaml.safe_load(path.read_text(encoding="utf-8"))
    state["project"]["playbook"] = playbook
    state["project"]["active_stage"] = stage
    state["role"] = role
    path.write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False), encoding="utf-8",
    )


def test_role_start_and_end_write_events(tmp_path):
    vault, project_dir = _setup(tmp_path)

    start = conductor_role_start(
        project="proj", stage_id="scope", role="architect", vault_root=vault,
    )
    assert start.ok, start.to_dict()
    assert start.data["skills"] == ["docs-first", "role/architect"]
    assert Path(start.data["skill_paths"][0]).as_posix().endswith("docs-first/SKILL.md")
    assert Path(start.data["role_skill"]["path"]).as_posix().endswith(
        "roles/architect/SKILL.md"
    )
    assert start.data["agent_type"] == "Explore"
    assert start.data["role_contract"]["model"] == "strong"
    assert start.data["role_contract"]["read_first"]
    artifact = project_dir / "handoffs" / "T-1" / "architecture-scope.md"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("---\ntask_id: T-1\nstatus: draft\n---\nbody\n", encoding="utf-8")
    end = conductor_role_end(
        project="proj", stage_id="scope", role="architect",
        status="done", tool_calls=9,
        artifacts=["handoffs/T-1/architecture-scope.md"],
        report="handoffs/T-1/architecture-scope.md",
        vault_root=vault,
    )
    assert end.ok, end.to_dict()

    events = _events(project_dir)
    assert [e["event"] for e in events] == ["role_start", "role_end"]
    assert events[0]["role"] == "architect" and events[0]["stage"] == "scope"
    assert events[0]["skills"] == ["docs-first", "role/architect"]
    assert events[0]["role_skill"]["name"] == "role/architect"
    assert events[0]["agent_type"] == "Explore"
    assert events[1]["status"] == "done"
    assert events[1]["tool_calls"] == 9
    assert events[1]["artifacts"] == ["handoffs/T-1/architecture-scope.md"]


def test_role_start_attaches_role_skill_and_agent_type(tmp_path):
    vault, project_dir = _setup(tmp_path)

    _set_stage(project_dir, "feature_development", "requirement", "requirement")
    req = conductor_role_start(
        project="proj", stage_id="requirement", role="requirement", vault_root=vault,
    )
    assert req.ok, req.to_dict()
    assert req.data["skills"] == ["role/requirement"]
    assert req.data["agent_type"] == "Explore"
    assert req.data["role_contract"]["model"] == "strong"
    assert any(
        Path(p).as_posix().endswith("roles/requirement/SKILL.md")
        for p in req.data["skill_paths"]
    )

    _set_stage(project_dir, "feature_development", "review", "reviewer")
    rev = conductor_role_start(
        project="proj", stage_id="review", role="reviewer", vault_root=vault,
    )
    assert rev.ok, rev.to_dict()
    assert rev.data["skills"] == ["role/reviewer"]
    assert rev.data["agent_type"] == "Explore"
    assert rev.data["role_contract"]["read_only"] is True
    assert rev.data["role_contract"]["model"] == "fast"

    _set_stage(project_dir, "existing_code_onboarding", "code_structure", "project-analyst")
    pa = conductor_role_start(
        project="proj", stage_id="code_structure", role="project-analyst", vault_root=vault,
    )
    assert pa.ok, pa.to_dict()
    assert pa.data["skills"] == [
        "docs-first", "rules-extraction", "role/project-analyst",
    ]
    assert pa.data["role_contract"]["model"] == "default"
    assert any(
        Path(p).as_posix().endswith("roles/project-analyst/SKILL.md")
        for p in pa.data["skill_paths"]
    )


def test_role_start_passes_stage_mode_and_model_hint(tmp_path):
    vault, project_dir = _setup(tmp_path)
    (vault / "playbooks" / "reviewer_modes.yaml").write_text(
        "name: reviewer_modes\n"
        "stages:\n"
        "  - id: requirement_review\n"
        "    role: reviewer\n"
        "    mode: requirement\n"
        "  - id: review\n"
        "    role: reviewer\n"
        "    mode: code\n",
        encoding="utf-8",
    )

    _set_stage(project_dir, "reviewer_modes", "requirement_review", "reviewer")
    req = conductor_role_start(
        project="proj", stage_id="requirement_review", role="reviewer", vault_root=vault,
    )
    assert req.ok, req.to_dict()
    assert req.data["mode"] == "requirement"
    assert req.data["role_contract"]["model_hint"] == "strong"

    _set_stage(project_dir, "reviewer_modes", "review", "reviewer")
    code = conductor_role_start(
        project="proj", stage_id="review", role="reviewer", vault_root=vault,
    )
    assert code.ok, code.to_dict()
    assert code.data["mode"] == "code"
    assert code.data["role_contract"]["model_hint"] == "fast"


def test_seed_role_skills_encode_user_workflow():
    req = (ROOT / "vault_seed" / "roles" / "requirement" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    dev = (ROOT / "vault_seed" / "roles" / "developer" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    pa = (ROOT / "vault_seed" / "roles" / "project-analyst" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "Verbatim" in req and "Normalized requirement" in req and "blocking" in req
    assert "调用方" in dev and "被调用方" in dev and "overlay" in dev
    assert "授权项目根内可以直接改" in dev
    assert "profile-notes" in pa and "公司封装" in pa and "company_docs" in pa
    tester = (ROOT / "vault_seed" / "roles" / "tester" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    arch = (ROOT / "vault_seed" / "roles" / "architect" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "Qt/UI" in tester and "test-plan" in tester and "主 CC" in tester
    assert "feature_design" in arch and "高风险" in arch
    product = (ROOT / "vault_seed" / "roles" / "product" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    user = (ROOT / "vault_seed" / "roles" / "user" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    git = (ROOT / "vault_seed" / "roles" / "git" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "需求守门员" in product and "高风险" in product
    assert "首次使用" in user and "误操作" in user and "恢复" in user
    assert "push-plan" in git and "pr-body" in git and "不自动 commit/push" in git
    tl = (ROOT / "vault_seed" / "roles" / "tech_lead" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    mentor = (ROOT / "vault_seed" / "roles" / "mentor" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    manager = (ROOT / "vault_seed" / "roles" / "manager" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "决策质量" in tl and "不做" in tl
    assert "teach-back" in mentor and "learning-plan" in mentor
    assert "轻量" in manager and "不做绩效" in manager


def test_role_start_dry_run_writes_nothing(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = conductor_role_start(
        project="proj", stage_id="scope", role="architect",
        vault_root=vault, dry_run=True,
    )
    assert r.ok
    assert _events(project_dir) == []


def test_role_rejects_unknown_role_and_stage(tmp_path):
    vault, _ = _setup(tmp_path)
    assert not conductor_role_start(
        project="proj", stage_id="scope", role="wizard", vault_root=vault,
    ).ok
    assert not conductor_role_start(
        project="proj", stage_id="ghost", role="architect", vault_root=vault,
    ).ok


def test_role_start_rejects_stage_role_mismatch(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = conductor_role_start(
        project="proj", stage_id="scope", role="reviewer", vault_root=vault,
    )
    assert not r.ok
    assert "does not match" in r.errors[0].message
    assert _events(project_dir) == []

    ok = conductor_role_start(
        project="proj", stage_id="scope", role="reviewer",
        allow_hat=True, vault_root=vault,
    )
    assert ok.ok, ok.to_dict()
    assert any("explicit hat" in w for w in ok.warnings)
    assert _events(project_dir)[0]["allow_hat"] is True


def test_role_start_requires_role_contract(tmp_path):
    vault, _ = _setup(tmp_path)
    (vault / "roles" / "architect" / "role.yaml").unlink()
    r = conductor_role_start(
        project="proj", stage_id="scope", role="architect", vault_root=vault,
    )
    assert not r.ok
    assert "role not found" in r.errors[0].message


def test_role_start_enforces_tool_whitelist(tmp_path):
    vault, _ = _setup(tmp_path)
    ok = conductor_role_start(
        project="proj", stage_id="risks", role="reviewer",
        tools=["read", "grep"], vault_root=vault,
    )
    assert ok.ok, ok.to_dict()
    assert ok.data["role_contract"]["tools"] == ["read", "grep"]
    assert ok.data["declared_tools"] == ["read", "grep"]

    denied = conductor_role_start(
        project="proj", stage_id="risks", role="reviewer",
        tools=["bash"], vault_root=vault,
    )
    assert not denied.ok
    assert "whitelist" in denied.errors[0].message
    assert denied.data["allowed_tools"] == ["read", "grep"]


def test_cli_role_start_tool_whitelist_and_allow_hat(tmp_path, capsys):
    from aiflow.cli import main

    vault, _ = _setup(tmp_path)
    rc = main([
        "conductor", "role", "start", "--project", "proj", "--stage", "risks",
        "--role", "reviewer", "--tool", "bash", "--vault-root", str(vault),
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["ok"] is False

    rc = main([
        "conductor", "role", "start", "--project", "proj", "--stage", "scope",
        "--role", "reviewer", "--allow-hat", "--vault-root", str(vault),
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True


def test_role_end_warns_when_over_budget(tmp_path):
    vault, project_dir = _setup(tmp_path)
    r = conductor_role_end(
        project="proj", stage_id="scope", role="architect",
        tool_calls=999, vault_root=vault,
    )
    assert r.ok
    assert any("budget" in w for w in r.warnings)
    assert _events(project_dir)[0]["budget_warning"]


def test_cli_role_start_and_end(tmp_path, capsys):
    from aiflow.cli import main

    vault, project_dir = _setup(tmp_path)
    artifact = project_dir / "handoffs" / "T-1" / "architecture-scope.md"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text("---\ntask_id: T-1\nstatus: draft\n---\nbody\n", encoding="utf-8")
    rc = main([
        "conductor", "role", "start", "--project", "proj", "--stage", "scope",
        "--role", "architect", "--vault-root", str(vault),
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["ok"] is True

    rc = main([
        "conductor", "role", "end", "--project", "proj", "--stage", "scope",
        "--role", "architect", "--tool-calls", "7",
        "--artifact", "handoffs/T-1/architecture-scope.md",
        "--vault-root", str(vault),
    ])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["data"]["tool_calls"] == 7
    assert [e["event"] for e in _events(project_dir)] == ["role_start", "role_end"]


def test_role_start_hat_developer_returns_skill_content(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "single_change", "work", "developer")
    r = conductor_role_start(
        project="proj", stage_id="work", role="developer",
        execution="hat", reason="1 file, clear", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    assert r.data["execution"] == "hat"
    assert r.data["planned_execution"] == "hat"
    assert r.data["agent_type"] == "hat"
    assert "developer" in (r.data["role_skill_content"] or "").lower()
    event = _events(project_dir)[-1]
    assert event["event"] == "role_start"
    assert event["execution"] == "hat"
    assert event["reason"] == "1 file, clear"


def test_role_start_rejects_hat_for_agent_only_role(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "feature_development", "requirement", "requirement")
    r = conductor_role_start(
        project="proj", stage_id="requirement", role="requirement",
        execution="hat", vault_root=vault,
    )
    assert not r.ok
    assert "agent-only" in r.errors[0].message


def test_role_start_rejects_reviewer_hat(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "feature_development", "review", "reviewer")
    r = conductor_role_start(
        project="proj", stage_id="review", role="reviewer",
        execution="hat", vault_root=vault,
    )
    assert not r.ok
    assert "reviewer must run as agent" in r.errors[0].message


def test_role_start_execution_mismatch_needs_override(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "single_change", "work", "developer")
    r = conductor_role_start(
        project="proj", stage_id="work", role="developer",
        execution="agent", vault_root=vault,
    )
    assert not r.ok
    assert "does not match planned" in r.errors[0].message

    ok = conductor_role_start(
        project="proj", stage_id="work", role="developer",
        execution="agent", allow_execution_override=True,
        reason="risk needs isolated agent", vault_root=vault,
    )
    assert ok.ok, ok.to_dict()
    assert ok.data["execution"] == "agent"


def test_role_end_rejects_stage_mismatch(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "architecture_review", "scope", "architect")
    r = conductor_role_end(
        project="proj", stage_id="scope", role="reviewer", vault_root=vault,
    )
    assert not r.ok
    assert "does not match" in r.errors[0].message


def _prepare_l1(tmp_path: Path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "single_change", "work", "developer")
    started = conductor_stage_start(
        project="proj", stage_id="work", vault_root=vault,
    )
    assert started.ok, started.to_dict()
    notes = project_dir / "handoffs" / "T-1" / "change-notes.md"
    notes.write_text(
        notes.read_text(encoding="utf-8").replace(
            "Created by `aiflow conductor stage start`.",
            "## Change notes\n\n- real change: verified",
        ),
        encoding="utf-8",
    )
    return vault, project_dir


def test_stage_finish_requires_role_lifecycle_for_l1(tmp_path):
    vault, _project_dir = _prepare_l1(tmp_path)
    f = conductor_stage_finish(
        project="proj", stage_id="work", status="done", vault_root=vault,
    )
    assert not f.ok
    assert "role lifecycle missing" in f.errors[0].message


def test_stage_finish_l1_role_lifecycle_and_adherence(tmp_path):
    vault, project_dir = _prepare_l1(tmp_path)
    assert conductor_role_start(
        project="proj", stage_id="work", role="developer",
        execution="hat", vault_root=vault,
    ).ok
    assert conductor_role_end(
        project="proj", stage_id="work", role="developer",
        status="done", vault_root=vault,
    ).ok
    f = conductor_stage_finish(
        project="proj", stage_id="work", status="done", vault_root=vault,
    )
    assert f.ok, f.to_dict()
    assert f.data["adherence"]["ok"] is True
    assert f.data["execution"] == "hat"
    stage_end = [e for e in _events(project_dir) if e["event"] == "stage_end"][-1]
    assert stage_end["adherence"]["strict"] is True
    assert stage_end["execution"] == "hat"


def test_stage_finish_l1_lean_escape(tmp_path):
    vault, project_dir = _prepare_l1(tmp_path)
    f = conductor_stage_finish(
        project="proj", stage_id="work", status="done",
        lean_escape=True, lean_reason="one-line emergency",
        vault_root=vault,
    )
    assert f.ok, f.to_dict()
    assert f.data["lean_escape"] is True
    escapes = [e for e in _events(project_dir) if e["event"] == "lean_escape"]
    assert escapes and escapes[-1]["reason"] == "one-line emergency"
    assert escapes[-1]["approved_by"] == "user"


def test_stage_finish_lean_escape_requires_reason(tmp_path):
    vault, _project_dir = _prepare_l1(tmp_path)
    f = conductor_stage_finish(
        project="proj", stage_id="work", status="done",
        lean_escape=True, vault_root=vault,
    )
    assert not f.ok
    assert "requires --lean-reason" in f.errors[0].message


def test_role_end_rejects_missing_artifact(tmp_path):
    vault, project_dir = _setup(tmp_path)
    _set_stage(project_dir, "architecture_review", "scope", "architect")
    assert conductor_role_start(
        project="proj", stage_id="scope", role="architect",
        execution="agent", vault_root=vault,
    ).ok
    r = conductor_role_end(
        project="proj", stage_id="scope", role="architect",
        status="done", artifacts=["handoffs/T-1/nope.md"], vault_root=vault,
    )
    assert not r.ok
    assert "not found" in r.errors[0].message
