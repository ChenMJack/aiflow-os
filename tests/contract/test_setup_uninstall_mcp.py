"""C3：`aiflow setup --uninstall-mcp` 契约。

位置：tests/contract/test_setup_uninstall_mcp.py
依赖：pytest、importlib、json、stat、subprocess、sys、pathlib。
被依赖：无。

契约：
  - 只移除 ~/.claude.json 的 mcpServers.aiflow，保留其他 server 与顶层字段；
  - 原子写并保留文件权限；坏 JSON / 非对象 mcpServers 不改文件；
  - 条目不存在时幂等成功；dry-run 不写；
  - `--uninstall-mcp` 不会顺手注册 aiflow；与 `--install-cc-skills` 互斥。
"""
from __future__ import annotations

import importlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture()
def cc():
    try:
        return importlib.import_module("aiflow.tools.cc_skills")
    except ImportError as e:
        pytest.fail(f"aiflow.tools.cc_skills 未实现: {e}")


def _config(home: Path) -> Path:
    return home / ".claude.json"


def _write(home: Path, data, mode: int = 0o600) -> Path:
    home.mkdir(parents=True, exist_ok=True)
    path = _config(home)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    path.chmod(mode)
    return path


def test_removes_only_aiflow_and_preserves_rest(cc, tmp_path):
    home = tmp_path / "home"
    path = _write(
        home,
        {
            "mcpServers": {
                "aiflow": {"command": "/x/aiflow", "args": ["serve"]},
                "other": {"command": "/x/other"},
            },
            "otherKey": 1,
        },
        mode=0o640,
    )

    r = cc.unregister_mcp(home=home)

    assert r.ok, r.to_dict()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert "aiflow" not in data["mcpServers"]
    assert data["mcpServers"]["other"] == {"command": "/x/other"}
    assert data["otherKey"] == 1
    # POSIX mode bits are not meaningful on Windows (stat reports 0o666).
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o640


def test_missing_config_is_ok_and_creates_nothing(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()

    r = cc.unregister_mcp(home=home)

    assert r.ok, r.to_dict()
    assert not _config(home).exists()


def test_missing_entry_is_idempotent(cc, tmp_path):
    home = tmp_path / "home"
    path = _write(home, {"mcpServers": {"other": {"command": "/x/other"}}})
    before = path.read_bytes()

    r = cc.unregister_mcp(home=home)

    assert r.ok, r.to_dict()
    assert path.read_bytes() == before


def test_dry_run_does_not_write(cc, tmp_path):
    home = tmp_path / "home"
    path = _write(home, {"mcpServers": {"aiflow": {"command": "/x/aiflow"}}})
    before = path.read_bytes()

    r = cc.unregister_mcp(home=home, dry_run=True)

    assert r.ok, r.to_dict()
    assert r.to_dict()["data"]["dry_run"] is True
    assert path.read_bytes() == before


def test_bad_json_is_left_unchanged(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    path = _config(home)
    path.write_text("{not json", encoding="utf-8")

    r = cc.unregister_mcp(home=home)

    assert not r.ok
    assert path.read_text(encoding="utf-8") == "{not json"


def test_non_object_mcp_servers_is_left_unchanged(cc, tmp_path):
    home = tmp_path / "home"
    path = _write(home, {"mcpServers": ["bad"]})
    before = path.read_bytes()

    r = cc.unregister_mcp(home=home)

    assert not r.ok
    assert path.read_bytes() == before


def test_cli_uninstall_mcp_dry_run_does_not_register_or_write(tmp_path):
    home = tmp_path / "home"
    path = _write(home, {"mcpServers": {"aiflow": {"command": "/x/aiflow"}}})
    before = path.read_bytes()
    env = os.environ.copy()
    env["HOME"] = str(home)
    # Windows: Path.home() 用 USERPROFILE，不是 HOME
    env["USERPROFILE"] = str(home)

    r = subprocess.run(
        [sys.executable, "-m", "aiflow.cli", "setup", "--uninstall-mcp", "--dry-run"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )

    assert r.returncode == 0, r.stderr + r.stdout
    assert "DRY-RUN" in r.stdout
    assert path.read_bytes() == before


def test_cli_uninstall_mcp_does_not_add_when_missing(tmp_path):
    home = tmp_path / "home"
    path = _write(home, {"mcpServers": {"other": {"command": "/x/other"}}})
    before = path.read_bytes()
    env = os.environ.copy()
    env["HOME"] = str(home)
    # Windows: Path.home() 用 USERPROFILE，不是 HOME
    env["USERPROFILE"] = str(home)

    r = subprocess.run(
        [sys.executable, "-m", "aiflow.cli", "setup", "--uninstall-mcp"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )

    assert r.returncode == 0, r.stderr + r.stdout
    assert path.read_bytes() == before


def test_cli_mutually_exclusive_flags(tmp_path):
    home = tmp_path / "home"
    env = os.environ.copy()
    env["HOME"] = str(home)
    # Windows: Path.home() 用 USERPROFILE，不是 HOME
    env["USERPROFILE"] = str(home)

    r = subprocess.run(
        [sys.executable, "-m", "aiflow.cli", "setup", "--install-cc-skills", "--uninstall-mcp"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )

    assert r.returncode == 2
    assert "mutually exclusive" in (r.stdout + r.stderr).lower()
    assert not _config(home).exists()