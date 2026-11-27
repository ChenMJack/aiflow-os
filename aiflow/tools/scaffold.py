"""New-project scaffold（Phase 3 P3-5）。

位置：aiflow/tools/scaffold.py
依赖：aiflow.core.paths、aiflow.core.result。
被依赖：cli.py。

约束（ARCHITECTURE 红线 1）：
- 只对**新项目**；已有非空目录拒绝；
- 默认 dry-run；`--yes` 才写；
- 写 manifest（路径+sha256），支持 rollback；
- 不写已有公司项目，拒绝危险路径。
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

from aiflow.core.paths import DATA_DIR, TOOL_ROOT
from aiflow.core.result import make_failure, make_success

TOOL_NAME = "scaffold"
MANIFEST_NAME = ".aiflow-scaffold.json"

TEMPLATES: dict[str, dict[str, str]] = {
    "make-cpp": {
        "Makefile": """CXX ?= g++
CXXFLAGS ?= -std=c++17 -Wall -Wextra -O0 -g
BIN := {name}
SRC := src/main.cpp
all: $(BIN)
$(BIN): $(SRC)
\t$(CXX) $(CXXFLAGS) -o $@ $<
test: $(BIN)
\t./$(BIN) --self-test
clean:
\trm -f $(BIN)
.PHONY: all test clean
""",
        "src/main.cpp": """#include <cstdio>
int main(int argc, char **argv) {{
    (void)argc; (void)argv;
    std::puts("{name}: hello");
    return 0;
}}
""",
        "README.md": "# {name}\n\nScaffolded by aiflow (`make-cpp`).\n\n```bash\nmake\n./{name}\n```\n",
        ".gitignore": "{name}\n*.o\n",
    },
    "qt-qmake": {
        "app.pro": """QT += core
QT -= gui
CONFIG += console c++17
TARGET = {name}
TEMPLATE = app
SOURCES += main.cpp
""",
        "main.cpp": """#include <QCoreApplication>
#include <cstdio>
int main(int argc, char **argv) {{
    QCoreApplication app(argc, argv);
    std::printf("{name}\\n");
    return 0;
}}
""",
        "README.md": "# {name}\n\nScaffolded by aiflow (`qt-qmake`).\n\n```bash\nqmake app.pro && make\n./{name}\n```\n",
        ".gitignore": "{name}\n*.o\nMakefile\n.qmake.stash\n",
    },
    "linux-minimal": {
        "Makefile": """CC ?= gcc
CFLAGS ?= -std=c11 -Wall -Wextra -O0 -g
BIN := {name}
SRC := src/main.c
all: $(BIN)
$(BIN): $(SRC)
\t$(CC) $(CFLAGS) -o $@ $<
clean:
\trm -f $(BIN)
.PHONY: all clean
""",
        "src/main.c": """#include <stdio.h>
int main(void) {{
    puts("{name}: hello");
    return 0;
}}
""",
        "README.md": "# {name}\n\nScaffolded by aiflow (`linux-minimal`).\n\n```bash\nmake\n./{name}\n```\n",
        ".gitignore": "{name}\n*.o\n",
    },
}


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _dangerous(path: Path) -> bool:
    return path in {
        Path("/").resolve(),
        Path.home().resolve(),
        Path(TOOL_ROOT).resolve(),
        Path(DATA_DIR).resolve(),
        (Path(TOOL_ROOT) / "vault").resolve(),
    }


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scaffold_project(
    dest: str,
    template: str,
    *,
    name: str | None = None,
    dry_run: bool = True,
):
    if template not in TEMPLATES:
        return _failure(f"unknown template: {template!r}",
                        actions=[f"choose from {sorted(TEMPLATES)}"])
    target = Path(dest).expanduser()
    if not target.is_absolute():
        target = (Path.cwd() / target).resolve()
    target = target.resolve()
    if _dangerous(target):
        return _failure(f"refusing dangerous destination: {target}")
    if target.exists():
        if not target.is_dir():
            return _failure(f"destination exists and is not a directory: {target}")
        if any(target.iterdir()):
            return _failure(f"destination is not empty: {target}",
                            actions=["scaffold only into a new/empty directory"])
    project_name = (name or target.name or "app").strip()
    files = {
        rel: text.format(name=project_name)
        for rel, text in TEMPLATES[template].items()
    }
    if dry_run:
        return make_success(TOOL_NAME, data={
            "dry_run": True,
            "dest": str(target),
            "template": template,
            "name": project_name,
            "files": sorted(files),
        })

    manifest = {
        "version": 1,
        "template": template,
        "name": project_name,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "files": {},
    }
    try:
        for rel, text in files.items():
            path = target / rel
            _atomic_write_text(path, text)
            manifest["files"][rel] = _sha256(path)
        _atomic_write_text(
            target / MANIFEST_NAME,
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )
    except OSError as e:
        return _failure(f"scaffold failed: {e}", data={"dest": str(target)})

    return make_success(TOOL_NAME, data={
        "dry_run": False,
        "dest": str(target),
        "template": template,
        "name": project_name,
        "files": sorted(files),
        "manifest": str(target / MANIFEST_NAME),
    })


def rollback_scaffold(
    dest: str,
    *,
    manifest_path: str | None = None,
    dry_run: bool = True,
):
    target = Path(dest).expanduser()
    if not target.is_absolute():
        target = (Path.cwd() / target).resolve()
    target = target.resolve()
    manifest_file = Path(manifest_path) if manifest_path else target / MANIFEST_NAME
    if not manifest_file.is_file():
        return _failure(f"manifest not found: {manifest_file}")
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return _failure(f"cannot read manifest: {e}")
    files = manifest.get("files") or {}
    to_delete: list[Path] = []
    conflicts: list[str] = []
    for rel, digest in files.items():
        path = (target / rel).resolve()
        if target not in path.parents:
            conflicts.append(f"{rel}: escapes destination")
            continue
        if not path.exists():
            continue
        if _sha256(path) != digest:
            conflicts.append(f"{rel}: modified since scaffold")
            continue
        to_delete.append(path)
    if conflicts:
        return _failure("rollback refused: " + "; ".join(conflicts),
                        data={"conflicts": conflicts})
    if dry_run:
        return make_success(TOOL_NAME, data={
            "dry_run": True,
            "dest": str(target),
            "would_delete": [str(p.relative_to(target)) for p in to_delete],
            "manifest": str(manifest_file),
        })
    for path in to_delete:
        path.unlink()
        parent = path.parent
        while parent != target and parent.is_dir():
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent
    if manifest_file.is_file():
        manifest_file.unlink()
    return make_success(TOOL_NAME, data={
        "dry_run": False,
        "dest": str(target),
        "deleted": [str(p.relative_to(target)) for p in to_delete],
    })