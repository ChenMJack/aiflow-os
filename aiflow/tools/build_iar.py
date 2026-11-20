"""IAR headless build adapter（W2-1）。

位置：aiflow/tools/build_iar.py —— 纯新增文件，不改 tools/build.py。
依赖：subprocess、pathlib、aiflow.core.registry、aiflow.tools.build。
被依赖：build dispatcher 自动 import 触发注册（profile.build.adapter == "iar"）。

配置（Profile v2 build.target；v1 可回退 raw build.iar）：
    exe:      IarBuild.exe 绝对路径（D500 必须 7.3，9.2 缺 core_cmFunc.h）
    project:  .ewp 路径（相对 profile.root 或绝对）
    config:   Flash / Debuf_Flash
    artifact: 产物（相对 project.root，或 $PROJ_DIR$ 附近；用存在者）

成功判定：returncode == 0 且输出 Errors: 0（能解析时）。IAR 的 returncode
在部分版本不可靠，因此同时看错误计数；没有计数时退回 returncode。
"""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import registry
from aiflow.core.result import Status, make_failure, make_success
from aiflow.tools.build import BuildAdapter

_ERRORS_RE = re.compile(r"Errors?\s*[:=]\s*(\d+)", re.I)
_WARNINGS_RE = re.compile(r"Warnings?\s*[:=]\s*(\d+)", re.I)


def _first_int(rx: re.Pattern[str], text: str) -> int | None:
    m = rx.search(text or "")
    return int(m.group(1)) if m else None


def _resolve_artifact(profile: Any, project: Path, artifact: str) -> Path | None:
    if not artifact:
        return None
    p = Path(artifact)
    if p.is_absolute():
        return p if p.exists() else None
    for base in (Path(profile.root), project.parent, project.parent.parent):
        candidate = base / p
        if candidate.exists():
            return candidate
    return None


@registry.register_adapter(
    "build", "iar",
    description="IAR IarBuild.exe headless (D500: 7.3, -build Flash)",
)
class IarAdapter(BuildAdapter):
    name = "iar"
    required_fields = {"build": ("exe", "project", "config")}

    @classmethod
    def validate(cls, profile: Any, *, side: str | None = None) -> list[str]:
        if side is None and profile.version == 1:
            return []
        return super().validate(profile, side=side)

    def build(self, profile: Any, timeout: int = 600) -> ToolResult:
        t0 = time.monotonic()
        tool_name = "build_iar"

        raw_build = (getattr(profile, "raw", {}) or {}).get("build", {}) or {}
        iar_raw = raw_build.get("iar") or {}
        cfg = getattr(profile, "build", None)

        exe_raw = str(
            getattr(cfg, "exe", "") or iar_raw.get("exe") or ""
        ).strip()
        project_raw = str(
            getattr(cfg, "project", "") or iar_raw.get("project") or ""
        ).strip()
        config = str(
            getattr(cfg, "config", "") or iar_raw.get("config") or ""
        ).strip()
        artifact_raw = str(
            getattr(cfg, "artifact", "") or iar_raw.get("artifact") or ""
        ).strip()

        if not exe_raw:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.exe (IarBuild.exe) missing"}],
                next_actions=["set build.target.exe to IarBuild.exe 7.3 absolute path"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not project_raw:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.project (.ewp) missing"}],
                next_actions=["set build.target.project (relative to profile.root or absolute)"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not config:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.config missing"}],
                next_actions=["set build.target.config (e.g. Flash / Debuf_Flash)"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        exe = Path(exe_raw)
        if not exe.exists():
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f"IarBuild.exe not found: {exe}"}],
                next_actions=["check build.target.exe (D500 uses IAR 7.3, not 9.2)"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        project = Path(project_raw)
        if not project.is_absolute():
            project = Path(profile.root) / project
        if not project.exists():
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f".ewp not found: {project}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        argv = [str(exe), str(project), "-build", config]
        try:
            p = run_capture(
                argv, cwd=str(project.parent), capture_output=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                tool_name,
                errors=[{"type": "timeout", "message": f"IarBuild timed out after {timeout}s"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except FileNotFoundError:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f"IarBuild not executable: {exe}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except Exception as e:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": str(e)}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        output = (p.stdout or "") + (p.stderr or "")
        errors = _first_int(_ERRORS_RE, output)
        warnings = _first_int(_WARNINGS_RE, output)
        artifact = _resolve_artifact(profile, project, artifact_raw)
        data = {
            "adapter": "iar", "command": argv, "exit_code": p.returncode,
            "errors": errors, "warnings": warnings,
            "artifact": str(artifact) if artifact else None,
            "project": str(project), "config": config,
        }
        failed = p.returncode != 0 or (errors is not None and errors > 0)
        if failed:
            return make_failure(
                tool_name,
                status=Status.FAILED,
                errors=[{
                    "type": "build",
                    "message": (
                        f"IAR build failed (exit {p.returncode}, errors {errors}, "
                        f"warnings {warnings})"
                    ),
                }],
                exit_code=p.returncode,
                data=data,
                raw_tail=output,
                next_actions=[
                    "read the first error in raw_tail",
                    "D500: use IAR 7.3 (9.2 lacks core_cmFunc.h)",
                ],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        return make_success(
            tool_name, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )