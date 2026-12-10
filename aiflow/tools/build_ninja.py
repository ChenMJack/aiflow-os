"""ninja build adapter（阶段 6 扩展性验收）。

位置：aiflow/tools/build_ninja.py —— 纯新增文件，不改 tools/build.py 一行。
被 import 时自动注册到 registry。
用途：证明"加 adapter 只新增文件、不改核心代码"（文档 §8 阶段 6 验收项）。

行为：
  - 若 profile.build.steps 有内容 → 按 steps 执行（与 cmake 一致）
  - 否则默认跑 `ninja -C build`
  - toolchain.path 注入 PATH（与 cmake 一致）
"""
from __future__ import annotations

import os
import subprocess
import time
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import registry
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.tools.build import BuildAdapter


@registry.register_adapter(
    "build", "ninja",
    version="0.1.0",
    description="Ninja build adapter (uses profile.build.steps or 'ninja -C build')",
)
class NinjaAdapter(BuildAdapter):
    name = "ninja"

    def build(self, profile: Any, timeout: int = 600) -> ToolResult:
        tool_name = "build_ninja"

        # 环境变量（只注入 toolchain.path）
        env = os.environ.copy()
        if profile.build.toolchain.path:
            env["PATH"] = os.pathsep.join(
                [str(profile.build.toolchain.path), env.get("PATH", "")]
            )

        raw_logs: list[str] = []
        exit_code = 0

        try:
            if profile.build.steps:
                for step in profile.build.steps:
                    argv = step.get("argv")
                    if not argv:
                        continue
                    p = run_capture(
                        argv, cwd=str(profile.root), env=env,
                        capture_output=True, timeout=timeout,
                        start_new_session=True,
                    )
                    raw_logs.append(f"$ {' '.join(argv)}\n{p.stdout}\n{p.stderr}")
                    if p.returncode != 0:
                        exit_code = p.returncode
                        break
            else:
                # 默认：ninja -C build
                argv = ["ninja", "-C", "build"]
                p = run_capture(
                    argv, cwd=str(profile.root), env=env,
                    capture_output=True, timeout=timeout,
                    start_new_session=True,
                )
                raw_logs.append(f"$ {' '.join(argv)}\n{p.stdout}\n{p.stderr}")
                exit_code = p.returncode
        except subprocess.TimeoutExpired:
            return make_failure(
                tool_name,
                errors=[{"type": "timeout", "message": f"ninja timed out after {timeout}s"}],
            )
        except FileNotFoundError:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "ninja not installed in PATH"}],
            )
        except Exception as e:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": str(e)}],
            )

        full_raw = "\n\n".join(raw_logs)
        if exit_code != 0:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": f"ninja failed with exit code {exit_code}"}],
                exit_code=exit_code,
                raw_tail=full_raw,
            )

        return make_success(
            tool_name,
            data={"adapter": "ninja", "exit_code": 0},
            raw_tail=full_raw,
        )
