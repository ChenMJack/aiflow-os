"""OpenOCD flash deploy adapter（W6-2）。

位置：aiflow/tools/deploy_openocd.py —— 纯新增文件，不改 tools/deploy.py。
依赖：subprocess、pathlib、aiflow.core.registry/policy、aiflow.tools.deploy。
被依赖：deploy dispatcher 自动 import 触发注册（profile.deploy.adapter == "openocd"）。

配置（Profile v2）：
    deploy.artifact        固件（.elf/.hex/.bin；相对 profile.root 或 build dir）
    deploy.base_address    .bin 必填（OpenOCD program 无内嵌地址）
    probe.exe              openocd 可执行文件绝对路径
    probe.interface        interface/*.cfg（如 interface/stlink.cfg）
    probe.target           target/*.cfg（如 target/stm32f1x.cfg）
    deploy.verify_marker   可选：覆盖校验成功标记（工具版本差异）

命令：openocd -f <interface> -f <target> -c "program <fw> [<addr>] verify reset exit"
成功判定：returncode == 0 且输出含 "Verified OK"（可被 deploy.verify_marker 覆盖）。
只信 returncode 会放过"烧了但没校验"，因此 fail-closed。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import policy, registry
from aiflow.core.result import make_denied, make_failure, make_success
from aiflow.tools.deploy import DeployAdapter

_TOOL = "deploy_openocd"
_DEFAULT_VERIFY_MARKER = "Verified OK"


def _resolve_artifact(profile: Any, artifact: str) -> Path | None:
    p = Path(artifact)
    if p.is_absolute():
        return p if p.exists() else None
    candidates = [Path(profile.root) / p]
    for cfg in (
        getattr(profile, "build_target", None),
        getattr(profile, "build_host", None),
        getattr(profile, "build", None),
    ):
        bd = getattr(cfg, "build_dir", "") if cfg is not None else ""
        if bd:
            bd_path = Path(bd)
            if not bd_path.is_absolute():
                bd_path = Path(profile.root) / bd_path
            candidates.append(bd_path / p)
    for c in candidates:
        if c.exists():
            return c
    return None


def _probe_value(profile: Any, key: str) -> str:
    probe = getattr(profile, "probe", {}) or {}
    if not isinstance(probe, dict):
        return ""
    return str(probe.get(key) or "").strip()


@registry.register_adapter(
    "deploy", "openocd",
    description="OpenOCD flash: program <fw> [addr] verify reset exit",
)
class OpenOCDFlashAdapter(DeployAdapter):
    name = "openocd"
    required_fields = {"deploy": ("artifact",)}

    @classmethod
    def validate(cls, profile: Any) -> list[str]:
        missing: list[str] = []
        if not str(getattr(profile.deploy, "artifact", "") or "").strip():
            missing.append("deploy.artifact")
        for key in ("exe", "interface", "target"):
            if not _probe_value(profile, key):
                missing.append(f"probe.{key}")
        return missing

    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ):
        # 本版不做 rebuild：先 aiflow build，再 aiflow deploy（避免误烧旧固件）。
        t0 = time.monotonic()
        d = profile.deploy
        artifact_raw = str(artifact or d.artifact or "").strip()
        if not artifact_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.deploy.artifact missing"}],
                next_actions=["build first, then set deploy.artifact"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        exe_raw = _probe_value(profile, "exe")
        interface = _probe_value(profile, "interface")
        target = _probe_value(profile, "target")
        for key, value in (
            ("probe.exe", exe_raw), ("probe.interface", interface), ("probe.target", target),
        ):
            if not value:
                return make_failure(
                    _TOOL,
                    errors=[{"type": "env", "message": f"profile.{key} missing"}],
                    next_actions=[
                        "set probe.exe / probe.interface / probe.target in profile.yaml",
                    ],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
        exe = Path(exe_raw)
        if not exe.exists():
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"openocd not found: {exe}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        local_artifact = _resolve_artifact(profile, artifact_raw)
        if local_artifact is None:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"artifact not found: {artifact_raw}"}],
                next_actions=["aiflow build --profile <p> --target"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        base_address = str(getattr(d, "base_address", "") or "").strip()
        suffix = local_artifact.suffix.lower()
        if suffix == ".bin" and not base_address:
            return make_failure(
                _TOOL,
                errors=[{
                    "type": "env",
                    "message": "deploy.base_address required for .bin (OpenOCD has no embedded address)",
                }],
                next_actions=["set deploy.base_address, or deploy an .elf/.hex"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        command_parts = ["program", str(local_artifact)]
        if suffix == ".bin":
            command_parts.append(base_address)
        command_parts += ["verify", "reset", "exit"]
        command = " ".join(command_parts)

        ctx = policy.ActionContext(
            action="deploy",
            command=f"openocd {interface} {target} -c '{command}'",
            project_root=Path(profile.root),
        )
        decision = policy.check(ctx)
        if decision.action in ("deny", "ask"):
            return make_denied(
                _TOOL,
                message=(
                    f"OpenOCD flash requires confirmation: {decision.reason}. "
                    "Approve with: aiflow policy approve deploy --scope project"
                ),
                policy_decision=decision,
            )

        argv = [str(exe), "-f", interface, "-f", target, "-c", command]
        try:
            p = run_capture(
                argv, cwd=str(profile.root),
                capture_output=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                _TOOL,
                errors=[{"type": "timeout", "message": f"openocd timed out after {timeout}s"}],
                next_actions=["check probe/power/wiring"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except FileNotFoundError:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"openocd executable not found: {exe}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        output = (p.stdout or "") + (p.stderr or "")
        raw = (getattr(profile, "raw", {}) or {}).get("deploy", {}) or {}
        marker = str(raw.get("verify_marker") or _DEFAULT_VERIFY_MARKER).strip()
        verify_ok = marker in output
        data = {
            "adapter": "openocd",
            "artifact": str(local_artifact),
            "interface": interface,
            "target": target,
            "command": command,
            "argv": argv,
            "exit_code": p.returncode,
            "verify_ok": verify_ok,
            "verify_marker": marker,
        }
        if p.returncode != 0:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "flash",
                    "message": f"openocd exited with {p.returncode}: {output.strip()[:300]}",
                }],
                data=data,
                raw_tail=output,
                next_actions=["check probe/power/wiring; verify interface/target cfg"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not verify_ok:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "flash",
                    "message": (
                        f"openocd output missing verification marker {marker!r} "
                        "(not trusting returncode alone)"
                    ),
                }],
                data=data,
                raw_tail=output,
                next_actions=[
                    "read raw_tail; confirm 'verify' ran and base_address is correct",
                ],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        return make_success(
            _TOOL, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )