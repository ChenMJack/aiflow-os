"""PlatformIO upload deploy adapter（W6-2）。

位置：aiflow/tools/deploy_platformio.py —— 纯新增文件，不改 tools/deploy.py。
依赖：subprocess、pathlib、aiflow.core.registry/policy、
      aiflow.tools.deploy、aiflow.tools.build_platformio。
被依赖：deploy dispatcher 自动 import 触发注册（profile.deploy.adapter == "platformio"）。

配置：复用 build.exe（pio）与 build.platformio.env，不重复配置。
行为：
    rebuild=True  → 先 pio run（失败则不 upload），再 pio run -t upload；
    rebuild=False → 只 upload（PlatformIO 会在需要时自行增量构建）。
烧写前必须过 policy（action="deploy"），ask/deny 阻断。
成功判定：returncode == 0 且输出含 "SUCCESS"。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import policy, registry
from aiflow.core.result import make_denied, make_failure, make_success
from aiflow.tools.build_platformio import PlatformIOBuildAdapter, pio_env
from aiflow.tools.deploy import DeployAdapter

_TOOL = "deploy_platformio"
_SUCCESS_MARKER = "SUCCESS"


@registry.register_adapter(
    "deploy", "platformio",
    description="PlatformIO pio run -t upload (reuses build.exe / build.platformio.env)",
)
class PlatformIODeployAdapter(DeployAdapter):
    name = "platformio"
    # 本 adapter 的烧写参数来自 build 侧（pio 与 env），因此声明 build.exe。
    required_fields = {"build": ("exe",)}
    # pio upload 使用自身构建产物，不能接受任意 artifact 覆盖。
    artifact_supported = False

    @classmethod
    def validate(cls, profile: Any) -> list[str]:
        missing: list[str] = []
        if not str(getattr(profile.build, "exe", "") or "").strip():
            missing.append("build.exe")
        return missing

    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ):
        t0 = time.monotonic()
        err = self.artifact_override_error(artifact, _TOOL)
        if err is not None:
            return err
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
        upload_argv = [str(exe), "run"]
        if env_name:
            upload_argv += ["-e", env_name]
        upload_argv += ["-t", "upload"]

        ctx = policy.ActionContext(
            action="deploy",
            command=" ".join(upload_argv),
            project_root=Path(profile.root),
        )
        decision = policy.check(ctx)
        if decision.action in ("deny", "ask"):
            return make_denied(
                _TOOL,
                message=(
                    f"PlatformIO upload requires confirmation: {decision.reason}. "
                    "Approve with: aiflow policy approve deploy --scope project"
                ),
                policy_decision=decision,
            )

        build_info: dict | None = None
        if rebuild:
            build_result = PlatformIOBuildAdapter().build(profile, timeout=timeout)
            if not build_result.ok:
                err_msg = (
                    build_result.errors[0].message
                    if build_result.errors else "build failed"
                )
                return make_failure(
                    _TOOL,
                    errors=[{
                        "type": "build",
                        "message": f"rebuild failed (not uploading): {err_msg}",
                    }],
                    exit_code=build_result.exit_code,
                    raw_tail=build_result.raw_tail or "",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            build_info = build_result.data

        try:
            p = run_capture(
                upload_argv, cwd=str(profile.root),
                capture_output=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                _TOOL,
                errors=[{"type": "timeout", "message": f"pio upload timed out after {timeout}s"}],
                next_actions=["check probe/power/wiring; retry"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except OSError as e:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"cannot exec pio: {e}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        output = (p.stdout or "") + (p.stderr or "")
        upload_ok = p.returncode == 0 and _SUCCESS_MARKER in output
        data = {
            "adapter": "platformio",
            "env": env_name,
            "exit_code": p.returncode,
            "rebuild": rebuild,
            "upload_ok": upload_ok,
            "argv": upload_argv,
        }
        if build_info is not None:
            data["build"] = build_info

        if p.returncode != 0:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "deploy",
                    "message": f"pio upload exited with {p.returncode}: {output.strip()[:300]}",
                }],
                data=data,
                raw_tail=output,
                next_actions=["check probe/power/wiring; read raw_tail"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if _SUCCESS_MARKER not in output:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "deploy",
                    "message": (
                        "pio upload output missing SUCCESS marker "
                        "(not trusting returncode alone)"
                    ),
                }],
                data=data,
                raw_tail=output,
                next_actions=["read raw_tail; confirm upload tool actually ran"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        return make_success(
            _TOOL, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )