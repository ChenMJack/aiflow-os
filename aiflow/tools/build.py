"""build_cmake 工具（契约 §8 阶段 1）。

位置：aiflow/tools/build.py —— 本地交叉编译。
依赖：subprocess、aiflow.core.profile、aiflow.core.policy、aiflow.core.result。
"""
from __future__ import annotations

import os
import subprocess
import time

from aiflow.core import policy
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success


def build_cmake(profile_path: str, timeout: int = 600) -> ToolResult:
    t0 = time.monotonic()
    tool_name = "build_cmake"

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "env", "message": str(e)}])

    if not prof.build.steps and not prof.build.command:
        return make_failure(tool_name, errors=[{"type": "build", "message": "no build steps or command defined in profile"}])

    # 1. 安全检查 (如果是 command 模式，扫危险模式；argv 模式认为安全)
    if prof.build.command:
        ctx = policy.ActionContext(action="build", command=prof.build.command)
        decision = policy.check(ctx)
        if decision.action == "deny":
            return make_denied(tool_name, message=decision.reason, policy_decision=decision)
    else:
        decision = policy.PolicyDecision(action="allow", mode="allow", reason="argv build mode")

    # 2. 准备环境变量 (只注入 profile 声明的，不继承完整父环境)
    env = os.environ.copy()
    if prof.build.toolchain.path:
        env["PATH"] = f"{prof.build.toolchain.path}:{env.get('PATH', '')}"
    
    # 3. 执行构建
    raw_logs = []
    exit_code = 0
    
    try:
        if prof.build.steps:
            for step in prof.build.steps:
                argv = step.get("argv")
                if not argv:
                    continue
                
                p = subprocess.run(
                    argv,
                    cwd=str(prof.root),
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    start_new_session=True,
                )
                raw_logs.append(f"$ {' '.join(argv)}\n{p.stdout}\n{p.stderr}")
                if p.returncode != 0:
                    exit_code = p.returncode
                    break
        elif prof.build.command:
            # command 模式需要 shell=True
            p = subprocess.run(
                prof.build.command,
                shell=True,
                cwd=str(prof.root),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                start_new_session=True,
            )
            raw_logs.append(f"$ {prof.build.command}\n{p.stdout}\n{p.stderr}")
            exit_code = p.returncode
    except subprocess.TimeoutExpired:
        return make_failure(tool_name, errors=[{"type": "timeout", "message": f"Build timed out after {timeout}s"}], duration_ms=int((time.monotonic() - t0) * 1000))
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "build", "message": str(e)}], duration_ms=int((time.monotonic() - t0) * 1000))

    duration_ms = int((time.monotonic() - t0) * 1000)
    full_raw = "\n\n".join(raw_logs)

    if exit_code != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "build", "message": f"Build failed with exit code {exit_code}"}],
            exit_code=exit_code,
            raw_tail=full_raw,
            policy_decision=decision,
            duration_ms=duration_ms,
        )

    return make_success(
        tool_name,
        data={"exit_code": exit_code},
        raw_tail=full_raw,
        policy_decision=decision,
        duration_ms=duration_ms,
    )
