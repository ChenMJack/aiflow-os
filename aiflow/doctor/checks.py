"""环境探测（契约 §8 阶段 2）。

位置：aiflow/doctor/checks.py —— 确定性地检查本机、工程、目标板的环境。
依赖：标准库（subprocess / shutil / platform / sys）、aiflow.core.profile。
被依赖：aiflow/cli.py、aiflow/mcp_server.py、aiflow/doctor/report.py。
"""
from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from aiflow.core.profile import load_profile


@dataclass
class CheckItem:
    name: str
    status: str  # ok | warn | fail
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": self.status, "message": self.message}


@dataclass
class DoctorReport:
    items: list[CheckItem] = field(default_factory=list)

    def add(self, name: str, status: str, message: str) -> None:
        self.items.append(CheckItem(name, status, message))

    @property
    def ok(self) -> bool:
        return all(i.status == "ok" for i in self.items)

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "items": [i.to_dict() for i in self.items]}


# ---------------------------------------------------------------------------
# 本机检查
# ---------------------------------------------------------------------------

def check_local(report: DoctorReport) -> None:
    # Python
    py_ver = platform.python_version()
    if sys.version_info >= (3, 10):
        report.add("python", "ok", f"Python {py_ver}")
    else:
        report.add("python", "fail", f"Python {py_ver} (need >=3.10)")

    # Git
    if shutil.which("git"):
        report.add("git", "ok", "git found")
    else:
        report.add("git", "warn", "git not found (workspace.vcs needs it)")

    # SSH client
    if shutil.which("ssh"):
        report.add("ssh", "ok", "ssh client found")
    else:
        report.add("ssh", "fail", "ssh client not found")


# ---------------------------------------------------------------------------
# 工程检查
# ---------------------------------------------------------------------------

def check_project(report: DoctorReport, profile_path: str | Path) -> None:
    try:
        prof = load_profile(profile_path)
        report.add("profile", "ok", f"loaded {prof.name}")
    except Exception as e:
        report.add("profile", "fail", str(e))
        return

    tc = prof.build.toolchain.path
    if tc:
        if Path(tc).exists():
            report.add("toolchain", "ok", f"toolchain path exists: {tc}")
        else:
            report.add("toolchain", "fail", f"toolchain path not found: {tc}")
    else:
        report.add("toolchain", "warn", "no toolchain configured")

    if prof.build.adapter == "cmake":
        if shutil.which("cmake"):
            report.add("cmake", "ok", "cmake found in PATH")
        else:
            report.add("cmake", "fail", "cmake not found")


# ---------------------------------------------------------------------------
# 目标板检查
# ---------------------------------------------------------------------------

def _run_quick(cmd: list[str], timeout: int = 5) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except Exception as e:
        return -1, "", str(e)


def check_target(report: DoctorReport, profile_path: str | Path) -> None:
    try:
        prof = load_profile(profile_path)
    except Exception:
        return

    host = prof.deploy.host
    if not host:
        report.add("target_host", "warn", "deploy.host not set, skip target checks")
        return

    target = prof.get_target_host()

    # 1. Ping
    rc, _, err = _run_quick(["ping", "-c", "1", "-W", "2", host])
    if rc == 0:
        report.add("target_ping", "ok", f"ping {host} ok")
    else:
        report.add("target_ping", "fail", f"ping {host} failed: {err}")

    # 2. SSH auth
    rc, out, err = _run_quick(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", target, "echo ok"]
    )
    if rc == 0 and "ok" in out:
        report.add("target_ssh", "ok", f"ssh key auth to {target} ok")
    else:
        report.add(
            "target_ssh",
            "fail",
            f"ssh key auth to {target} failed: {err or 'prompted for password'}",
        )

    # 3. /root perms
    rc, out, _ = _run_quick(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", target,
         "stat -c '%a %U:%G' /root"]
    )
    if rc == 0:
        if out.startswith("700 root:root"):
            report.add("target_root_perm", "ok", "/root perms ok (700 root:root)")
        else:
            report.add(
                "target_root_perm",
                "warn",
                f"/root perms are '{out}' (expected 700 root:root). "
                f"Fix: chown root:root /root && chmod 700 /root",
            )

    # 4. Target dir
    if prof.deploy.target_dir:
        rc, _, _ = _run_quick(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", target,
             f"test -d {prof.deploy.target_dir}"]
        )
        if rc == 0:
            report.add("target_dir", "ok", f"{prof.deploy.target_dir} exists")
        else:
            report.add(
                "target_dir",
                "warn",
                f"{prof.deploy.target_dir} does not exist (scp_put will fail)",
            )


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def run_doctor(
    profile_path: str | None = None, check_target_host: bool = False
) -> DoctorReport:
    report = DoctorReport()
    check_local(report)
    if profile_path:
        check_project(report, profile_path)
        if check_target_host:
            check_target(report, profile_path)
    return report
