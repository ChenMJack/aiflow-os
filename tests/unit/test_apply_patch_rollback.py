"""P0-3: apply_patch 失败路径的副作用补偿测试（红阶段）。

覆盖 ARCHITECTURE.md §8 P0-3：
- 失败路径返回 side_effects_started + backup_dir + backup_manifest
- _restore_applied_backup 在 side_effects_started=True 且 ok=False 时执行恢复
- _apply_retry 在 apply_patch 失败（不在 completed_nodes，但 side_effects_started=True）时调用恢复

当前实现（修复前）：
- node_apply_patch 所有路径都没有 side_effects_started 字段
- _restore_applied_backup 以 ok 为门槛（ok=False 直接 return）
- _apply_retry 只在 "apply_patch" in completed_nodes 时恢复（失败路径不在）

红阶段预期：6 failed（断言失败）+ 1 passed（保护性测试，防修复过度）。
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess

import yaml


def _rmtree(path):
    """Windows 上 .git/objects 是只读文件，rmtree 需要先 chmod。"""
    def onerror(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
        except OSError:
            pass
        func(p)
    shutil.rmtree(path, onerror=onerror)

from aiflow.core import state
from aiflow.core.runner import _apply_retry, _restore_applied_backup
from aiflow.nodes.qt_debug_nodes import _backup_files, node_apply_patch


def _git_repo(tmp_path, write_paths=None, readonly_paths=None):
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "master"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "t@e"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    (root / "app").mkdir()
    (root / "app" / "main.c").write_text("int main(void) {\n    return 0;\n}\n", encoding="utf-8")
    (root / "secret").mkdir()
    (root / "secret" / "x.c").write_text("int x;\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=str(root), check=True)

    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "linux-generic-cmake", "root": ".."},
        "workspace": {
            "write_paths": write_paths if write_paths is not None else ["app/"],
            "readonly_paths": readonly_paths or [],
            "allow_modify_outside_write_paths": False,
        },
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")

    db = str(af / "aiflow.db")
    state.init_db(db)
    return root, str(pp), db


def _make_state(db, profile, patch):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    return {"db_path": db, "task_id": tid, "params": {"profile": profile}, "patch": patch}


def _diff_for(path: str) -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        f"@@ -1,3 +1,3 @@\n"
        f" int main(void) {{\n"
        f"-    return 0;\n"
        f"+    return 1;\n"
        f" }}\n"
    )


# ---------- T-P0-3-1: git apply 真失败 -> side_effects_started=True + 备份 ----------

def test_p03_workspace_ask_blocks_before_side_effects(tmp_path, monkeypatch):
    """allow_modify_outside 产生 ask 时，node 必须阻断且不产生副作用。"""
    from aiflow.core.policy import PolicyDecision
    from aiflow.nodes import qt_debug_nodes

    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c"))

    def fake_check_workspace(path, ws):
        return PolicyDecision(action="ask", mode="always_ask", reason="outside write_paths")

    monkeypatch.setattr(qt_debug_nodes.policy, "check_workspace", fake_check_workspace)
    before = (root / "app" / "main.c").read_text(encoding="utf-8")
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is False
    assert ap.get("side_effects_started") is False
    assert "requires confirmation" in ap["reason"]
    assert (root / "app" / "main.c").read_text(encoding="utf-8") == before


def test_p03_git_apply_fail_returns_side_effects_started(tmp_path, monkeypatch):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c"))

    def fake_run(argv, **kwargs):
        if "--check" in argv:
            return subprocess.CompletedProcess(argv, 0, "", "")
        return subprocess.CompletedProcess(argv, 1, "", "simulated failure")
    monkeypatch.setattr(subprocess, "run", fake_run)

    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is False
    assert ap.get("side_effects_started") is True, (
        "git apply 真失败时 side_effects_started 必须为 True（可能已部分应用）"
    )
    assert "backup_dir" in ap
    assert "backup_manifest" in ap
    assert out["_retry_from"] == "propose_fix"


# ---------- T-P0-3-2: git apply --check 失败 -> side_effects_started=False ----------

def test_p03_git_check_fail_side_effects_not_started(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    bad = (
        "--- a/app/main.c\n+++ b/app/main.c\n"
        "@@ -1,3 +1,3 @@\n int main(void) {\n-    return 99;\n+    return 1;\n }\n"
    )
    st = _make_state(db, pp, bad)
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is False
    assert ap.get("side_effects_started") is False, (
        "--check 失败时文件未动，side_effects_started 必须为 False"
    )
    assert "backup_dir" in ap
    assert "backup_manifest" in ap


# ---------- T-P0-3-3: python fallback 失败 -> side_effects_started=True ----------

def test_p03_python_fallback_fail_side_effects_started(tmp_path):
    root, pp, db = _git_repo(tmp_path, write_paths=["app/", "secret/"])
    _rmtree(root / ".git")
    multi = (
        "--- a/app/main.c\n+++ b/app/main.c\n"
        "@@ -1,3 +1,3 @@\n int main(void) {\n-    return 0;\n+    return 1;\n }\n"
        "--- a/secret/x.c\n+++ b/secret/x.c\n"
        "@@ -1,1 +1,1 @@\n-int NOT_MATCH;\n+int y;\n"
    )
    st = _make_state(db, pp, multi)
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is False
    assert ap.get("side_effects_started") is True, (
        "python fallback 逐文件写入，失败前可能已写部分文件"
    )
    assert "backup_dir" in ap


# ---------- T-P0-3-4: 成功路径也有 side_effects_started=True ----------

def test_p03_success_side_effects_started(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c"))
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is True
    assert ap.get("side_effects_started") is True


# ---------- T-P0-3-5: _restore_applied_backup 在 ok=False + side_effects_started=True 时恢复 ----------

def test_p03_restore_backup_on_failed_apply(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    before = (root / "app" / "main.c").read_text(encoding="utf-8")

    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    manifest = _backup_files(root, ["app/main.c"], backup_dir)
    (root / "app" / "main.c").write_text("int main(void) {\n    return 1;\n}\n", encoding="utf-8")

    merged = {
        "params": {"profile": pp},
        "applied_patch": {
            "ok": False,
            "side_effects_started": True,
            "backup_dir": str(backup_dir),
            "backup_manifest": manifest,
        },
    }
    _restore_applied_backup(merged)
    assert (root / "app" / "main.c").read_text(encoding="utf-8") == before, (
        "失败路径的副作用必须被恢复（当前实现以 ok 为门槛，不恢复）"
    )


# ---------- T-P0-3-6: 保护性测试：side_effects_started=False 时跳过 ----------

def test_p03_restore_skips_when_no_side_effects(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    before = (root / "app" / "main.c").read_text(encoding="utf-8")

    merged = {
        "params": {"profile": pp},
        "applied_patch": {"ok": False, "side_effects_started": False},
    }
    _restore_applied_backup(merged)
    assert (root / "app" / "main.c").read_text(encoding="utf-8") == before


# ---------- T-P0-3-7: _apply_retry 在 apply_patch 失败时调用恢复 ----------

def test_p03_apply_retry_restores_on_apply_patch_failure(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    before = (root / "app" / "main.c").read_text(encoding="utf-8")

    backup_dir = tmp_path / "backup"
    backup_dir.mkdir()
    manifest = _backup_files(root, ["app/main.c"], backup_dir)
    (root / "app" / "main.c").write_text("int main(void) {\n    return 1;\n}\n", encoding="utf-8")

    merged = {
        "params": {"profile": pp},
        "completed_nodes": ["propose_fix"],
        "applied_patch": {
            "ok": False,
            "side_effects_started": True,
            "backup_dir": str(backup_dir),
            "backup_manifest": manifest,
        },
        "retry_counts": {},
        "gates": {},
    }
    delta = {"_retry_from": "propose_fix", "max_retries": 3}
    wf = [("propose_fix", None), ("apply_patch", None), ("build_cross", None)]
    _apply_retry(merged, delta, wf)
    assert (root / "app" / "main.c").read_text(encoding="utf-8") == before, (
        "apply_patch 失败时 _apply_retry 必须仍触发恢复（当前条件漏掉失败场景）"
    )
