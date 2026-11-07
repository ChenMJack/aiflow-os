"""纯 Python 实现的文本补丁（unified diff）应用器。
位置：aiflow/core/text_patch.py —— 供无法使用 git 的项目提供降级打补丁能力。
依赖：re, pathlib。被依赖：aiflow/nodes/qt_debug_nodes.py 中的 apply_patch。
"""
from __future__ import annotations
import re
from pathlib import Path

def apply_unified_diff(diff_text: str, root: Path) -> tuple[bool, str]:
    """将 unified diff 应用到 root 目录下的文件。支持新建、删除、修改。"""
    file_patches = re.split(r'(?=^--- )', diff_text, flags=re.MULTILINE)
    file_patches = [p for p in file_patches if p.strip()]
    if not file_patches:
        return False, "no valid file patches found in diff"

    applied_files = 0
    for fp in file_patches:
        lines = fp.splitlines()
        if len(lines) < 2 or not lines[0].startswith("--- ") or not lines[1].startswith("+++ "):
            continue
            
        old_path = lines[0][4:].strip().split('\t')[0]
        new_path = lines[1][4:].strip().split('\t')[0]
        
        is_new_file = (old_path == "/dev/null")
        is_delete_file = (new_path == "/dev/null")
        
        if new_path.startswith('b/'): new_path = new_path[2:]
        if old_path.startswith('a/'): old_path = old_path[2:]

        target_file = root / new_path
        if is_new_file:
            content_lines = []
        else:
            if not target_file.exists():
                return False, f"target file not found: {target_file}"
            try:
                content = target_file.read_text(encoding='utf-8', errors='replace')
            except Exception as e:
                return False, f"failed to read {target_file}: {e}"
            content_lines = content.splitlines()

        if is_delete_file:
            if target_file.exists(): target_file.unlink()
            applied_files += 1
            continue

        # 解析 hunk (@@ -x,y +a,b @@)
        hunk_starts = [i for i, line in enumerate(lines) if line.startswith('@@ ')]
        if not hunk_starts: continue

        for i in reversed(range(len(hunk_starts))):
            hunk_start = hunk_starts[i]
            hunk_end = hunk_starts[i+1] if i + 1 < len(hunk_starts) else len(lines)
            hunk_lines = lines[hunk_start+1 : hunk_end]
            
            hunk_lines = [l for l in hunk_lines if l and not l.startswith('\\')]
            if not hunk_lines: continue

            old_lines = [l[1:] for l in hunk_lines if l.startswith('-')]
            new_lines = [l[1:] for l in hunk_lines if l.startswith('+')]
            
            if is_new_file:
                # 新建文件直接把所有 + 开头的行加进去
                content_lines.extend(new_lines)
                continue
                
            match_idx = -1
            for idx in range(len(content_lines) - len(old_lines) + 1):
                if content_lines[idx : idx + len(old_lines)] == old_lines:
                    match_idx = idx
                    break
                    
            if match_idx == -1:
                for idx in range(len(content_lines) - len(old_lines) + 1):
                    if all(a.strip() == b.strip() for a, b in zip(content_lines[idx : idx + len(old_lines)], old_lines)):
                        match_idx = idx
                        break
                        
            if match_idx == -1:
                return False, f"hunk failed to apply: cannot find target lines in {new_path}"

            content_lines[match_idx : match_idx + len(old_lines)] = new_lines

        try:
            target_file.write_text('\n'.join(content_lines) + '\n', encoding='utf-8')
            applied_files += 1
        except Exception as e:
            return False, f"failed to write {target_file}: {e}"

    if applied_files == 0:
        return False, "no patches were applied"
    return True, f"successfully applied patches to {applied_files} file(s)"
