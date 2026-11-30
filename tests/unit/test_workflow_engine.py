"""workflow_engine 单测：注册、YAML 校验、解析、选链、discover 静默。"""
from __future__ import annotations

import yaml

import pytest

from aiflow.core import workflow_engine as we


def _write_wf(tmp_path, data: dict, name: str = "wf.yaml"):
    p = tmp_path / name
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return p


def _valid(name="demo", nodes=None):
    return {
        "version": 1,
        "name": name,
        "nodes": nodes or ["n_a", "n_b"],
    }


# ---------- 注册 ----------

def test_register_node_and_list():
    @we.register_node("unit_n_x")
    def _fn(state):
        return {}

    assert "unit_n_x" in we.list_registered_nodes()
    assert we._NODES["unit_n_x"] is _fn


def test_register_node_overwrites():
    @we.register_node("unit_n_dup")
    def _f1(state):
        return {"a": 1}

    @we.register_node("unit_n_dup")
    def _f2(state):
        return {"a": 2}

    assert we._NODES["unit_n_dup"] is _f2


# ---------- YAML 校验 ----------

def test_load_yaml_missing(tmp_path):
    with pytest.raises(we.WorkflowError, match="not found"):
        we.load_workflow_yaml("nope", search_dir=tmp_path)


def test_load_yaml_bad_version(tmp_path):
    _write_wf(tmp_path, {"version": 2, "name": "x", "nodes": ["a"]})
    with pytest.raises(we.WorkflowError, match="unsupported workflow version"):
        we.load_workflow_yaml("wf", search_dir=tmp_path)


def test_load_yaml_missing_name(tmp_path):
    _write_wf(tmp_path, {"version": 1, "nodes": ["a"]})
    with pytest.raises(we.WorkflowError, match="workflow.name missing"):
        we.load_workflow_yaml("wf", search_dir=tmp_path)


def test_load_yaml_empty_nodes(tmp_path):
    _write_wf(tmp_path, {"version": 1, "name": "x", "nodes": []})
    with pytest.raises(we.WorkflowError, match="non-empty list"):
        we.load_workflow_yaml("wf", search_dir=tmp_path)


def test_load_yaml_non_string_node(tmp_path):
    _write_wf(tmp_path, {"version": 1, "name": "x", "nodes": [{"bad": 1}]})
    with pytest.raises(we.WorkflowError, match="must be strings"):
        we.load_workflow_yaml("wf", search_dir=tmp_path)


# ---------- get_workflow ----------

def test_get_workflow_missing_returns_none(tmp_path):
    assert we.get_workflow("nope", search_dir=tmp_path) is None


def test_get_workflow_unregistered_node_raises(tmp_path):
    _write_wf(tmp_path, _valid(nodes=["definitely_not_registered_zzz"]))
    with pytest.raises(we.WorkflowError) as ei:
        we.get_workflow("wf", search_dir=tmp_path)
    assert "definitely_not_registered_zzz" in str(ei.value)


def test_get_workflow_resolves_in_order(tmp_path):
    @we.register_node("unit_ord_1")
    def _n1(state):
        return {}

    @we.register_node("unit_ord_2")
    def _n2(state):
        return {}

    _write_wf(tmp_path, _valid(nodes=["unit_ord_1", "unit_ord_2"]))
    wf = we.get_workflow("wf", search_dir=tmp_path)
    assert wf is not None
    assert [n for n, _fn in wf] == ["unit_ord_1", "unit_ord_2"]
    assert wf[0][1] is _n1
    assert wf[1][1] is _n2


# ---------- select_workflow ----------

@pytest.mark.parametrize("ptype,intent,expected", [
    ("linux-arm", "debug_crash", "qt_debug_crash"),
    ("qt-cmake", "debug_crash", "qt_debug_crash"),
    ("c-qmake", "debug_crash", "c_qmake_debug_crash"),
    ("mcu-keil", "debug_crash", "mcu_debug_crash"),
    ("mcu-gcc", "debug_crash", "mcu_debug_crash"),
    ("anything", "git_merge", "git_merge"),
    ("linux-arm", "unknown_intent", None),
    ("weird-type", "debug_crash", None),
])
def test_select_workflow(ptype, intent, expected):
    assert we.select_workflow(ptype, intent) == expected


# ---------- discover_nodes ----------

def test_discover_nodes_silent_when_package_absent():
    # 切片 4 时 aiflow.nodes 还不存在，discover 必须静默不抛
    we.discover_nodes()


# ---------- requires ----------

def test_workflow_requires(tmp_path):
    data = _valid(nodes=["x"])
    data["requires"] = {"profile_fields": ["deploy.host"]}
    _write_wf(tmp_path, data)
    req = we.workflow_requires("wf", search_dir=tmp_path)
    assert req == {"profile_fields": ["deploy.host"]}


def test_workflow_requires_absent_returns_empty(tmp_path):
    _write_wf(tmp_path, _valid(nodes=["x"]))
    assert we.workflow_requires("wf", search_dir=tmp_path) == {}
