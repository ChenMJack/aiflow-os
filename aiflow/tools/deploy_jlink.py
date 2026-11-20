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
    loadfile <artifact>; VerifyBin <bin>, <base>; r; g; exit

为什么需要 VerifyBin：
    J-Link Commander 的 LoadFile 只打印 "Downloading file ... O.K."，不校验；
    Commander 也没有 .axf/.elf 的 verify 命令，只有 VerifyBin <bin>, <addr>，
    实测 V9.80 输出 "Verify successful."（旧日志里的 "Verify OK" 来自 Keil 烧写日志）。
    因此 .axf/.elf 先用 fromelf 转 .bin 再 VerifyBin；.bin 直接 VerifyBin。
成功判定：returncode == 0 且输出含 "Verify successful." 或 "Verify OK"。
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import paths, policy, registry
from aiflow.core.result import (
    Status,
    make_denied,
    make_failure,
    make_success,
)
from aiflow.tools.deploy import DeployAdapter

_TOOL = "deploy_jlink"

# JLink Commander 的校验成功标记：V9.80 为 "Verify successful."，
# 旧版/Keil 日志为 "Verify OK"。
_VERIFY_MARKERS = ("Verify successful", "Verify OK")
_ELF_SUFFIXES = (".axf", ".elf", ".out")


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


def _resolve_verify_image(
    profile: Any, local_artifact: Path, script_dir: Path,
) -> tuple[Path | None, str]:
    """返回供 VerifyBin 使用的 .bin 路径；无法校验时返回 (None, 原因)。

    优先级：deploy.verify_bin → 本身就是 .bin → .axf/.elf 用 deploy.fromelf 转换。
    无法校验时失败关闭（不烧写、也不静默放行）。
    """
    d = profile.deploy
    verify_bin_raw = str(getattr(d, "verify_bin", "") or "").strip()
    if verify_bin_raw:
        p = Path(verify_bin_raw)
        if not p.is_absolute():
            p = Path(profile.root) / p
        if not p.exists():
            return None, f"deploy.verify_bin not found: {p}"
        return p, ""

    suffix = local_artifact.suffix.lower()
    if suffix == ".bin":
        return local_artifact, ""
    if suffix not in _ELF_SUFFIXES:
        return None, (
            f"cannot verify {suffix or 'file'} with JLink Commander; "
            "set deploy.verify_bin or deploy an .axf/.elf/.bin"
        )

    fromelf_raw = str(getattr(d, "fromelf", "") or "").strip()
    if not fromelf_raw:
        return None, (
            "deploy.fromelf missing: required to convert "
            f"{suffix} to .bin for VerifyBin"
        )
    fromelf = Path(fromelf_raw)
    if not fromelf.exists():
        return None, f"fromelf not found: {fromelf}"

    bin_path = script_dir / f"{local_artifact.stem}-verify.bin"
    try:
        p = run_capture(
            [str(fromelf), "--bin", "--output", str(bin_path), str(local_artifact)],
            capture_output=True, timeout=120,
        )
    except (subprocess.TimeoutExpired, OSError) as e:
        return None, f"fromelf failed: {e}"
    if p.returncode != 0:
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        return None, f"fromelf exited with {p.returncode}: {out[:300]}"
    if not bin_path.exists() or bin_path.stat().st_size == 0:
        return None, f"fromelf produced no bin: {bin_path}"
    return bin_path, ""


@registry.register_adapter(
    "deploy", "jlink",
    description="JLink Commander flash: loadfile + VerifyBin + r + g",
)
class JLinkFlashAdapter(DeployAdapter):
    name = "jlink"
    required_fields = {"deploy": ("device",)}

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

        # 先确定校验镜像：拿不到就失败关闭，避免"烧了但没校验"。
        verify_path, verify_err = _resolve_verify_image(
            profile, local_artifact, script_dir,
        )
        if verify_path is None:
            return make_failure(
                _TOOL,
                errors=[{"type": "flash", "message": verify_err}],
                next_actions=[
                    "set deploy.fromelf (fromelf.exe) and deploy.base_address",
                    "or set deploy.verify_bin to a prebuilt .bin",
                ],
            )
        base_address = str(getattr(d, "base_address", "") or "0").strip() or "0"

        script_path = script_dir / f"jlink-flash-{time.strftime('%Y%m%d-%H%M%S')}.jlink"
        script = "\n".join([
            f"device {device}",
            f"si {interface}",
            f"speed {speed}",
            "connect",
            "halt",
            f"loadfile {local_artifact}",
            f"VerifyBin {verify_path}, {base_address}",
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
            p = run_capture(
                argv, capture_output=True, 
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
        verify_marker = next((m for m in _VERIFY_MARKERS if m in output), None)
        verify_ok = verify_marker is not None
        data = {
            "adapter": "jlink", "artifact": str(local_artifact),
            "device": device, "interface": interface, "speed": speed,
            "script": str(script_path), "exit_code": p.returncode,
            "verify_bin": str(verify_path), "base_address": base_address,
            "verify_ok": verify_ok, "verify_marker": verify_marker,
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
                    "message": (
                        "JLink output missing verification marker "
                        "('Verify successful.' / 'Verify OK') "
                        "(not trusting returncode alone)"
                    ),
                }],
                data=data,
                raw_tail=output,
                next_actions=[
                    "read raw_tail; confirm VerifyBin ran and base_address is correct",
                ],
            )
        return make_success(
            _TOOL, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )