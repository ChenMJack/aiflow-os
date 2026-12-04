"""C3：uninstall.sh 默认 dry-run、只删 aiflow 资产、可选手删工具目录。

位置：tests/contract/test_uninstall.py —— 用临时 HOME 和真实 aiflow CLI
执行安装/卸载，不写真实 ~/.claude.json。
依赖：pytest、subprocess、sys、json、pathlib。
被依赖：无。

契约：
  - 默认 dry-run 零改动；--yes 才执行；
  - 只移除 mcpServers.aiflow 与 aiflow 安装的 skills，保留其他 MCP/用户技能/顶层字段；
  - 不写 pip.conf、不碰公司项目；
  - --remove-tool-dir 需显式绝对路径 + 守卫（拒绝 /、$HOME、非 aiflow 目录）；
  - 幂等。
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.slow,
    # uninstall.sh 是 POSIX 专用；Windows 上跳过（见 docs/STATUS.md §3 的 8 条 skip）。
    pytest.mark.skipif(sys.platform == "win32", reason="uninstall.sh is POSIX-only"),
]

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "uninstall.sh"
_AIFLOW_EXE = shutil.which("aiflow")
AIFLOW = Path(_AIFLOW_EXE) if _AIFLOW_EXE else Path(sys.executable).parent / "aiflow"

BASH_MISSING = pytest.mark.skipif(
    shutil.which("bash") is None, reason="uninstall.sh requires bash"
)


def _need() -> None:
    if not SCRIPT.is_file():
        pytest.fail("scripts/uninstall.sh 未实现（C3 待做）")
    if not AIFLOW.is_file():
        pytest.skip(f"aiflow executable not found: {AIFLOW}")


def _write_exe(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _prepare(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    home = tmp_path / "home"
    home.mkdir()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    r = subprocess.run(
        [str(AIFLOW), "setup", "--install-cc-skills"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout

    config = home / ".claude.json"
    data = json.loads(config.read_text(encoding="utf-8"))
    data["mcpServers"]["other"] = {"command": "/x/other"}
    data["otherKey"] = 1
    config.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    config.chmod(0o640)

    user_skill = home / ".claude" / "skills" / "user-skill" / "SKILL.md"
    user_skill.parent.mkdir(parents=True)
    user_skill.write_text("keep me\n", encoding="utf-8")
    return home, env


def _run(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    return subprocess.run(
        ["bash", str(SCRIPT), "--aiflow", str(AIFLOW), *args],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )


def _snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    out: dict[str, tuple[bytes, int]] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = (p.read_bytes(), p.stat().st_mtime_ns)
    return out


@BASH_MISSING
def test_default_is_dry_run_and_changes_nothing(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    (home / ".config" / "pip").mkdir(parents=True)
    pip_conf = home / ".config" / "pip" / "pip.conf"
    pip_conf.write_text("[global]\n", encoding="utf-8")
    before = _snapshot(home)

    r = _run(home)

    assert r.returncode == 0, r.stderr + r.stdout
    assert "dry-run" in (r.stdout + r.stderr).lower() or "DRY-RUN" in r.stdout
    assert _snapshot(home) == before


@BASH_MISSING
def test_yes_removes_only_aiflow_and_preserves_user_assets(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    config = home / ".claude.json"

    r = _run(home, "--yes")

    assert r.returncode == 0, r.stderr + r.stdout
    data = json.loads(config.read_text(encoding="utf-8"))
    assert "aiflow" not in data["mcpServers"]
    assert data["mcpServers"]["other"] == {"command": "/x/other"}
    assert data["otherKey"] == 1
    assert stat.S_IMODE(config.stat().st_mode) == 0o640

    skills = home / ".claude" / "skills"
    assert (skills / "user-skill" / "SKILL.md").is_file()
    assert not (skills / "aiflow-onboarding").exists()
    assert not (skills / ".aiflow-cc-skills.json").exists()


@BASH_MISSING
def test_yes_is_idempotent(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)

    first = _run(home, "--yes")
    second = _run(home, "--yes")

    assert first.returncode == 0, first.stderr + first.stdout
    assert second.returncode == 0, second.stderr + second.stdout


@BASH_MISSING
def test_pip_conf_mtime_unchanged_and_project_untouched(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    (home / ".config" / "pip").mkdir(parents=True)
    pip_conf = home / ".config" / "pip" / "pip.conf"
    pip_conf.write_text("[global]\n", encoding="utf-8")
    before = pip_conf.stat().st_mtime_ns

    project = tmp_path / "company-project"
    project.mkdir()
    (project / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    project_before = _snapshot(project)

    r = _run(home, "--yes")

    assert r.returncode == 0, r.stderr + r.stdout
    assert pip_conf.stat().st_mtime_ns == before
    assert _snapshot(project) == project_before


@BASH_MISSING
def test_tool_dir_guard_refuses_home(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)

    r = _run(home, "--yes", "--remove-tool-dir", str(home))

    assert r.returncode != 0
    assert home.is_dir()
    assert "refus" in (r.stdout + r.stderr).lower() or "unsafe" in (r.stdout + r.stderr).lower()


@BASH_MISSING
def test_tool_dir_guard_refuses_non_aiflow_dir(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "keep.txt").write_text("keep\n", encoding="utf-8")

    r = _run(home, "--yes", "--remove-tool-dir", str(plain))

    assert r.returncode != 0
    assert (plain / "keep.txt").is_file()


@BASH_MISSING
def test_tool_dir_guard_refuses_relative_path(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    plain = tmp_path / "plain"
    plain.mkdir()

    r = _run(home, "--yes", "--remove-tool-dir", "plain")

    assert r.returncode != 0
    assert plain.is_dir()


@BASH_MISSING
def test_removes_explicit_aiflow_tool_dir(tmp_path):
    _need()
    home, _ = _prepare(tmp_path)
    tool = tmp_path / "tool"
    (tool / "aiflow").mkdir(parents=True)
    (tool / "aiflow" / "__init__.py").write_text("", encoding="utf-8")
    (tool / "pyproject.toml").write_text(
        '[project]\nname = "aiflow"\nversion = "0.1.0"\n', encoding="utf-8"
    )

    r = _run(home, "--yes", "--remove-tool-dir", str(tool))

    assert r.returncode == 0, r.stderr + r.stdout
    assert not tool.exists()


def test_uninstall_ps1_exists_and_defaults_to_dry_run():
    ps1 = REPO / "scripts" / "uninstall.ps1"
    assert ps1.is_file()
    text = ps1.read_text(encoding="utf-8")
    assert "dry-run" in text.lower()
    assert "--uninstall-mcp" in text
    assert "--uninstall-cc-skills" in text
    assert "RemoveToolDir" in text