"""C2：`aiflow setup --install-cc-skills` 的安装/卸载契约。

位置：tests/contract/test_setup_cc_skills.py
依赖：pytest、importlib、json、pathlib。
被依赖：无。

契约：
  - 默认不写 `~/.claude/skills`；只有显式 `--install-cc-skills` 才安装；
  - dry-run 不产生任何写入；
  - 安装按 `cc_skills/manifest.yaml` 复制，不覆盖用户同名技能（除非 --force）；
  - 卸载只删自己装过的、未被用户修改的技能；保留用户技能；
  - `~/.claude.json` 只增/改 aiflow 条目，保留其他配置；坏 JSON 不覆盖。
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import stat
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "cc_skills"
SKILL_NAMES = (
    "aiflow-onboarding",
    "aiflow-usage",
    "aiflow-router",
    "aiflow-role-architect",
    "aiflow-role-developer",
    "aiflow-role-qa",
)


@pytest.fixture()
def cc():
    try:
        return importlib.import_module("aiflow.tools.cc_skills")
    except ImportError as e:
        pytest.fail(f"aiflow.tools.cc_skills 未实现（C2 待做）: {e}")


def _skill_path(home: Path, name: str) -> Path:
    return home / ".claude" / "skills" / name / "SKILL.md"


def _install(cc, home: Path, **kwargs):
    return cc.install_cc_skills(home=home, source_dir=SOURCE, **kwargs)


def test_install_copies_all_manifest_skills(cc, tmp_path):
    home = tmp_path / "home"

    r = _install(cc, home)

    assert r.ok, r.to_dict()
    for name in SKILL_NAMES:
        target = _skill_path(home, name)
        assert target.is_file(), name
    assert (home / ".claude" / "skills" / cc.INSTALL_MANIFEST_NAME).is_file()
    assert _skill_path(home, "aiflow-usage").read_text(encoding="utf-8").startswith("---\n")


def test_dry_run_writes_nothing(cc, tmp_path):
    home = tmp_path / "home"

    r = _install(cc, home, dry_run=True)

    assert r.ok, r.to_dict()
    assert not (home / ".claude").exists()
    assert r.to_dict()["data"]["actions"]


def test_install_is_idempotent(cc, tmp_path):
    home = tmp_path / "home"

    first = _install(cc, home)
    second = _install(cc, home)

    assert first.ok, first.to_dict()
    assert second.ok, second.to_dict()
    for name in SKILL_NAMES:
        assert _skill_path(home, name).is_file()


def test_refuses_to_overwrite_unowned_skill(cc, tmp_path):
    home = tmp_path / "home"
    target = _skill_path(home, "aiflow-onboarding")
    target.parent.mkdir(parents=True)
    target.write_text("user-owned\n", encoding="utf-8")

    r = _install(cc, home)

    assert not r.ok
    assert "conflict" in json.dumps(r.to_dict(), ensure_ascii=False).lower()
    assert target.read_text(encoding="utf-8") == "user-owned\n"


def test_force_overwrites_unowned_skill(cc, tmp_path):
    home = tmp_path / "home"
    target = _skill_path(home, "aiflow-onboarding")
    target.parent.mkdir(parents=True)
    target.write_text("user-owned\n", encoding="utf-8")

    r = _install(cc, home, force=True)

    assert r.ok, r.to_dict()
    assert target.read_text(encoding="utf-8").startswith("---\n")


def test_uninstall_removes_only_owned_and_preserves_user_skill(cc, tmp_path):
    home = tmp_path / "home"
    assert _install(cc, home).ok
    user = home / ".claude" / "skills" / "user-skill" / "SKILL.md"
    user.parent.mkdir(parents=True)
    user.write_text("keep me\n", encoding="utf-8")

    r = cc.uninstall_cc_skills(home=home)

    assert r.ok, r.to_dict()
    for name in SKILL_NAMES:
        assert not (home / ".claude" / "skills" / name).exists(), name
    assert user.read_text(encoding="utf-8") == "keep me\n"
    assert not (home / ".claude" / "skills" / cc.INSTALL_MANIFEST_NAME).exists()


def test_uninstall_refuses_modified_skill(cc, tmp_path):
    home = tmp_path / "home"
    assert _install(cc, home).ok
    modified = _skill_path(home, "aiflow-usage")
    modified.write_text(modified.read_text(encoding="utf-8") + "\nuser edit\n", encoding="utf-8")

    r = cc.uninstall_cc_skills(home=home)

    assert not r.ok
    assert modified.exists()
    assert "modified" in json.dumps(r.to_dict(), ensure_ascii=False).lower()


def test_uninstall_force_removes_modified_skill(cc, tmp_path):
    home = tmp_path / "home"
    assert _install(cc, home).ok
    modified = _skill_path(home, "aiflow-usage")
    modified.write_text(modified.read_text(encoding="utf-8") + "\nuser edit\n", encoding="utf-8")

    r = cc.uninstall_cc_skills(home=home, force=True)

    assert r.ok, r.to_dict()
    assert not modified.exists()


def test_uninstall_dry_run_keeps_files(cc, tmp_path):
    home = tmp_path / "home"
    assert _install(cc, home).ok

    r = cc.uninstall_cc_skills(home=home, dry_run=True)

    assert r.ok, r.to_dict()
    assert _skill_path(home, "aiflow-usage").exists()
    assert (home / ".claude" / "skills" / cc.INSTALL_MANIFEST_NAME).exists()


def test_register_mcp_preserves_other_config(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    cfg = home / ".claude.json"
    cfg.write_text(
        json.dumps({"foo": 1, "mcpServers": {"other": {"command": "x"}}}),
        encoding="utf-8",
    )

    r = cc.register_mcp(home=home)

    assert r.ok, r.to_dict()
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["foo"] == 1
    assert data["mcpServers"]["other"] == {"command": "x"}
    assert data["mcpServers"]["aiflow"]["args"] == ["serve"]


def test_register_mcp_uses_runtime_launcher(cc, tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    (runtime / "RUNTIME.json").write_text("{}", encoding="utf-8")
    launcher = runtime / ("aiflow.cmd" if sys.platform == "win32" else "aiflow")
    launcher.write_text("", encoding="utf-8")
    monkeypatch.setenv("AIFLOW_RUNTIME_ROOT", str(runtime))
    home = tmp_path / "home"
    home.mkdir()

    r = cc.register_mcp(home=home)

    assert r.ok, r.to_dict()
    data = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
    assert data["mcpServers"]["aiflow"]["command"] == str(launcher)


def test_runtime_launcher_finds_repo_runtime(cc, tmp_path, monkeypatch):
    """开发模式从仓库源码运行时，runtime 在 <repo>/runtime。"""
    repo = tmp_path / "repo"
    (repo / "aiflow" / "tools").mkdir(parents=True)
    fake_module = repo / "aiflow" / "tools" / "cc_skills.py"
    fake_module.write_text("", encoding="utf-8")

    runtime = repo / "runtime"
    runtime.mkdir()
    (runtime / "RUNTIME.json").write_text("{}", encoding="utf-8")
    launcher = runtime / ("aiflow.cmd" if sys.platform == "win32" else "aiflow")
    launcher.write_text("", encoding="utf-8")

    monkeypatch.delenv("AIFLOW_RUNTIME_ROOT", raising=False)
    monkeypatch.setattr(cc, "__file__", str(fake_module))

    assert cc._runtime_launcher() == launcher


def test_register_mcp_writes_dev_repo_env(cc, tmp_path, monkeypatch):
    """runtime 在仓库内时，MCP 条目带 AIFLOW_DEV_REPO，旧 runtime 也跑仓库源码。"""
    repo = tmp_path / "repo"
    (repo / "aiflow" / "tools").mkdir(parents=True)
    (repo / "aiflow" / "cli.py").write_text("", encoding="utf-8")
    (repo / "pyproject.toml").write_text('[project]\nname = "aiflow"\n', encoding="utf-8")
    runtime = repo / "runtime"
    runtime.mkdir()
    (runtime / "RUNTIME.json").write_text("{}", encoding="utf-8")
    launcher = runtime / ("aiflow.cmd" if sys.platform == "win32" else "aiflow")
    launcher.write_text("", encoding="utf-8")

    monkeypatch.delenv("AIFLOW_RUNTIME_ROOT", raising=False)
    monkeypatch.delenv("AIFLOW_DEV_REPO", raising=False)
    monkeypatch.setattr(cc, "__file__", str(repo / "aiflow" / "tools" / "cc_skills.py"))
    home = tmp_path / "home"
    home.mkdir()

    r = cc.register_mcp(home=home)

    assert r.ok, r.to_dict()
    entry = json.loads((home / ".claude.json").read_text(encoding="utf-8"))["mcpServers"]["aiflow"]
    assert entry["command"] == str(launcher)
    assert entry["env"]["AIFLOW_DEV_REPO"] == str(repo)


def test_register_mcp_dry_run_writes_nothing(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()

    r = cc.register_mcp(home=home, dry_run=True)

    assert r.ok, r.to_dict()
    assert not (home / ".claude.json").exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX mode bits")
def test_register_mcp_preserves_file_mode(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    cfg = home / ".claude.json"
    cfg.write_text("{}", encoding="utf-8")
    os.chmod(cfg, 0o600)

    r = cc.register_mcp(home=home)

    assert r.ok, r.to_dict()
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o600


def test_register_mcp_invalid_json_does_not_overwrite(cc, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    cfg = home / ".claude.json"
    cfg.write_text("{not-json", encoding="utf-8")

    r = cc.register_mcp(home=home)

    assert not r.ok
    assert cfg.read_text(encoding="utf-8") == "{not-json"


def test_cli_setup_install_cc_skills(cc, tmp_path, monkeypatch, capsys):
    from aiflow import cli

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    rc = cli.main(["setup", "--install-cc-skills"])

    assert rc == 0
    assert _skill_path(home, "aiflow-usage").is_file()
    assert (home / ".claude.json").is_file()


def test_cli_setup_dry_run_writes_nothing(cc, tmp_path, monkeypatch):
    from aiflow import cli

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    rc = cli.main(["setup", "--dry-run"])

    assert rc == 0
    assert not (home / ".claude.json").exists()
    assert not (home / ".claude").exists()


def test_cli_setup_rejects_conflicting_flags(cc):
    from aiflow import cli

    rc = cli.main(["setup", "--install-cc-skills", "--uninstall-cc-skills"])

    assert rc == 2