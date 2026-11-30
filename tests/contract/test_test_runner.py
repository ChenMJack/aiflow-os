"""P4-3 契约：tester test-script 沙箱 runner。

位置：tests/contract/test_test_runner.py
契约：
  1) 只在 vault/data//tmp/aiflow-* 执行脚本；公司路径拒绝；
  2) sandbox + RLIMIT_CORE=0；超时杀进程组；
  3) 归一化 passed/failed/skipped → pass/fail/skip，summary 重算；
  4) test-run.json 只写 allowed roots；字段符合 schema；
  5) 脚本无 JSON 结果时不伪造 pass。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

from aiflow.tools.test_runner import _command_for, normalize_test_run, run_test_script

TASK = "T-20261128-201"


def _handoff(tmp_path: Path) -> Path:
    path = tmp_path / "vault" / "projects" / "proj" / "handoffs" / TASK
    path.mkdir(parents=True)
    return path


def _script(handoff: Path, body: str, name: str = "test-script.py") -> Path:
    path = handoff / name
    path.write_text(body, encoding="utf-8")
    return path


def _run(script: Path, tmp_path: Path, **kwargs):
    return run_test_script(
        script,
        vault_root=tmp_path / "vault",
        data_root=tmp_path / "data",
        **kwargs,
    )


def _emit(cases: list[dict], exit_code: int = 0) -> str:
    summary = {
        "total": len(cases),
        "passed": sum(1 for c in cases if c["status"] in ("pass", "passed")),
        "failed": sum(1 for c in cases if c["status"] in ("fail", "failed")),
        "skipped": sum(1 for c in cases if c["status"] in ("skip", "skipped")),
    }
    return (
        "import json, sys\n"
        "try:\n"
        "    import resource\n"
        "    core = str(resource.getrlimit(resource.RLIMIT_CORE))\n"
        "except ImportError:\n"
        "    core = 'unsupported'\n"
        f"cases = {cases!r}\n"
        "for c in cases:\n"
        "    if c['id'] == 'core':\n"
        "        c['evidence'] = [core]\n"
        f"print(json.dumps({{'cases': cases, 'summary': {summary!r}}}))\n"
        f"sys.exit({exit_code})\n"
    )


def test_normalizes_statuses_and_recomputes_summary(tmp_path):
    handoff = _handoff(tmp_path)
    cases = [
        {"id": "a", "status": "passed", "evidence": ["ok"]},
        {"id": "b", "status": "failed", "evidence": ["bad"]},
        {"id": "c", "status": "skipped"},
        {"id": "core", "status": "passed", "evidence": []},
    ]
    script = _script(handoff, _emit(cases, exit_code=1))

    result = _run(script, tmp_path)

    assert result.ok, result.to_dict()
    test_run = result.data["test_run"]
    assert [c["status"] for c in test_run["cases"]] == ["pass", "fail", "skip", "pass"]
    assert test_run["summary"] == {"total": 4, "passed": 2, "failed": 1, "skipped": 1}
    assert test_run["task_id"] == TASK
    assert test_run["plan"] == "test-plan.md"
    assert result.data["exit_code"] == 1
    assert result.data["timed_out"] is False
    assert Path(result.data["stdout_log"]).is_file()
    assert Path(result.data["stderr_log"]).is_file()
    core_evidence = str(test_run["cases"][3]["evidence"])
    if os.name == "posix":
        assert "(0, 0)" in core_evidence
    else:
        assert "unsupported" in core_evidence


def test_out_writes_valid_test_run(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, _emit([{"id": "a", "status": "passed", "evidence": ["ok"]}]))
    out = handoff / "test-run.json"

    result = _run(script, tmp_path, out=out)

    assert result.ok, result.to_dict()
    assert result.data["test_run_path"] == str(out)
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written == result.data["test_run"]
    assert set(written) == {"version", "task_id", "plan", "cases", "summary"}


def test_out_outside_allowed_roots_refused(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, _emit([{"id": "a", "status": "passed", "evidence": ["ok"]}]))
    out = tmp_path / "company" / "test-run.json"
    out.parent.mkdir()

    result = _run(script, tmp_path, out=out)

    assert not result.ok
    assert "refusing to write" in result.errors[0].message
    assert not out.exists()


def test_script_outside_allowed_roots_refused(tmp_path):
    company = tmp_path / "company"
    company.mkdir()
    script = company / "test-script.py"
    script.write_text("print('x')\n", encoding="utf-8")

    result = _run(script, tmp_path)

    assert not result.ok
    assert "must live under" in result.errors[0].message


def test_unsupported_script_type(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, "not a script\n", name="test-script.txt")

    result = _run(script, tmp_path)

    assert not result.ok
    assert "unsupported test script type" in result.errors[0].message


def test_timeout_kills_and_reports(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, "import time\ntime.sleep(5)\n")

    result = _run(script, tmp_path, timeout=0.5)

    assert result.ok, result.to_dict()
    assert result.data["timed_out"] is True
    assert result.data["exit_code"] == 124
    assert result.data["test_run"] is None
    assert any("timed out" in w for w in result.warnings)


def test_no_json_result_does_not_fake_pass(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, "print('hello')\n")

    result = _run(script, tmp_path)

    assert result.ok
    assert result.data["exit_code"] == 0
    assert result.data["test_run"] is None
    assert result.warnings


def test_script_can_write_test_run_in_sandbox_cwd(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(
        handoff,
        "import json\n"
        "open('test-run.json','w').write(json.dumps({"
        "'cases':[{'id':'a','status':'pass','evidence':['file']}],"
        "'summary':{'total':1,'passed':1,'failed':0,'skipped':0}}))\n",
    )

    result = _run(script, tmp_path)

    assert result.ok
    assert result.data["test_run"]["cases"][0]["evidence"] == ["file"]


def test_invalid_task_id_rejected(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, _emit([{"id": "a", "status": "pass", "evidence": []}]))

    result = _run(script, tmp_path, task_id="bad")

    assert not result.ok
    assert "invalid task id" in result.errors[0].message


def test_normalize_requires_cases_and_id():
    with pytest.raises(ValueError):
        normalize_test_run({"cases": []}, task_id=TASK, plan="p")
    with pytest.raises(ValueError):
        normalize_test_run({"cases": [{"status": "pass"}]}, task_id=TASK, plan="p")


def test_project_dir_untouched(tmp_path):
    handoff = _handoff(tmp_path)
    script = _script(handoff, _emit([{"id": "a", "status": "passed", "evidence": ["ok"]}]))
    before = {p.name: p.read_bytes() for p in handoff.iterdir() if p.is_file()}

    _run(script, tmp_path)

    after = {p.name: p.read_bytes() for p in handoff.iterdir() if p.is_file()}
    assert before == after


def test_cli_test_run_pass_and_fail(tmp_path, capsys):
    from aiflow.cli import main

    handoff = _handoff(tmp_path)
    good = _script(handoff, _emit([{"id": "a", "status": "passed", "evidence": ["ok"]}]), name="good.py")
    bad = _script(handoff, _emit([{"id": "a", "status": "failed", "evidence": ["bad"]}], exit_code=1), name="bad.py")

    rc = main([
        "test", "run", "--script", str(good),
        "--vault-root", str(tmp_path / "vault"), "--data-root", str(tmp_path / "data"),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["test_run"]["summary"]["failed"] == 0

    rc = main([
        "test", "run", "--script", str(bad),
        "--vault-root", str(tmp_path / "vault"), "--data-root", str(tmp_path / "data"),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 1 and payload["data"]["test_run"]["summary"]["failed"] == 1


def test_command_for_windows_and_posix_types(tmp_path):
    py = tmp_path / "t.py"
    py.write_text("", encoding="utf-8")
    assert _command_for(py, os_name="nt")[:2] == [sys.executable, "-I"]
    assert _command_for(py, os_name="posix")[:2] == [sys.executable, "-I"]

    for suffix in (".cmd", ".bat"):
        script = tmp_path / f"t{suffix}"
        script.write_text("", encoding="utf-8")
        assert _command_for(script, os_name="nt") == ["cmd", "/c", str(script)]

    exe = tmp_path / "t.exe"
    exe.write_text("", encoding="utf-8")
    assert _command_for(exe, os_name="nt") == [str(exe)]

    sh = tmp_path / "t.sh"
    sh.write_text("", encoding="utf-8")
    assert _command_for(sh, os_name="posix") == ["/bin/bash", str(sh)]
    with pytest.raises(ValueError, match="POSIX"):
        _command_for(sh, os_name="nt")

    txt = tmp_path / "t.txt"
    txt.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported"):
        _command_for(txt, os_name="nt")

    bare = tmp_path / "runme"
    bare.write_text("", encoding="utf-8")
    bare.chmod(0o755)
    assert _command_for(bare, os_name="posix") == [str(bare)]