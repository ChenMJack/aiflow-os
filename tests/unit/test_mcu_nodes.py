"""测试 MCU 链路专属节点。"""
from pathlib import Path
import pytest
from aiflow.core import state
from aiflow.nodes import mcu_nodes


@pytest.fixture
def db(tmp_path):
    p = tmp_path / ".aiflow" / "test.db"
    p.parent.mkdir(parents=True)
    state.init_db(p)
    return str(p)


def test_generate_no_symptom_no_hypothesis(db):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    delta = mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid, "params": {},
        "analyze": {},
    })
    assert delta["breakpoint_script"]["ok"] is False
    assert "symptom" in delta["breakpoint_script"]["reason"]


def test_generate_success_with_mock_llm(db, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    fake = {
        "ok": True,
        "script": "connect\nhalt\nregs\nexit",
        "explanation": "check PC at crash",
        "expected_observations": ["PC in HardFault"],
        "tokens_used": 88,
        "error": None,
    }
    monkeypatch.setattr(mcu_nodes.llm, "generate_jlink_script", lambda **kw: fake)

    delta = mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid,
        "params": {"symptom": "死机"},
        "analyze": {"hypothesis": "空指针"},
        "retrieved": {},
    })
    bps = delta["breakpoint_script"]
    assert bps["ok"] is True
    assert Path(bps["path"]).exists()
    assert Path(bps["path"]).read_text() == fake["script"]
    assert bps["tokens_used"] == 88


def test_generate_uses_retrieved_snippets(db, monkeypatch):
    """P2-10（AL）：retrieved['results'] 的代码片段必须传给 LLM。"""
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    captured: dict = {}

    def fake_generate(**kw):
        captured.update(kw)
        return {"ok": False, "script": "", "explanation": "",
                "expected_observations": [], "tokens_used": 0, "error": "stop"}

    monkeypatch.setattr(mcu_nodes.llm, "generate_jlink_script", fake_generate)
    mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid,
        "params": {"symptom": "死机"},
        "analyze": {"hypothesis": "空指针"},
        "retrieved": {
            "ok": True,
            "results": [
                {"file": "main.c", "line": 42,
                 "snippet": "# main.c:42\nvoid HardFault_Handler(void) {}"},
                {"file": "uart.c", "line": 7,
                 "snippet": "# uart.c:7\nUART_Init();"},
            ],
        },
    })

    snippets = captured.get("code_snippets", "")
    assert "HardFault_Handler" in snippets
    assert "UART_Init" in snippets


def test_generate_llm_failure(db, monkeypatch):
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    fake = {"ok": False, "script": "", "explanation": "",
            "expected_observations": [], "tokens_used": 0, "error": "API down"}
    monkeypatch.setattr(mcu_nodes.llm, "generate_jlink_script", lambda **kw: fake)

    delta = mcu_nodes.node_generate_breakpoint_script({
        "db_path": db, "task_id": tid, "params": {"symptom": "x"},
        "analyze": {}, "retrieved": {},
    })
    assert delta["breakpoint_script"]["ok"] is False
    assert "API down" in delta["breakpoint_script"]["reason"]


def test_user_execute_skips_when_gate_answered():
    delta = mcu_nodes.node_user_execute_script({
        "gates": {"g-jlink-exec": {"value": "accept"}},
    })
    assert delta == {}


def test_user_execute_skipped_when_no_script():
    delta = mcu_nodes.node_user_execute_script({
        "gates": {},
        "breakpoint_script": {"ok": False, "reason": "llm failed"},
    })
    assert delta["user_execute_script"]["skipped"] is True


def test_user_execute_returns_gate(db):
    delta = mcu_nodes.node_user_execute_script({
        "gates": {},
        "breakpoint_script": {
            "ok": True,
            "script": "connect\nhalt\nexit",
            "path": "/tmp/x.jlink",
            "expected_observations": ["PC in HardFault", "LR=0xFFFFFFFF"],
        },
    })
    g = delta["_gate"]
    assert g["gate_id"] == "g-jlink-exec"
    assert "connect" in g["question"]["text"]
    assert "PC in HardFault" in g["question"]["text"]
    assert "artifact_ref" in g["question"]
