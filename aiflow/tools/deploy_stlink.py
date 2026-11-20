"""ST-Link flash deploy adapter（W6-2）。

位置：aiflow/tools/deploy_stlink.py —— 纯新增文件，不改 tools/deploy.py。
依赖：subprocess、pathlib、aiflow.core.registry/policy、aiflow.tools.deploy。
被依赖：deploy dispatcher 自动 import 触发注册（profile.deploy.adapter == "stlink"）。

支持两种 CLI（由 profile.probe.cli 选择，缺省按 exe 文件名推断）：
    st-flash    : st-flash --reset write <fw> <addr>          （Linux, stlink-tools）
    stlink-cli  : ST-LINK_CLI.exe -c SWD -P <fw> <addr> -V -Rst（Windows, ST 官方）

配置：
    deploy.artifact / deploy.base_address（必填）
    probe.exe（st-flash 或 ST-LINK_CLI.exe 绝对路径）
    probe.cli: st-flash | stlink-cli（可选）
    deploy.verify_marker（可选：覆盖成功标记）

成功判定：returncode == 0 且输出含工具校验标记；无法推断 CLI 或拿不到标记时失败关闭。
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

_TOOL = "deploy_stlink"
_SUPPORTED_CLIS = ("st-flash", "stlink-cli")
_MARKERS: dict[str, tuple[str, ...]] = {
    "st-flash": ("Flash written and verified", "Flash written"),
    "stlink-cli": ("Verification OK", "Programmed and verified"),
}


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


def _select_cli(profile: Any, exe: Path) -> tuple[str, str]:
    """返回 (cli, error)。cli ∈ st-flash/stlink-cli；error 非空表示无法确定。"""
    explicit = _probe_value(profile, "cli").lower()
    if explicit:
        if explicit in _SUPPORTED_CLIS:
            return explicit, ""
        return "", (
            f"unsupported probe.cli {explicit!r}; use st-flash or stlink-cli"
        )
    name = exe.name.lower()
    if "st-flash" in name:
        return "st-flash", ""
    if "st-link_cli" in name or "stlink_cli" in name or (
        "st-link" in name and "cli" in name
    ):
        return "stlink-cli", ""
    return "", (
        f"cannot infer probe.cli from exe name {exe.name!r}; "
        "set probe.cli: st-flash or stlink-cli"
    )


@registry.register_adapter(
    "deploy", "stlink",
    description="ST-Link flash: st-flash write / ST-LINK_CLI -P",
)
class StLinkFlashAdapter(DeployAdapter):
    name = "stlink"
    required_fields = {"deploy": ("artifact", "base_address")}

    @classmethod
    def validate(cls, profile: Any) -> list[str]:
        missing: list[str] = []
        d = profile.deploy
        if not str(getattr(d, "artifact", "") or "").strip():
            missing.append("deploy.artifact")
        if not str(getattr(d, "base_address", "") or "").strip():
            missing.append("deploy.base_address")
        if not _probe_value(profile, "exe"):
            missing.append("probe.exe")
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
        base_address = str(getattr(d, "base_address", "") or "").strip()

        if not artifact_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.deploy.artifact missing"}],
                next_actions=["build first, then set deploy.artifact"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not base_address:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.deploy.base_address missing"}],
                next_actions=["set deploy.base_address (e.g. 0x08000000)"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        exe_raw = _probe_value(profile, "exe")
        if not exe_raw:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": "profile.probe.exe missing"}],
                next_actions=["set probe.exe to st-flash or ST-LINK_CLI.exe"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        exe = Path(exe_raw)
        if not exe.exists():
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"ST-Link CLI not found: {exe}"}],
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

        cli, cli_err = _select_cli(profile, exe)
        if cli_err:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": cli_err}],
                next_actions=["add probe.cli: st-flash | stlink-cli"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        if cli == "st-flash":
            argv = [str(exe), "--reset", "write", str(local_artifact), base_address]
        else:
            argv = [
                str(exe), "-c", "SWD", "-P", str(local_artifact), base_address,
                "-V", "-Rst",
            ]

        ctx = policy.ActionContext(
            action="deploy",
            command=" ".join(argv),
            project_root=Path(profile.root),
        )
        decision = policy.check(ctx)
        if decision.action in ("deny", "ask"):
            return make_denied(
                _TOOL,
                message=(
                    f"ST-Link flash requires confirmation: {decision.reason}. "
                    "Approve with: aiflow policy approve deploy --scope project"
                ),
                policy_decision=decision,
            )

        try:
            p = run_capture(
                argv, cwd=str(profile.root),
                capture_output=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                _TOOL,
                errors=[{"type": "timeout", "message": f"ST-Link flash timed out after {timeout}s"}],
                next_actions=["check probe/power/wiring"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except FileNotFoundError:
            return make_failure(
                _TOOL,
                errors=[{"type": "env", "message": f"ST-Link CLI not found: {exe}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        output = (p.stdout or "") + (p.stderr or "")
        raw = (getattr(profile, "raw", {}) or {}).get("deploy", {}) or {}
        override = str(raw.get("verify_marker") or "").strip()
        markers = (override,) if override else _MARKERS[cli]
        verify_marker = next((m for m in markers if m in output), None)
        verify_ok = verify_marker is not None
        data = {
            "adapter": "stlink",
            "cli": cli,
            "artifact": str(local_artifact),
            "base_address": base_address,
            "argv": argv,
            "exit_code": p.returncode,
            "verify_ok": verify_ok,
            "verify_marker": verify_marker,
        }
        if p.returncode != 0:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "flash",
                    "message": f"ST-Link exited with {p.returncode}: {output.strip()[:300]}",
                }],
                data=data,
                raw_tail=output,
                next_actions=["check probe/power/wiring; verify base_address"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not verify_ok:
            return make_failure(
                _TOOL,
                exit_code=p.returncode,
                errors=[{
                    "type": "flash",
                    "message": (
                        "ST-Link output missing verification marker "
                        f"({', '.join(markers)}) (not trusting returncode alone)"
                    ),
                }],
                data=data,
                raw_tail=output,
                next_actions=[
                    "read raw_tail; confirm -V/verify ran and base_address is correct",
                ],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        return make_success(
            _TOOL, data=data, raw_tail=output,
            duration_ms=int((time.monotonic() - t0) * 1000),
        )