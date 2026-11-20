"""PlatformIO build adapter（W6-2）。

位置：aiflow/tools/build_platformio.py —— 纯新增文件，不改 tools/build.py。
依赖：subprocess、pathlib、aiflow.core.registry、aiflow.tools.build。
被依赖：build dispatcher 自动 import 触发注册（profile.build.adapter == "platformio"）。

配置（Profile v2 扁平 build；工具专属字段走 raw，不改 profile.py）：
    exe:                  pio 可执行文件绝对路径（必填）
    build.platformio.env: PlatformIO 环境名（platformio.ini 的 [env:<name>]，可选）

成功判定：returncode == 0 且输出含 "SUCCESS"（PlatformIO 成功行
"=== [SUCCESS] Took ..."）。失败时打印 "[FAILED]"，因此只信 returncode 不够。
产物：从 .pio/build/<env>/firmware.{elf,bin,hex} 解析；找不到只给 warning，不伪装失败。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import registry
from aiflow.core.result import Status, make_failure, make_success
from aiflow.tools.build import BuildAdapter

_TOOL = "build_platformio"
_SUCCESS_MARKER = "SUCCESS"
_FIRMWARE_NAMES = ("firmware.elf", "firmware.bin", "firmware.hex")


def pio_env(profile: Any) -> str:
    """读 profile.raw.build.platformio.env；缺失返回空串。"""
    raw = (getattr(profile, "raw", {}) or {}).get("build", {}) or {}
    pio = raw.get("platformio") or {}
    if not isinstance(pio, dict):
        return ""
    return str(pio.get("env") or "").strip()


def _artifact_candidates(root: Path, env: str) -> list[str]:
    base = root / ".pio" / "build"
    if not base.exists():
        return []
    if env:
        dirs = [base / env]
    else:
        dirs = sorted(p for p in base.iterdir() if p.is_dir())
    found: list[str] = []
    for d in dirs:
        for name in _FIRMWARE_NAMES:
            p = d / name
            if p.exists():
                found.append(str(p))
    return found


@registry.register_adapter(
    "build", "platformio",
    description="PlatformIO pio run build adapter (env via build.platformio.env)",
)
class PlatformIOBuildAdapter(BuildAdapter):
    name = "platformio"
    required_fields = {"build": ("exe",)}

    def build(self, profile: Any, timeout: int = 600):
        t0 = time.monotonic()
        exe_raw = str(getattr(profile.build, "exe", "") or "").strip()
        if not exe_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.build.exe (pio) missing"}],
                next_actions=["set build.exe to the pio executable absolute path"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        exe = Path(exe_raw)
        if not exe.exists():
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"pio not found: {exe}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        env_name = pio_env(profile)
        argv = [str(exe), "run"]
        if env_name:
            argv += ["-e", env_name]

        try:
            p = run_capture(
                argv, cwd=str(profile.root),
                capture_output=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                _TOOL,
                status=Status.TIMEOUT,
                errors=[{"type": "timeout", "message": f"pio run timed out after {timeout}s"}],
                next_actions=["check build logs; increase --timeout if needed"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except OSError as e:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"cannot exec pio: {e}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        output = (p.stdout or "") + (p.stderr or "")
        artifacts = _artifact_candidates(Path(profile.root), env_name)
        data = {
            "adapter": "platformio",
            "env": env_name,
            "exit_code": p.returncode,
            "artifacts": artifacts,
            "build_dir": str(Path(profile.root) / ".pio" / "build" / env_name)
            if env_name else str(Path(profile.root) / ".pio" / "build"),
        }

        if p.returncode != 0:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "build",
                    "message": f"pio run exited with {p.returncode}: {output.strip()[:300]}",
                }],
                data=data,
                raw_tail=output,
                next_actions=["read raw_tail; fix compile errors and retry"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if _SUCCESS_MARKER not in output:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "build",
                    "message": (
                        "pio output missing SUCCESS marker "
                        "(not trusting returncode alone)"
                    ),
                }],
                data=data,
                raw_tail=output,
                next_actions=["read raw_tail; confirm the selected env actually built"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        warnings = [] if artifacts else [
            "no firmware.elf/.bin/.hex found under .pio/build (custom build_dir?)"
        ]
        return make_success(
            _TOOL, data=data, raw_tail=output, warnings=warnings,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )