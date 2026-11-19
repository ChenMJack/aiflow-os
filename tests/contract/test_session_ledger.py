"""W5-2 契约：session ledger（工具输出字节 / 内部 LLM token / 重试）。

位置：tests/contract/test_session_ledger.py
契约：
  1) ledger 只写工具侧 data/workspaces/，不写项目目录；
  2) 记录 tool 事件（output_bytes/duration）、llm_tokens 事件、retry 事件；
  3) state.update_task(token_used_delta) 自动写 llm_tokens；
  4) `aiflow ledger --json` 可汇总。
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from aiflow.core import paths


def _ledger_mod():
    try:
        return importlib.import_module("aiflow.core.ledger")
    except ModuleNotFoundError:
        pytest.fail("aiflow.core.ledger 未实现（W5-2 待修）")


def test_record_and_summarize(tmp_path):
    ledger = _ledger_mod()
    workspace = tmp_path / "ws"
    ledger.record({"kind": "tool", "tool": "brief", "ok": True, "output_bytes": 120, "duration_ms": 5}, workspace=workspace)
    ledger.record({"kind": "tool", "tool": "build", "ok": False, "output_bytes": 80, "duration_ms": 7}, workspace=workspace)
    ledger.record({"kind": "llm_tokens", "task_id": "t1", "llm_tokens": 42}, workspace=workspace)
    ledger.record({"kind": "retry", "task_id": "t1", "retry_key": "propose_fix:build", "retries": 2}, workspace=workspace)

    summary = ledger.summarize(ledger.ledger_path_for_workspace(workspace))
    assert summary["tool_calls"] == 2
    assert summary["output_bytes"] == 200
    assert summary["llm_tokens"] == 42
    assert summary["retries"] == 2
    assert summary["by_tool"] == {"brief": 1, "build": 1}
    assert summary["malformed"] == 0


def test_update_task_writes_llm_tokens_to_ledger(tmp_path):
    from aiflow.core import state

    db = tmp_path / "aiflow.db"
    state.init_db(db)
    created = state.create_task(str(db), "mcu_debug_crash", "p")
    assert created.ok
    task_id = created.data["task_id"]

    r = state.update_task(str(db), task_id, token_used_delta=17)
    assert r.ok

    ledger = _ledger_mod()
    summary = ledger.summarize(ledger.ledger_path_for_db(str(db)))
    assert summary["llm_tokens"] == 17


def test_record_tool_never_writes_project_dir(tmp_path):
    ledger = _ledger_mod()
    project = tmp_path / "proj"
    project.mkdir()
    (project / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
    before = sorted(p.relative_to(project).as_posix() for p in project.rglob("*"))

    ledger.record_tool(
        "brief", {"ok": True}, started_at=None, project_dir=str(project),
    )

    after = sorted(p.relative_to(project).as_posix() for p in project.rglob("*"))
    assert after == before
    assert not (project / "ledger.jsonl").exists()
    assert paths.WORKSPACES_DIR.exists()


def test_cli_ledger_json(tmp_path, capsys):
    import aiflow.cli as cli_mod

    parser = cli_mod._build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd")
    if "ledger" not in (sub.choices or {}):
        pytest.fail("CLI ledger 子命令未实现（W5-2 待修）")

    ledger = _ledger_mod()
    db = tmp_path / "aiflow.db"
    workspace = db.parent
    ledger.record({"kind": "tool", "tool": "brief", "ok": True, "output_bytes": 10}, workspace=workspace)

    rc = cli_mod.main(["ledger", "--db", str(db), "--json"])
    out = capsys.readouterr().out
    assert rc == 0
    payload = json.loads(out)
    assert payload["tool_calls"] == 1
    assert payload["output_bytes"] == 10