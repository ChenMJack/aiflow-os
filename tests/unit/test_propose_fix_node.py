"""propose_fix 节点测试：mock llm，验证成功写 patch/artifact/token、失败抛异常、无 profile skipped。"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from aiflow.core import state
from aiflow.nodes import qt_debug_nodes as qn


def _profile(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    af = root / ".aiflow"
    af.mkdir()
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "linux-generic-cmake", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
    }
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return str(pp)


def _db(tmp_path):
    p = tmp_path / "proj" / ".aiflow" / "aiflow.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    state.init_db(str(p))
    tid = state.create_task(str(p), "qt_debug_crash", "p").data["task_id"]
    return str(p), tid


VALID_PATCH = "--- a/app/main.c\n+++ b/app/main.c\n@@ -1 +1 @@\n-a\n+b\n"


def test_propose_fix_no_profile_skipped():
    out = qn.node_propose_fix({"params": {}})
    assert out["propose_fix"]["skipped"] is True


def test_propose_fix_success_writes_patch_and_token(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "symptom": "闪退"},
        "analyze": {"hypothesis": "null deref"},
        "retrieved": {"ok": True, "results": [{"file": "a.c", "line": 1, "snippet": "x"}]},
    }
    fake = {"ok": True, "model": "deepseek-flash", "patch": VALID_PATCH,
            "tokens_used": 250, "raw": "…", "error": None}
    with patch.object(qn.llm, "propose_fix", return_value=fake):
        out = qn.node_propose_fix(st)

    assert out["patch"] == VALID_PATCH
    assert out["propose_fix"]["ok"] is True
    assert out["propose_fix"]["tokens_used"] == 250
    assert out["propose_fix"]["artifact"] is not None
    assert Path(out["propose_fix"]["artifact"]).exists()
    # token 已记账
    assert state.get_task(db, tid).data["token_used"] == 250


def test_propose_fix_ds_failure_raises(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "symptom": "x"},
          "analyze": {}, "retrieved": {}}
    fake = {"ok": False, "model": None, "patch": "", "tokens_used": 0,
            "raw": "", "error": "API down"}
    with patch.object(qn.llm, "propose_fix", return_value=fake):
        with pytest.raises(RuntimeError, match="propose_fix failed"):
            qn.node_propose_fix(st)


def test_propose_fix_empty_patch_raises(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "symptom": "x"},
          "analyze": {}, "retrieved": {}}
    fake = {"ok": True, "model": "m", "patch": "", "tokens_used": 10,
            "raw": "", "error": None}
    with patch.object(qn.llm, "propose_fix", return_value=fake):
        with pytest.raises(RuntimeError, match="empty patch"):
            qn.node_propose_fix(st)


def test_propose_fix_zero_tokens_no_update(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {"db_path": db, "task_id": tid, "params": {"profile": pp, "symptom": "x"},
          "analyze": {}, "retrieved": {}}
    fake = {"ok": True, "model": "m", "patch": VALID_PATCH, "tokens_used": 0,
            "raw": "", "error": None}
    with patch.object(qn.llm, "propose_fix", return_value=fake):
        out = qn.node_propose_fix(st)
    assert out["patch"] == VALID_PATCH
    assert state.get_task(db, tid).data["token_used"] == 0


def test_propose_fix_merges_located_when_retrieved_fails(tmp_path):
    """中文 symptom 首轮 retrieved 失败时，locate 的二次检索结果必须被用上（端到端发现）。"""
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "symptom": "空指针崩溃"},
        "analyze": {"hypothesis": "null deref", "llm_causes": ["null deref"]},
        "retrieved": {"ok": False, "reason": "no usable tokens"},
        "located": {"ok": True, "results": [{"file": "main.cpp", "line": 7, "snippet": "int *p = nullptr;"}]},
    }
    captured = {}

    def fake_propose(symptom, hypothesis, snippets, redact_config=None):
        captured["snippets"] = snippets
        return {"ok": True, "model": "m", "patch": VALID_PATCH,
                "tokens_used": 1, "raw": "", "error": None}

    with patch.object(qn.llm, "propose_fix", side_effect=fake_propose):
        out = qn.node_propose_fix(st)
    assert out["propose_fix"]["ok"] is True
    assert captured["snippets"] == [{"file": "main.cpp", "line": 7, "snippet": "int *p = nullptr;"}]


def test_propose_fix_dedupes_retrieved_and_located(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    same = {"file": "a.c", "line": 10, "snippet": "s"}
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "symptom": "x"},
        "analyze": {},
        "retrieved": {"ok": True, "results": [same, {"file": "b.c", "line": 1, "snippet": "t"}]},
        "located": {"ok": True, "results": [same, {"file": "c.c", "line": 2, "snippet": "u"}]},
    }
    captured = {}

    def fake_propose(symptom, hypothesis, snippets, redact_config=None):
        captured["snippets"] = snippets
        return {"ok": True, "model": "m", "patch": VALID_PATCH,
                "tokens_used": 1, "raw": "", "error": None}

    with patch.object(qn.llm, "propose_fix", side_effect=fake_propose):
        qn.node_propose_fix(st)
    # a.c:10 只出现一次，共 3 条
    assert len(captured["snippets"]) == 3
    files = sorted(s["file"] for s in captured["snippets"])
    assert files == ["a.c", "b.c", "c.c"]


def test_propose_fix_passes_snippets_and_hypothesis(tmp_path):
    pp = _profile(tmp_path)
    db, tid = _db(tmp_path)
    st = {
        "db_path": db, "task_id": tid,
        "params": {"profile": pp, "symptom": "闪退"},
        "analyze": {"hypothesis": "H1"},
        "retrieved": {"ok": True, "results": [{"file": "a.c", "line": 9, "snippet": "S"}]},
    }
    captured = {}

    def fake_propose(symptom, hypothesis, snippets, redact_config=None):
        captured.update(symptom=symptom, hypothesis=hypothesis, snippets=snippets)
        return {"ok": True, "model": "m", "patch": VALID_PATCH,
                "tokens_used": 1, "raw": "", "error": None}

    with patch.object(qn.llm, "propose_fix", side_effect=fake_propose):
        qn.node_propose_fix(st)
    assert captured["symptom"] == "闪退"
    assert captured["hypothesis"] == "H1"
    assert captured["snippets"] == [{"file": "a.c", "line": 9, "snippet": "S"}]
