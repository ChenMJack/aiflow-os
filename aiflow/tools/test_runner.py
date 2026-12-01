"""Tester test-script runner（Phase 4 P4-3）。

位置：aiflow/tools/test_runner.py
依赖：aiflow.core.paths、aiflow.core.write_policy、标准库。
被依赖：cli.py、tests。

边界：
- 只执行 vault/data//tmp/aiflow-* 下的脚本；拒绝公司项目路径。
- 在工具侧 sandbox 中运行（cwd、TMPDIR、日志），RLIMIT_CORE=0；超时杀进程组。
- 只写 `--out` 指定且位于 allowed roots 的 test-run.json；不写公司项目。
- 不是强沙箱：脚本仍可访问绝对路径；这是 best-effort 隔离（P4-3 v1）。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiflow.core.paths import DATA_DIR, TOOL_ROOT, default_vault_root
from aiflow.core.result import make_failure, make_success
from aiflow.core.write_policy import is_under, matches_glob, normalize_path

TOOL_NAME = "test"
TASK_ID_RE = re.compile(r"^T-[0-9A-Za-z-]+$")
_STATUS_MAP = {
    "pass": "pass",
    "passed": "pass",
    "ok": "pass",
    "fail": "fail",
    "failed": "fail",
    "error": "fail",
    "skip": "skip",
    "skipped": "skip",
}
_ALLOWED_GLOBS = ("/tmp/aiflow-*",)
_TAIL_LIMIT = 4000


def _failure(message: str, *, actions: list[str] | None = None, data: dict | None = None):
    return make_failure(
        TOOL_NAME,
        errors=[{"type": "env", "message": message}],
        next_actions=actions or [],
        data=data or {},
    )


def _vault_root(vault_root) -> Path:
    return Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()


def _data_root(data_root) -> Path:
    return Path(data_root).expanduser().resolve() if data_root else DATA_DIR


def _allowed(path: Path, *, vault: Path, data: Path) -> bool:
    return (
        is_under(path, vault)
        or is_under(path, data)
        or any(matches_glob(path, pattern) for pattern in _ALLOWED_GLOBS)
    )


def _derive_task_id(script: Path) -> str | None:
    parent = script.parent.name
    return parent if TASK_ID_RE.fullmatch(parent) else None


def _command_for(script: Path, *, os_name: str | None = None) -> list[str]:
    name = os_name or os.name
    suffix = script.suffix.lower()
    if suffix == ".py":
        return [sys.executable, "-I", str(script)]
    if name == "nt":
        if suffix in (".cmd", ".bat"):
            return ["cmd", "/c", str(script)]
        if suffix == ".exe":
            return [str(script)]
        if suffix == ".sh":
            raise ValueError(
                ".sh test scripts require POSIX bash; on Windows use .py/.cmd/.bat/.exe"
            )
        raise ValueError(
            f"unsupported test script type: {script.name} (use .py/.cmd/.bat/.exe on Windows)"
        )
    if suffix == ".sh":
        return ["/bin/bash", str(script)]
    if name == "posix" and os.access(script, os.X_OK):
        return [str(script)]
    raise ValueError(f"unsupported test script type: {script.name} (use .py/.sh or executable)")


def _preexec(timeout: float):
    """Linux/POSIX：core=0，CPU 上限；Windows 返回 None。"""
    if os.name != "posix":
        return None
    try:
        import resource
    except ImportError:
        return None

    def _limits() -> None:
        try:
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        except (ValueError, OSError):
            pass
        try:
            cpu = max(1, int(timeout) + 1)
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        except (ValueError, OSError):
            pass

    return _limits


def _extract_cases(stdout: str, work_dir: Path) -> dict | None:
    """优先读 sandbox work/test-run.json，其次从 stdout 逆序找 JSON 对象。"""
    candidate = work_dir / "test-run.json"
    if candidate.is_file():
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("cases"), list):
            return data
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("cases"), list):
            return data
    return None


def _normalize_case(case: Any) -> dict[str, Any]:
    if not isinstance(case, dict) or not str(case.get("id") or "").strip():
        raise ValueError("each case needs a non-empty id")
    raw_status = str(case.get("status") or "").strip().lower()
    status = _STATUS_MAP.get(raw_status, "fail")
    evidence = case.get("evidence")
    if isinstance(evidence, str):
        evidence = [evidence]
    elif not isinstance(evidence, list):
        evidence = []
    return {
        "id": str(case["id"]),
        "status": status,
        "evidence": [str(item) for item in evidence],
    }


def normalize_test_run(
    raw: dict,
    *,
    task_id: str,
    plan: str,
) -> dict[str, Any]:
    """把 tester 脚本输出归一化为 docs/schema/test-run.schema.yaml 形状。"""
    if not TASK_ID_RE.fullmatch(task_id or ""):
        raise ValueError(f"invalid task id: {task_id!r} (expected T-...)")
    if not plan:
        raise ValueError("plan must be non-empty")
    raw_cases = raw.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("test output needs a non-empty cases list")
    cases = [_normalize_case(case) for case in raw_cases]
    summary = {
        "total": len(cases),
        "passed": sum(1 for c in cases if c["status"] == "pass"),
        "failed": sum(1 for c in cases if c["status"] == "fail"),
        "skipped": sum(1 for c in cases if c["status"] == "skip"),
    }
    return {
        "version": 1,
        "task_id": task_id,
        "plan": plan,
        "cases": cases,
        "summary": summary,
    }


def _atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".aiflow-tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _tail(text: str) -> str:
    return text[-_TAIL_LIMIT:] if len(text) > _TAIL_LIMIT else text


def _kill_group(proc: subprocess.Popen) -> None:
    if os.name == "posix":
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return
        except (ProcessLookupError, PermissionError, OSError):
            pass
    try:
        proc.kill()
    except OSError:
        pass


def run_test_script(
    script: str | Path,
    *,
    task_id: str | None = None,
    plan: str = "test-plan.md",
    timeout: float = 60.0,
    out: str | Path | None = None,
    vault_root=None,
    data_root=None,
):
    """在工具侧 sandbox 执行脚本，解析并归一化 test-run。"""
    vault = _vault_root(vault_root)
    data = _data_root(data_root)
    script_path = Path(script).expanduser().resolve()
    if not script_path.is_file():
        return _failure(f"test script not found: {script_path}")
    if not _allowed(script_path, vault=vault, data=data):
        return _failure(
            f"test script must live under vault/, data/ or /tmp/aiflow-*: {script_path}",
            actions=["move the tester script into vault/projects/<p>/handoffs/<task>/"],
        )
    if timeout <= 0:
        return _failure(f"invalid timeout: {timeout}")

    task = task_id or _derive_task_id(script_path)
    if not task:
        return _failure(
            "task id is required (--task-id or a handoffs/T-.../ parent directory)",
            actions=["pass --task-id T-..."],
        )
    if not TASK_ID_RE.fullmatch(task):
        return _failure(f"invalid task id: {task!r}")

    out_path: Path | None = None
    if out is not None:
        out_path = Path(out).expanduser().resolve()
        if not _allowed(out_path, vault=vault, data=data):
            return _failure(
                f"refusing to write test-run outside vault/, data/ or /tmp/aiflow-*: {out_path}",
                actions=["write to vault/projects/<p>/handoffs/<task>/test-run.json"],
            )

    try:
        command = _command_for(script_path)
    except ValueError as exc:
        return _failure(str(exc), actions=["use a .py/.sh script or an executable"])

    runs_root = data / "test-runs"
    runs_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"{stamp}-{os.getpid()}"
    run_dir = Path(tempfile.mkdtemp(prefix=f"run-{run_id}-", dir=runs_root))
    script_dir = run_dir / "script"
    work_dir = run_dir / "work"
    tmp_dir = run_dir / "tmp"
    for directory in (script_dir, work_dir, tmp_dir):
        directory.mkdir(parents=True, exist_ok=True)
    sandbox_script = script_dir / script_path.name
    shutil.copy2(script_path, sandbox_script)
    command = [str(sandbox_script) if part == str(script_path) else part for part in command]

    env = os.environ.copy()
    env["AIFLOW_TEST_SANDBOX"] = str(run_dir)
    env["AIFLOW_TEST_RUN_ID"] = run_id
    env["TMPDIR"] = str(tmp_dir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    started = time.monotonic()
    timed_out = False
    exit_code: int
    stdout = ""
    stderr = ""
    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen(
            command,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            preexec_fn=_preexec(timeout),
            start_new_session=(os.name == "posix"),
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(proc)
            stdout, stderr = proc.communicate()
            exit_code = 124
    except OSError as exc:
        return _failure(f"cannot execute test script: {exc}")
    finally:
        duration_ms = int((time.monotonic() - started) * 1000)
        if proc is not None and proc.poll() is None:
            _kill_group(proc)

    (run_dir / "stdout.log").write_text(stdout, encoding="utf-8")
    (run_dir / "stderr.log").write_text(stderr, encoding="utf-8")

    raw = _extract_cases(stdout, work_dir)
    normalized = None
    normalize_error = None
    if raw is not None:
        try:
            normalized = normalize_test_run(raw, task_id=task, plan=plan)
        except ValueError as exc:
            normalize_error = str(exc)

    written: Path | None = None
    if out_path is not None:
        if normalized is None:
            return _failure(
                f"cannot write test-run: {normalize_error or 'script did not emit cases/summary'}",
                actions=["scripts should print a JSON line with cases[] and summary"],
                data={"run_dir": str(run_dir), "exit_code": exit_code, "timed_out": timed_out},
            )
        try:
            _atomic_write_json(out_path, normalized)
            written = out_path
        except OSError as exc:
            return _failure(f"cannot write {out_path}: {exc}")

    warnings = []
    if timed_out:
        warnings.append(f"test script timed out after {timeout}s")
    if normalized is None:
        warnings.append(normalize_error or "script did not emit a parseable cases/summary result")

    return make_success(
        TOOL_NAME,
        data={
            "run_id": run_id,
            "script": str(script_path),
            "sandbox": str(run_dir),
            "work_dir": str(work_dir),
            "task_id": task,
            "plan": plan,
            "exit_code": exit_code,
            "timed_out": timed_out,
            "duration_ms": duration_ms,
            "stdout_tail": _tail(stdout),
            "stderr_tail": _tail(stderr),
            "test_run": normalized,
            "test_run_path": str(written) if written else None,
            "stdout_log": str(run_dir / "stdout.log"),
            "stderr_log": str(run_dir / "stderr.log"),
        },
        warnings=warnings,
    )