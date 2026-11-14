"""SSH deploy adapter：上传产物到远程主机，可选重启服务。
位置：aiflow/tools/deploy_ssh.py —— deploy dispatcher 按 profile.deploy.adapter=="ssh" 派发到此。
依赖：subprocess、aiflow.core.policy、aiflow.core.registry、aiflow.tools.deploy.DeployAdapter。
被依赖：deploy dispatcher 自动 import 触发注册（_ensure_adapter_loaded）。

产物来源（按优先级）：
  1) rebuild=True 时 build 结果里的 data["artifact"]（qmake adapter 会返回）
  2) profile.deploy.local_artifact（显式配置，相对 project.root 或绝对路径）
两者都没有则失败，不猜路径。

rollback_cmd 本版不调：失败回滚策略（scp 失败还是 restart 失败回滚）需单独设计。
"""
from __future__ import annotations

import importlib
import shlex
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from aiflow.core import policy, registry
from aiflow.core.result import make_failure, make_success
from aiflow.tools.deploy import DeployAdapter


def _run_build(profile: Any, timeout: int):
    """按 profile.build.adapter 跑 build（复用 adapter 对象，不需 profile_path）。"""
    name = (profile.build.adapter or "cmake").strip()
    try:
        importlib.import_module(f"aiflow.tools.build_{name}")
    except ModuleNotFoundError:
        pass
    cls = registry.resolve_adapter("build", name)
    return cls().build(profile, timeout=timeout)


def _board_now(remote: str, port: int) -> str | None:
    """取板子本地时间（YYYY-MM-DD HH:MM:SS），失败返回 None。

    模块级函数便于测试 patch（不打乱 subprocess.run 的 mock 序列）。
    """
    try:
        p = subprocess.run(
            ["ssh", "-p", str(port), remote, 'date "+%Y-%m-%d %H:%M:%S"'],
            capture_output=True, text=True, timeout=15,
        )
        if p.returncode == 0:
            return p.stdout.strip()
    except Exception:
        pass
    return None


