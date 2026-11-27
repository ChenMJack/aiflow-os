"""P2-1 契约：aiflow stage advance（gate + state 原子转移）。

位置：tests/contract/test_stage_advance.py
契约：
  1) gate 失败 → 非零退出，state 字节不变、无 backup、无事件；
  2) gate 通过 → phase/role 更新，写 backup + stage_advance 事件；
  3) 非法阶段转移 → 拒绝，state 不变（即使 gate 通过）；
  4) git 门映射到 done，但必须从 test 进入（review→done 非法）；
  5) --dry-run 不落盘；
  6) CLI 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.tools.handoff import init_handoff
from aiflow.tools.project import attach_project
from aiflow.tools.stage import advance_stage
from aiflow.tools.state import set_state

TASK = "T-20261127-004"


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    assert init_handoff(name, TASK, vault_root=vault).ok
    project_dir = vault / "projects" / name
    return vault, project_dir, project_dir / "handoffs" / TASK, project_dir / "state.yaml"


def _fm(role: str, status: str, **extra):
    data = {
        "task_id": TASK,
        "author_role": role,
        "created_at": "2026-11-27T18:00:00+08:00",
        "status": status,
        "evidence_refs": ["x"],
        "confidence": "verified",
    }
    data.update(extra)
    return data


def _write(directory: Path, name: str, fm: dict, body: str = "body\n") -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body,
        encoding="utf-8",
    )


def _dev_ready(task_dir: Path) -> None:
    _write(task_dir, "requirement.md", _fm("requirement", "approved"))
    _write(task_dir, "summary.md", _fm("requirement", "approved"))


def _review_ready(task_dir: Path) -> None:
    _write(task_dir, "impact.md", _fm("developer", "ready_for_review"))
    (task_dir / "diff.patch").write_text("--- a\n+++ b\n", encoding="utf-8")
    _write(task_dir, "code-notes.md", _fm("developer", "ready_for_review"))
    _write(task_dir, "verify.md", _fm("conductor", "verified", build_ok=True))


def _git_ready(task_dir: Path) -> None:
    _write(task_dir, "review.md", _fm("reviewer", "approved"))
    _write(task_dir, "summary.md", _fm("conductor", "done"))


def _write_test_run(task_dir: Path, failed: int = 0) -> None:
    data = {
        "version": 1,
        "task_id": TASK,
        "plan": "test-plan.md",
        "cases": [{"id": "T1", "status": "fail" if failed else "pass", "evidence": ["x"]}],
        "summary": {"total": 1, "passed": 1 - failed, "failed": failed, "skipped": 0},
    }
    (task_dir / "test-run.json").write_text(json.dumps(data), encoding="utf-8")


def test_gate_failure_leaves_state_unchanged(tmp_path):
    vault, project_dir, task_dir, state_path = _setup(tmp_path)
    assert set_state("proj", phase="requirement", vault_root=vault).ok
    # remove the backup created by the setup set_state; advance must not create one on failure
    state_path.with_name("state.yaml.bak").unlink(missing_ok=True)
    before = state_path.read_text(encoding="utf-8")
    r = advance_stage("proj", TASK, "development", vault_root=vault)
    assert not r.ok
    assert state_path.read_text(encoding="utf-8") == before
    assert not state_path.with_name("state.yaml.bak").exists()
    assert not (project_dir / "events.jsonl").exists()


def test_advance_development_success(tmp_path):
    vault, project_dir, task_dir, state_path = _setup(tmp_path)
    assert set_state("proj", phase="requirement", vault_root=vault).ok
    _dev_ready(task_dir)
    r = advance_stage("proj", TASK, "development", vault_root=vault)
    assert r.ok, r.to_dict()
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    assert state["project"]["phase"] == "development"
    assert state["role"] == "developer"
    assert state_path.with_name("state.yaml.bak").is_file()
    events = [json.loads(l) for l in (project_dir / "events.jsonl").read_text(encoding="utf-8").splitlines() if l]
    assert events[-1]["event"] == "stage_advance"
    assert events[-1]["from"] == "requirement"
    assert events[-1]["next_stage"] == "development"


def test_illegal_transition_rejected_even_if_gate_passes(tmp_path):
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    # attach sets code_init; development gate is ready but code_init -> development is illegal
    _dev_ready(task_dir)
    before = state_path.read_text(encoding="utf-8")
    r = advance_stage("proj", TASK, "development", vault_root=vault)
    assert not r.ok
    assert "illegal transition" in r.errors[0].message
    assert state_path.read_text(encoding="utf-8") == before
    assert not (state_path.parent / "events.jsonl").exists()


def test_advance_review_success(tmp_path):
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    assert set_state("proj", phase="requirement", vault_root=vault).ok
    assert set_state("proj", phase="development", vault_root=vault).ok
    _review_ready(task_dir)
    r = advance_stage("proj", TASK, "review", vault_root=vault)
    assert r.ok, r.to_dict()
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["project"]["phase"] == "review"
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["role"] == "reviewer"


def test_git_requires_test_phase(tmp_path):
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    for phase in ("requirement", "development", "review"):
        assert set_state("proj", phase=phase, vault_root=vault).ok
    _git_ready(task_dir)
    r = advance_stage("proj", TASK, "git", vault_root=vault)
    assert not r.ok
    assert "review -> done" in r.errors[0].message
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["project"]["phase"] == "review"

    assert set_state("proj", phase="test", vault_root=vault).ok
    r = advance_stage("proj", TASK, "git", vault_root=vault)
    assert r.ok, r.to_dict()
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["project"]["phase"] == "done"
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["role"] == "git"


def test_advance_test_then_git(tmp_path):
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    for phase in ("requirement", "development", "review"):
        assert set_state("proj", phase=phase, vault_root=vault).ok
    _write(task_dir, "review.md", _fm("reviewer", "approved"))
    _write(task_dir, "summary.md", _fm("conductor", "done"))
    _write(task_dir, "test-plan.md", _fm("tester", "approved"))

    r = advance_stage("proj", TASK, "test", vault_root=vault)
    assert r.ok, r.to_dict()
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    assert state["project"]["phase"] == "test"
    assert state["role"] == "tester"

    _write_test_run(task_dir, failed=1)
    r = advance_stage("proj", TASK, "git", vault_root=vault)
    assert not r.ok
    assert any("summary.failed must be 0" in e for e in r.data["gate"]["errors"])

    _write_test_run(task_dir, failed=0)
    r = advance_stage("proj", TASK, "git", vault_root=vault)
    assert r.ok, r.to_dict()
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["project"]["phase"] == "done"


def test_dry_run_does_not_write(tmp_path):
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    assert set_state("proj", phase="requirement", vault_root=vault).ok
    _dev_ready(task_dir)
    before = state_path.read_text(encoding="utf-8")
    r = advance_stage("proj", TASK, "development", vault_root=vault, dry_run=True)
    assert r.ok and r.data["dry_run"] is True
    assert state_path.read_text(encoding="utf-8") == before
    assert not (state_path.parent / "events.jsonl").exists()


def test_invalid_args_rejected(tmp_path):
    vault, _project_dir, _task_dir, _state_path = _setup(tmp_path)
    assert not advance_stage("proj", TASK, "deliver", vault_root=vault).ok
    assert not advance_stage("proj", TASK, "development", phase="nope", vault_root=vault).ok
    assert not advance_stage("proj", TASK, "development", role="robot", vault_root=vault).ok


def test_cli_stage_advance(tmp_path, capsys):
    from aiflow.cli import main
    vault, _project_dir, task_dir, state_path = _setup(tmp_path)
    assert set_state("proj", phase="requirement", vault_root=vault).ok
    _dev_ready(task_dir)
    rc = main([
        "stage", "advance", "--project", "proj", "--task", TASK,
        "--next-stage", "development", "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert yaml.safe_load(state_path.read_text(encoding="utf-8"))["project"]["phase"] == "development"