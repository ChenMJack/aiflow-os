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

import hashlib
import importlib
import re
import shlex
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core import policy, registry
from aiflow.core.result import make_failure, make_success
from aiflow.tools.deploy import DeployAdapter


def _run_build(profile: Any, timeout: int):
    """按 profile.build.adapter 跑 build（复用 adapter 对象，不需 profile_path）。"""
    name = (profile.build.adapter or "").strip()
    if not name:
        raise registry.AdapterNotFoundError(
            "no build adapter configured (profile.build.adapter is empty)"
        )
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
        p = run_capture(
            ["ssh", "-p", str(port), remote, 'date "+%Y-%m-%d %H:%M:%S"'],
            capture_output=True, timeout=15,
        )
        if p.returncode == 0:
            return p.stdout.strip()
    except Exception:
        pass
    return None


_SERVICE_RE = re.compile(r"^[A-Za-z0-9_.@:\-]+$")


def _resolve_artifact(profile: Any, artifact_cfg: str) -> Path:
    """解析 artifact：绝对路径 → root 相对 → build_dir 相对（target/host/扁平）。"""
    p = Path(artifact_cfg)
    if p.is_absolute():
        return p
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
    return candidates[0]


def _service_active(remote: str, port: int, service: str, timeout: int = 15) -> tuple:
    """返回 (is_active, raw)。模块级便于测试 patch。"""
    cmd = f"systemctl is-active {shlex.quote(service)}"
    try:
        p = run_capture(
            ["ssh", "-p", str(port), remote, cmd],
            capture_output=True, timeout=timeout,
        )
    except Exception as e:
        return False, str(e)
    out = (p.stdout or "").strip()
    return (p.returncode == 0 and out == "active"), out or (p.stderr or "").strip()


def _journal(
    remote: str, port: int, service: str,
    since: str | None, lines: int = 100, timeout: int = 30,
) -> str:
    """抓本次启动后的 journal 尾部。模块级便于测试 patch。"""
    base = f"journalctl -u {shlex.quote(service)}"
    if since:
        base += f' --since "{since}"'
    base += f" -n {int(lines)} --no-pager"
    try:
        p = run_capture(
            ["ssh", "-p", str(port), remote, base],
            capture_output=True, timeout=timeout,
        )
    except Exception as e:
        return str(e)
    return (p.stdout or p.stderr or "").strip()


def _service_details(remote: str, port: int, service: str, timeout: int = 15) -> dict:
    """读取新进程的 MainPID/NRestarts/启动时间/Result；失败返回空 dict。"""
    cmd = (
        f"systemctl show {shlex.quote(service)} "
        "-p MainPID -p NRestarts -p ExecMainStartTimestamp -p Result --no-pager"
    )
    try:
        p = run_capture(
            ["ssh", "-p", str(port), remote, cmd],
            capture_output=True, timeout=timeout,
        )
    except Exception:
        return {}
    if p.returncode != 0:
        return {}
    data: dict[str, str] = {}
    for line in (p.stdout or "").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    return data


def _local_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _remote_sha(remote: str, port: int, path: str, timeout: int = 15) -> str | None:
    cmd = f"sha256sum {shlex.quote(path)} 2>/dev/null || true"
    try:
        p = run_capture(["ssh", "-p", str(port), remote, cmd], capture_output=True, timeout=timeout)
    except Exception:
        return None
    out = (p.stdout or "").strip()
    return out.split()[0] if out else None


def _remote_backup(remote: str, port: int, target_dir: str, name: str, timeout: int = 15) -> str | None:
    cmd = (
        f"ls -1t {shlex.quote(target_dir.rstrip('/') + '/' + name)}.bak-* "
        "2>/dev/null | head -n 1 || true"
    )
    try:
        p = run_capture(["ssh", "-p", str(port), remote, cmd], capture_output=True, timeout=timeout)
    except Exception:
        return None
    out = (p.stdout or "").strip().splitlines()
    return out[0] if out else None


