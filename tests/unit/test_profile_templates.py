"""仓库模板必须能被 load_profile 解析（v1/v2 共存）。

位置：tests/unit/test_profile_template.py。
依赖：aiflow.core.profile、profiles/templates/。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core.profile import load_profile

TEMPLATES = Path(__file__).resolve().parents[2] / "profiles" / "templates"


def test_d8013_template_is_v2_and_loadable():
    prof = load_profile(TEMPLATES / "d8013-qmake.yaml")
    assert prof.version == 2
    assert prof.build_host is not None
    assert prof.build_target is not None
    assert prof.build.adapter == "qmake"


def test_all_templates_loadable():
    files = sorted(TEMPLATES.glob("*.yaml"))
    assert files, "profiles/templates 下应有模板"
    for path in files:
        prof = load_profile(path)
        assert prof.name, path
        assert prof.version in (1, 2), path