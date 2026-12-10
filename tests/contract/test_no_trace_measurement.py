"""W0 无痕契约：measurement 无 db 时不得在 CWD 创建 .aiflow/。

位置：tests/contract/test_no_trace_measurement.py。
依赖：aiflow.tools.measurement、aiflow.core.paths。
对应 docs/HISTORY/TESTING_2026-11-30.md W-0.3。
"""
from __future__ import annotations

from pathlib import Path

from aiflow.core import paths
from aiflow.tools.measurement import record_physical_measurement


def test_measurement_without_db_leaves_cwd_clean(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.chdir(project)

    r = record_physical_measurement("multimeter", "VDD", "3.3V")
    assert r.ok

    # 1) CWD 下不能出现 .aiflow 或 measurement 残留
    assert not (project / ".aiflow").exists()
    assert list(project.iterdir()) == []

    # 2) 记录必须落在工具侧 data/workspaces
    out = Path(r.data["path"]).resolve()
    assert out.is_relative_to(Path(paths.WORKSPACES_DIR).resolve())
    assert out.exists()