@registry.register_adapter(
    "deploy", "ssh",
    description="SSH deploy: scp artifact to host:target_dir + optional restart_cmd",
)
class SshDeployAdapter(DeployAdapter):
    name = "ssh"

    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ):
        t0 = time.monotonic()
        tool_name = "deploy_ssh"

        d_raw = (getattr(profile, "raw", {}) or {}).get("deploy", {}) or {}
        host = (profile.deploy.host or "").strip()
        user = (profile.deploy.user or "").strip()
        target_dir = (profile.deploy.target_dir or "").strip()
        restart_cmd = (profile.deploy.restart_cmd or "").strip()
        local_artifact_cfg = (d_raw.get("local_artifact") or "").strip()
        port = int(d_raw.get("port", 22) or 22)

        if not host:
            return make_failure(tool_name, errors=[{"type": "env", "message": "profile.deploy.host missing"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if not target_dir:
            return make_failure(tool_name, errors=[{"type": "env", "message": "profile.deploy.target_dir missing"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))

        remote = f"{user}@{host}" if user else host

        # 1) rebuild + 解析产物
        build_info: dict | None = None
        artifact_path: str | None = None

        if rebuild:
            try:
                br = _run_build(profile, timeout=timeout)
            except registry.AdapterNotFoundError as e:
                return make_failure(tool_name, errors=[{"type": "env", "message": f"build adapter not found: {e}"}],
                                    duration_ms=int((time.monotonic() - t0) * 1000))
            if not br.ok:
                msg = br.to_dict()["errors"][0]["message"] if br.to_dict().get("errors") else "build failed"
                return make_failure(
                    tool_name,
                    errors=[{"type": "build", "message": f"rebuild failed (not deploying): {msg}"}],
                    exit_code=br.exit_code, raw_tail=br.raw_tail or "",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            build_info = br.data
            artifact_path = (br.data or {}).get("artifact")

        if not artifact_path and artifact:
            artifact_path = artifact

        if not artifact_path and local_artifact_cfg:
            p = Path(local_artifact_cfg)
            artifact_path = str(p if p.is_absolute() else (profile.root / p))

        if not artifact_path:
            return make_failure(
                tool_name,
                errors=[{"type": "env",
                         "message": "no artifact to deploy: set profile.deploy.local_artifact "
                                    "(or use build adapter that returns artifact, e.g. qmake)"}],
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        local_artifact = Path(artifact_path)
        if not local_artifact.exists():
            return make_failure(tool_name,
                                errors=[{"type": "env", "message": f"artifact not found: {local_artifact}"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))

        # 2) ssh mkdir -p target_dir（P0-11：shlex.quote 防远程命令注入）
        mkdir_argv = ["ssh", "-p", str(port), remote, f"mkdir -p {shlex.quote(target_dir)}"]
        try:
            p = subprocess.run(mkdir_argv, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": "ssh mkdir timed out"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        except FileNotFoundError:
            return make_failure(tool_name, errors=[{"type": "env", "message": "ssh client not found"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if p.returncode != 0:
            return make_failure(tool_name,
                                errors=[{"type": "network", "message": f"ssh mkdir failed: {p.stderr.strip()[:300]}"}],
                                exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000))

        # 3) scp 到同目录临时文件（P0-5：原子部署，避免 "Text file busy" 和部分写入）
        #    scp 不支持 rename，必须"临时名 + ssh mv"两步。临时名每次唯一，防并发上传冲突。
        target_dir_norm = target_dir.rstrip('/')
        tmp_name = f".{local_artifact.name}.aiflow-{uuid.uuid4().hex[:8]}.tmp"
        tmp_remote_path = f"{target_dir_norm}/{tmp_name}"
        remote_dst = f"{remote}:{shlex.quote(target_dir_norm)}/{shlex.quote(tmp_name)}"
        scp_argv = ["scp", "-P", str(port), str(local_artifact), remote_dst]
        try:
            p = subprocess.run(scp_argv, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": "scp timed out"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if p.returncode != 0:
            return make_failure(tool_name,
                                errors=[{"type": "network", "message": f"scp failed: {p.stderr.strip()[:300]}"}],
                                exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000))

        # 4) ssh mv -f 临时文件 → 最终路径（同目录 rename，原子替换）
        final_remote_path = f"{target_dir_norm}/{local_artifact.name}"
        mv_cmd = f"mv -f -- {shlex.quote(tmp_remote_path)} {shlex.quote(final_remote_path)}"
        try:
            p = subprocess.run(["ssh", "-p", str(port), remote, mv_cmd],
                               capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": "ssh mv timed out"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if p.returncode != 0:
            return make_failure(
                tool_name,
                errors=[{
                    "type": "deploy",
                    "message": (f"mv failed (exit {p.returncode}): {p.stderr.strip()[:300]}. "
                                f"Temp file may remain: {tmp_remote_path}"),
                }],
                exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000),
            )

        remote_path = final_remote_path

        # 5) restart_cmd（过 policy）
        restart_ran = False
        if restart_cmd:
            ctx = policy.ActionContext(
                action="ssh_run",
                command=restart_cmd,
                project_root=Path(profile.root),
            )
            decision = policy.check(ctx)
            if decision.action in ("deny", "ask"):
                # P0-10：ask 也必须阻断。文件已上传，但重启不执行，避免未确认的命令落地。
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "policy_denied",
                        "message": (
                            f"restart_cmd requires confirmation: {decision.reason}. "
                            "File uploaded, restart NOT executed. "
                            "Approve with: aiflow policy approve ssh_run --scope global"
                        ),
                    }],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            try:
                p = subprocess.run(["ssh", "-p", str(port), remote, restart_cmd],
                                   capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return make_failure(tool_name, errors=[{"type": "timeout", "message": "restart_cmd timed out"}],
                                    duration_ms=int((time.monotonic() - t0) * 1000))
            if p.returncode != 0:
                return make_failure(
                    tool_name,
                    errors=[{"type": "deploy", "message": f"restart_cmd failed (exit {p.returncode}): {p.stderr.strip()[:300]}"}],
                    exit_code=p.returncode,
                    raw_tail=(p.stdout + p.stderr)[-2000:],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            restart_ran = True

        data: dict[str, Any] = {
            "adapter": "ssh",
            "host": host,
            "user": user,
            "remote_path": remote_path,
            "artifact": str(local_artifact),
            "restart_ran": restart_ran,
            # 部署完成时间：取板子本地时间（与 journalctl 同源），供 verify 做 --since。
            # 不能用本机时钟：开发机与板子可能时区不同（端到端真机发现，差 8 小时）。
            "completed_at": _board_now(remote, port),
        }
        if build_info is not None:
            data["build"] = {"adapter": build_info.get("adapter"), "artifact": build_info.get("artifact")}

        return make_success(tool_name, data=data, duration_ms=int((time.monotonic() - t0) * 1000))
