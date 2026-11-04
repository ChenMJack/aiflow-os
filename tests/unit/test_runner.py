"""runner.py 单测：单 gate、多 gate、取消、冲突闭环。"""
import subprocess
import time

import pytest

from aiflow.core import runner, state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


@pytest.fixture
def local_log(tmp_path):
    p = tmp_path / "crash.log"
    p.write_text("segfault at 0x0\ncore dumped\n", encoding="utf-8")
    return str(p)


def _wait(db_path, task_id, target_status, timeout=15.0):
    start = time.time()
    while time.time() - start < timeout:
        t = state.get_task(db_path, task_id)
        if t.ok and t.data["status"] == target_status:
            return t
        time.sleep(0.05)
    t = state.get_task(db_path, task_id)
    raise TimeoutError(
        f"task {task_id} did not reach {target_status}; "
        f"last status={t.data['status']}, node={t.data['current_node']}, "
        f"state_keys={list(t.data['state'].keys())}"
    )


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def test_start_debug_crash(db, local_log):
    r = runner.start_workflow(
        db, "debug_crash", "proj", params={"local_log_path": local_log},
    )
    assert r.ok
    tid = r.data["task_id"]
    t = _wait(db, tid, "awaiting_input")
    assert t.data["current_node"] == "review_gate"
    assert t.data["state"]["completed_nodes"] == ["collect_evidence", "analyze_crash"]


def test_submit_review_gate_succeeds(db, local_log):
    r = runner.start_workflow(
        db, "debug_crash", "proj", params={"local_log_path": local_log},
    )
    tid = r.data["task_id"]
    _wait(db, tid, "awaiting_input")
    s = runner.submit_gate(db, tid, "g-review", {"value": "accept"})
    assert s.ok
    t = _wait(db, tid, "succeeded")
    assert t.data["current_node"] == "done"
    assert "review_gate" in t.data["state"]["completed_nodes"]


def test_submit_wrong_gate_id(db, local_log):
    r = runner.start_workflow(
        db, "debug_crash", "proj", params={"local_log_path": local_log},
    )
    tid = r.data["task_id"]
    _wait(db, tid, "awaiting_input")
    s = runner.submit_gate(db, tid, "g-wrong", {"value": "accept"})
    assert not s.ok
    assert "gate_id mismatch" in s.errors[0].message


def test_reject_cancels_task(db, local_log):
    r = runner.start_workflow(
        db, "debug_crash", "proj", params={"local_log_path": local_log},
    )
    tid = r.data["task_id"]
    _wait(db, tid, "awaiting_input")
    s = runner.submit_gate(db, tid, "g-review", {"value": "reject"})
    assert s.ok
    assert s.data["status"] == "cancelled"


def test_cancel_running(db, local_log):
    r = runner.start_workflow(
        db, "debug_crash", "proj", params={"local_log_path": local_log},
    )
    tid = r.data["task_id"]
    c = runner.cancel_task(db, tid)
    assert c.ok
    _wait(db, tid, "cancelled")


def test_git_merge_no_conflicts_completes(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "master")
    _git(root, "config", "user.email", "t@e")
    _git(root, "config", "user.name", "T")
    (root / "a.txt").write_text("hi")
    _git(root, "add", ".")
    _git(root, "commit", "-qm", "init")
    pd = root / ".aiflow"
    pd.mkdir()
    profile = pd / "profile.yaml"
    profile.write_text("version: 1\nproject:\n  name: x\n  root: ..\n")
    db = str(tmp_path / "test.db")
    state.init_db(db)
    r = runner.start_workflow(db, "git_merge", "proj", params={"profile": str(profile)})
    assert r.ok
    tid = r.data["task_id"]
    t = _wait(db, tid, "succeeded")
    assert t.data["current_node"] == "done"
    assert "strategy_gate" in t.data["state"]["completed_nodes"]
    assert "push_gate" in t.data["state"]["completed_nodes"]


def test_git_merge_with_conflicts_dual_gates(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "master")
    _git(root, "config", "user.email", "t@e")
    _git(root, "config", "user.name", "T")
    (root / "a.txt").write_text("base\n")
    _git(root, "add", ".")
    _git(root, "commit", "-qm", "init")
    pd = root / ".aiflow"
    pd.mkdir()
    profile = pd / "profile.yaml"
    profile.write_text("""version: 1
project:
  name: x
  root: ..
workspace:
  write_paths:
    - .
  readonly_paths: []
""")
    (root / ".gitignore").write_text(".aiflow/artifacts/\n")
    _git(root, "add", ".aiflow", ".gitignore")
    _git(root, "commit", "-qm", "profile")
    _git(root, "checkout", "-q", "-b", "feature")
    (root / "a.txt").write_text("feature line\n")
    _git(root, "commit", "-qam", "feature edit")
    _git(root, "checkout", "-q", "master")
    (root / "a.txt").write_text("master line\n")
    _git(root, "commit", "-qam", "master edit")
    subprocess.run(["git", "merge", "feature"], cwd=root, capture_output=True, text=True)
    db = str(tmp_path / "test.db")
    state.init_db(db)
    r = runner.start_workflow(db, "git_merge", "proj", params={"profile": str(profile)})
    assert r.ok
    tid = r.data["task_id"]
    t = _wait(db, tid, "awaiting_input")
    assert t.data["current_node"] == "strategy_gate"
    assert t.data["state"]["_pending_gate"]["gate_id"] == "g-strategy"
    s = runner.submit_gate(db, tid, "g-strategy", {"value": "ours"})
    assert s.ok
    t = _wait(db, tid, "awaiting_input")
    assert t.data["current_node"] == "push_gate"
    assert t.data["state"]["_pending_gate"]["gate_id"] == "g-push"
    assert t.data["state"]["verify"]["ok"] is True
    r_after = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=U"],
        cwd=root, capture_output=True, text=True,
    )
    assert r_after.stdout.strip() == ""
    s2 = runner.submit_gate(db, tid, "g-push", {"value": "approve"})
    assert s2.ok
    t = _wait(db, tid, "succeeded")
    push = t.data["state"].get("push", {})
    assert push.get("ok") is False
    assert "protected branch" in (push.get("error") or "")
