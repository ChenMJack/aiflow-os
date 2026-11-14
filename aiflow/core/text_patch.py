"""纯 Python 实现的文本补丁（unified diff）应用器。
位置：aiflow/core/text_patch.py —— 供无法使用 git 的项目提供降级打补丁能力。
依赖：re, pathlib。被依赖：aiflow/nodes/qt_debug_nodes.py 中的 apply_patch。
"""
from __future__ import annotations
import re
from pathlib import Path

def apply_unified_diff(diff_text: str, root: Path) -> tuple[bool, str]:
    """将 unified diff 应用到 root 目录下的文件。支持新建、删除、修改。

    P0-4：两阶段执行——阶段 1 全部计算（读文件、解析 hunk、算 new content），
    任何失败立即返回，不碰磁盘；阶段 2 全部落盘。保证多文件 patch 中任一文件
    失败时，所有文件保持原状（类似 git apply 的原子语义）。
    删除文件时 target 是 old_path（被删的源），不是 /dev/null（P0-4 顺带修的 path bug）。
    """
    file_patches = re.split(r'(?=^--- )', diff_text, flags=re.MULTILINE)
    file_patches = [p for p in file_patches if p.strip()]
    if not file_patches:
        return False, "no valid file patches found in diff"

    # 阶段 1：全部计算，不碰磁盘。每项 = (target_file, action, payload)
    # action="write" -> payload 是 content_lines（list[str]）；"delete" -> payload=None
    plan: list[tuple[Path, str, list[str] | None]] = []
    for fp in file_patches:
        lines = fp.splitlines()
        if len(lines) < 2 or not lines[0].startswith("--- ") or not lines[1].startswith("+++ "):
            continue

        old_path = lines[0][4:].strip().split('\t')[0]
        new_path = lines[1][4:].strip().split('\t')[0]

        is_new_file = (old_path == "/dev/null")
        is_delete_file = (new_path == "/dev/null")

        if new_path.startswith('b/'):
            new_path = new_path[2:]
        if old_path.startswith('a/'):
            old_path = old_path[2:]

        # P0-4：删除文件时 target 是 old_path（被删的源），不是 new_path("/dev/null")
        target_rel = old_path if is_delete_file else new_path
        target_file = root / target_rel

        if is_delete_file:
            if not target_file.exists():
                return False, f"target file not found for delete: {target_file}"
            plan.append((target_file, "delete", None))
            continue

        if is_new_file:
            content_lines: list[str] = []
        else:
            if not target_file.exists():
                return False, f"target file not found: {target_file}"
            try:
                content = target_file.read_text(encoding='utf-8', errors='replace')
            except Exception as e:
                return False, f"failed to read {target_file}: {e}"
            content_lines = content.splitlines()

        # 解析 hunk (@@ -x,y +a,b @@)
        hunk_starts = [i for i, line in enumerate(lines) if line.startswith('@@ ')]
        if not hunk_starts:
            continue

        # 逆序应用，避免前面的 hunk 改动影响后面的行号
        for i in reversed(range(len(hunk_starts))):
            hunk_start = hunk_starts[i]
            hunk_end = hunk_starts[i + 1] if i + 1 < len(hunk_starts) else len(lines)
            hunk_lines = lines[hunk_start + 1:hunk_end]

            hunk_lines = [l for l in hunk_lines if l and not l.startswith('\\')]
            if not hunk_lines:
                continue

            old_lines = [l[1:] for l in hunk_lines if l.startswith('-')]
            new_lines = [l[1:] for l in hunk_lines if l.startswith('+')]

            if is_new_file:
                content_lines.extend(new_lines)
                continue

            match_idx = -1
            for idx in range(len(content_lines) - len(old_lines) + 1):
                if content_lines[idx:idx + len(old_lines)] == old_lines:
                    match_idx = idx
                    break

            if match_idx == -1:
                for idx in range(len(content_lines) - len(old_lines) + 1):
                    if all(a.strip() == b.strip() for a, b in zip(content_lines[idx:idx + len(old_lines)], old_lines)):
                        match_idx = idx
                        break

            if match_idx == -1:
                return False, f"hunk failed to apply: cannot find target lines in {target_rel}"

            content_lines[match_idx:match_idx + len(old_lines)] = new_lines

        plan.append((target_file, "write", content_lines))

    if not plan:
        return False, "no patches were applied"

    # 阶段 2：全部落盘。到这里所有计算都成功了，剩余失败只可能是环境（磁盘/权限），
    # 由调用方 node_apply_patch 的 backup + side_effects_started=True 兜底恢复。
    applied_files = 0
    for target_file, action, payload in plan:
        if action == "delete":
            try:
                target_file.unlink()
            except Exception as e:
                return False, f"failed to delete {target_file}: {e}"
        else:
            try:
                target_file.write_text('\n'.join(payload) + '\n', encoding='utf-8')
            except Exception as e:
                return False, f"failed to write {target_file}: {e}"
        applied_files += 1

    return True, f"successfully applied patches to {applied_files} file(s)"
