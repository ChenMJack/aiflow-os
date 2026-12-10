"""build 工具（契约 §8 阶段 1 + 阶段 6 扩展）。

位置：aiflow/tools/build.py —— build 派发器。
依赖：subprocess、aiflow.core.profile、aiflow.core.policy、aiflow.core.registry、aiflow.core.result。
被依赖：cli.py、mcp_server.py。

阶段 6 变更：
  - build 不再硬编码 cmake，而是根据 profile.build.adapter 从 registry 拿 adapter
  - 新增 adapter 只需新增 tools/build_<name>.py 文件，不改本文件核心
  - build_cmake() 保留为兼容函数，内部委托给 CMakeAdapter
"""
from __future__ import annotations

import importlib
import os
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture, split_command
from aiflow.core import policy, registry
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success


# ---------------------------------------------------------------------------
# BuildAdapter 基类
# ---------------------------------------------------------------------------

# P1-15：shell 元字符检测。command 分支不再经过 shell，含元字符直接拒绝，
# 多命令构建必须改用 profile.build.steps（argv 列表）。
_SHELL_META_TOKENS = (";", "&", "|", "`", "$(", ">", "<")


def _find_shell_meta(command: str) -> str | None:
    """返回 command 中第一个命中的 shell 元字符 token；无则返回 None。"""
    for tok in _SHELL_META_TOKENS:
        if tok in command:
            return tok
    return None


class BuildAdapter(ABC):
    """所有 build adapter 的基类。

    子类必须实现 build()，签名统一为 (profile, timeout) -> ToolResult。
    注册方式：
        @registry.register_adapter("build", "<name>", description="...")
        class MyAdapter(BuildAdapter): ...

    W4-3 契约：
      - actions/required_fields 由子类覆盖，注册时进入 capability descriptor；
      - validate(profile, side=...) 返回缺失字段（点路径），是 Profile 校验的来源；
      - detect(profile) 默认等价于"必需字段齐全"。
    """

    name: str = "abstract"
    actions: tuple[str, ...] = ("detect", "validate", "build")
    required_fields: dict[str, tuple[str, ...]] = {}

    @classmethod
    def detect(cls, profile: Any) -> bool:
        return not cls.validate(profile)

    @classmethod
    def validate(cls, profile: Any, *, side: str | None = None) -> list[str]:
        try:
            cfg = profile.select_build(side) if side else profile.build
        except ValueError:
            return [f"build.{side}" if side else "build"]
        if cfg is None:
            return ["build"]
        missing: list[str] = []
        for name in cls.required_fields.get("build", ()):
            field = f"build.{side}.{name}" if side else f"build.{name}"
            if not str(getattr(cfg, name, "") or "").strip():
                missing.append(field)
        return missing

    @abstractmethod
    def build(self, profile: Any, timeout: int = 600) -> ToolResult:
        ...


# ---------------------------------------------------------------------------
# CMakeAdapter（从原 build_cmake 逻辑搬过来，行为不变）
# ---------------------------------------------------------------------------

@registry.register_adapter("build", "cmake", description="CMake build adapter (steps or command)")
class CMakeAdapter(BuildAdapter):
    name = "cmake"

    def build(self, profile: Any, timeout: int = 600) -> ToolResult:
        tool_name = "build_cmake"
        if not profile.build.steps and not profile.build.command:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": "no build steps or command in profile"}],
                next_actions=[
                    "add profile.build.steps (argv list) or profile.build.command to profile.yaml",
                ],
            )

        # 安全检查
        if profile.build.command:
            ctx = policy.ActionContext(action="build", command=profile.build.command)
            decision = policy.check(ctx)
            if decision.action in ("deny", "ask"):
                msg = decision.reason
                if decision.action == "ask":
                    msg = f"{msg}; {policy.approval_hint('build')}"
                return make_denied(tool_name, message=msg, policy_decision=decision)
        else:
            decision = policy.PolicyDecision(action="allow", mode="allow", reason="argv build mode")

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
            elif profile.build.command:
                meta = _find_shell_meta(profile.build.command)
                if meta:
                    return make_failure(
                        tool_name,
                        errors=[{
                            "type": "policy_denied",
                            "message": (
                                f"build.command contains shell metacharacter {meta!r}; "
                                "multi-command builds must use profile.build.steps "
                                "(argv list) instead of shell chaining"
                            ),
                        }],
                        policy_decision=decision,
                        next_actions=[
                            "use profile.build.steps (argv list) for multi-command builds",
                        ],
                    )
                try:
                    argv = split_command(profile.build.command)
                except ValueError as e:
                    return make_failure(
                        tool_name,
                        errors=[{
                            "type": "build",
                            "message": (
                                f"cannot parse build.command (unbalanced quotes?): {e}"
                            ),
                        }],
                        policy_decision=decision,
                        next_actions=[
                            "fix quoting in profile.build.command, or switch to profile.build.steps",
                        ],
                    )
                p = run_capture(
                    argv, shell=False, cwd=str(profile.root), env=env,
                    capture_output=True, timeout=timeout,
                    start_new_session=True,
                )
                raw_logs.append(f"$ {' '.join(argv)}\n{p.stdout}\n{p.stderr}")
                exit_code = p.returncode
        except subprocess.TimeoutExpired:
            return make_failure(
                tool_name,
                errors=[{"type": "timeout", "message": f"build timed out after {timeout}s"}],
                next_actions=[
                    f"increase timeout (current {timeout}s) or check for build hangs",
                ],
            )
        except Exception as e:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": str(e)}],
                next_actions=[
                    "check profile.build.steps/command and build.toolchain.path",
                ],
            )

        full_raw = "\n\n".join(raw_logs)
        if exit_code != 0:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": f"build failed with exit code {exit_code}"}],
                next_actions=[
                    "inspect raw_tail for compiler/linker errors",
                ],
                exit_code=exit_code,
                raw_tail=full_raw,
                policy_decision=decision,
            )

        return make_success(
            tool_name,
            data={"adapter": "cmake", "exit_code": 0},
            raw_tail=full_raw,
            policy_decision=decision,
        )


