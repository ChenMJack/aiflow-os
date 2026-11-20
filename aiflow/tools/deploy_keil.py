"""Keil UV4 flash deploy adapter（阶段 7 MCU 支持）。

位置：aiflow/tools/deploy_keil.py —— 纯新增文件，不改 tools/deploy.py。
被 import 时自动注册到 registry；profile.deploy.adapter == "keil" 时由 deploy() 派发。

配置：复用 profile.raw["build"]["keil"] 的 uv4_path/project/target，不重复配。
    理由：烧写和编译用同一个 Keil 工程、同一个 JLink、同一个 target，重复配置反而易错。

成功判定（依赖 log，不依赖 exit code）：
    实测 UV4.exe -f 的返回码不可靠，但日志里必有 "Flash Load finished"。
    命中该字符串才算 flash 成功；同时记录 "Verify OK" 是否出现作为辅助信息。

rebuild=True 时的行为：
    先调 KeilAdapter().build(profile) 编译，编译失败直接返回（不会 flash 旧固件）。
    这跟"先 build 后 flash"的工程习惯一致，避免烧写陈旧代码。
"""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import policy, registry
from aiflow.core.result import ToolResult, make_denied, make_failure, make_success
from aiflow.tools.build_keil import KeilAdapter as _KeilBuildAdapter
from aiflow.tools.build_keil import _read_targets_from_uvprojx
from aiflow.tools.deploy import DeployAdapter


_FLASH_OK_RE = re.compile(r"Flash Load finished")
_VERIFY_OK_RE = re.compile(r"Verify OK")


@registry.register_adapter(
    "deploy", "keil",
    version="0.1.0",
    description="Keil UV4 flash adapter (Windows, UV4.exe -f; reuses build.keil config)",
)
class KeilDeployAdapter(DeployAdapter):
    name = "keil"
    # 烧写对象来自 build.keil / build.target 工程配置，不能接受任意 artifact 覆盖。
    artifact_supported = False

    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ) -> ToolResult:
        t0 = time.monotonic()
        tool_name = "deploy_keil"
        err = self.artifact_override_error(artifact, tool_name)
        if err is not None:
            return err

        raw_build = (getattr(profile, "raw", {}) or {}).get("build", {}) or {}
        keil = raw_build.get("keil") or {}
        cfg = getattr(profile, "build", None)
        # v2: build.target.exe/project/target_name；v1: build.keil.*
        uv4_raw = str(
            getattr(cfg, "exe", "") or keil.get("uv4_path") or ""
        ).strip()
        project_raw = str(
            getattr(cfg, "project", "") or keil.get("project") or ""
        ).strip()
        target_opt = str(
            getattr(cfg, "target_name", "") or keil.get("target") or ""
        ).strip()

        if not uv4_raw:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.keil.uv4_path missing"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not project_raw:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.keil.project missing"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        uv4 = Path(uv4_raw)
        project = Path(project_raw)
        if not project.is_absolute():
            project = Path(profile.root) / project
        if not project.exists():
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f".uvprojx not found: {project}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        target = target_opt
        if not target:
            try:
                targets = _read_targets_from_uvprojx(project)
            except Exception as e:
                return make_failure(
                    tool_name,
                    errors=[{"type": "build", "message": f"failed to read targets: {e}"}],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            if not targets:
                return make_failure(
                    tool_name,
                    errors=[{"type": "build", "message": "no <TargetName> in .uvprojx"}],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            target = targets[0]

        # W0：烧写是不可逆副作用，必须先过 policy；ask 与 deny 都阻断。
        ctx = policy.ActionContext(
            action="deploy",
            command=f"UV4.exe -f {project} -t {target}",
            project_root=Path(profile.root),
        )
        decision = policy.check(ctx)
        if decision.action in ("deny", "ask"):
            return make_denied(
                tool_name,
                message=(
                    f"deploy_keil requires confirmation: {decision.reason}. "
                    "Approve with: aiflow policy approve deploy --scope global"
                ),
                policy_decision=decision,
            )

        # rebuild 前置：build 失败直接返回，不 flash 旧固件
        build_info: dict | None = None
        if rebuild:
            build_result = _KeilBuildAdapter().build(profile, timeout=timeout)
            if not build_result.ok:
                err_msg = build_result.errors[0].message if build_result.errors else "build failed"
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "build",
                        "message": f"rebuild failed (not flashing): {err_msg}",
                    }],
                    exit_code=build_result.exit_code,
                    raw_tail=build_result.raw_tail or "",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            build_info = build_result.data

        # flash
        objects_dir = project.parent / "Objects"
        log_path = objects_dir / f"flash_{target}.log"
        # W3：先删旧 flash log，避免失败时把上次的 "Verify OK" 当本次成功
        objects_dir.mkdir(parents=True, exist_ok=True)
        if log_path.exists():
            try:
                log_path.unlink()
            except OSError as e:
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "env",
                        "message": f"cannot remove old flash log {log_path}: {e}",
                    }],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )

        try:
            returncode, log_text = self._invoke_uv4_flash(
                uv4=uv4, project=project, target=target,
                log_path=log_path, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                tool_name,
                errors=[{"type": "timeout", "message": f"UV4 flash timed out after {timeout}s"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except FileNotFoundError as e:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f"cannot exec UV4: {e}"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        flash_ok = _FLASH_OK_RE.search(log_text) is not None
        verify_ok = _VERIFY_OK_RE.search(log_text) is not None
        full_raw = (
            f"target={target} exit={returncode} "
            f"flash_ok={flash_ok} verify_ok={verify_ok}\n--- log ---\n{log_text}"
        )

        if not flash_ok:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "deploy",
                    "message": (
                        f"keil flash failed: target={target} "
                        f"flash_ok={flash_ok} verify_ok={verify_ok} exit={returncode}"
                    ),
                }],
                exit_code=returncode,
                raw_tail=full_raw[-4000:],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        data: dict[str, Any] = {
            "adapter": "keil",
            "target": target,
            "verify_ok": verify_ok,
            "log_path": str(log_path),
            "exit_code": returncode,
        }
        if build_info is not None:
            data["build"] = {
                "target": build_info.get("target"),
                "axf": build_info.get("axf"),
                "incremental": not bool(build_info.get("axf")),
            }

        return make_success(
            tool_name,
            data=data,
            raw_tail=full_raw[-4000:],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    def _invoke_uv4_flash(
        self, *, uv4: Path, project: Path, target: str,
        log_path: Path, timeout: int,
    ) -> tuple[int, str]:
        """抽出便于单测 mock。返回 (returncode, log_text)。"""
        argv = [str(uv4), "-f", str(project), "-t", target, "-j0", "-o", str(log_path)]
        p = run_capture(
            argv,
            cwd=str(project.parent),
            capture_output=True, timeout=timeout,
            start_new_session=True,
        )
        log_text = ""
        if log_path.exists():
            log_text = log_path.read_text(encoding="utf-8", errors="replace")
        return p.returncode, log_text
