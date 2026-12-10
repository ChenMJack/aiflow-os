"""qmake build adapter：.pro 项目影子构建。
位置：aiflow/tools/build_qmake.py —— 跑 qmake + make，产物在 build/ 子目录。
依赖：subprocess、os、re、aiflow.core.policy、aiflow.tools.build.BuildAdapter。
被依赖：build dispatcher 自动 import 触发注册（_ensure_adapter_loaded）。
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from aiflow.core.proc import run_capture
from aiflow.core import policy, registry
from aiflow.core.result import make_failure, make_success
from aiflow.tools.build import BuildAdapter

_TARGET_RE = re.compile(r"^\s*TARGET\s*=\s*(\S+)", re.M)


@registry.register_adapter("build", "qmake", description="qmake build adapter (.pro, shadow build)")
class QMakeAdapter(BuildAdapter):
    name = "qmake"
    # v2 必须显式给 qmake + pro_file；v1 允许回退 PATH qmake + 根目录 *.pro
    required_fields = {"build": ("qmake", "pro_file")}

    @classmethod
    def validate(cls, profile, *, side=None):
        if side is None and profile.version == 1:
            return []
        return super().validate(profile, side=side)

    def _find_pro(self, profile) -> tuple[object, str]:
        """返回 (pro_path, error)。

        优先 build.pro_file（v2 侧或 v1），否则 glob 根目录 *.pro。
        P2-18：根目录有多个 .pro 且未显式配置时报错，不静默取第一个。
        """
        custom = profile.build.pro_file
        if custom:
            p = Path(custom)
            if not p.is_absolute():
                p = profile.root / custom
            if p.exists():
                return p, ""
        # v1 兼容：raw build.pro_file
        raw_custom = (profile.raw.get("build") or {}).get("pro_file")
        if raw_custom:
            p = profile.root / raw_custom
            if p.exists():
                return p, ""
        pros = sorted(profile.root.glob("*.pro"))
        if not pros:
            return None, ""
        if len(pros) > 1:
            names = ", ".join(p.name for p in pros)
            return None, (
                f"multiple .pro files found ({names}); set build.pro_file "
                "to choose one explicitly"
            )
        return pros[0], ""

    def _target_of(self, pro_path) -> str:
        try:
            text = pro_path.read_text(encoding="utf-8", errors="replace")
            m = _TARGET_RE.search(text)
            if m:
                return m.group(1)
        except OSError:
            pass
        return pro_path.stem

    def build(self, profile, timeout: int = 600):
        tool_name = "build_qmake"

        pro, error = self._find_pro(profile)
        if pro is None:
            if error:
                return make_failure(
                    tool_name,
                    errors=[{"type": "env", "message": error}],
                    next_actions=[
                        "set build.pro_file (or build.target.pro_file) to one of the listed .pro files",
                    ],
                )
            return make_failure(
                tool_name,
                errors=[{"type": "env", "message": "no .pro file found in project root (set build.pro_file to specify)"}],
            )

        env = os.environ.copy()
        if profile.build.toolchain.path:
            env["PATH"] = os.pathsep.join(
                [str(profile.build.toolchain.path), env.get("PATH", "")]
            )

        if profile.build.build_dir:
            build_dir = Path(profile.build.build_dir)
            if not build_dir.is_absolute():
                build_dir = profile.root / build_dir
        else:
            build_dir = profile.root / "build"
        build_dir.mkdir(parents=True, exist_ok=True)

        # 固定 argv（qmake + make），与 cmake argv 分支一致：直接 allow
        decision = policy.PolicyDecision(action="allow", mode="allow", reason="argv build mode")

        raw_logs: list[str] = []

        # qmake（v2 kit：绝对 qmake + -spec + qmake_args + DEFINES + sysroot）
        qmake_bin = profile.build.qmake or "qmake"
        qmake_argv = [qmake_bin, str(pro)]
        if profile.build.spec:
            qmake_argv += ["-spec", profile.build.spec]
        qmake_argv += list(profile.build.qmake_args)
        qmake_argv += [f"DEFINES+={d}" for d in profile.build.defines]
        # 注意：不要向 qmake 传 -sysroot（部分交叉 qmake 不识别）。
        # 目标 sysroot 由 kit 的 mkspec/QT_SYSROOT 自动注入编译/链接参数；
        # profile.build.sysroot 仅用于 doctor 校验与 debug 的 set sysroot。
        try:
            p = run_capture(
                qmake_argv, cwd=str(build_dir), env=env,
                capture_output=True, timeout=timeout, start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": f"qmake timed out after {timeout}s"}])
        except FileNotFoundError:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "env",
                    "message": (
                        f"qmake not found: {qmake_bin} "
                        "(set build.qmake to an absolute path, or build.toolchain.path)"
                    ),
                }],
                next_actions=["check profile build.qmake / build.toolchain.path"],
            )
        except Exception as e:
            return make_failure(tool_name, errors=[{"type": "build", "message": str(e)}])
        raw_logs.append(f"$ {' '.join(qmake_argv)}\n{p.stdout}\n{p.stderr}")
        if p.returncode != 0:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": f"qmake failed (exit {p.returncode})"}],
                exit_code=p.returncode, raw_tail="\n\n".join(raw_logs), policy_decision=decision,
            )

        # make
        jobs = os.cpu_count() or 1
        make_argv = ["make", f"-j{jobs}"]
        try:
            p = run_capture(
                make_argv, cwd=str(build_dir), env=env,
                capture_output=True, timeout=timeout, start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": f"make timed out after {timeout}s"}])
        except Exception as e:
            return make_failure(tool_name, errors=[{"type": "build", "message": str(e)}])
        raw_logs.append(f"$ make -j{jobs}\n{p.stdout}\n{p.stderr}")
        if p.returncode != 0:
            return make_failure(
                tool_name,
                errors=[{"type": "build", "message": f"make failed (exit {p.returncode})"}],
                exit_code=p.returncode, raw_tail="\n\n".join(raw_logs), policy_decision=decision,
            )

        target = profile.build.target or self._target_of(pro)
        artifact = build_dir / target
        artifact_path = str(artifact) if artifact.exists() else None

        return make_success(
            tool_name,
            data={
                "adapter": "qmake", "exit_code": 0,
                "pro": str(pro), "build_dir": str(build_dir),
                "target": target, "artifact": artifact_path,
                "qmake": qmake_bin,
                "spec": profile.build.spec,
                "defines": list(profile.build.defines),
                "qmake_args": list(profile.build.qmake_args),
                "sysroot": profile.build.sysroot,
            },
            raw_tail="\n\n".join(raw_logs),
            policy_decision=decision,
        )
