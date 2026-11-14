"""P0-4: text_patch.apply_unified_diff 原子性测试（红阶段）。

覆盖 ARCHITECTURE.md §8 P0-4：
- 多文件 patch 时，任一文件失败 -> 所有文件不被修改（当前逐文件写入，部分失败留脏）

当前实现（修复前）：
- 逐文件 write_text，前序文件成功落盘后，后续文件失败不回滚

红阶段预期：2 failed（断言失败）+ 2 passed（保护性）。
"""
from __future__ import annotations

import pytest

from aiflow.core.text_patch import apply_unified_diff


def test_multi_file_second_fails_first_untouched(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "a.c").write_text("int a = 1;\n", encoding="utf-8")
    (root / "b.c").write_text("int b = 2;\n", encoding="utf-8")

    diff = (
        "--- a/a.c\n+++ b/a.c\n@@ -1,1 +1,1 @@\n-int a = 1;\n+int a = 99;\n"
        "--- a/b.c\n+++ b/b.c\n@@ -1,1 +1,1 @@\n-int WRONG;\n+int b = 99;\n"
    )
    ok, msg = apply_unified_diff(diff, root)
    assert not ok
    assert (root / "a.c").read_text(encoding="utf-8") == "int a = 1;\n", (
        "多文件 patch 第二个失败时，第一个文件必须不被写入"
    )


def test_new_file_not_created_when_later_fails(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "existing.c").write_text("int x = 1;\n", encoding="utf-8")

    diff = (
        "--- /dev/null\n+++ b/new.c\n@@ -0,0 +1,1 @@\n+int new = 1;\n"
        "--- a/existing.c\n+++ b/existing.c\n@@ -1,1 +1,1 @@\n-int WRONG;\n+int x = 99;\n"
    )
    ok, msg = apply_unified_diff(diff, root)
    assert not ok
    assert not (root / "new.c").exists(), (
        "后续文件失败时，前面规划的新建文件必须不被创建"
    )


def test_multi_file_success(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "a.c").write_text("int a = 1;\n", encoding="utf-8")
    (root / "b.c").write_text("int b = 2;\n", encoding="utf-8")

    diff = (
        "--- a/a.c\n+++ b/a.c\n@@ -1,1 +1,1 @@\n-int a = 1;\n+int a = 99;\n"
        "--- a/b.c\n+++ b/b.c\n@@ -1,1 +1,1 @@\n-int b = 2;\n+int b = 99;\n"
    )
    ok, msg = apply_unified_diff(diff, root)
    assert ok, msg
    assert (root / "a.c").read_text(encoding="utf-8") == "int a = 99;\n"
    assert (root / "b.c").read_text(encoding="utf-8") == "int b = 99;\n"


def test_single_new_file_success(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    diff = "--- /dev/null\n+++ b/new.c\n@@ -0,0 +1,2 @@\n+int new = 1;\n+\n"
    ok, msg = apply_unified_diff(diff, root)
    assert ok, msg
    assert (root / "new.c").read_text(encoding="utf-8").strip() == "int new = 1;"


def test_delete_file_multi_file(tmp_path):
    """P0-4 顺带修 path bug：删除文件的 target 是 old_path（被删的源），不是 /dev/null。"""
    root = tmp_path / "proj"
    root.mkdir()
    (root / "old.c").write_text("int old = 1;\n", encoding="utf-8")
    (root / "keep.c").write_text("int keep = 2;\n", encoding="utf-8")

    diff = (
        "--- a/old.c\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-int old = 1;\n"
        "--- a/keep.c\n+++ b/keep.c\n@@ -1,1 +1,1 @@\n-int keep = 2;\n+int keep = 3;\n"
    )
    try:
        ok, msg = apply_unified_diff(diff, root)
    except Exception as e:
        pytest.fail(
            f"删除文件 patch 不应抛异常，应由函数返回 (False, msg)：{type(e).__name__}: {e}"
        )
    assert ok, msg
    assert not (root / "old.c").exists(), "删除文件的 patch 应删除 old_path，不是 /dev/null"
    assert (root / "keep.c").read_text(encoding="utf-8") == "int keep = 3;\n"
