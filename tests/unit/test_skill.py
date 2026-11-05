"""skill.py 单测：加载、环境变量覆盖、非法 name、fallback。"""
from __future__ import annotations

from pathlib import Path

import pytest

from aiflow.core import skill


def _make_skill(root: Path, name: str, content: str) -> None:
    d = root / name
    d.mkdir()
    (d / "prompt.md").write_text(content, encoding="utf-8")


def test_load_existing_skill(tmp_path):
    _make_skill(tmp_path, "analyze_crash", "  You are a debugger.  \n")
    text = skill.load_skill_prompt("analyze_crash", skills_root=tmp_path)
    assert text == "You are a debugger."


def test_load_missing_skill_returns_none(tmp_path):
    assert skill.load_skill_prompt("nonexistent", skills_root=tmp_path) is None


def test_load_skill_dir_without_prompt_returns_none(tmp_path):
    (tmp_path / "empty").mkdir()
    assert skill.load_skill_prompt("empty", skills_root=tmp_path) is None


def test_name_with_path_separator_rejected(tmp_path):
    _make_skill(tmp_path, "ok", "x")
    assert skill.load_skill_prompt("../ok", skills_root=tmp_path) is None
    assert skill.load_skill_prompt("ok/../ok", skills_root=tmp_path) is None
    assert skill.load_skill_prompt("a\\b", skills_root=tmp_path) is None


def test_name_with_dotdot_rejected(tmp_path):
    # ".." 本身不匹配 _NAME_RE
    assert skill.load_skill_prompt("..", skills_root=tmp_path) is None


def test_empty_name_returns_none(tmp_path):
    assert skill.load_skill_prompt("", skills_root=tmp_path) is None


def test_env_var_overrides_default(tmp_path, monkeypatch):
    _make_skill(tmp_path, "from_env", "env prompt")
    monkeypatch.setenv("AIFLOW_SKILLS_DIR", str(tmp_path))
    assert skill.load_skill_prompt("from_env") == "env prompt"


def test_get_skills_root_env(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_SKILLS_DIR", str(tmp_path))
    assert skill.get_skills_root() == tmp_path


def test_get_skills_root_default_is_repo_skills(monkeypatch):
    monkeypatch.delenv("AIFLOW_SKILLS_DIR", raising=False)
    root = skill.get_skills_root()
    assert root.name == "skills"
    # 仓库根的 skills 目录（可能在 CI 里不存在，不 assert exists）


def test_list_skills(tmp_path):
    _make_skill(tmp_path, "a", "x")
    _make_skill(tmp_path, "b", "y")
    (tmp_path / "c").mkdir()  # 没有 prompt.md
    assert skill.list_skills(skills_root=tmp_path) == ["a", "b"]


def test_list_skills_missing_dir_returns_empty(tmp_path):
    assert skill.list_skills(skills_root=tmp_path / "nope") == []


def test_real_analyze_crash_skill_exists():
    """仓库里真的存在 analyze_crash/prompt.md（阶段 8 落地验证）。"""
    text = skill.load_skill_prompt("analyze_crash")
    assert text is not None
    assert "untrusted_data" in text
    assert "hypothesis" in text
