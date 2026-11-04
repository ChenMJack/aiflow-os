"""profile.yaml 加载与解析（契约 §5.6 / §7.3）。

位置：aiflow/core/profile.py —— 统一读取项目配置。
依赖：pyyaml、标准库。
被依赖：tools/ssh.py、tools/build_cmake.py 等。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


def _expand(p: str) -> str:
    """展开 ~ 和 ${ENV}"""
    return os.path.expandvars(os.path.expanduser(p))


@dataclass
class ToolchainConfig:
    path: str = ""
    prefix: str = ""


@dataclass
class BuildConfig:
    adapter: str = "cmake"
    steps: list[dict] = field(default_factory=list)
    command: str | None = None
    toolchain: ToolchainConfig = field(default_factory=ToolchainConfig)
    status: str = "ready"


@dataclass
class DeployConfig:
    adapter: str = "ssh"
    host: str = ""
    user: str = ""
    target_dir: str = ""
    restart_cmd: str | None = None
    rollback_cmd: str | None = None
    status: str = "ready"


@dataclass
class WorkspaceConfig:
    vcs: str = "git"
    write_paths: list[str] = field(default_factory=list)
    readonly_paths: list[str] = field(default_factory=list)
    allow_modify_outside_write_paths: bool = False


@dataclass
class Profile:
    version: int
    name: str
    type: str
    root: Path
    workspace: WorkspaceConfig
    build: BuildConfig
    deploy: DeployConfig
    raw: dict

    def get_target_host(self) -> str:
        """用于 ssh/scp 的 host 字符串。"""
        if self.deploy.user:
            return f"{self.deploy.user}@{self.deploy.host}"
        return self.deploy.host


def load_profile(path: str | Path) -> Profile:
    """读取 profile.yaml 并返回 Profile 对象。"""
    p = Path(_expand(str(path))).resolve()
    if not p.exists():
        raise ValueError(f"profile not found: {p}")

    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if not isinstance(data, dict):
        raise ValueError("profile root must be a mapping")
    if data.get("version") != 1:
        raise ValueError(f"unsupported profile version: {data.get('version')}")

    proj = data.get("project", {})
    if not proj.get("name"):
        raise ValueError("profile.project.name is required")

    # §5.6：project.root 相对 profile 所在目录解析
    prof_dir = p.parent
    root_raw = proj.get("root", ".")
    prof_root = (prof_dir / _expand(str(root_raw))).resolve()

    # 解析 workspace
    ws_raw = data.get("workspace", {})
    ws = WorkspaceConfig(
        vcs=ws_raw.get("vcs", "git"),
        write_paths=ws_raw.get("write_paths", []),
        readonly_paths=ws_raw.get("readonly_paths", []),
        allow_modify_outside_write_paths=ws_raw.get(
            "allow_modify_outside_write_paths", False
        ),
    )

    # 解析 build
    b_raw = data.get("build", {})
    tc_raw = b_raw.get("toolchain", {})
    b = BuildConfig(
        adapter=b_raw.get("adapter", "cmake"),
        steps=b_raw.get("steps", []),
        command=b_raw.get("command"),
        toolchain=ToolchainConfig(
            path=_expand(tc_raw.get("path", "")),
            prefix=tc_raw.get("prefix", ""),
        ),
        status=b_raw.get("status", "ready"),
    )

    # 解析 deploy
    d_raw = data.get("deploy", {})
    d = DeployConfig(
        adapter=d_raw.get("adapter", "ssh"),
        host=d_raw.get("host", ""),
        user=d_raw.get("user", ""),
        target_dir=d_raw.get("target_dir", ""),
        restart_cmd=d_raw.get("restart_cmd"),
        rollback_cmd=d_raw.get("rollback_cmd"),
        status=d_raw.get("status", "ready"),
    )

    return Profile(
        version=1,
        name=proj["name"],
        type=proj.get("type", "unknown"),
        root=prof_root,
        workspace=ws,
        build=b,
        deploy=d,
        raw=data,
    )
