"""P1-10 契约执行测试：start_workflow 创建任务前调 workflow_requires 校验。

红阶段预期：T-1/T-2 因 start_workflow 当前不校验 requires 而失败（返回 success）；
T-3 保护性通过（无 profile 跳过校验）。

绿阶段修法：start_workflow 在 auto 分支之后、create_task 之前：
- requires = workflow_engine.workflow_requires(workflow_name)
- 有 requires 且传了 params.profile → 校验 prof.type 在 project_type 里、profile_fields 每个点路径值非 None 非 ""
- 校验失败 → make_failure(errors=[{"type": "env", ...}])，不创建任务

依据：ARCHITECTURE.md §8 P1-10 + 红线 2（契约必须被执行）
"""
from __future__ import annotations

import pytest

from aiflow.core import runner, state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "test.db"
    state.init_db(p)
    return str(p)


def _write_profile(tmp_path, content: str) -> str:
    p = tmp_path / "profile.yaml"
    p.write_text(content, encoding="utf-8")
    return str(p)


# ---------- T-P1-10-1: project_type 不匹配 → 拒，不创建任务 ----------

def test_start_workflow_rejects_project_type_mismatch(db, tmp_path):
    profile = _write_profile(tmp_path, """
version: 1
project:
  name: t
  type: linux-arm
  root: .
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    r = runner.start_workflow(db, "mcu_debug_crash", "p", params={"profile": profile})
    assert r.ok is False, f"project_type 不匹配应被拒，实际 r={r.to_dict()}"
    assert any("project_type" in (e.message or "") for e in r.errors), (
        f"错误信息应含 project_type，实际 errors={[e.message for e in r.errors]}"
    )


# ---------- T-P1-10-2: profile_fields 缺失 → 拒 ----------

def test_start_workflow_rejects_missing_profile_field(db, tmp_path):
    profile = _write_profile(tmp_path, """
version: 1
project:
  name: t
  type: qt-cmake
  root: .
deploy:
  host: 127.0.0.1
  user: root
  target_dir: /tmp
""")
    r = runner.start_workflow(db, "qt_debug_crash", "p", params={"profile": profile})
    assert r.ok is False, f"缺 telemetry 应被拒，实际 r={r.to_dict()}"
    assert any("telemetry" in (e.message or "") for e in r.errors), (
        f"错误信息应含 telemetry，实际 errors={[e.message for e in r.errors]}"
    )


# ---------- T-P1-10-3（保护性）: 无 profile → 跳过校验，放行 ----------

def test_start_workflow_allows_no_profile(db, monkeypatch):
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: True)
    r = runner.start_workflow(db, "mcu_debug_crash", "p")
    assert r.ok is True, f"无 profile 应跳过校验，实际 r={r.to_dict()}"
    assert "task_id" in r.data
