"""review_diff gate 测试：有 patch 展示 diff、无 patch 提示、截断、artifact_ref。"""
from __future__ import annotations

from aiflow.nodes.qt_debug_nodes import node_review_diff


def _base_state(**extra):
    st = {
        "analyze": {"hypothesis": "H", "tokens_used": 100},
        "retrieved": {"count": 3},
        "not_implemented_steps": ["locate"],
        "gates": {},
    }
    st.update(extra)
    return st


def test_review_diff_no_patch_shows_notice():
    out = node_review_diff(_base_state())
    g = out["_gate"]
    assert g["gate_id"] == "g-review-diff"
    assert "无 patch" in g["question"]["text"]
    assert "H" in g["question"]["text"]
    assert "locate" in g["question"]["text"]


def test_review_diff_with_patch_shows_diff():
    patch = "--- a/x.c\n+++ b/x.c\n@@ -1 +1 @@\n-a\n+b\n"
    st = _base_state(patch=patch, propose_fix={"artifact": "/tmp/proposed.patch"})
    out = node_review_diff(st)
    g = out["_gate"]
    assert "待审 patch" in g["question"]["text"]
    assert "+++ b/x.c" in g["question"]["text"]
    assert g["question"]["artifact_ref"] == "/tmp/proposed.patch"
    assert "patch_chars=" in g["question"]["context_summary"]


def test_review_diff_long_patch_truncated():
    patch = "--- a/x.c\n+++ b/x.c\n" + ("+ " + "x" * 100 + "\n") * 50
    st = _base_state(patch=patch, propose_fix={"artifact": "/tmp/p.patch"})
    text = node_review_diff(st)["_gate"]["question"]["text"]
    assert "truncated" in text
    assert len(text) < len(patch)


def test_review_diff_artifact_falls_back_to_analyze():
    st = _base_state(analyze={"hypothesis": "H", "artifact_ref": "/tmp/analysis.json"})
    g = node_review_diff(st)["_gate"]
    assert g["question"]["artifact_ref"] == "/tmp/analysis.json"


def test_review_diff_already_answered_returns_empty():
    st = _base_state(gates={"g-review-diff": {"value": "accept"}})
    assert node_review_diff(st) == {}
