"""W4-2 契约：init 类型 ↔ workflow / build adapter 映射。

位置：tests/contract/test_project_type_mapping.py
依赖：aiflow.tools.init、aiflow.core.workflow_engine、profiles/templates/。
契约：
  1) 选链规则来自 workflow YAML 的 selection 段，不在 Python 里写死前缀；
  2) 每个 init 已知类型要么映射到 workflow，要么显式声明"无闭环"；
  3) 每个已知类型要么映射到已注册 build adapter，要么显式声明无 adapter；
  4) requires 支持 v2 字段（D500 mcu-iar / HC32 mcu-keil 不再被拒）。
"""
from __future__ import annotations

from pathlib import Path

import pytest

import aiflow.tools.init as init_mod
from aiflow.core import registry, runner, state, workflow_engine
from aiflow.core.profile import load_profile

TEMPLATES = Path(__file__).resolve().parents[2] / "profiles" / "templates"


def test_mcu_generic_not_advertised_without_detector():
    """P2-15：init 不产出 mcu-generic，workflow 不得在 selection/requires 里广告它。"""
    data = workflow_engine.load_workflow_yaml("mcu_debug_crash")
    selection_types = (data.get("selection") or {}).get("project_types") or []
    requires_types = (data.get("requires") or {}).get("project_type") or []
    assert "mcu-generic" not in selection_types
    assert "mcu-generic" not in requires_types
    assert workflow_engine.select_workflow("mcu-generic", "debug_crash") is None

# 显式"无闭环"声明：新增 init 类型时，若不在此表且未映射，契约测试会失败。
NO_WORKFLOW = {"generic-make", "python", "node", "rust", "unknown"}
NO_BUILD_ADAPTER = {
    "linux-arm-make", "generic-make",
    "python", "node", "rust", "unknown",
}


def _known_types() -> tuple[str, ...]:
    types = getattr(init_mod, "KNOWN_PROJECT_TYPES", None)
    if types is None:
        pytest.fail("init.KNOWN_PROJECT_TYPES 未实现（W4-2 待修）")
    return tuple(types)


def _build_adapter_for(project_type: str) -> str:
    fn = getattr(init_mod, "build_adapter_for_type", None)
    if fn is None:
        pytest.fail("init.build_adapter_for_type 未实现（W4-2 待修）")
    return fn(project_type)


def _missing_required(profile_raw: dict, requires: dict) -> list[str]:
    fn = getattr(workflow_engine, "missing_required_fields", None)
    if fn is None:
        pytest.fail("workflow_engine.missing_required_fields 未实现（W4-2 待修）")
    return fn(profile_raw, requires)


def _register_build_adapters() -> set[str]:
    # 触发 adapter 自注册（与 build dispatcher 的 _ensure_adapter_loaded 同义）
    import aiflow.tools.build  # noqa: F401
    import aiflow.tools.build_iar  # noqa: F401
    import aiflow.tools.build_keil  # noqa: F401
    import aiflow.tools.build_ninja  # noqa: F401
    import aiflow.tools.build_platformio  # noqa: F401
    import aiflow.tools.build_qmake  # noqa: F401

    return set(registry.list_adapters("build"))


# ---------- 1. selection 外置 ----------

def test_all_workflows_declare_selection():
    for name in workflow_engine.list_workflows():
        data = workflow_engine.load_workflow_yaml(name)
        selection = data.get("selection")
        assert isinstance(selection, dict), f"{name} 缺少 selection 段"
        intents = selection.get("intents")
        assert isinstance(intents, list) and intents, f"{name} selection.intents 必须非空"