# ---------------------------------------------------------------------------
# 兼容层：build_cmake() 保留旧签名
# ---------------------------------------------------------------------------

def build_cmake(profile_path: str, timeout: int = 600) -> ToolResult:
    """兼容函数：等价于 build(profile_path, timeout) 但强制 cmake adapter。"""
    t0 = time.monotonic()
    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            "build_cmake", errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    result = CMakeAdapter().build(prof, timeout=timeout)
    result.duration_ms = int((time.monotonic() - t0) * 1000)
    return result


# ---------------------------------------------------------------------------
# 新派发入口：根据 profile.build.adapter 自动找 adapter
# ---------------------------------------------------------------------------

def _ensure_adapter_loaded(adapter_name: str) -> None:
    """尝试 import aiflow.tools.build_<name> 触发注册。找不到静默忽略。"""
    try:
        importlib.import_module(f"aiflow.tools.build_{adapter_name}")
    except ModuleNotFoundError:
        pass


def build(profile_path: str, timeout: int = 600, side: str | None = None) -> ToolResult:
    """根据 profile.build.adapter 派发到对应 adapter。

    side: None（默认扁平 build）或 "host"/"target"（Profile v2 双 kit）。
    """
    t0 = time.monotonic()
    tool_name = "build"

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            tool_name, errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    try:
        prof.build = prof.select_build(side)
    except ValueError as e:
        msg = str(e)
        next_actions = [
            f"aiflow build --profile {profile_path} --host",
            f"aiflow build --profile {profile_path} --target",
        ]
        if "version 1" in msg:
            next_actions.append(
                "upgrade the profile to version 2 to use --host/--target"
            )
        elif side == "target":
            next_actions.append(
                "add a Profile v2 build.target "
                "(adapter/qmake/pro_file/toolchain/sysroot/build_dir)"
            )
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": msg}],
            next_actions=next_actions,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    adapter_name = (prof.build.adapter or "").strip()
    if not adapter_name:
        return make_failure(
            tool_name,
            errors=[{
                "type": "build",
                "message": "no build adapter configured (profile.build.adapter is empty)",
            }],
            next_actions=[
                "set profile.build.adapter (cmake / qmake / keil / iar / ninja / platformio)",
                "or declare profile.build.steps / profile.build.command for a direct build",
            ],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    _ensure_adapter_loaded(adapter_name)

    try:
        cls = registry.resolve_adapter("build", adapter_name)
    except registry.AdapterNotFoundError as e:
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    instance = cls()
    if not isinstance(instance, BuildAdapter):
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": f"adapter {adapter_name} does not subclass BuildAdapter",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    result = instance.build(prof, timeout=timeout)
    result.duration_ms = int((time.monotonic() - t0) * 1000)
    # 统一 tool_name 为 "build"（adapter 内部可能返回 "build_cmake"，这里覆盖）
    if result.tool_name != tool_name:
        result.tool_name = tool_name
    return result


def list_build_adapters() -> list[str]:
    """返回所有已注册的 build adapter 名。"""
    return registry.list_adapters("build")
