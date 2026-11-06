"""测试 collect_physical 物理证据采集节点。"""
import json
from pathlib import Path
import pytest
from aiflow.core import state
from aiflow.nodes import physical_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "test.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


def test_no_answer_returns_gate(db):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {}, "analyze": {"hypothesis": "空指针"},
    })
    g = delta["_gate"]
    assert g["gate_id"] == "g-physical"
    assert "空指针" in g["question"]["text"]
    assert any(o["value"] == "skip" for o in g["options"])


def test_skip_answer(db):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {"g-physical": {"value": "skip"}},
    })
    assert delta["collect_physical"]["skipped"] is True


def test_accept_without_image_path(db):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {"g-physical": {"value": "accept"}},
    })
    assert delta["collect_physical"]["skipped"] is True
    assert "image_path" in delta["collect_physical"]["reason"]


def test_accept_success(db, tmp_path, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    img = tmp_path / "fake.png"
    img.write_bytes(b"fake png bytes")

    fake = {
        "ok": True,
        "observation": "波形平直",
        "interpretation": "电源未上电",
        "evidence_quality": "conclusive",
        "next_steps": ["检查电源", "量 VCC"],
        "tokens_used": 120,
        "raw": "{}",
        "error": None,
    }
    monkeypatch.setattr(physical_nodes, "analyze_image", lambda *a, **kw: fake)

    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {"g-physical": {
            "value": "accept",
            "image_path": str(img),
            "question": "波形正常吗？",
        }},
        "analyze": {"hypothesis": "电源问题"},
    })
    cp = delta["collect_physical"]
    assert cp["ok"] is True
    assert cp["evidence_quality"] == "conclusive"
    assert cp["tokens_used"] == 120
    assert Path(cp["artifact"]).exists()

    # artifact 内容可读且结构正确
    data = json.loads(Path(cp["artifact"]).read_text(encoding="utf-8"))
    assert data["image_path"] == str(img)
    assert data["observation"] == "波形平直"


def test_llm_failure(db, tmp_path, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    img = tmp_path / "fake.png"
    img.write_bytes(b"x")

    fake = {"ok": False, "error": "API down", "tokens_used": 0}
    monkeypatch.setattr(physical_nodes, "analyze_image", lambda *a, **kw: fake)

    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {"g-physical": {
            "value": "accept", "image_path": str(img),
        }},
    })
    assert delta["collect_physical"]["ok"] is False
    assert "API down" in delta["collect_physical"]["error"]


# ---------- Qt 链前置检查：verify 状态决定是否触发物理证据 ----------

def test_qt_verify_passed_skips_physical(db):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {},
        "verify": {"ok": True},
    })
    cp = delta["collect_physical"]
    assert cp["skipped"] is True
    assert "verify passed" in cp["reason"]


def test_qt_verify_skipped_skips_physical(db):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {},
        "verify": {"ok": True, "skipped": True},
    })
    assert delta["collect_physical"]["skipped"] is True


def test_qt_verify_failed_not_accepted_skips_physical(db):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {},
        "verify": {"ok": False, "accepted_by_human": False},
    })
    cp = delta["collect_physical"]
    assert cp["skipped"] is True
    assert "deferred" in cp["reason"]


def test_qt_verify_failed_accepted_triggers_gate(db):
    tid = state.create_task(db, "qt_debug_crash", "p").data["task_id"]
    delta = physical_nodes.node_collect_physical({
        "db_path": db, "task_id": tid,
        "gates": {},
        "verify": {"ok": False, "accepted_by_human": True},
        "analyze": {"hypothesis": "UI 渲染问题"},
    })
    g = delta["_gate"]
    assert g["gate_id"] == "g-physical"
    assert "UI 渲染问题" in g["question"]["text"]