def preflight_ssh(profile: Any, *, artifact: str | None = None, timeout: int = 30):
    """只读部署预检：可达性/目录/服务/远端 sha/备份/policy；不写远端。"""
    t0 = time.monotonic()
    tool_name = "deploy_preflight"
    d_raw = (getattr(profile, "raw", {}) or {}).get("deploy", {}) or {}
    host = (profile.deploy.host or "").strip()
    user = (profile.deploy.user or "").strip()
    target_dir = (profile.deploy.target_dir or "").strip()
    service = (profile.deploy.service or "").strip()
    port = int(profile.deploy.port or d_raw.get("port", 22) or 22)
    restart_cmd = (profile.deploy.restart_cmd or "").strip()
    if service and not restart_cmd:
        restart_cmd = f"systemctl restart {service}"
    if not host or not target_dir:
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": "profile.deploy.host/target_dir missing"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    artifact_cfg = artifact or str(d_raw.get("local_artifact") or profile.deploy.artifact or "")
    if not artifact_cfg:
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": "no artifact: pass --artifact or set profile.deploy.local_artifact"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    local_artifact = Path(artifact_cfg) if Path(artifact_cfg).is_absolute() else _resolve_artifact(profile, artifact_cfg)
    if not local_artifact.is_file():
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": f"artifact not found: {local_artifact}"}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    remote = f"{user}@{host}" if user else host
    warnings: list[str] = []
    next_actions: list[str] = []

    # reachability + target dir
    try:
        p = run_capture(
            ["ssh", "-p", str(port), remote, f"test -d {shlex.quote(target_dir)}"],
            capture_output=True, timeout=timeout,
        )
    except Exception as e:
        return make_failure(tool_name, errors=[{"type": "network", "message": f"ssh preflight failed: {e}"}],
                            duration_ms=int((time.monotonic() - t0) * 1000))
    if p.returncode != 0:
        return make_failure(
            tool_name,
            errors=[{"type": "network", "message": f"target_dir not found/unreachable: {target_dir}"}],
            next_actions=["check host/SSH key/target_dir in profile"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    local_sha = _local_sha(local_artifact)
    remote_path = f"{target_dir.rstrip('/')}/{local_artifact.name}"
    remote_sha = _remote_sha(remote, port, remote_path)
    same_binary = bool(remote_sha and remote_sha == local_sha)
    if same_binary:
        warnings.append("remote binary already matches the local artifact; deploy would only restart the service")
        next_actions.append("if the goal is only to confirm the running build, use `aiflow dashboard` / read-only health checks")

    backup = _remote_backup(remote, port, target_dir, local_artifact.name)
    if not backup:
        warnings.append("no .bak-* backup found next to the remote binary; back it up before deploy")
        next_actions.append("backup: ssh <host> 'cp -p <target_dir>/<artifact> <target_dir>/<artifact>.bak-<timestamp>'")

    service_active = None
    if service:
        service_active, _raw = _service_active(remote, port, service)
        if not service_active:
            warnings.append(f"service {service} is not active before deploy")

    policy_blocked = False
    if restart_cmd:
        decision = policy.check(policy.ActionContext(
            action="ssh_run", command=restart_cmd, project_root=Path(profile.root),
        ))
        if decision.action in ("deny", "ask"):
            policy_blocked = True
            warnings.append(f"restart would be blocked by policy: {decision.reason}")
            next_actions.append("approve restart first: aiflow policy approve ssh_run --scope global")

    return make_success(
        tool_name,
        data={
            "host": host,
            "user": user,
            "target_dir": target_dir,
            "service": service or None,
            "service_active": service_active,
            "artifact": str(local_artifact),
            "local_sha256": local_sha,
            "remote_sha256": remote_sha,
            "same_binary": same_binary,
            "backup": backup,
            "policy_blocked": policy_blocked,
            "restart_cmd": restart_cmd or None,
            "warnings": warnings,
            "next_actions": next_actions,
        },
        warnings=warnings,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )


@registry.register_adapter(
    "deploy", "ssh",
    description="SSH deploy: scp artifact to host:target_dir + optional restart_cmd",
)
class SshDeployAdapter(DeployAdapter):
    name = "ssh"
    required_fields = {"deploy": ("host", "target_dir")}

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
        service = (profile.deploy.service or "").strip()
        settle_seconds = int(profile.deploy.settle_seconds or 0)
        port = int(profile.deploy.port or d_raw.get("port", 22) or 22)

        if not host:
            return make_failure(tool_name, errors=[{"type": "env", "message": "profile.deploy.host missing"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if not target_dir:
            return make_failure(tool_name, errors=[{"type": "env", "message": "profile.deploy.target_dir missing"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if service:
            if not _SERVICE_RE.match(service):
                return make_failure(
                    tool_name,
                    errors=[{"type": "env", "message": f"invalid service name: {service!r}"}],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            if not restart_cmd:
                restart_cmd = f"systemctl restart {service}"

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

        artifact_cfg = local_artifact_cfg or (profile.deploy.artifact or "").strip()
        if not artifact_path and artifact_cfg:
            artifact_path = str(_resolve_artifact(profile, artifact_cfg))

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

        # 1.5) restart policy 预检：必须在 mkdir/scp 之前，避免“文件已换、进程未重启”的半部署
        decision = None
        if restart_cmd:
            decision = policy.check(policy.ActionContext(
                action="ssh_run", command=restart_cmd, project_root=Path(profile.root),
            ))
            if decision.action in ("deny", "ask"):
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "policy_denied",
                        "message": (
                            f"restart_cmd requires confirmation: {decision.reason}. "
                            "Nothing was uploaded (preflight policy check). "
                            "Approve with: aiflow policy approve ssh_run --scope global"
                        ),
                    }],
                    next_actions=["aiflow policy approve ssh_run --scope global"],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )

        # 2) ssh mkdir -p target_dir（P0-11：shlex.quote 防远程命令注入）
        mkdir_argv = ["ssh", "-p", str(port), remote, f"mkdir -p {shlex.quote(target_dir)}"]
        try:
            p = run_capture(mkdir_argv, capture_output=True, timeout=timeout)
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
            p = run_capture(scp_argv, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": "scp timed out"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if p.returncode != 0:
            return make_failure(tool_name,
                                errors=[{"type": "network", "message": f"scp failed: {p.stderr.strip()[:300]}"}],
                                exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000))

        # 4) ssh mv -f 临时文件 → 最终路径（同目录 rename，原子替换）
        final_remote_path = f"{target_dir_norm}/{local_artifact.name}"
        # 同一次 ssh 内“先备份旧二进制，再原子替换”；备份失败则中止，避免无回滚点。
        final_q = shlex.quote(final_remote_path)
        mv_cmd = (
            f"if [ -f {final_q} ]; then "
            f"ts=$(date +%Y%m%d-%H%M%S); "
            f"cp -p {final_q} {final_q}.bak-$ts || "
            f"{{ echo AIFLOW_BACKUP_FAILED >&2; exit 7; }}; "
            f"echo AIFLOW_BACKUP:{final_remote_path}.bak-$ts; "
            f"fi; "
            f"mv -f -- {shlex.quote(tmp_remote_path)} {shlex.quote(final_remote_path)}"
        )
        try:
            p = run_capture(["ssh", "-p", str(port), remote, mv_cmd],
                               capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return make_failure(tool_name, errors=[{"type": "timeout", "message": "ssh mv timed out"}],
                                duration_ms=int((time.monotonic() - t0) * 1000))
        if p.returncode != 0:
            detail = (p.stderr or "").strip()[:300]
            if "AIFLOW_BACKUP_FAILED" in detail or p.returncode == 7:
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "deploy",
                        "message": (
                            f"backup failed (exit {p.returncode}); deploy aborted before replacing "
                            f"{final_remote_path}"
                        ),
                    }],
                    exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000),
                )
            return make_failure(
                tool_name,
                errors=[{
                    "type": "deploy",
                    "message": (f"mv failed (exit {p.returncode}): {detail}. "
                                f"Temp file may remain: {tmp_remote_path}"),
                }],
                exit_code=p.returncode, duration_ms=int((time.monotonic() - t0) * 1000),
            )

        backup_path = None
        for line in (p.stdout or "").splitlines():
            if line.startswith("AIFLOW_BACKUP:"):
                backup_path = line.split(":", 1)[1].strip()
        remote_path = final_remote_path
        # 板子本地时间：restart 前取，作为 journalctl --since（本次启动）
        started_at = _board_now(remote, port) if service else None

        # 5) restart_cmd（policy 已在 1.5 预检通过）
        restart_ran = False
        if restart_cmd:
            try:
                p = run_capture(["ssh", "-p", str(port), remote, restart_cmd],
                                   capture_output=True, timeout=timeout)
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

        # 6) service 语义：settle → is-active → 本次 journal
        service_active: bool | None = None
        journal_tail = ""
        service_details: dict[str, str] = {}
        if service:
            if settle_seconds > 0:
                time.sleep(settle_seconds)
            service_active, _ = _service_active(remote, port, service)
            journal_tail = _journal(remote, port, service, started_at)
            service_details = _service_details(remote, port, service)

        data: dict[str, Any] = {
            "adapter": "ssh",
            "host": host,
            "user": user,
            "remote_path": remote_path,
            "artifact": str(local_artifact),
            "backup_created": bool(backup_path),
            "backup_path": backup_path,
            "restart_ran": restart_ran,
            # 部署完成时间：取板子本地时间（与 journalctl 同源），供 verify 做 --since。
            # 不能用本机时钟：开发机与板子可能时区不同（端到端真机发现，差 8 小时）。
            "completed_at": _board_now(remote, port),
        }
        if build_info is not None:
            data["build"] = {"adapter": build_info.get("adapter"), "artifact": build_info.get("artifact")}

        if service:
            data.update({
                "service": service,
                "service_active": service_active,
                "settle_seconds": settle_seconds,
                "started_at": started_at,
                "journal_tail": journal_tail,
                "service_details": service_details,
                "new_pid": service_details.get("MainPID"),
                "n_restarts": service_details.get("NRestarts"),
                "service_result": service_details.get("Result"),
                "service_started_at": service_details.get("ExecMainStartTimestamp"),
            })
            if not service_active:
                return make_failure(
                    tool_name,
                    errors=[{
                        "type": "service",
                        "message": f"service {service} is not active after restart",
                    }],
                    data=data,
                    raw_tail=journal_tail,
                    next_actions=[
                        f"aiflow logs --profile <profile> --service {service}",
                        f"ssh -p {port} {remote} systemctl status {service}",
                    ],
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )

        return make_success(tool_name, data=data, duration_ms=int((time.monotonic() - t0) * 1000))
