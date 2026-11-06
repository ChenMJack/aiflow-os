"""locate 节点测试：有 causes 二次检索、无 causes skipped、检索失败不阻塞、无 profile skipped。"""
from __future__ import annotations

from unittest.mock import patch

from aiflow.core.result import make_failure, make_success
from aiflow.nodes import qt_debug_nodes as qn


def _state(**extra):
    st = {"params": {"profile": "/tmp/p.yaml"}}
    st.update(extra)
    return st


def test_locate_no_profile_skipped():
    out = qn.node_locate({"params": {}})
    assert out["located"]["skipped"] is True
    assert "no profile" in out["located"]["reason"]


def test_locate_no_causes_skipped():
    out = qn.node_locate(_state(analyze={"hypothesis": "H", "llm_causes": []}))
    assert out["located"]["skipped"] is True
    assert "no llm_causes" in out["located"]["reason"]


def test_locate_missing_analyze_skipped():
    out = qn.node_locate(_state())
    assert out["located"]["skipped"] is True


def test_locate_queries_with_causes():
    fake = make_success("retrieve_context", data={
        "count": 2,
        "results": [
            {"file": "a.c", "line": 10, "snippet": "s1"},
            {"file": "b.c", "line": 20, "snippet": "s2"},
        ],
    })
    captured = {}

    def fake_retrieve(profile, query, top_k=10):
        captured["profile"] = profile
        captured["query"] = query
        captured["top_k"] = top_k
        return fake

    st = _state(analyze={"llm_causes": ["null deref", "missing init"]})
    with patch.object(qn, "_retrieve_tool", side_effect=fake_retrieve):
        out = qn.node_locate(st)

    loc = out["located"]
    assert loc["ok"] is True
    assert loc["count"] == 2
    assert len(loc["results"]) == 2
    # causes 用空格拼接成 query
    assert captured["query"] == "null deref missing init"
    assert captured["top_k"] == 5


def test_locate_retrieve_failure_not_blocking():
    fake = make_failure("retrieve_context", errors=[{"type": "env", "message": "no usable tokens"}])
    with patch.object(qn, "_retrieve_tool", return_value=fake):
        out = qn.node_locate(_state(analyze={"llm_causes": ["空指针"]}))
    loc = out["located"]
    # 失败但不抛异常、不阻塞流程
    assert loc["ok"] is False
    assert "skipped" not in loc or loc.get("skipped") is not True
    assert loc["query"] == "空指针"


def test_locate_filters_empty_causes():
    fake = make_success("retrieve_context", data={"count": 0, "results": []})
    captured = {}

    def fake_retrieve(profile, query, top_k=10):
        captured["query"] = query
        return fake

    st = _state(analyze={"llm_causes": ["", "real cause", None]})
    with patch.object(qn, "_retrieve_tool", side_effect=fake_retrieve):
        qn.node_locate(st)
    assert captured["query"] == "real cause"
