"""回退时恢复工作区测试：patch 改了文件 -> build 失败回退 -> 文件恢复原始。"""
from __future__ import annotations

import yaml

from aiflow.core import runner, state


def _setup(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "main.c").write_text("int main(void) {\n    return 0;\n}\n", encoding="utf-8")
    af = root / ".aiflow"
    af.mkdir()
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump({
        "version": 1,
        "project": {"name": "p", "type": "linux-generic-cmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": [], "allow_modify_outside_write_paths": False},
    }), encoding="utf-8")
    db = str(af / "aiflow.db")
    state.init_db(db)
    return root, str(pp), db


def _patch(text):
    return f"--- a/main.c\n+++ b/main.c\n@@ -1,3 +1,3 @@\n int main(void) {{\n-    return 0;\n+    return 1;\n }}\n"


def test_retry_restores_file_to_pre_patch_state(monkeypatch, tmp_path):
    root, pp, db = _setup(tmp_path)
    original = (root / "main.c").read_text(encoding="utf-8")
    calls = {"build": 0}

    fix_calls = {"n": 0}
    def fix(st):
        fix_calls["n"] += 1
        # 第一次给真 patch（会改文件）；第二次给空 patch（不改文件），
        # 让第二次 build 能验证"回退是否把文件恢复成原始内容"。
        return {"patch": _patch("x") if fix_calls["n"] == 1 else ""}

    def apply(st):
        # 真用 apply_patch 节点（会备份 + 应用）
        from aiflow.nodes.qt_debug_nodes import node_apply_patch
        return node_apply_patch(st)

    def build(st):
        calls["build"] += 1
        if calls["build"] == 1:
            # 编译失败，回退到 fix
            return {"_retry_from": "fix", "max_retries": 3, "build_cross": {"ok": False}}
        # 第二次：确认文件已恢复原始
        content = (root / "main.c").read_text(encoding="utf-8")
        return {"build_cross": {"ok": content == original}, "seen": content}

    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [("fix", fix), ("apply_patch", apply), ("build_cross", build)])
    tid = state.create_task(db, "rst", "p", params={"profile": pp}).data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rst")

    assert out["status"] == "succeeded"
    t = state.get_task(db, tid).data
    # 第二次 build 看到的文件应等于原始内容（已被回退恢复）
    assert t["state"]["build_cross"]["ok"] is True
    assert t["state"]["seen"] == original
    # 磁盘上最终也已恢复
    assert (root / "main.c").read_text(encoding="utf-8") == original


def test_retry_removes_newly_created_file(monkeypatch, tmp_path):
    """patch 新建的文件，回退时应被删除。"""
    root, pp, db = _setup(tmp_path)
    calls = {"build": 0}

    new_file_patch = (
        "--- /dev/null\n+++ b/newfile.c\n@@ -0,0 +1,2 @@\n+int x = 1;\n+\n"
    )

    fix_calls = {"n": 0}
    def fix(st):
        fix_calls["n"] += 1
        return {"patch": new_file_patch if fix_calls["n"] == 1 else ""}

    def apply(st):
        from aiflow.nodes.qt_debug_nodes import node_apply_patch
        return node_apply_patch(st)

    def build(st):
        calls["build"] += 1
        if calls["build"] == 1:
            return {"_retry_from": "fix", "max_retries": 3, "build_cross": {"ok": False}}
        # 第二次：新建文件应已被删除
        return {"build_cross": {"ok": True}, "exists": (root / "newfile.c").exists()}

    monkeypatch.setattr(runner, "_resolve_workflow", lambda wf_name: [("fix", fix), ("apply_patch", apply), ("build_cross", build)])
    tid = state.create_task(db, "rst2", "p", params={"profile": pp}).data["task_id"]
    out = runner.run_workflow_sync(db, tid, "rst2")
    assert out["status"] == "succeeded"
    t = state.get_task(db, tid).data
    assert t["state"]["exists"] is False
    assert not (root / "newfile.c").exists()
