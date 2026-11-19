"""profile.yaml 加载与解析（契约 §5.6 / §7.3）。

位置：aiflow/core/profile.py —— 统一读取项目配置。
依赖：pyyaml、标准库。
被依赖：tools/ssh.py、tools/build.py、tools/git.py 等。

关键约定：workspace.write_paths / readonly_paths 在加载时被解析为
相对 project.root 的绝对路径，下游工具直接用于越界判断，不需再猜相对谁。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


def _expand(p: str) -> str:
    """展开 ~ 和 ${ENV}"""
    return os.path.expandvars(os.path.expanduser(p))


def _resolve_under(root: Path, paths: list[str]) -> list[str]:
    """把相对路径按 root 解析成绝对路径；绝对路径保留（幂等）。"""
    result: list[str] = []
    for p in paths:
        pp = (root / p).resolve()
        result.append(str(pp))
    return result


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
    # Profile v2：build.host / build.target 的 kit 字段（v1 保持默认空）
    qmake: str = ""
    pro_file: str = ""
    spec: str = ""
    defines: list[str] = field(default_factory=list)
    qmake_args: list[str] = field(default_factory=list)
    build_dir: str = ""
    target: str = ""
    sysroot: str = ""
    toolchain_file: str = ""
    exe: str = ""
    project: str = ""
    config: str = ""
    target_name: str = ""
    artifact: str = ""


@dataclass
class DeployConfig:
    adapter: str = "ssh"
    host: str = ""
    user: str = ""
    target_dir: str = ""
    restart_cmd: str | None = None
    rollback_cmd: str | None = None
    status: str = "ready"
    # Profile v2：部署/重启/服务语义
    port: int | None = None
    artifact: str = ""
    service: str = ""
    settle_seconds: int | None = None
    local_artifact: str = ""
    device: str = ""
    interface: str = ""
    speed: int | None = None
    # JLink Commander 校验：.axf/.elf 用 fromelf 转 bin 后 VerifyBin
    fromelf: str = ""
    base_address: str = ""
    verify_bin: str = ""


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
    board: str = ""
    chip: str = ""
    build_host: BuildConfig | None = None
    build_target: BuildConfig | None = None
    run: dict = field(default_factory=dict)
    debug: dict = field(default_factory=dict)
    probe: dict = field(default_factory=dict)
    telemetry: list = field(default_factory=list)
    capabilities: dict = field(default_factory=dict)

    def get_target_host(self) -> str:
        if self.deploy.user:
            return f"{self.deploy.user}@{self.deploy.host}"
        return self.deploy.host

    def select_build(self, side: str | None = None) -> BuildConfig:
        """选择 build 侧：None 用扁平 build；host/target 用 v2 对应侧。"""
        if side is None or not str(side).strip():
            return self.build
        side = str(side).strip().lower()
        if self.version == 1:
            raise ValueError(
                "profile version 1 has no build.host/target; "
                "upgrade the profile to version 2 to use --host/--target"
            )
        if side not in ("host", "target"):
            raise ValueError(
                f"unknown build side: {side!r}; expected host or target"
            )
        cfg = self.build_host if side == "host" else self.build_target
        if cfg is None:
            available = [
                s for s, c in (("host", self.build_host), ("target", self.build_target))
                if c is not None
            ]
            raise ValueError(
                f"build.{side} is not defined; available sides: {available or 'none'}"
            )
        return cfg


def _parse_build_config(raw: dict | None, default_adapter: str = "") -> BuildConfig | None:
    """解析一个 build 侧（v1 扁平或 v2 host/target）；不是 mapping 时返回 None。"""
    if not isinstance(raw, dict):
        return None
    tc_raw = raw.get("toolchain") or {}
    return BuildConfig(
        adapter=str(raw.get("adapter") or default_adapter),
        steps=raw.get("steps") or [],
        command=raw.get("command"),
        toolchain=ToolchainConfig(
            path=_expand(str(tc_raw.get("path", "") or "")),
            prefix=str(tc_raw.get("prefix", "") or ""),
        ),
        status=str(raw.get("status", "ready") or "ready"),
        qmake=_expand(str(raw.get("qmake", "") or "")),
        pro_file=str(raw.get("pro_file", "") or ""),
        spec=str(raw.get("spec", "") or ""),
        defines=list(raw.get("defines") or []),
        qmake_args=list(raw.get("qmake_args") or []),
        build_dir=_expand(str(raw.get("build_dir", "") or "")),
        target=str(raw.get("target", "") or ""),
        sysroot=_expand(str(raw.get("sysroot", "") or "")),
        toolchain_file=_expand(str(raw.get("toolchain_file", "") or "")),
        exe=_expand(str(raw.get("exe", "") or "")),
        project=str(raw.get("project", "") or ""),
        config=str(raw.get("config", "") or ""),
        target_name=str(raw.get("target_name", "") or ""),
        artifact=str(raw.get("artifact", "") or ""),
    )


def _parse_optional_int(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_address(value) -> str:
    """地址统一成 0x 前缀的十六进制字符串。

    YAML 会把 0x08000000 解析成 int；直接 str() 会变成十进制，
    传给 JLink VerifyBin 时就错了。
    """
    if value in (None, ""):
        return ""
    if isinstance(value, int):
        return hex(value)
    text = str(value).strip()
    if not text:
        return ""
    try:
        return hex(int(text, 0))
    except ValueError:
        return text


def load_profile(path: str | Path) -> Profile:
    """读取 profile.yaml 并返回 Profile 对象。"""
    p = Path(_expand(str(path))).resolve()
    if not p.exists():
        raise ValueError(f"profile not found: {p}")

    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if not isinstance(data, dict):
        raise ValueError("profile root must be a mapping")
    version = data.get("version")
    if version not in (1, 2):
        raise ValueError(f"unsupported profile version: {version}")

    proj = data.get("project", {})
    if not proj.get("name"):
        raise ValueError("profile.project.name is required")

    prof_dir = p.parent
    root_raw = proj.get("root", ".")
    prof_root = (prof_dir / _expand(str(root_raw))).resolve()

    # §5.6：write_paths / readonly_paths 相对 project.root，加载时解析为绝对
    ws_raw = data.get("workspace", {})
    ws = WorkspaceConfig(
        vcs=ws_raw.get("vcs", "git"),
        write_paths=_resolve_under(prof_root, ws_raw.get("write_paths") or []),
        readonly_paths=_resolve_under(prof_root, ws_raw.get("readonly_paths") or []),
        allow_modify_outside_write_paths=ws_raw.get(
            "allow_modify_outside_write_paths", False
        ),
    )

    b_raw = data.get("build", {}) or {}
    build_host: BuildConfig | None = None
    build_target: BuildConfig | None = None

    if version == 2:
        build_host = _parse_build_config(b_raw.get("host"))
        build_target = _parse_build_config(b_raw.get("target"))
        # 兼容映射：旧代码只认扁平 build；v2 默认选 target，其次 host。
        if build_target is not None and build_target.adapter:
            b = build_target
        elif build_host is not None and build_host.adapter:
            b = build_host
        elif any(k in b_raw for k in ("adapter", "steps", "command")):
            b = _parse_build_config(b_raw, "cmake") or BuildConfig()
        else:
            b = BuildConfig()
    else:
        b = _parse_build_config(b_raw, "cmake") or BuildConfig()

    d_raw = data.get("deploy", {}) or {}
    d = DeployConfig(
        adapter=d_raw.get("adapter", "ssh"),
        host=d_raw.get("host", ""),
        user=d_raw.get("user", ""),
        target_dir=d_raw.get("target_dir", ""),
        restart_cmd=d_raw.get("restart_cmd"),
        rollback_cmd=d_raw.get("rollback_cmd"),
        status=d_raw.get("status", "ready"),
        port=_parse_optional_int(d_raw.get("port")),
        artifact=str(d_raw.get("artifact", "") or ""),
        service=str(d_raw.get("service", "") or ""),
        settle_seconds=_parse_optional_int(d_raw.get("settle_seconds")),
        local_artifact=str(d_raw.get("local_artifact", "") or ""),
        device=str(d_raw.get("device", "") or ""),
        interface=str(d_raw.get("interface", "") or ""),
        speed=_parse_optional_int(d_raw.get("speed")),
        fromelf=_expand(str(d_raw.get("fromelf", "") or "")),
        base_address=_parse_address(d_raw.get("base_address")),
        verify_bin=str(d_raw.get("verify_bin", "") or ""),
    )

    return Profile(
        version=version,
        name=proj["name"],
        type=proj.get("type", "unknown"),
        root=prof_root,
        workspace=ws,
        build=b,
        deploy=d,
        raw=data,
        board=str(proj.get("board", "") or ""),
        chip=str(proj.get("chip", "") or ""),
        build_host=build_host,
        build_target=build_target,
        run=data.get("run") or {},
        debug=data.get("debug") or {},
        probe=data.get("probe") or {},
        telemetry=data.get("telemetry") or [],
        capabilities=data.get("capabilities") or {},
    )


def resolve_profile_path(cwd: str | Path | None = None) -> Path | None:
    """无痕架构：当用户没有显式传入 profile 时，根据当前工作目录去寻找全局配置。"""
    cwd_path = Path(cwd or os.getcwd()).resolve()
    
    # 1. 如果有 .aiflow/profile.yaml（向下兼容旧项目）
    local_prof = cwd_path / ".aiflow" / "profile.yaml"
    if local_prof.exists():
        return local_prof

    # 2. 去 ~/.aiflow/workspaces/ 里找 root 匹配的
    from aiflow.core.paths import WORKSPACES_DIR
    global_ws = WORKSPACES_DIR
    if not global_ws.exists():
        return None
        
    for proj_dir in global_ws.iterdir():
        if not proj_dir.is_dir():
            continue
        prof_file = proj_dir / "profile.yaml"
        if prof_file.exists():
            try:
                with open(prof_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                root_str = data.get("project", {}).get("root", "")
                if root_str and Path(root_raw := os.path.expandvars(os.path.expanduser(root_str))).resolve() == cwd_path:
                    return prof_file
            except Exception:
                pass
    return None
