"""profile.yaml 加载与解析（契约 §5.6 / §7.3）。

位置：aiflow/core/profile.py —— 统一读取项目配置。
依赖：pyyaml、标准库。
被依赖：tools/ssh.py、tools/build.py、tools/git.py 等。

关键约定：workspace.write_paths / readonly_paths 在加载时被解析为
相对 project.root 的绝对路径，下游工具直接用于越界判断，不需再猜相对谁。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from aiflow.core import registry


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
class CompanyConfig:
    """W6-3：公司数据隔离配置。data_root 为空时使用全局 data/workspaces。"""

    name: str = ""
    data_root: str = ""
    purge_on_switch: bool = False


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
    company: CompanyConfig = field(default_factory=CompanyConfig)

    @property
    def workspace_dir(self):
        """项目资产目录：company.data_root 优先，否则全局 workspaces。"""
        from aiflow.core.paths import workspace_dir_for

        return workspace_dir_for(self.root, self.company.data_root or None)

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

    @property
    def unknowns(self) -> list[str]:
        """profile.capabilities.unknown 的一等入口（brief/doctor 共用）。"""
        unknown = self.capabilities.get("unknown") or []
        if not isinstance(unknown, list):
            return []
        return [str(x) for x in unknown]

    def run_side(self, side: str) -> dict:
        """取 run.host / run.target；未声明返回 {}，非法侧名抛 ValueError。"""
        side = str(side).strip().lower()
        if side not in ("host", "target"):
            raise ValueError(
                f"unknown run side: {side!r}; expected host or target"
            )
        cfg = self.run.get(side) if isinstance(self.run, dict) else None
        return cfg if isinstance(cfg, dict) else {}

    @property
    def debug_target(self) -> dict:
        """取 debug.target（gnuserver/jlink 共用）；未声明返回 {}。"""
        cfg = self.debug.get("target") if isinstance(self.debug, dict) else None
        return cfg if isinstance(cfg, dict) else {}


def _parse_build_config(raw: dict | None, default_adapter: str = "") -> BuildConfig | None:
    """解析一个 build 侧（v1 扁平或 v2 host/target）；不是 mapping 时返回 None。"""
    if not isinstance(raw, dict):
        return None
    tc_raw = raw.get("toolchain") or {}
    # 显式 `adapter: ""` 表示"无构建闭环"（W4-2），不能被默认值覆盖；
    # 未写该键或写 null 的旧 profile 才回退到 default_adapter（v1 兼容 cmake）。
    raw_adapter = raw.get("adapter", None)
    adapter = default_adapter if raw_adapter is None else str(raw_adapter).strip()
    return BuildConfig(
        adapter=adapter,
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


# ---------------------------------------------------------------------------
# Profile 契约校验（W4-1 / W4-3）
# ---------------------------------------------------------------------------
#
# 结构检查在本文件；adapter 特有的必需字段来自 adapter 自己声明的
# capability（registry + cls.validate()）。本文件不维护任何 adapter 字段表。
# 如果 adapter 模块尚未加载，只做结构检查，不误报缺失字段（doctor 会先加载）。


@dataclass(frozen=True)
class ProfileIssue:
    """一条 profile 契约问题：severity = error | warning | unknown。"""

    severity: str
    field: str
    message: str


@dataclass
class ProfileValidation:
    """validate_profile 的返回：errors 决定 ok，warnings/unknowns 供 brief 展示。"""

    issues: list[ProfileIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    @property
    def errors(self) -> list[ProfileIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ProfileIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def unknowns(self) -> list[str]:
        return [i.field for i in self.issues if i.severity == "unknown"]

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": [{"field": i.field, "message": i.message} for i in self.errors],
            "warnings": [{"field": i.field, "message": i.message} for i in self.warnings],
            "unknowns": self.unknowns,
        }


def _check_build(profile: Profile, raw: dict, issues: list[ProfileIssue]) -> None:
    raw_build = raw.get("build") or {}
    if not isinstance(raw_build, dict):
        issues.append(ProfileIssue("error", "build", "build must be a mapping"))
        return

    if profile.version == 2:
        for side in ("host", "target"):
            if side in raw_build and not isinstance(raw_build[side], dict):
                issues.append(ProfileIssue(
                    "error", f"build.{side}", f"build.{side} must be a mapping",
                ))

        sides = {"host": profile.build_host, "target": profile.build_target}
        declared = {s: c for s, c in sides.items() if c is not None}
        if not declared and not any(
            k in raw_build for k in ("adapter", "steps", "command")
        ):
            issues.append(ProfileIssue(
                "error", "build",
                "v2 profile must declare build.host and/or build.target",
            ))
        for side, cfg in declared.items():
            _check_build_side(profile, side, cfg, issues)
        return

    # v1：字段布局由 adapter 的 validate() 自己解释
    _check_build_side(profile, None, profile.build, issues)


def _check_build_side(
    profile: Profile, side: str | None, cfg: BuildConfig, issues: list[ProfileIssue]
) -> None:
    prefix = f"build.{side}" if side else "build"
    adapter = str(cfg.adapter or "").strip()
    if not adapter:
        # v1 扁平 build 的显式空 adapter 是合法 fallback（W4-2）；
        # v2 的 host/target 侧必须各自声明 adapter。
        if side is not None:
            issues.append(ProfileIssue("error", f"{prefix}.adapter", f"{prefix}.adapter is empty"))
        return

    cls = registry.get_adapter("build", adapter)
    validate = getattr(cls, "validate", None) if cls is not None else None
    if not callable(validate):
        return
    try:
        missing = validate(profile, side=side)
    except TypeError:
        missing = validate(profile)
    for field in missing or []:
        issues.append(ProfileIssue(
            "error", str(field),
            f"{field} is required by adapter {adapter!r}",
        ))


def _check_deploy(profile: Profile, raw: dict, issues: list[ProfileIssue]) -> None:
    raw_deploy = raw.get("deploy")
    if not isinstance(raw_deploy, dict) or not raw_deploy:
        issues.append(ProfileIssue(
            "warning", "deploy.adapter",
            "no deploy section; deploy closure is not declared",
        ))
        return
    adapter = str(raw_deploy.get("adapter") or "").strip()
    if not adapter:
        issues.append(ProfileIssue("error", "deploy.adapter", "deploy.adapter is empty"))
        return

    cls = registry.get_adapter("deploy", adapter)
    validate = getattr(cls, "validate", None) if cls is not None else None
    if not callable(validate):
        return
    for field in validate(profile) or []:
        issues.append(ProfileIssue(
            "error", str(field),
            f"{field} is required by adapter {adapter!r}",
        ))


def _check_debug_probe(profile: Profile, raw: dict, issues: list[ProfileIssue]) -> None:
    raw_debug = raw.get("debug")
    if raw_debug is not None and not isinstance(raw_debug, dict):
        issues.append(ProfileIssue("error", "debug", "debug must be a mapping"))
    elif isinstance(raw_debug, dict) and raw_debug:
        target = raw_debug.get("target")
        if target is not None and not isinstance(target, dict):
            issues.append(ProfileIssue("error", "debug.target", "debug.target must be a mapping"))
        elif isinstance(target, dict) and not str(target.get("adapter") or "").strip():
            issues.append(ProfileIssue(
                "error", "debug.target.adapter", "debug.target.adapter is empty",
            ))

    raw_probe = raw.get("probe")
    if raw_probe is not None and not isinstance(raw_probe, dict):
        issues.append(ProfileIssue("error", "probe", "probe must be a mapping"))
    elif isinstance(raw_probe, dict) and raw_probe:
        if not str(raw_probe.get("adapter") or "").strip():
            issues.append(ProfileIssue("error", "probe.adapter", "probe.adapter is empty"))


def _check_run_telemetry_capabilities(
    profile: Profile, raw: dict, issues: list[ProfileIssue]
) -> None:
    raw_run = raw.get("run")
    if raw_run is not None and not isinstance(raw_run, dict):
        issues.append(ProfileIssue("error", "run", "run must be a mapping"))
    elif isinstance(raw_run, dict):
        for side in ("host", "target"):
            if side in raw_run and not isinstance(raw_run[side], dict):
                issues.append(ProfileIssue(
                    "error", f"run.{side}", f"run.{side} must be a mapping",
                ))

    if not isinstance(profile.telemetry, list):
        issues.append(ProfileIssue("error", "telemetry", "telemetry must be a list"))
    else:
        for idx, item in enumerate(profile.telemetry):
            if not isinstance(item, dict) or not str(item.get("type") or "").strip():
                issues.append(ProfileIssue(
                    "error", f"telemetry[{idx}].type",
                    "each telemetry item must be a mapping with a type",
                ))

    raw_caps = raw.get("capabilities")
    if raw_caps is not None and not isinstance(raw_caps, dict):
        issues.append(ProfileIssue("error", "capabilities", "capabilities must be a mapping"))
    elif isinstance(raw_caps, dict):
        for key in ("can", "missing", "unknown"):
            if key in raw_caps and not isinstance(raw_caps[key], list):
                issues.append(ProfileIssue(
                    "error", f"capabilities.{key}",
                    f"capabilities.{key} must be a list",
                ))


def validate_profile(profile: Profile) -> ProfileValidation:
    """校验 Profile 的结构契约（v1/v2 通用）。

    只做只读检查：不访问网络、不写文件、不执行构建。未知 project.type
    不会被判 error（允许 brief + 原语的 fallback），仅 project.type 为空时
    计入 unknowns。
    """
    raw = profile.raw if isinstance(profile.raw, dict) else {}
    issues: list[ProfileIssue] = []

    if not str(profile.type or "").strip():
        issues.append(ProfileIssue(
            "unknown", "project.type",
            "project.type missing; brief/fallback required",
        ))

    root = profile.root
    if not str(root or "").strip():
        issues.append(ProfileIssue("error", "project.root", "project.root is empty"))
    elif not Path(root).exists():
        issues.append(ProfileIssue(
            "warning", "project.root",
            f"project.root not found on this host: {root}",
        ))

    _check_build(profile, raw, issues)
    _check_deploy(profile, raw, issues)
    _check_debug_probe(profile, raw, issues)
    _check_run_telemetry_capabilities(profile, raw, issues)

    return ProfileValidation(issues=issues)


def validate_profile_file(path: str | Path) -> ProfileValidation:
    """load_profile + validate_profile 的便捷入口（只读）。"""
    return validate_profile(load_profile(path))


def load_profile(path: str | Path) -> Profile:
    """读取 profile.yaml 并返回 Profile 对象。"""
    p = Path(_expand(str(path))).resolve()
    if not p.exists():
        raise ValueError(f"profile not found: {p}")
    if p.is_dir():
        raise ValueError(
            f"profile path is a directory: {p}; pass the profile.yaml file "
            f"(run `aiflow init {p}` and use the printed profile_yaml)"
        )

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

    # 没有 deploy 段（或空映射）表示"无部署闭环"，不能默认成 ssh；
    # 写了 deploy 段但省略 adapter 键的旧 profile 仍默认 ssh。
    d_raw = data.get("deploy")
    if not isinstance(d_raw, dict) or not d_raw:
        d_raw = {}
        deploy_default = ""
    else:
        deploy_default = "ssh"
    d = DeployConfig(
        adapter=d_raw.get("adapter", deploy_default),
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

    c_raw = data.get("company") or {}
    if not isinstance(c_raw, dict):
        c_raw = {}
    company_root = _expand(str(c_raw.get("data_root") or ""))
    if company_root and not Path(company_root).is_absolute():
        company_root = str((prof_dir / company_root).resolve())
    company = CompanyConfig(
        name=str(c_raw.get("name") or ""),
        data_root=company_root,
        purge_on_switch=bool(c_raw.get("purge_on_switch", False)),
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
        company=company,
    )


_INDEX_FILENAME = "index.json"


def _workspace_index_path(global_ws: Path) -> Path:
    return global_ws / _INDEX_FILENAME


def _load_workspace_index(global_ws: Path) -> dict[str, str]:
    """读取 root → workspace 目录名索引；缺失或损坏时返回空表。"""
    try:
        with open(_workspace_index_path(global_ws), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, dict):
        return {}
    return {
        str(key): str(value)
        for key, value in projects.items()
        if isinstance(key, str) and isinstance(value, str)
    }


def _write_workspace_index(global_ws: Path, projects: dict[str, str]) -> None:
    """原子写 index.json；写失败不影响解析结果（下次仍可回退扫描）。"""
    target = _workspace_index_path(global_ws)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(
                {"version": 1, "projects": projects},
                f,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        os.replace(tmp, target)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def _profile_root(prof_file: Path) -> Path | None:
    """读 profile.yaml 的 project.root；相对路径按 profile 目录解析。

    必须与 load_profile 的 ``prof_dir / project.root`` 语义一致，否则
    workspace 索引 key 与运行时 root 不同，自动解析会命中错误目录。
    """
    try:
        with open(prof_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        root_str = data.get("project", {}).get("root", "")
        if root_str:
            return (prof_file.parent / _expand(str(root_str))).resolve()
    except (OSError, yaml.YAMLError, AttributeError):
        return None
    return None


def _scan_workspace_index(global_ws: Path) -> dict[str, str]:
    """线性扫描所有工作区，建立 root → 目录名索引（仅在索引缺失/失效时调用）。"""
    projects: dict[str, str] = {}
    for proj_dir in sorted(p for p in global_ws.iterdir() if p.is_dir()):
        prof_file = proj_dir / "profile.yaml"
        if not prof_file.exists():
            continue
        root = _profile_root(prof_file)
        if root is not None:
            projects.setdefault(str(root), proj_dir.name)
    return projects


def _candidate_profile(
    global_ws: Path, projects: dict[str, str], root: Path
) -> Path | None:
    """返回 root 对应且仍有效的 profile；索引过期/文件缺失返回 None。"""
    dirname = projects.get(str(root))
    if not dirname:
        return None
    prof_file = global_ws / dirname / "profile.yaml"
    if not prof_file.exists():
        return None
    if _profile_root(prof_file) != root:
        return None
    return prof_file


def _collect_candidates(
    global_ws: Path, projects: dict[str, str], cwd_path: Path
) -> list[Path]:
    """从 cwd 向上收集 profile，顺序为“深 → 浅”（最具体优先）。"""
    out: list[Path] = []
    for root in (cwd_path, *cwd_path.parents):
        prof = _candidate_profile(global_ws, projects, root)
        if prof is not None:
            out.append(prof)
    return out


def resolve_profile_candidates(cwd: str | Path | None = None) -> list[Path]:
    """按 cwd 从深到浅返回所有匹配的 profile（嵌套项目取最深）。

    精确 cwd 命中索引时保持 O(1)；子目录或索引缺失/过期时回退一次线性
    扫描并原子重建索引。只读工具侧索引/工作区，不写项目目录。
    """
    cwd_path = Path(cwd or os.getcwd()).resolve()

    # 1. 向下兼容旧项目的本地 profile（只看 cwd，不向上找 .aiflow）
    local_prof = cwd_path / ".aiflow" / "profile.yaml"
    if local_prof.exists():
        return [local_prof]

    # 2. 工具侧工作区：先查索引
    from aiflow.core.paths import WORKSPACES_DIR
    global_ws = Path(WORKSPACES_DIR)
    if not global_ws.exists():
        return []

    projects = _load_workspace_index(global_ws)
    found = _collect_candidates(global_ws, projects, cwd_path)
    # 精确 cwd 有有效 profile 时不再扫描（P2-17 的 O(1) 路径）。
    if _candidate_profile(global_ws, projects, cwd_path) is not None:
        return found

    # 3. 子目录/索引缺失/索引过期：扫描一次并原子重建
    projects = _scan_workspace_index(global_ws)
    _write_workspace_index(global_ws, projects)
    return _collect_candidates(global_ws, projects, cwd_path)


def resolve_profile_path(cwd: str | Path | None = None) -> Path | None:
    """无痕架构：按 cwd 自动找 profile；子目录向上匹配，嵌套项目取最深。

    P2-17：精确 cwd 命中 WORKSPACES_DIR/index.json 时保持 O(1)；子目录
    或索引缺失/过期时回退一次线性扫描并原子重建索引。
    """
    candidates = resolve_profile_candidates(cwd)
    return candidates[0] if candidates else None
