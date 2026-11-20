"""W5-3 无痕契约：init 生成的文档不得再引导用户编辑 `.aiflow/`。"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import paths
from aiflow.tools.init import init_project


def test_generated_profile_md_has_no_aiflow_dir(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.10)\n", encoding="utf-8")

    r = init_project(str(root))
    assert r.ok, r.to_dict()

    md = Path(r.data["profile_md"]).read_text(encoding="utf-8")
    assert ".aiflow" not in md, md

    yaml_path = Path(r.data["profile_yaml"])
    assert str(paths.WORKSPACES_DIR) in str(yaml_path) or "data/workspaces" in str(yaml_path)
    assert root not in yaml_path.parents