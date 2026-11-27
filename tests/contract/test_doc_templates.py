"""P2-5 布局契约：vault/templates 文档模板。

位置：tests/contract/test_doc_templates.py
契约：
  1) 需求/设计/接口/测试/决策 5 个模板存在；
  2) 每个模板含必需章节；
  3) README 明确“不自动复制公司文档”。
vault 为 gitignored 本地资产；CI 无 vault 时跳过。
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "vault" / "templates"

REQUIRED = {
    "requirement.md": ("## Goal", "## Scope", "## Acceptance criteria", "## Open questions"),
    "design.md": ("## Context", "## Boundaries", "## Options & tradeoffs", "## Decision", "## Risks & rollback"),
    "interface.md": ("## Contract", "## Examples", "## Errors", "## Compatibility"),
    "test-plan.md": ("## Scope", "## Environment", "## Cases", "## Exit criteria"),
    "decision.md": ("## Context", "## Decision", "## Alternatives", "## Consequences", "## Review"),
    "commit-message.md": ("## Types", "## Rules"),
    "branch-strategy.md": ("## 分支", "## 合并", "## 回滚"),
    "conflict.md": ("## 步骤", "## 禁止"),
    "management-plan.md": ("## Goal / non-goals", "## Milestones", "## Dependencies", "## Risks"),
    "risk-register.md": ("## 规则",),
    "stakeholder-map.md": ("## 规则",),
}


@pytest.mark.parametrize("name,sections", REQUIRED.items())
def test_template_sections(name, sections):
    if not TEMPLATES.is_dir():
        pytest.skip("vault/templates 尚未创建")
    path = TEMPLATES / name
    assert path.is_file(), f"缺少模板 {name}"
    text = path.read_text(encoding="utf-8")
    for section in sections:
        assert section in text, f"{name} 缺少章节 {section}"


def test_templates_readme_has_no_copy_rule():
    path = TEMPLATES / "README.md"
    if not path.is_file():
        pytest.skip("vault/templates 尚未创建")
    text = path.read_text(encoding="utf-8")
    assert "不自动复制" in text or "不复制" in text
    assert "vault/projects" in text