def test_selection_is_data_driven(tmp_path):
    import inspect

    params = inspect.signature(workflow_engine.select_workflow).parameters
    if "search_dir" not in params:
        pytest.fail("select_workflow 未支持 search_dir（W4-2 待修）")

    wf_dir = tmp_path / "workflows"
    wf_dir.mkdir()
    (wf_dir / "custom.yaml").write_text(
        "version: 1\n"
        "name: custom\n"
        "nodes: [noop]\n"
        "selection:\n"
        "  intents: [demo]\n"
        "  project_types: [weird-type]\n",
        encoding="utf-8",
    )
    assert workflow_engine.select_workflow(
        "weird-type", "demo", search_dir=wf_dir
    ) == "custom"
    assert workflow_engine.select_workflow(
        "weird-type", "other", search_dir=wf_dir
    ) is None
    assert workflow_engine.select_workflow(
        "other-type", "demo", search_dir=wf_dir
    ) is None


def test_workflow_selection_and_requires_agree():
    for name in workflow_engine.list_workflows():
        data = workflow_engine.load_workflow_yaml(name)
        selection = data.get("selection") or {}
        selected_types = selection.get("project_types") or []
        allowed = (data.get("requires") or {}).get("project_type") or []
        for project_type in selected_types:
            assert project_type in allowed, (
                f"{name} 选中 {project_type}，但 requires.project_type 不含它: {allowed}"
            )


# ---------- 2/3. 每个 init 类型有闭环或显式无闭环 ----------

def test_every_known_type_has_explicit_closure():
    registered = _register_build_adapters()

    for project_type in _known_types():
        wf = workflow_engine.select_workflow(project_type, "debug_crash")
        if project_type in NO_WORKFLOW:
            assert wf is None, f"{project_type} 声明无 workflow，却被 {wf} 选中"
        else:
            assert wf is not None, (
                f"{project_type} 未映射到 workflow，也未列入 NO_WORKFLOW"
            )

        adapter = _build_adapter_for(project_type)
        if project_type in NO_BUILD_ADAPTER:
            assert adapter == "", f"{project_type} 声明无 adapter，实际 {adapter!r}"
        else:
            assert adapter, f"{project_type} 未映射到 build adapter"
            assert adapter in registered, (
                f"{project_type} 映射到未注册 adapter {adapter!r}；已注册: {sorted(registered)}"
            )


# ---------- 4. requires 接受真实 v2 profile ----------

def test_mcu_requires_accepts_v2_iar_and_keil():
    requires = workflow_engine.workflow_requires("mcu_debug_crash")
    for name in ("d500-iar-v2.yaml", "hc32l110-v2.yaml"):
        path = TEMPLATES / name
        assert path.exists(), f"缺少模板: {path}"
        prof = load_profile(path)
        assert workflow_engine.select_workflow(prof.type, "debug_crash") == "mcu_debug_crash"
        assert prof.type in requires.get("project_type", [])
        assert _missing_required(prof.raw, requires) == [], (
            f"{name} 被 mcu_debug_crash requires 拒绝"
        )


def test_qt_requires_accepts_d8013_v2():
    path = TEMPLATES / "d8013-qmake.yaml"
    prof = load_profile(path)
    requires = workflow_engine.workflow_requires("qt_debug_crash")
    assert workflow_engine.select_workflow(prof.type, "debug_crash") == "qt_debug_crash"
    assert _missing_required(prof.raw, requires) == []


# ---------- 5. start_workflow 集成：v2 IAR 能创建任务 ----------

def test_start_workflow_accepts_v2_iar_profile(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    state.init_db(db)
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: True)

    prof_path = TEMPLATES / "d500-iar-v2.yaml"
    r = runner.start_workflow(
        str(db), "mcu_debug_crash", "d500", params={"profile": str(prof_path)},
    )
    assert r.ok, r.to_dict()
    task = state.get_task(str(db), r.data["task_id"])
    assert task.ok
    assert task.data["workflow_name"] == "mcu_debug_crash"


def test_auto_selects_mcu_for_v2_iar(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    state.init_db(db)
    monkeypatch.setattr("aiflow.daemon.is_daemon_running", lambda x: True)

    prof_path = TEMPLATES / "d500-iar-v2.yaml"
    r = runner.start_workflow(str(db), "auto", "d500", params={"profile": str(prof_path)})
    assert r.ok, r.to_dict()
    task = state.get_task(str(db), r.data["task_id"])
    assert task.data["workflow_name"] == "mcu_debug_crash"