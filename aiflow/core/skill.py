"""Skill prompt 加载器（阶段 8）。

位置：aiflow/core/skill.py —— 从 skills/<name>/prompt.md 加载 prompt。
依赖：标准库。
被依赖：aiflow/core/llm.py（懒加载，找不到则 fallback 到硬编码）。

设计（阶段 8 最小实现）：
  - 只做 prompt 外置，不做完整 skill 库
  - 不做 skill.yaml 的 allowed_tools / 验收标准 / 重试策略（runner 不消费，做了是死代码）
  - 找不到 skill 文件时返回 None，调用方自己 fallback

skills 目录查找顺序（命中即停）：
  1. 显式 skills_root 参数
  2. AIFLOW_SKILLS_DIR 环境变量
  3. 仓库根 skills/（Path(__file__).parent.parent.parent / "skills"）
"""
from __future__ import annotations

import os
import re
from pathlib import Path

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _default_skills_root() -> Path:
    # __file__ = <repo>/aiflow/core/skill.py → parent.parent.parent = <repo>
    return Path(__file__).resolve().parent.parent.parent / "skills"


def get_skills_root() -> Path:
    """返回当前生效的 skills 目录（可能不存在）。"""
    env = os.environ.get("AIFLOW_SKILLS_DIR")
    if env:
        return Path(env)
    return _default_skills_root()


def load_skill_prompt(
    name: str,
    skills_root: Path | str | None = None,
) -> str | None:
    """加载 skills/<name>/prompt.md，返回文本（去掉首尾空白）。

    找不到 / name 非法 / 读失败 都返回 None，不抛异常。
    """
    if not name or not _NAME_RE.match(name):
        return None

    root = Path(skills_root) if skills_root is not None else get_skills_root()
    path = root / name / "prompt.md"
    try:
        if not path.is_file():
            return None
        return path.read_text(encoding="utf-8").strip()
    except Exception:
        return None


def list_skills(skills_root: Path | str | None = None) -> list[str]:
    """返回 skills 目录下所有带 prompt.md 的 skill 名（排序后）。"""
    root = Path(skills_root) if skills_root is not None else get_skills_root()
    if not root.is_dir():
        return []
    out = []
    for child in sorted(root.iterdir()):
        if child.is_dir() and (child / "prompt.md").is_file():
            out.append(child.name)
    return out
