"""阶段 5 CLI 观测命令：list / show / task-logs / stats / clean。"""
import time
from pathlib import Path

import pytest

from aiflow import cli
from aiflow.core import state


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


@pytest.fixture
def task_ids(db):
    ids = []
    for i in range(3):
        tid = state.create_task(db, "debug_crash", "proj", {"i": i}).data["task_id"]
        ids.append(tid)
        time.sleep(0.01)
    state.update_task(db, ids[0], status="succeeded", finished=True, token_used_delta=100)
    state.update_task(db, ids[1], status="failed", finished=True, token_used_delta=50)
    # ids[2] 保持 created
    return ids


def test_list_shows_tasks(db, task_ids, capsys):
    rc = cli.main(["list", "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert "task_id" in out
    assert "debug_crash" not in out  # list 不显示 workflow，只显示 status/project/current_node
    assert "proj" in out
    for tid in task_ids:
        assert tid in out


def test_list_filter_by_status(db, task_ids, capsys):
    rc = cli.main(["list", "--db", db, "--status", "succeeded"])
    assert rc == 0
    out = capsys.readouterr().out
    assert task_ids[0] in out
    assert task_ids[1] not in out
    assert task_ids[2] not in out


def test_list_empty(db, capsys):
    rc = cli.main(["list", "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert "(no tasks" in out


def test_show_prints_markdown(db, task_ids, capsys):
    rc = cli.main(["show", task_ids[0], "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert f"# Task Summary: {task_ids[0]}" in out
    assert "**succeeded**" in out


def test_show_missing_task(db, capsys):
    rc = cli.main(["show", "NOPE", "--db", db])
    assert rc != 0


def test_task_logs_no_artifacts(db, task_ids, capsys):
    rc = cli.main(["task-logs", task_ids[0], "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert "(no artifacts" in out


def test_task_logs_with_artifacts(db, task_ids, tmp_path, capsys):
    f = tmp_path / "x.log"
    f.write_text("line 1\nline 2\n")
    state.write_artifact(db, task_ids[0], node="collect", type="runtime_log",
                         path=str(f), size_bytes=len(f.read_bytes()))
    rc = cli.main(["task-logs", task_ids[0], "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert "runtime_log" in out
    assert "line 1" in out
    assert "line 2" in out


def test_stats_aggregates(db, task_ids, capsys):
    rc = cli.main(["stats", "--db", db])
    assert rc == 0
    out = capsys.readouterr().out
    assert "total tasks:   3" in out
    assert "total tokens:  150" in out
    assert "50.0%" in out  # 1 succeeded of 2 finished


def test_stats_json(db, task_ids, capsys):
    rc = cli.main(["stats", "--db", db, "--json"])
    assert rc == 0
    import json as _json
    obj = _json.loads(capsys.readouterr().out)
    assert obj["total_tasks"] == 3
    assert obj["total_tokens"] == 150
    assert obj["by_status"]["succeeded"] == 1
    assert obj["by_status"]["failed"] == 1
    assert obj["by_status"]["created"] == 1


def test_clean_dry_run(db, tmp_path, capsys):
    """老的 artifact 默认 dry-run 不删。"""
    from datetime import datetime, timedelta, timezone
    import sqlite3

    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    f = tmp_path / "old.log"
    f.write_text("old")
    state.write_artifact(db, tid, node="n", type="runtime_log",
                         path=str(f), size_bytes=3)
    # 手工把 created_at 改到 100 天前
    old_ts = (datetime.now(timezone.utc) - timedelta(days=100)).isoformat(timespec="seconds")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE artifacts SET created_at = ?", (old_ts,))
    conn.commit()
    conn.close()

    rc = cli.main(["clean", "--db", db, "--artifacts-days", "90"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "would remove 1 artifact" in out
    assert "dry-run" in out
    assert f.exists()  # 未删


def test_clean_yes_deletes(db, tmp_path, capsys):
    from datetime import datetime, timedelta, timezone
    import sqlite3

    tid = state.create_task(db, "debug_crash", "p").data["task_id"]
    f = tmp_path / "old.log"
    f.write_text("old")
    state.write_artifact(db, tid, node="n", type="runtime_log",
                         path=str(f), size_bytes=3)
    old_ts = (datetime.now(timezone.utc) - timedelta(days=100)).isoformat(timespec="seconds")
    conn = sqlite3.connect(db)
    conn.execute("UPDATE artifacts SET created_at = ?", (old_ts,))
    conn.commit()
    conn.close()

    rc = cli.main(["clean", "--db", db, "--artifacts-days", "90", "--yes"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "deleted 1 file" in out
    assert not f.exists()
    # DB 也清空了
    assert state.list_artifacts(db, tid).data["count"] == 0
