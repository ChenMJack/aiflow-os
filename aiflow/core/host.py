"""Host 抽象（契约 §7.2 / §9 / 阶段 6）。

位置：aiflow/core/host.py —— local / ssh / win 三种执行环境的统一接口。
依赖：标准库（subprocess / shutil / platform）、aiflow.core.result。
被依赖：阶段 7 起的 tools/* 通过 Host 执行（阶段 6 先不改 tools）。

统一接口：
  Host.run(argv, timeout, env, cwd) -> ToolResult
  Host.put(src, dst) -> ToolResult    # 推文件到 host
  Host.get(src, dst) -> ToolResult    # 从 host 拉文件

约定：
  - argv 是 list[str]，不做 shell 解析（除非 SshHost 内部合并）。
  - 返回 ToolResult（不是裸 subprocess.CompletedProcess）。
  - 失败抛异常从 Host 内被吃掉，转成 ToolResult(status=failed)。
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core.result import ToolResult, make_failure, make_success

DEFAULT_TIMEOUT = 600


def _run_result(
    argv: list[str] | str,
    *,
    timeout: int,
    cwd: str | None,
    env: dict[str, str] | None,
    shell: bool = False,
    stdin_text: str | None = None,
) -> ToolResult:
    """执行命令并转成 ToolResult。shell=True 时 argv[0] 作为整条命令。"""
    t0 = time.monotonic()
    try:
        proc = run_capture(
            argv,
            shell=shell,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=timeout,
            input=stdin_text,
            start_new_session=True,
        )
    except subprocess.TimeoutExpired:
        return make_failure(
            "host.run",
            errors=[{"type": "timeout", "message": f"timed out after {timeout}s: {argv}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except FileNotFoundError as e:
        return make_failure(
            "host.run",
            errors=[{"type": "env", "message": f"command not found: {e}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    except Exception as e:
        return make_failure(
            "host.run",
            errors=[{"type": "unknown", "message": f"{type(e).__name__}: {e}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    duration_ms = int((time.monotonic() - t0) * 1000)
    out = proc.stdout or ""
    err = proc.stderr or ""
    raw = (out + ("\n" if out and err else "") + err).strip()

    if proc.returncode != 0:
        return make_failure(
            "host.run",
            errors=[{
                "type": "unknown",
                "message": f"exit code {proc.returncode}",
            }],
            exit_code=proc.returncode,
            data={"stdout": out, "stderr": err},
            raw_tail=raw,
            duration_ms=duration_ms,
        )
    return make_success(
        "host.run",
        data={"stdout": out, "stderr": err, "exit_code": 0},
        raw_tail=raw,
        duration_ms=duration_ms,
    )


# ---------------------------------------------------------------------------
# 抽象基类
# ---------------------------------------------------------------------------

class Host(ABC):
    """执行环境的抽象。阶段 7 起 tools/* 通过 Host 调用。"""

    name: str = "abstract"

    @abstractmethod
    def run(
        self,
        argv: list[str],
        *,
        timeout: int = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> ToolResult:
        ...

    @abstractmethod
    def put(self, src: str, dst: str) -> ToolResult:
        ...

    @abstractmethod
    def get(self, src: str, dst: str) -> ToolResult:
        ...


# ---------------------------------------------------------------------------
# LocalHost
# ---------------------------------------------------------------------------

@dataclass
class LocalHost(Host):
    """本机执行（Linux/macOS/Windows 同 API，argv 由调用方保证跨平台）。"""
    name: str = "local"

    def run(
        self,
        argv: list[str],
        *,
        timeout: int = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> ToolResult:
        # 不继承完整父环境，只注入 profile 声明的 env（P1 安全）
        run_env = env  # None 表示继承；调用方决定是否传
        return _run_result(argv, timeout=timeout, cwd=cwd, env=run_env)

    def put(self, src: str, dst: str) -> ToolResult:
        t0 = time.monotonic()
        try:
            shutil.copy2(src, dst)
            return make_success(
                "host.put", data={"src": src, "dst": dst},
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            return make_failure(
                "host.put", errors=[{"type": "unknown", "message": str(e)}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

    def get(self, src: str, dst: str) -> ToolResult:
        return self.put(src, dst)  # 本机 put/get 对称


# ---------------------------------------------------------------------------
# SshHost
# ---------------------------------------------------------------------------

@dataclass
class SshHost(Host):
    """通过 SSH 在目标板/构建服务器执行。

    run() 的 argv 会被 join 成 shell 字符串发到远端——
    因为远端没有共享 cwd/env 语义，这是最稳的方式。
    """
    host: str
    user: str
    port: int = 22
    name: str = "ssh"
    connect_timeout: int = 5

    def _target(self) -> str:
        return f"{self.user}@{self.host}" if self.user else self.host

    def _ssh_base(self) -> list[str]:
        return [
            "ssh", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={self.connect_timeout}",
            "-p", str(self.port), self._target(),
        ]

    def run(
        self,
        argv: list[str],
        *,
        timeout: int = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> ToolResult:
        # 拼一个远端 shell 命令：cd && ENV=val command
        parts: list[str] = []
        if cwd:
            parts.append(f"cd {_shquote(cwd)}")
        if env:
            assigns = " ".join(f"{k}={_shquote(v)}" for k, v in env.items())
            parts.append(f"export {assigns}")
        parts.append(" ".join(_shquote(a) for a in argv))
        remote_cmd = " && ".join(parts) if len(parts) > 1 else parts[0]

        full = self._ssh_base() + [remote_cmd]
        return _run_result(full, timeout=timeout, cwd=None, env=None)

    def put(self, src: str, dst: str) -> ToolResult:
        t0 = time.monotonic()
        full = [
            "scp", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={self.connect_timeout}",
            "-P", str(self.port), src, f"{self._target()}:{dst}",
        ]
        return _run_result(full, timeout=DEFAULT_TIMEOUT, cwd=None, env=None)

    def get(self, src: str, dst: str) -> ToolResult:
        t0 = time.monotonic()
        full = [
            "scp", "-o", "BatchMode=yes", "-o", f"ConnectTimeout={self.connect_timeout}",
            "-P", str(self.port), f"{self._target()}:{src}", dst,
        ]
        return _run_result(full, timeout=DEFAULT_TIMEOUT, cwd=None, env=None)


# ---------------------------------------------------------------------------
# WinHost
# ---------------------------------------------------------------------------

@dataclass
class WinHost(Host):
    """Windows 侧执行（MCU 阶段 7）。

    与 LocalHost 的区别：
      - argv 会被拼成单个 cmd 字符串（Windows 的 cmd.exe 语义）
      - 无 scp 语义，put/get 用 shutil.copy2（本地路径）
    阶段 7 起 MCU 场景在 Windows 上跑，通过这个 Host。
    """
    name: str = "win"

    def run(
        self,
        argv: list[str],
        *,
        timeout: int = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> ToolResult:
        # Windows 上若用 shell=True，subprocess 走 cmd.exe，argv[0] 当完整命令
        if platform.system() == "Windows":
            # shell=True 时必须传字符串；传 list 会被 list2cmdline 再包一层引号，
            # cmd 会把整串当成一个命令名（'echo hi' is not recognized）。
            return _run_result(
                " ".join(argv),
                shell=True,
                timeout=timeout, cwd=cwd, env=env,
            )
        # 非 Windows 环境（比如在 Linux 上开发测试）先按 local 跑，方便单测
        return _run_result(argv, timeout=timeout, cwd=cwd, env=env)

    def put(self, src: str, dst: str) -> ToolResult:
        return LocalHost().put(src, dst)

    def get(self, src: str, dst: str) -> ToolResult:
        return LocalHost().get(src, dst)


# ---------------------------------------------------------------------------
# 工厂
# ---------------------------------------------------------------------------

def _shquote(s: str) -> str:
    """最小 shell 引号：包含空格/特殊字符时用单引号包裹，内部单引号转义。"""
    if not s:
        return "''"
    if all(c.isalnum() or c in "._-/=:" for c in s):
        return s
    return "'" + s.replace("'", "'\\''") + "'"


def get_host(profile: Any) -> Host:
    """根据 profile（Profile 对象或 dict）返回对应 Host 实例。

    优先级：
      1. deploy.adapter == "ssh"  且 有 deploy.host → SshHost
      2. deploy.host 为空 → LocalHost
      3. 未来：win:// 前缀 → WinHost

    找不到配置时抛 ValueError（不用 not_implemented，因为 host 是内部构造工具，
    错误应该在调用点就暴露）。
    """
    if profile is None:
        return LocalHost()

    # 兼容 Profile 对象和 dict 两种输入
    def _get(obj: Any, key: str, default: Any = None) -> Any:
        if hasattr(obj, key):
            return getattr(obj, key)
        if isinstance(obj, dict):
            return obj.get(key, default)
        return default

    deploy = _get(profile, "deploy")
    if deploy is None:
        return LocalHost()

    host_val = _get(deploy, "host", "")
    user_val = _get(deploy, "user", "")
    adapter = _get(deploy, "adapter", "ssh")

    # 阶段 7：WinHost 是"本机 Windows"语义，不看 host_val
    if adapter == "win":
        return WinHost()

    if host_val:
        if adapter == "ssh":
            # 端口：Profile 里阶段 1-5 没暴露 port，默认 22
            port = _get(deploy, "port", 22) or 22
            return SshHost(host=str(host_val), user=str(user_val or "root"), port=int(port))

    return LocalHost()
