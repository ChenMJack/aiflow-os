"""JLink flash deploy adapter（W2-2）。

位置：aiflow/tools/deploy_jlink.py —— 纯新增文件，不改 tools/deploy.py。
依赖：subprocess、pathlib、aiflow.core.registry、aiflow.core.policy、
      aiflow.core.paths、aiflow.tools.deploy。
被依赖：deploy dispatcher 自动 import 触发注册（deploy.adapter == "jlink"）。

配置（Profile v2）：
    deploy.artifact / deploy.device / deploy.interface / deploy.speed
    probe.exe（JLink.exe 绝对路径）

脚本模板（实测 HC32 / D500 可用）：
    device <device>; si SWD; speed 4000; connect; halt;
    loadfile <artifact>; r; g; exit
成功判定：returncode == 0 且输出含 "Verify OK"（不只看 returncode）。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core import paths, policy, registry
from aiflow.core.result import (
    Status,
    make_denied,
    make_failure,
    make_success,
)
from aiflow.tools.deploy import DeployAdapter

_TOOL = "deploy_jlink"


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


@registry.register_adapter(
    "deploy", "jlink",
    description="JLink Commander flash: loadfile + r + g + Verify OK",
)
class JLinkFlashAdapter(DeployAdapter):
    name = "jlink"

    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ):
        t0 = time.monotonic()
        # 本版不做 rebuild：请先 aiflow build，再 aiflow deploy（避免误烧旧固件）。
        d = profile.deploy
        artifact_raw = str(artifact or d.artifact or "").strip()
        device = str(d.device or "").strip()
        interface = str(d.interface or "SWD").strip()
        speed = int(d.speed or 4000)

        if not artifact_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.deploy.artifact missing"}],
                next_actions=["build first, then set deploy.artifact"],
            )
        if not device:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.deploy.device missing"}],
                next_actions=["set deploy.device (e.g. LPC1765 / Cortex-M0)"],
            )

        probe = (getattr(profile, "probe", {}) or {})
        jlink_raw = str(
            probe.get("exe")
            or (getattr(profile, "raw", {}) or {}).get("probe", {}).get("exe")
            or ""
        ).strip()
        if not jlink_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.probe.exe (JLink.exe) missing"}],
                next_actions=["set probe.exe to JLink.exe absolute path"],
            )
        jlink = Path(jlink_raw)
        if not jlink.exists():
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"JLink.exe not found: {jlink}"}],
            )

        local_artifact = _resolve_artifact(profile, artifact_raw)
        if local_artifact is None:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"artifact not found: {artifact_raw}"}],
                next_actions=["aiflow build --profile <p> --target"],
            )

        ctx = policy.ActionContext(
            action="deploy",
            command=f"JLink flash {local_artifact} device={device}",
            project_root=Path(profile.root),
        )
        decision = policy.check(ctx)
        if decision.action in ("deny", "ask"):
            return make_denied(
                _TOOL,
                message=(
                    f"JLink flash requires confirmation: {decision.reason}. "
                    "Approve with: aiflow policy approve deploy --scope project"
                ),
                policy_decision=decision,
            )

        script_dir = paths.default_workspace_dir(profile.root) / "artifacts"
        script_dir.mkdir(parents=True, exist_ok=True)
        script_path = script_dir / f"jlink-flash-{time.strftime('%Y%m%d-%H%M%S')}.jlink"
        script = "\n".join([
            f"device {device}",
            f"si {interface}",
            f"speed {speed}",
            "connect",
            "halt",
            f"loadfile {local_artifact}",
            "r",
            "g",
            "exit",
        ]) + "\n"
        script_path.write_text(script, encoding="utf-8")

        argv = [
            str(jlink), "-CommanderScript", str(script_path),
            "-ExitOnError", "1", "-NoGui", "1",
        ]
        try:
            p = subprocess.run(
                argv, capture_output=True, text=True,
                timeout=timeout, cwd=str(script_dir),
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                _TOOL,
                errors=[{"type": "timeout", "message": f"JLink timed out after {timeout}s"}],
                next_actions=["check probe/power/wiring"],
            )
        except FileNotFoundError:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"JLink executable not found: {jlink}"}],
            )

        output = (p.stdout or "") + (p.stderr or "")
        verify_ok = "Verify OK" in output
        data = {
            "adapter": "jlink", "artifact": str(local_artifact),
            "device": device, "interface": interface, "speed": speed,
            "script": str(script_path), "exit_code": p.returncode,
            "verify_ok": verify_ok,
        }
        if p.returncode != 0:
            return make_failure(
                _TOOL,
                status=Status.FAILED,
                exit_code=p.returncode,
                errors=[{
                    "type": "flash",
                    "message": f"JLink exited with {p.returncode}: {output.strip()[:300]}",
                }],
                data=data,
                raw_tail=output,
                next_actions=["check board power/probe/device", "retry with Cortex-M3 if LPC1765 fails"],
            )
        if not verify_ok:
            return make_failure(
                _TOOL,
                status=Status.FAILED,
                errors=[{
                    "type": "flash",
                    "message": "JLink output missing 'Verify OK' (not trusting returncode alone)",
                }],
                data=data,
                raw_tail=output,
                next_actions=["read raw_tail; check loadfile path/device"],
            )
        return make_success(
            _TOOL, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )