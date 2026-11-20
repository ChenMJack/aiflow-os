"""W6-3：Profile.company 解析与 per-company workspace 解析。"""
from __future__ import annotations

from pathlib import Path

import pytest

from aiflow.core.paths import default_workspace_dir
from aiflow.core.profile import load_profile


def _write(tmp_path, company_yaml: str = "") -> str:
    p = tmp_path / "profile.yaml"
    p.write_text(
        f"""\
version: 2
project:
  name: demo
  type: qt-qmake
  root: {tmp_path}
{company_yaml}""",
        encoding="utf-8",
    )
    return str(p)


def test_company_section_parsed(tmp_path):
    data_root = tmp_path / "acme-data"
    prof = load_profile(_write(tmp_path, f"""\
company:
  name: acme
  data_root: {data_root}
  purge_on_switch: true
"""))
    company = getattr(prof, "company", None)
    if company is None:
        pytest.fail("Profile.company 未实现（W6-3 待修）")
    assert company.name == "acme"
    assert Path(company.data_root) == data_root
    assert company.purge_on_switch is True


def test_workspace_dir_uses_company_root(tmp_path):
    data_root = tmp_path / "acme-data"
    prof = load_profile(_write(tmp_path, f"""\
company:
  name: acme
  data_root: {data_root}
"""))
    ws = getattr(prof, "workspace_dir", None)
    if ws is None:
        pytest.fail("Profile.workspace_dir 未实现（W6-3 待修）")
    assert ws.parent.name == "workspaces"
    assert ws.parent.parent == data_root.resolve()
    assert ws != default_workspace_dir(prof.root)


def test_workspace_dir_defaults_without_company(tmp_path):
    prof = load_profile(_write(tmp_path))
    ws = getattr(prof, "workspace_dir", None)
    if ws is None:
        pytest.fail("Profile.workspace_dir 未实现（W6-3 待修）")
    assert ws == default_workspace_dir(prof.root)


def test_relative_company_root_resolves_under_profile_dir(tmp_path):
    prof = load_profile(_write(tmp_path, """\
company:
  name: acme
  data_root: company-data
"""))
    ws = getattr(prof, "workspace_dir", None)
    if ws is None:
        pytest.fail("Profile.workspace_dir 未实现（W6-3 待修）")
    assert ws.parent.name == "workspaces"
    assert ws.parent.parent == (tmp_path / "company-data").resolve()