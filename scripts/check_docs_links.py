#!/usr/bin/env python3
"""检查活跃文档中的相对 Markdown 链接是否指向存在的文件。

范围：根目录 `*.md` + `docs/**/*.md`（默认排除 `docs/HISTORY/**` 与
`docs/archive/**`；历史文档不作为活跃契约）。
只检查相对路径；http(s)/mailto/锚点链接跳过。代码块内的示例链接跳过。
用法：`python3 scripts/check_docs_links.py [--include-archive]`
退出码：有断链返回 1，否则 0。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_FENCE = re.compile(r"```.*?```", re.S)
_SKIP_PREFIXES = ("http://", "https://", "mailto:", "#", "tel:")


def iter_docs(root: Path, *, include_archive: bool = False) -> list[Path]:
    files = sorted(root.glob("*.md"))
    docs = root / "docs"
    for path in sorted(docs.rglob("*.md")):
        parts = path.relative_to(docs).parts
        if not include_archive and ("archive" in parts or "HISTORY" in parts):
            continue
        files.append(path)
    return files


def broken_links(files: list[Path]) -> list[tuple[Path, int, str]]:
    broken: list[tuple[Path, int, str]] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = _FENCE.sub("", text)
        for lineno, line in enumerate(text.splitlines(), 1):
            for match in _LINK.finditer(line):
                target = match.group(1).strip()
                if target.startswith(_SKIP_PREFIXES):
                    continue
                if target.startswith("<") and target.endswith(">"):
                    target = target[1:-1]
                location = target.split("#", 1)[0].split("?", 1)[0].strip()
                if ' "' in location:
                    location = location.split(' "', 1)[0].strip()
                if not location:
                    continue
                if not (path.parent / location).exists():
                    broken.append((path, lineno, target))
    return broken


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="check relative Markdown links")
    parser.add_argument(
        "--root",
        default=Path(__file__).resolve().parents[1],
        help="repository root (default: parent of scripts/)",
    )
    parser.add_argument(
        "--include-archive",
        action="store_true",
        help="also check docs/archive/** (historical reports may have stale links)",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    files = iter_docs(root, include_archive=args.include_archive)
    broken = broken_links(files)
    for path, lineno, target in broken:
        print(f"{path.relative_to(root)}:{lineno}: broken link: {target}")
    print(f"checked {len(files)} files; broken links: {len(broken)}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())