"""V-4 扩展：aiflow handoff init/check/list（Phase 1 P1-3）。

位置：tests/contract/test_handoff_cli.py
契约：
  1) init 建 handoffs/<task>/task.md（合法 frontmatter），幂等，--force 覆盖；
  2) check 走 core.handoff_gate；缺文件/状态不对时非零退出并列出错误；
  3) 进入 development / review / git 的三个质量门可分别通过/拒绝；
  4) list 返回任务、文件与状态；
  5) 非法 task id / 缺失项目被拒绝；
  6) CLI init/check/list 走通。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from aiflow.core.handoff_gate import read_frontmatter
from aiflow.core.vault_seed import seed_vault
from aiflow.tools.handoff import check_handoff, init_handoff, list_handoffs
from aiflow.tools.project import attach_project

TASK = "T-20261127-001"


def _setup(tmp_path: Path, name: str = "proj"):
    code = tmp_path / "company" / name
    code.mkdir(parents=True)
    (code / "Makefile").write_text("all:\n\t@true\n", encoding="utf-8")
    vault = tmp_path / "vault"
    r = attach_project(code, name=name, vault_root=vault, data_root=tmp_path / "data")
    assert r.ok, r.to_dict()
    return vault, vault / "projects" / name / "handoffs"


def _fm(role: str = "developer", status: str = "ready_for_review", **extra):
    data = {
        "task_id": TASK,
        "author_role": role,
        "created_at": "2026-11-27T14:10:00+08:00",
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


def _set_playbook(vault: Path, name: str = "proj", playbook: str = "architecture_review") -> None:
    seed_vault(vault)
    state_path = vault / "projects" / name / "state.yaml"
    state = yaml.safe_load(state_path.read_text(encoding="utf-8"))
    state["project"]["playbook"] = playbook
    state_path.write_text(
        yaml.safe_dump(state, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def test_init_creates_task_and_is_idempotent(tmp_path):
    vault, base = _setup(tmp_path)
    r = init_handoff("proj", TASK, vault_root=vault)
    assert r.ok
    assert r.data["created"] is True
    task_md = base / TASK / "task.md"
    fm = read_frontmatter(task_md)
    assert fm["task_id"] == TASK
    assert fm["status"] == "draft"
    assert fm["author_role"] == "conductor"

    r2 = init_handoff("proj", TASK, vault_root=vault)
    assert r2.ok and r2.data["created"] is False

    r3 = init_handoff("proj", TASK, vault_root=vault, force=True)
    assert r3.ok and r3.data["created"] is True


def test_check_missing_handoff_fails(tmp_path):
    vault, _ = _setup(tmp_path)
    r = check_handoff("proj", TASK, "development", vault_root=vault)
    assert not r.ok
    assert "not found" in r.errors[0].message


def test_playbook_gate_architecture_requires_complete_scope(tmp_path):
    vault, base = _setup(tmp_path)
    _set_playbook(vault)
    task_dir = base / TASK
    task_dir.mkdir(parents=True)

    r = check_handoff("proj", TASK, "architecture", vault_root=vault)
    assert not r.ok
    assert any("missing architecture-scope.md" in e for e in r.data["errors"])

    _write(task_dir, "architecture-scope.md", _fm(role="architect", status="ready_for_review"))
    r = check_handoff("proj", TASK, "architecture", vault_root=vault)
    assert r.ok, r.to_dict()


def test_playbook_gate_risks_requires_architecture_outputs(tmp_path):
    vault, base = _setup(tmp_path)
    _set_playbook(vault)
    task_dir = base / TASK
    task_dir.mkdir(parents=True)
    _write(task_dir, "architecture-scope.md", _fm(role="architect", status="ready_for_review"))
    _write(task_dir, "architecture.md", _fm(role="architect", status="ready_for_review"))
    _write(task_dir, "interfaces.md", _fm(role="architect", status="ready_for_review"))

    r = check_handoff("proj", TASK, "risks", vault_root=vault)
    assert r.ok, r.to_dict()

    (task_dir / "interfaces.md").unlink()
    r = check_handoff("proj", TASK, "risks", vault_root=vault)
    assert not r.ok
    assert any("missing interfaces.md" in e for e in r.data["errors"])


def test_development_gate_requires_requirement_and_summary(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    task_dir.mkdir(parents=True)
    r = check_handoff("proj", TASK, "development", vault_root=vault)
    assert not r.ok
    errors = r.data["errors"]
    assert any("missing requirement.md" in e for e in errors)
    assert any("missing summary.md" in e for e in errors)


def test_development_gate_passes_when_approved(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "requirement.md", _fm("requirement", "approved"))
    _write(task_dir, "summary.md", _fm("requirement", "approved"))
    r = check_handoff("proj", TASK, "development", vault_root=vault)
    assert r.ok, r.to_dict()


def test_development_gate_rejects_draft_requirement(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "requirement.md", _fm("requirement", "draft"))
    _write(task_dir, "summary.md", _fm("requirement", "draft"))
    r = check_handoff("proj", TASK, "development", vault_root=vault)
    assert not r.ok
    assert any("status must be approved" in e for e in r.data["errors"])


def test_review_gate_passes_with_build_ok(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "impact.md", _fm("developer", "ready_for_review"))
    (task_dir / "diff.patch").write_text("--- a\n+++ b\n", encoding="utf-8")
    _write(task_dir, "code-notes.md", _fm("developer", "ready_for_review"))
    _write(task_dir, "verify.md", _fm("conductor", "verified", build_ok=True))
    r = check_handoff("proj", TASK, "review", vault_root=vault)
    assert r.ok, r.to_dict()


def test_review_gate_rejects_build_failure(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "impact.md", _fm("developer", "ready_for_review"))
    (task_dir / "diff.patch").write_text("--- a\n+++ b\n", encoding="utf-8")
    _write(task_dir, "code-notes.md", _fm("developer", "ready_for_review"))
    _write(task_dir, "verify.md", _fm("conductor", "verified", build_ok=False))
    r = check_handoff("proj", TASK, "review", vault_root=vault)
    assert not r.ok
    assert any("build_ok must be true" in e for e in r.data["errors"])


def test_review_gate_requires_diff(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "impact.md", _fm("developer", "ready_for_review"))
    _write(task_dir, "code-notes.md", _fm("developer", "ready_for_review"))
    _write(task_dir, "verify.md", _fm("conductor", "verified", build_ok=True))
    r = check_handoff("proj", TASK, "review", vault_root=vault)
    assert not r.ok
    assert any("missing diff.patch" in e for e in r.data["errors"])


def test_git_gate_requires_approved_review(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "review.md", _fm("reviewer", "changes_requested"))
    _write(task_dir, "summary.md", _fm("conductor", "done"))
    r = check_handoff("proj", TASK, "git", vault_root=vault)
    assert not r.ok
    assert any("status must be approved" in e for e in r.data["errors"])


def test_git_gate_passes_when_approved(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "review.md", _fm("reviewer", "approved"))
    _write(task_dir, "summary.md", _fm("conductor", "done"))
    r = check_handoff("proj", TASK, "git", vault_root=vault)
    assert r.ok, r.to_dict()


def test_list_returns_tasks_and_statuses(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "requirement.md", _fm("requirement", "approved"))
    r = list_handoffs("proj", vault_root=vault)
    assert r.ok
    tasks = r.data["tasks"]
    assert len(tasks) == 1
    assert tasks[0]["task"] == TASK
    assert tasks[0]["statuses"]["requirement.md"] == "approved"


def test_invalid_task_id_rejected(tmp_path):
    vault, _ = _setup(tmp_path)
    r = init_handoff("proj", "../evil", vault_root=vault)
    assert not r.ok
    assert "invalid task id" in r.errors[0].message


def _write_test_run(task_dir: Path, failed: int = 0) -> None:
    data = {
        "version": 1,
        "task_id": TASK,
        "plan": "test-plan.md",
        "cases": [
            {"id": "T1", "status": "fail" if failed else "pass", "evidence": ["x"]}
        ],
        "summary": {"total": 1, "passed": 1 - failed, "failed": failed, "skipped": 0},
    }
    (task_dir / "test-run.json").write_text(json.dumps(data), encoding="utf-8")


def test_test_gate_requires_review_and_plan(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "review.md", _fm("reviewer", "approved"))
    r = check_handoff("proj", TASK, "test", vault_root=vault)
    assert not r.ok
    assert any("missing test-plan.md" in e for e in r.data["errors"])

    _write(task_dir, "test-plan.md", _fm("tester", "approved"))
    r = check_handoff("proj", TASK, "test", vault_root=vault)
    assert r.ok, r.to_dict()


def test_git_gate_requires_passing_test_run_if_plan_exists(tmp_path):
    vault, base = _setup(tmp_path)
    task_dir = base / TASK
    _write(task_dir, "review.md", _fm("reviewer", "approved"))
    _write(task_dir, "summary.md", _fm("conductor", "done"))
    _write(task_dir, "test-plan.md", _fm("tester", "approved"))

    r = check_handoff("proj", TASK, "git", vault_root=vault)
    assert not r.ok
    assert any("missing test-run.json" in e for e in r.data["errors"])

    _write_test_run(task_dir, failed=1)
    r = check_handoff("proj", TASK, "git", vault_root=vault)
    assert not r.ok
    assert any("summary.failed must be 0" in e for e in r.data["errors"])

    _write_test_run(task_dir, failed=0)
    r = check_handoff("proj", TASK, "git", vault_root=vault)
    assert r.ok, r.to_dict()


def test_cli_handoff_init_check_list(tmp_path, capsys):
    from aiflow.cli import main
    vault, base = _setup(tmp_path)

    rc = main(["handoff", "init", "--project", "proj", "--task", TASK,
               "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["created"] is True

    rc = main(["handoff", "check", "--project", "proj", "--task", TASK,
               "--next-stage", "development", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 1 and payload["ok"] is False

    rc = main(["handoff", "list", "--project", "proj", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["tasks"][0]["task"] == TASK

# ---------- ad-hoc follow-up：handoff add ----------

def test_add_handoff_fills_frontmatter(tmp_path):
    from aiflow.tools.handoff import add_handoff

    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    src = tmp_path / "refined.md"
    src.write_text("# refined\n\nbody\n", encoding="utf-8")

    r = add_handoff(
        "proj", TASK, source_path=src, role="reviewer", vault_root=vault,
    )
    assert r.ok, r.to_dict()
    out = base / TASK / "refined.md"
    fm = read_frontmatter(out)
    assert fm is not None
    assert fm["task_id"] == TASK
    assert fm["author_role"] == "reviewer"
    assert fm["status"] == "ready_for_review"
    assert "body" in out.read_text(encoding="utf-8")

    memory_file = vault / "projects" / "proj" / "knowledge" / "memory.jsonl"
    assert memory_file.is_file()
    record = json.loads(memory_file.read_text(encoding="utf-8").splitlines()[-1])
    assert record["type"] == "followup"
    assert record["task"] == TASK
    assert "\n" not in record["summary"]
    assert len(record["summary"]) <= 320


def test_add_handoff_memory_summary_is_compact(tmp_path):
    from aiflow.tools.handoff import add_handoff

    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    src = tmp_path / "long.md"
    src.write_text(
        "# Deploy result：Round 2\n\n"
        "## 结果\n"
        "- 本地 target md5：58353abd\n"
        "- 远端 md5：58353abd\n"
        "- 服务：active\n"
        "## 回滚\n"
        "ssh root@192.168.31.78 \"systemctl stop main_application\"\n",
        encoding="utf-8",
    )

    r = add_handoff("proj", TASK, source_path=src, vault_root=vault)
    assert r.ok, r.to_dict()
    memory_file = vault / "projects" / "proj" / "knowledge" / "memory.jsonl"
    record = json.loads(memory_file.read_text(encoding="utf-8").splitlines()[-1])
    assert "\n" not in record["summary"]
    assert len(record["summary"]) <= 320
    assert "Deploy result" in record["summary"]


def test_add_handoff_preserves_existing_frontmatter(tmp_path):
    from aiflow.tools.handoff import add_handoff

    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    src = tmp_path / "followup.md"
    src.write_text(
        "---\n"
        + yaml.safe_dump(
            _fm(role="architect", parent_risk="R1"), sort_keys=False,
        )
        + "---\n# refined\nbody\n",
        encoding="utf-8",
    )

    r = add_handoff("proj", TASK, source_path=src, vault_root=vault)
    assert r.ok, r.to_dict()
    text = (base / TASK / "followup.md").read_text(encoding="utf-8")
    assert text.count("---\n") == 2  # 一组 frontmatter
    fm = read_frontmatter(base / TASK / "followup.md")
    assert fm["parent_risk"] == "R1"
    assert fm["author_role"] == "architect"

    memory_file = vault / "projects" / "proj" / "knowledge" / "memory.jsonl"
    record = json.loads(memory_file.read_text(encoding="utf-8").splitlines()[-1])
    assert record["type"] == "risk"


def test_add_handoff_normalizes_confidence_high(tmp_path):
    """handoff add 与 stage finish 一致：high -> inferred。"""
    from aiflow.tools.handoff import add_handoff

    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    src = tmp_path / "followup.md"
    src.write_text(
        "---\n"
        + yaml.safe_dump(_fm(role="reviewer", confidence="high"), sort_keys=False)
        + "---\nbody\n",
        encoding="utf-8",
    )

    r = add_handoff("proj", TASK, source_path=src, vault_root=vault)
    assert r.ok, r.to_dict()
    fm = read_frontmatter(base / TASK / "followup.md")
    assert fm["confidence"] == "inferred"


def test_add_handoff_rejects_bad_name_and_missing_task(tmp_path):
    from aiflow.tools.handoff import add_handoff

    vault, _base = _setup(tmp_path)
    src = tmp_path / "x.md"
    src.write_text("body\n", encoding="utf-8")

    missing = add_handoff("proj", TASK, source_path=src, vault_root=vault)
    assert not missing.ok

    assert init_handoff("proj", TASK, vault_root=vault).ok
    bad = add_handoff("proj", TASK, source_path=src, name="../x.md", vault_root=vault)
    assert not bad.ok
    assert "invalid artifact name" in bad.errors[0].message


def test_list_handoffs_marks_summary_entry(tmp_path):
    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    (base / TASK / "summary.md").write_text(
        "---\n" + yaml.safe_dump(_fm(role="conductor"), sort_keys=False) + "---\n# summary\n",
        encoding="utf-8",
    )

    r = list_handoffs("proj", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["tasks"][0]["entry"] == "summary.md"


def test_cli_handoff_add(tmp_path, capsys):
    from aiflow.cli import main

    vault, base = _setup(tmp_path)
    assert init_handoff("proj", TASK, vault_root=vault).ok
    src = tmp_path / "refined.md"
    src.write_text("# refined\n", encoding="utf-8")

    rc = main([
        "handoff", "add", "--project", "proj", "--task", TASK,
        "--file", str(src), "--role", "reviewer", "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["ok"] is True
    assert (base / TASK / "refined.md").is_file()
