"""apply_patch 节点专项测试：真 git 仓库下应用、workspace 越界、--check 失败不动文件。"""
from __future__ import annotations

import subprocess

import pytest
import yaml

from aiflow.core import state
from aiflow.nodes.qt_debug_nodes import _parse_patch_paths, node_apply_patch


def _git_repo(tmp_path, write_paths=None, readonly_paths=None):
    """建一个带 profile 的真 git 仓库，返回 (root, profile_path, db_path)。"""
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


def _diff_for(path: str, old_line: str, new_line: str) -> str:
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


# ---------- 路径解析 ----------

def test_parse_patch_paths():
    patch = "--- a/x.c\n+++ b/x.c\n--- a/y.h\n+++ b/y.h\n"
    assert _parse_patch_paths(patch) == ["x.c", "y.h"]


def test_parse_patch_paths_dedup_and_devnull():
    patch = "+++ b/a.c\n+++ b/a.c\n+++ /dev/null\n"
    assert _parse_patch_paths(patch) == ["a.c"]


# ---------- 真应用 ----------

def test_apply_patch_applies_real_change(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c", "return 0", "return 1"))

    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is True
    assert out["applied_patch"]["files"] == ["app/main.c"]
    assert "return 1" in (root / "app" / "main.c").read_text(encoding="utf-8")


def test_apply_patch_writes_artifact(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c", "return 0", "return 1"))
    out = node_apply_patch(st)
    from pathlib import Path
    assert Path(out["applied_patch"]["artifact"]).exists()


# ---------- workspace 越界 ----------

def test_apply_patch_denies_outside_write_paths(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    diff = (
        "--- a/secret/x.c\n+++ b/secret/x.c\n"
        "@@ -1,1 +1,1 @@\n-int x;\n+int y;\n"
    )
    st = _make_state(db, pp, diff)
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "workspace denied" in out["applied_patch"]["reason"]
    assert "_retry_from" not in out  # 权限问题重试无用，不回退
    # 文件未被修改
    assert (root / "secret" / "x.c").read_text(encoding="utf-8") == "int x;\n"


def test_apply_patch_denies_readonly(tmp_path):
    root, pp, db = _git_repo(tmp_path, write_paths=["app/", "secret/"], readonly_paths=["secret/"])
    diff = (
        "--- a/secret/x.c\n+++ b/secret/x.c\n"
        "@@ -1,1 +1,1 @@\n-int x;\n+int y;\n"
    )
    st = _make_state(db, pp, diff)
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "read-only" in out["applied_patch"]["reason"] or "denied" in out["applied_patch"]["reason"]


# ---------- --check 失败不动文件 ----------

def test_apply_patch_check_fail_leaves_file_untouched(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    # 上下文不匹配（文件里没有 "return 99"）
    bad = (
        "--- a/app/main.c\n+++ b/app/main.c\n"
        "@@ -1,3 +1,3 @@\n int main(void) {\n-    return 99;\n+    return 1;\n }\n"
    )
    st = _make_state(db, pp, bad)
    before = (root / "app" / "main.c").read_text(encoding="utf-8")
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "check failed" in out["applied_patch"]["reason"]
    assert out["_retry_from"] == "propose_fix"
    assert out["max_retries"] == 3
    assert (root / "app" / "main.c").read_text(encoding="utf-8") == before


# ---------- 边界 ----------

def test_apply_patch_wrong_lineno_but_context_ok(tmp_path):
    """LLM 常生成行号不准的 patch；--recount 应按上下文正确应用（端到端真机发现）。"""
    root, pp, db = _git_repo(tmp_path)
    # 真实内容在 1-3 行，但 patch 声称 @@ -7,6 —— 行号错，上下文对
    bad_lineno_patch = (
        "--- a/app/main.c\n"
        "+++ b/app/main.c\n"
        "@@ -7,6 +7,7 @@\n"
        " int main(void) {\n"
        "-    return 0;\n"
        "+    return 1;\n"
        " }\n"
    )
    st = _make_state(db, pp, bad_lineno_patch)
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is True
    assert "return 1" in (root / "app" / "main.c").read_text(encoding="utf-8")


def test_apply_patch_noop_rejected(tmp_path):
    """patch 应用后内容不变（-x/+x）应拒收，不当作成功（端到端真机发现）。"""
    root, pp, db = _git_repo(tmp_path)
    # 改一行又改回同一内容：等价 no-op
    noop_patch = (
        "--- a/app/main.c\n"
        "+++ b/app/main.c\n"
        "@@ -1,3 +1,3 @@\n"
        " int main(void) {\n"
        "-    return 0;\n"
        "+    return 0;\n"
        " }\n"
    )
    st = _make_state(db, pp, noop_patch)
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "no-op" in out["applied_patch"]["reason"]
    assert out["_retry_from"] == "propose_fix"


def test_apply_patch_success_records_backup_manifest(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, _diff_for("app/main.c", "return 0", "return 1"))
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is True
    assert "backup_dir" in ap
    assert ap["backup_manifest"] == [{"path": "app/main.c", "existed": True}]
    # 备份里是改前内容
    from pathlib import Path as _P
    backup_file = _P(ap["backup_dir"]) / "app" / "main.c"
    assert backup_file.exists()
    assert "return 0" in backup_file.read_text(encoding="utf-8")


def test_apply_patch_backup_marks_new_file_not_existed(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    # 新建文件的 patch（原本不存在）
    new_file_patch = (
        "--- /dev/null\n"
        "+++ b/app/new.c\n"
        "@@ -0,0 +1,2 @@\n"
        "+int add(int a, int b) { return a + b; }\n"
        "+\n"
    )
    st = _make_state(db, pp, new_file_patch)
    out = node_apply_patch(st)
    ap = out["applied_patch"]
    assert ap["ok"] is True
    assert {"path": "app/new.c", "existed": False} in ap["backup_manifest"]


def test_apply_patch_no_patch(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, "")
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "no patch" in out["applied_patch"]["reason"]


def test_apply_patch_no_paths_in_patch(tmp_path):
    root, pp, db = _git_repo(tmp_path)
    st = _make_state(db, pp, "not a diff\n")
    out = node_apply_patch(st)
    assert out["applied_patch"]["ok"] is False
    assert "no file paths" in out["applied_patch"]["reason"]
