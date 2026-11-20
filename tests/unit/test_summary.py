"""summary.py 单测：结构完整性 + 两种 workflow 定制段。"""
import pytest

from aiflow.core import state, summary


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


def test_generate_missing_task_returns_none(db):
    assert summary.generate_summary(db, "NOPE") is None


def test_generate_basic_structure(db):
    tid = state.create_task(db, "debug_crash", "myproj", {"x": 1}).data["task_id"]
    state.update_task(db, tid, status="succeeded", finished=True)
    text = summary.generate_summary(db, tid)
    assert text is not None
    assert f"# Task Summary: {tid}" in text
    assert "## Task" in text
    assert "## Decisions" in text
    assert "## Artifacts" in text
    assert "## State Summary" in text
    assert "**succeeded**" in text


def test_decisions_section(db):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    state.record_decision(
        db, tid, "g1", "review_diff",
        {"text": "ok?"}, {"value": "accept"}, scope="project",
    )
    state.update_task(db, tid, status="succeeded", finished=True)
    text = summary.generate_summary(db, tid)
    assert "**g1** (review_diff)" in text
    assert "accept" in text


def test_artifacts_section(db, tmp_path):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    fake = tmp_path / "x.log"
    fake.write_text("hi")
    state.write_artifact(db, tid, node="collect", type="runtime_log",
                         path=str(fake), size_bytes=2)
    state.update_task(db, tid, status="succeeded", finished=True)
    text = summary.generate_summary(db, tid)
    assert "runtime_log" in text
    assert str(fake) in text


def test_debug_crash_state_section(db):
    # P2-2：渲染器由 workflow YAML 的 summary 声明，使用真实 workflow 名。
    tid = state.create_task(db, "mcu_debug_crash", "p").data["task_id"]
    state.update_task(db, tid, state={
        "collect": {"service": "ssh", "line_count": 42, "log_path": "/tmp/x"},
        "analyze": {"rule_hits": 3, "pattern_types": ["segfault"],
                    "llm_ok": True, "tokens_used": 200, "hypothesis": "null ptr"},
    }, status="succeeded", finished=True)
    text = summary.generate_summary(db, tid)
    assert "日志行数: 42" in text
    assert "规则命中: 3" in text
    assert "segfault" in text
    assert "null ptr" in text


def test_git_merge_state_section(db):
    tid = state.create_task(db, "git_merge", "p").data["task_id"]
    state.update_task(db, tid, state={
        "preflight": {"count": 2},
        "conflicts": {"count": 1, "files": ["a.c"]},
        "applied": {"count": 1, "strategy": "ours"},
        "verify": {"ok": True},
        "push": {"ok": False, "error": "protected branch", "branch": "master"},
    }, status="succeeded", finished=True)
    text = summary.generate_summary(db, tid)
    assert "冲突文件数: 1" in text
    assert "a.c" in text
    assert "处理策略: ours" in text
    assert "冲突已清空: 是" in text
    assert "Push: 失败" in text
    assert "protected branch" in text


def test_write_summary_artifact(db, tmp_path):
    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    state.update_task(db, tid, status="succeeded", finished=True)
    result = summary.write_summary_artifact(db, tid)
    assert result is not None
    p = __import__("pathlib").Path(result["path"])
    assert p.exists()
    assert p.name == "summary.md"
    assert result["bytes"] > 0

    arts = state.list_artifacts(db, tid).data["artifacts"]
    summary_arts = [a for a in arts if a["type"] == "summary" and a["node"] == "summary"]
    assert len(summary_arts) == 1
