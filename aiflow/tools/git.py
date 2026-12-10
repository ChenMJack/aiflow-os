"""git 工具（契约 §8 阶段 4）。

位置：aiflow/tools/git.py —— 只实现 git adapter，svn 留接口。
依赖：subprocess、aiflow.core.policy、aiflow.core.profile、aiflow.core.result。
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success


def _run_git(argv: list[str], cwd: str, timeout: int = 60) -> tuple[int, str, str]:
    try:
        p = run_capture(
            ["git", *argv],
            cwd=cwd,
            capture_output=True,
            timeout=timeout,
        )
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"git {argv[0]} timed out"
    except Exception as e:
        return -1, "", str(e)


def _workspace_root(profile_path: str) -> tuple[Path, Any]:
    prof = load_profile(profile_path)
    return prof.root, prof


def _make_ctx(prof: Any, action: str, **kwargs: Any) -> policy.ActionContext:
    """构造带 project_root 的 ctx，触发三档加载。"""
    return policy.ActionContext(
        action=action,
        workspace=prof.workspace,
        project_root=prof.root,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# 只读操作
# ---------------------------------------------------------------------------

def git_status(profile_path: str) -> ToolResult:
    t0 = time.monotonic()
    try:
        root, _ = _workspace_root(profile_path)
    except Exception as e:
        return make_failure("git_status", errors=[{"type": "env", "message": str(e)}])

    rc, out, err = _run_git(["status", "--porcelain"], str(root))
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            "git_status",
            errors=[{"type": "unknown", "message": err}],
            exit_code=rc, duration_ms=duration_ms,
        )
    lines = [l for l in out.splitlines() if l.strip()]
    return make_success(
        "git_status",
        data={"dirty": len(lines) > 0, "files": lines, "count": len(lines)},
        duration_ms=duration_ms,
    )


def git_diff(profile_path: str, staged: bool = False) -> ToolResult:
    t0 = time.monotonic()
    try:
        root, _ = _workspace_root(profile_path)
    except Exception as e:
        return make_failure("git_diff", errors=[{"type": "env", "message": str(e)}])

    argv = ["diff"]
    if staged:
        argv.append("--staged")
    rc, out, err = _run_git(argv, str(root))
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            "git_diff",
            errors=[{"type": "unknown", "message": err}],
            exit_code=rc, duration_ms=duration_ms,
        )
    return make_success(
        "git_diff",
        data={"diff": out, "line_count": len(out.splitlines())},
        duration_ms=duration_ms,
    )


def git_list_conflicts(profile_path: str) -> ToolResult:
    t0 = time.monotonic()
    try:
        root, _ = _workspace_root(profile_path)
    except Exception as e:
        return make_failure("git_list_conflicts", errors=[{"type": "env", "message": str(e)}])

    rc, out, err = _run_git(["diff", "--name-only", "--diff-filter=U"], str(root))
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            "git_list_conflicts",
            errors=[{"type": "unknown", "message": err}],
            exit_code=rc, duration_ms=duration_ms,
        )
    files = [f for f in out.splitlines() if f.strip()]
    return make_success(
        "git_list_conflicts",
        data={"conflict_count": len(files), "files": files},
        duration_ms=duration_ms,
    )


# ---------------------------------------------------------------------------
# 写操作
# ---------------------------------------------------------------------------

def _check_workspace_for_files(root: Path, files: list[str], prof: Any) -> ToolResult | None:
    if not files:
        return None
    for f in files:
        full_path = root / f
        ws = policy.check_workspace(str(full_path), prof.workspace)
        if ws and ws.action in ("deny", "ask"):
            # 空 write_paths 按 policy 语义是 deny；allow_modify_outside 产生
            # ask，但工具无法交互确认，一律阻断。
            message = f"file outside write_paths: {f}"
            if ws.action == "ask":
                message = (
                    f"file requires confirmation (allow_modify_outside_write_paths): {f}; "
                    "add it to workspace.write_paths or return a patch"
                )
            return make_denied(
                "git_commit",
                message=message,
                policy_decision=ws,
                error_type="workspace_denied",
                location=f,
            )
    return None


def git_commit(profile_path: str, message: str, files: list[str] | None = None) -> ToolResult:
    t0 = time.monotonic()
    tool_name = "git_commit"
    try:
        root, prof = _workspace_root(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    # 关键修复：files=None 时从暂存区读取文件列表做越界检查
    if files:
        to_check = files
    else:
        rc, staged_out, _ = _run_git(["diff", "--cached", "--name-only"], str(root))
        to_check = [l for l in staged_out.splitlines() if l.strip()] if rc == 0 else []

    # workspace 越界先检查（比 policy 更硬）
    ws_denial = _check_workspace_for_files(root, to_check, prof)
    if ws_denial is not None:
        return ws_denial

    # policy 三档：ask 也必须阻断（工具无法交互确认）
    ctx = _make_ctx(prof, "git_commit", command=f"git commit -m {message}")
    decision = policy.check(ctx)
    if decision.action in ("deny", "ask"):
        msg = decision.reason
        if decision.action == "ask":
            msg = f"{msg}; {policy.approval_hint('git_commit')}"
        return make_denied(tool_name, message=msg, policy_decision=decision)

    argv = ["commit", "-m", message]
    if files:
        argv.extend(files)

    rc, out, err = _run_git(argv, str(root))
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "build", "message": err or out}],
            exit_code=rc, duration_ms=duration_ms,
            policy_decision=decision,
        )
    return make_success(
        tool_name,
        data={"stdout": out, "checked_files": to_check},
        policy_decision=decision,
        duration_ms=duration_ms,
    )


def git_push(
    profile_path: str,
    remote: str = "origin",
    branch: str = "",
    force: bool = False,
) -> ToolResult:
    t0 = time.monotonic()
    tool_name = "git_push"
    try:
        root, prof = _workspace_root(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    # 硬编码底线：force push
    if force:
        return make_denied(
            tool_name,
            message="git push --force is forbidden (hardcoded)",
            policy_decision=policy.PolicyDecision(action="deny", mode="deny", reason="force push"),
        )

    # git.push_mode 检查（§5.6 明确：阶段 4 只实现 direct）
    push_mode = (prof.raw.get("git") or {}).get("push_mode", "direct")
    if push_mode == "review":
        return make_failure(
            tool_name,
            status="not_implemented",  # type: ignore[arg-type]
            errors=[{
                "type": "unknown",
                "message": "git.push_mode=review (Gerrit refs/for/) not implemented — stage 8",
            }],
        )

    if not branch:
        rc, branch, _ = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], str(root))
        if rc != 0:
            return make_failure(tool_name, errors=[{"type": "unknown", "message": "cannot determine current branch"}])

    # push 前展示 commit 范围（§8 阶段 4："push 批准展示将推送的 commit 范围"）
    rc, log_out, _ = _run_git(
        ["log", f"origin/{branch}..{branch}", "--oneline", "--no-decorate"],
        str(root),
    )
    commit_range = [l for l in log_out.splitlines() if l.strip()] if rc == 0 else []

    # policy 三档：always_ask 必须阻断，不能直接推送
    ctx = _make_ctx(
        prof, "git_push",
        command=f"git push {remote} {branch}",
        target_branch=branch,
    )
    decision = policy.check(ctx)
    if decision.action in ("deny", "ask"):
        msg = decision.reason
        if decision.action == "ask":
            msg = f"{msg}; {policy.approval_hint('git_push')}"
        return make_denied(tool_name, message=msg, policy_decision=decision)

    rc, out, err = _run_git(["push", remote, branch], str(root), timeout=120)
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "network", "message": err or out}],
            exit_code=rc, duration_ms=duration_ms,
            policy_decision=decision,
        )
    return make_success(
        tool_name,
        data={
            "remote": remote,
            "branch": branch,
            "commit_range": commit_range,
            "stdout": out,
        },
        policy_decision=decision,
        duration_ms=duration_ms,
    )


def git_apply_strategy(profile_path: str, file_path: str, strategy: str) -> ToolResult:
    """解决单个冲突文件。关键：checkout 之后必须 git add 标记 resolved。"""
    t0 = time.monotonic()
    tool_name = "git_apply_strategy"
    try:
        root, prof = _workspace_root(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    ws = policy.check_workspace(str(root / file_path), prof.workspace)
    if ws and ws.action in ("deny", "ask"):
        message = f"file outside write_paths: {file_path}"
        if ws.action == "ask":
            message = (
                f"file requires confirmation (allow_modify_outside_write_paths): "
                f"{file_path}; add it to workspace.write_paths or return a patch"
            )
        return make_denied(
            tool_name,
            message=message,
            policy_decision=ws,
            error_type="workspace_denied",
            location=file_path,
        )

    if strategy not in ("ours", "theirs"):
        return make_failure(
            tool_name,
            errors=[{"type": "unknown", "message": f"unsupported strategy: {strategy}"}],
        )

    backup_dir = Path(profile_path).parent / "artifacts" / "conflict_backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    src = root / file_path
    if src.exists():
        shutil.copy2(src, backup_dir / Path(file_path).name.replace("/", "_"))

    rc, out, err = _run_git(["checkout", f"--{strategy}", "--", file_path], str(root))
    if rc != 0:
        duration_ms = int((time.monotonic() - t0) * 1000)
        return make_failure(
            tool_name,
            errors=[{"type": "unknown", "message": f"checkout --{strategy} failed: {err}"}],
            exit_code=rc, duration_ms=duration_ms,
        )

    # 关键修复：git add 标记 resolved
    rc, out, err = _run_git(["add", "--", file_path], str(root))
    duration_ms = int((time.monotonic() - t0) * 1000)
    if rc != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "unknown", "message": f"git add failed: {err}"}],
            exit_code=rc, duration_ms=duration_ms,
        )

    return make_success(
        tool_name,
        data={
            "file": file_path, "strategy": strategy,
            "backup_dir": str(backup_dir),
        },
        duration_ms=duration_ms,
    )
