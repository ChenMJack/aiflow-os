"""Keil UV4 build adapter（阶段 7 MCU 支持）。

位置：aiflow/tools/build_keil.py —— 纯新增文件，不改 tools/build.py。
被 import 时自动注册到 registry；profile.build.adapter == "keil" 时由 build() 派发。

配置（profile.raw["build"]["keil"]）：
    uv4_path:  E:/soltware/Keil5/Self/CORE/UV4/UV4.exe
    project:   wirelessLed.uvprojx    # 相对 profile.root，或绝对路径
    target:    null                   # 可选；null 时自动读 .uvprojx 的第一个 <TargetName>

为什么走 profile.raw 而不是 profile.build.keil：
    BuildConfig dataclass 没有 keil 字段；走 raw 不需要改 profile.py，不破现有测试。
    与 cmake adapter 的 steps/toolchain 字段互不干扰。

为什么必须检查 axf mtime + log "0 Error(s)"：
    UV4.exe 返回码不可靠（可能 exit=0 但没重编译，也可能 exit=1 但实际成功）。
    见 PROGRESS §7-1 同类问题。
"""
from __future__ import annotations

import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import registry
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.tools.build import BuildAdapter


_ZERO_ERRORS_RE = re.compile(r"(?<!\d)0 Error\(s\)")


def _read_targets_from_uvprojx(uvprojx: Path) -> list[str]:
    """从 .uvprojx 读全部 <TargetName>。支持 utf-8-sig/utf-8/gbk。"""
    raw = uvprojx.read_bytes()
    text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError(f"cannot decode {uvprojx} (tried utf-8-sig/utf-8/gbk)")
    tree = ET.fromstring(text)
    out: list[str] = []
    for el in tree.iter("TargetName"):
        t = (el.text or "").strip()
        if t:
            out.append(t)
    return out


@registry.register_adapter(
    "build", "keil",
    version="0.1.0",
    description="Keil UV4 build adapter (Windows, UV4.exe -b; auto-reads TargetName)",
)
class KeilAdapter(BuildAdapter):
    name = "keil"
    required_fields = {"build": ("exe", "project")}

    @classmethod
    def validate(cls, profile: Any, *, side: str | None = None) -> list[str]:
        if profile.version == 1:
            raw_build = (getattr(profile, "raw", {}) or {}).get("build", {}) or {}
            keil = raw_build.get("keil") or {}
            missing: list[str] = []
            uv4 = str(keil.get("uv4_path") or getattr(profile.build, "exe", "") or "").strip()
            project = str(keil.get("project") or getattr(profile.build, "project", "") or "").strip()
            if not uv4:
                missing.append("build.keil.uv4_path")
            if not project:
                missing.append("build.keil.project")
            return missing
        return super().validate(profile, side=side)

    def build(self, profile: Any, timeout: int = 600) -> ToolResult:
        t0 = time.monotonic()
        tool_name = "build_keil"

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
                next_actions=["set profile.build.keil.uv4_path (e.g. E:/Keil5/UV4/UV4.exe)"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        if not project_raw:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "profile.build.keil.project missing"}],
                next_actions=["set profile.build.keil.project (relative to profile.root, or absolute .uvprojx path)"],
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
                next_actions=["verify profile.build.keil.project path, or run aiflow init to regenerate profile"],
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
                    next_actions=["check .uvprojx encoding (utf-8/utf-8-sig/gbk) or set profile.build.keil.target explicitly"],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            if not targets:
                return make_failure(
                    tool_name,
                    errors=[{"type": "build", "message": "no <TargetName> in .uvprojx"}],
                    next_actions=["set profile.build.keil.target to a valid target name from the .uvprojx"],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            target = targets[0]

        objects_dir = project.parent / "Objects"
        log_path = objects_dir / f"build_{target}.log"

        # P1-16：构建前删除旧日志。UV4 若因工程配置错误等原因未写新日志，
        # 旧日志残留的 "0 Error(s)" 会让 has_zero_errors 误判本次构建成功。
        try:
            if log_path.exists():
                log_path.unlink()
        except OSError as e:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "build",
                    "message": f"cannot remove stale log {log_path}: {e}",
                }],
                next_actions=[
                    f"check write permission on {log_path.parent} or remove the stale log manually",
                ],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        try:
            returncode, log_text, axf_updated = self._invoke_uv4(
                uv4=uv4, project=project, target=target,
                log_path=log_path, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return make_failure(
                tool_name,
                errors=[{"type": "timeout", "message": f"UV4 timed out after {timeout}s"}],
                next_actions=[f"increase timeout (current {timeout}s) or check UV4 process for hangs"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
        except FileNotFoundError as e:
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": f"cannot exec UV4: {e}"}],
                next_actions=["verify UV4.exe path is executable and not locked by another process"],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        has_zero_errors = _ZERO_ERRORS_RE.search(log_text) is not None
        success = has_zero_errors and (bool(axf_updated) or returncode == 0)
        full_raw = f"target={target} exit={returncode} axf_updated={axf_updated}\n--- log ---\n{log_text}"

        if not success:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "build",
                    "message": (
                        f"keil build failed: target={target} "
                        f"zero_errors={has_zero_errors} axf_updated={bool(axf_updated)} exit={returncode}"
                    ),
                }],
                next_actions=[
                    "inspect raw_tail for compile/link errors, or verify the Keil target name and toolchain",
                ],
                exit_code=returncode,
                raw_tail=full_raw[-4000:],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        return make_success(
            tool_name,
            data={
                "adapter": "keil",
                "target": target,
                "axf": axf_updated,
                "log_path": str(log_path),
                "exit_code": returncode,
            },
            raw_tail=full_raw[-4000:],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    def _invoke_uv4(
        self, *, uv4: Path, project: Path, target: str,
        log_path: Path, timeout: int,
    ) -> tuple[int, str, list[str]]:
        """抽出便于单测 mock。返回 (returncode, log_text, axf_updated)。"""
        objects_dir = project.parent / "Objects"
        before_mtime: dict[Path, float] = {}
        if objects_dir.exists():
            for axf in objects_dir.glob("*.axf"):
                before_mtime[axf] = axf.stat().st_mtime

        argv = [str(uv4), "-b", str(project), "-t", target, "-j0", "-o", str(log_path)]
        p = run_capture(
            argv,
            cwd=str(project.parent),
            capture_output=True, timeout=timeout,
            start_new_session=True,
        )

        log_text = ""
        if log_path.exists():
            log_text = log_path.read_text(encoding="utf-8", errors="replace")

        axf_updated: list[str] = []
        if objects_dir.exists():
            for axf in objects_dir.glob("*.axf"):
                new = axf.stat().st_mtime
                if axf not in before_mtime or new > before_mtime[axf]:
                    axf_updated.append(str(axf))
        return p.returncode, log_text, axf_updated
