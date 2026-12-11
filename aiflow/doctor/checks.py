"""环境探测（契约 §8 阶段 2 + 阶段 8 扩展）。

位置：aiflow/doctor/checks.py —— 确定性地检查本机、工程、目标板的环境，
并识别项目类型、推导"能跑什么命令、还缺什么"。
依赖：标准库、aiflow.core.profile、aiflow.tools.init（懒加载）、
      aiflow.tools.build_keil（懒加载）。
被依赖：aiflow/cli.py、aiflow/mcp_server.py、aiflow/doctor/report.py。

阶段 8 变更：
  - DoctorReport 新增 project_recognition / ready 两字段（可选）
  - 新增 detect_project_info / compute_ready 两个函数
  - run_doctor 有 profile 时自动调上述两个
  - 保持 items / ok / to_dict 现有语义不变（向后兼容）
"""
from __future__ import annotations

import importlib
import importlib.util
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from aiflow.core.proc import run_capture
from aiflow.core.profile import load_profile
from aiflow.core.datasheets import datasheet_index_status, find_datasheets
from aiflow.core.rag_env import rag_environment


@dataclass
class CheckItem:
    name: str
    status: str  # ok | info | warn | fail
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": self.status, "message": self.message}


@dataclass
class DoctorReport:
    items: list[CheckItem] = field(default_factory=list)
    # 阶段 8 新增（可选；无 profile 时为 None）
    project_recognition: dict[str, Any] | None = None
    ready: dict[str, Any] | None = None
    # W4-3：adapter capability descriptor（{category: [{name, actions, ...}]}）
    adapters: dict[str, Any] | None = None

    def add(self, name: str, status: str, message: str) -> None:
        self.items.append(CheckItem(name, status, message))

    @property
    def ok(self) -> bool:
        # 保持原语义：只看 items，不看 ready。
        # info 只记录环境特征，不参与成功判定（结论 AY）。
        return all(i.status in ("ok", "info") for i in self.items)

    @property
    def ready_ok(self) -> bool:
        """doctor 是否“就绪”：环境项全 ok/info，且有 profile 时 ready.missing 为空。

        与 ok 分开：ok 是环境自检，ready_ok 才对应文档里的“doctor 到 Ready”，
        CLI 退出码与 --json 信封按 ready_ok 判定。
        """
        if not self.ok:
            return False
        if self.ready is None:
            return True
        return bool(self.ready.get("fully_ready", True))

    @property
    def blocking_items(self) -> list[str]:
        """warn/fail 项名；用于解释 `fully_ready=true` 但整体仍需注意。"""
        return [i.name for i in self.items if i.status in ("warn", "fail")]

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "ok": self.ok,
            "items": [i.to_dict() for i in self.items],
        }
        if self.project_recognition is not None:
            d["project_recognition"] = self.project_recognition
        if self.ready is not None:
            d["ready"] = self.ready
        if self.adapters is not None:
            d["adapters"] = self.adapters
        return d


# ---------------------------------------------------------------------------
# 本机检查
# ---------------------------------------------------------------------------

_WIN_GIT_SSH_CACHE: dict[str, tuple[bool, str]] = {}


def _win_git_ssh_status(git_path: str) -> tuple[bool, str]:
    """Windows git core.sshCommand 检查；进程内缓存，避免每个 doctor 测试起子进程。"""
    if git_path in _WIN_GIT_SSH_CACHE:
        return _WIN_GIT_SSH_CACHE[git_path]
    try:
        r = run_capture(["git", "config", "--global", "core.sshCommand"], capture_output=True, timeout=3)
        ssh_cmd = r.stdout.strip()
        if "ssh.exe" not in ssh_cmd.lower():
            result = (False, '未配置 core.sshCommand，Git 内置 ssh 可能无法正确处理 HOME 路径。建议：`git config --global core.sshCommand "C:/Windows/System32/OpenSSH/ssh.exe"`')
        else:
            result = (True, f"SSH 路径已配置: {ssh_cmd}")
    except Exception as e:
        result = (False, f"无法读取 Git SSH 配置: {e}")
    _WIN_GIT_SSH_CACHE[git_path] = result
    return result


def check_local(report: DoctorReport) -> None:
    py_ver = platform.python_version()
    if sys.version_info >= (3, 10):
        report.add("python", "ok", f"Python {py_ver}")
    else:
        report.add("python", "fail", f"Python {py_ver} (need >=3.10)")

    if shutil.which("git"):
        report.add("git", "ok", "git found")
    else:
        report.add("git", "warn", "git not found (workspace.vcs needs it)")

    # ==== RAG 环境自检（阶段 13；ADR-056 可选）====
    # 只做可用性探测，不 import lancedb/sentence-transformers；后者会连带
    # 加载 torch（数秒），doctor 无权为“检查”付这个成本。
    # RAG 可选：缺失记 info，不参与 ok / 退出码；提示与 brief 共用 rag_env。
    env = rag_environment()
    if env["deps_available"]:
        report.add("rag_deps", "ok", "RAG 依赖已安装")
        if env["model_path"]:
            report.add("rag_model", "ok", f"RAG 模型已就位: {env['model_path']}")
        else:
            report.add("rag_model", "info", env["message"])
    else:
        report.add("rag_deps", "info", env["message"])

    # ==== write guard 安装状态（零写入闭环）====
    try:
        from aiflow.tools.hooks import status as hooks_status

        hs = hooks_status()
        data = hs.data or {}
        if data.get("installed") and data.get("script_exists"):
            report.add("write_guard", "ok", f"installed; policy {data.get('policy')}")
        elif data.get("installed"):
            report.add(
                "write_guard", "warn",
                "installed but script missing; run `aiflow hooks install --yes`",
            )
        else:
            report.add(
                "write_guard", "info",
                "not installed; zero-write is best-effort only (optional: `aiflow hooks install --yes`)",
            )
    except Exception as e:  # noqa: BLE001 - doctor must not break on hook status
        report.add("write_guard", "info", f"cannot check write guard: {e}")

    # ==== Windows 专项检查（阶段 11.5）====
    if platform.system() == "Windows":
        # 1. 检查 setuptools (Python 3.12 venv 默认缺失)
        try:
            importlib.import_module("setuptools")
            report.add("win_setuptools", "ok", "setuptools 已安装")
        except ImportError:
            report.add("win_setuptools", "fail", "缺失 setuptools，请运行 `pip install setuptools wheel`")

        # 2. 检查终端编码 (避免乱码)
        encoding = sys.stdout.encoding or ""
        if encoding.lower() not in ("utf-8", "utf8"):
            report.add("win_encoding", "warn", f"当前终端编码为 {encoding}，建议执行 `chcp 65001` 并设置 $PROFILE 强制 UTF-8，否则中文会乱码")

        # 3. 检查 Git SSH 配置 (避免 HOME 路径解析错误)
        git_bin = shutil.which("git")
        if git_bin:
            ok, message = _win_git_ssh_status(git_bin)
            report.add("win_git_ssh", "ok" if ok else "warn", message)

    if shutil.which("ssh"):
        report.add("ssh", "ok", "ssh client found")
    else:
        report.add("ssh", "fail", "ssh client not found")

    _add_env_profile(report)


def _add_env_profile(report: DoctorReport) -> None:
    """记录本机环境特征（只记录不评判）：时区、locale、shell、文件编码。

    目的：环境差异不是错误，但要知道它存在。不同公司/项目环境不同，
    aiflow 适配环境而非假设环境。
    """
    from datetime import datetime
    import locale

    # 时区
    try:
        tz = datetime.now().astimezone().strftime("%Z %z")
        report.add("env_timezone", "info", f"local timezone: {tz}")
    except Exception:
        report.add("env_timezone", "info", "local timezone: unknown")

    # locale（影响外部工具输出语言，如 Aborted / 已中止）
    try:
        loc = locale.getlocale()
        report.add("env_locale", "info", f"locale: {loc[0] or 'C'}.{loc[1] or ''}")
    except Exception:
        report.add("env_locale", "info", "locale: unknown")

    # shell（影响工具拼的命令语法兼容性）
    import os
    shell = os.environ.get("SHELL", "unknown")
    report.add("env_shell", "info", f"SHELL={shell}")

    # 默认文件编码（影响读源码/日志）
    import sys
    enc = sys.getdefaultencoding()
    fsenc = sys.getfilesystemencoding()
    report.add("env_encoding", "info", f"default={enc}, filesystem={fsenc}")


# ---------------------------------------------------------------------------
# 工程检查
# ---------------------------------------------------------------------------

def _is_plain_gcc(fname: str) -> bool:
    """文件名是否为 <prefix>gcc；要求 prefix 含 '-'（真实交叉工具链前缀惯例）。

    排除裸 gcc 与无连字符的垃圾名（如 notgcc）；版本/binutils 变体不以 gcc 结尾，自然排除。
    """
    if not fname.endswith("gcc") or fname == "gcc":
        return False
    return "-" in fname[:-3]


@lru_cache(maxsize=8)
def _detect_cross_toolchains(
    max_depth: int = 6,
    roots: tuple[Path, ...] | None = None,
) -> list[tuple[str, str]]:
    """扫有限深度找交叉编译器，返回 [(bin_dir, prefix)]。

    从 <prefix>gcc 文件名反推 prefix，不依赖用户先填对 prefix。
    只探测、不写入 profile —— 多版本机器由用户确认候选。
    roots 默认 (/opt, /usr/local)；测试可注入。
    """
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    for root in (roots if roots is not None else (Path("/opt"), Path("/usr/local"))):
        if not root.is_dir():
            continue
        try:
            for p in root.rglob("*-gcc"):
                if len(p.relative_to(root).parts) > max_depth:
                    continue
                if not p.is_file():
                    continue
                fname = p.name
                if not _is_plain_gcc(fname):
                    continue
                bin_dir = str(p.parent)
                prefix = fname[: -len("gcc")]
                key = (bin_dir, prefix)
                if key not in seen:
                    seen.add(key)
                    found.append(key)
        except OSError:
            continue
    return found


def check_project(report: DoctorReport, profile_path: str | Path) -> None:
    try:
        prof = load_profile(profile_path)
        report.add("profile", "ok", f"loaded {prof.name}")
    except Exception as e:
        report.add("profile", "fail", str(e))
        return

    try:
        pdfs = find_datasheets(
            prof.root, extra_dirs=[Path(prof.workspace_dir) / "references"],
        )
    except Exception:  # noqa: BLE001 - discovery must not break doctor
        pdfs = []
    if pdfs:
        index = datasheet_index_status(prof.name)
        if index.get("present"):
            report.add(
                "rag_datasheet", "ok",
                f"{len(pdfs)} PDF datasheet(s); index "
                f"{index.get('files', 0)} file(s)/{index.get('pages', 0)} pages",
            )
        else:
            report.add(
                "rag_datasheet", "info",
                f"{len(pdfs)} PDF datasheet(s) found, no index; optional: "
                "`aiflow rag index-datasheet <profile> --path <pdf-dir>`",
            )

    tc = prof.build.toolchain.path
    if tc:
        if Path(tc).exists():
            report.add("toolchain", "ok", f"toolchain path exists: {tc}")
        else:
            report.add("toolchain", "fail", f"toolchain path not found: {tc}")
    else:
        report.add("toolchain", "warn", "no toolchain configured")
        cands = _detect_cross_toolchains()
        if cands:
            desc = "; ".join(f"path={d} prefix={pfx}" for d, pfx in cands)
            report.add(
                "toolchain_candidates", "warn",
                f"发现 {len(cands)} 个交叉编译器候选（未自动写入 profile，请确认后手填 "
                f"build.toolchain.path/prefix）: {desc}",
            )
        else:
            report.add(
                "toolchain_candidates", "warn",
                "/opt 与 /usr/local 下未找到交叉编译器，请手动提供工具链位置",
            )

    if prof.build.adapter == "cmake":
        if shutil.which("cmake"):
            report.add("cmake", "ok", "cmake found in PATH")
        else:
            report.add("cmake", "fail", "cmake not found")

    # qmake preflight：报版本，并对比 README/docs 中的候选，避免误用 /usr/bin/qmake。
    if prof.build.adapter == "qmake" or "qmake" in str(prof.type):
        raw = getattr(prof, "raw", {}) or {}
        host = (raw.get("build") or {}).get("host") or {}
        qmake = str(host.get("qmake") or "").strip()
        if qmake:
            rc, out, _err = _run_quick([qmake, "-query", "QT_VERSION"])
            if rc == 0 and out:
                report.add("qmake_version", "info", f"{qmake}: Qt {out}")
            else:
                report.add(
                    "qmake_version", "warn",
                    f"cannot query QT_VERSION via {qmake}; verify it is the project's qmake",
                )
        try:
            from aiflow.tools.init import _doc_qmake_candidates

            docs = _doc_qmake_candidates(Path(prof.root))
        except Exception:
            docs = []
        existing_docs = [p for p in docs if Path(p).expanduser().is_file()]
        if existing_docs and qmake and qmake not in existing_docs:
            report.add(
                "qmake_candidates", "warn",
                f"profile qmake={qmake}; README/docs mention {existing_docs}; verify "
                "build.host.qmake before building",
            )
        elif existing_docs and not qmake:
            report.add(
                "qmake_candidates", "warn",
                f"README/docs mention qmake {existing_docs}; profile qmake is empty",
            )


# ---------------------------------------------------------------------------
# 阶段 8：项目识别 + 就绪检查
# ---------------------------------------------------------------------------

def detect_project_info(report: DoctorReport, profile_path: str | Path) -> None:
    """从 profile 读 type（优先）或实时探测，写入 report.project_recognition。"""
    try:
        prof = load_profile(profile_path)
    except Exception:
        return

    raw = getattr(prof, "raw", {}) or {}
    project_type = ((raw.get("project") or {}).get("type") or "").strip() or "unknown"
    detected_files: list[str] = []
    targets: list[str] = []

    # profile 未填 type 时，用 init 的探测逻辑兜底
    if project_type == "unknown":
        try:
            from aiflow.tools.init import _detect_project_type
            project_type, _hints, detected_files = _detect_project_type(Path(prof.root))
        except Exception:
            pass

    # mcu-keil 时再读 targets
    if project_type == "mcu-keil":
        try:
            from aiflow.tools.build_keil import _read_targets_from_uvprojx
            keil = (raw.get("build") or {}).get("keil") or {}
            proj_name = (keil.get("project") or "").strip()
            if proj_name:
                uvproj = Path(prof.root) / proj_name
                if uvproj.exists():
                    targets = _read_targets_from_uvprojx(uvproj)
                    if proj_name not in detected_files:
                        detected_files.append(proj_name)
        except Exception:
            pass

    report.project_recognition = {
        "type": project_type,
        "root": str(prof.root),
        "detected_files": detected_files,
        "targets": targets,
    }


def compute_ready(report: DoctorReport, profile_path: str | Path) -> None:
    """推导"能跑什么命令、还缺什么"，写入 report.ready。"""
    try:
        prof = load_profile(profile_path)
    except Exception:
        return

    raw = getattr(prof, "raw", {}) or {}
    project_type = ((raw.get("project") or {}).get("type") or "").strip() or "unknown"

    # 缺什么（按 project_type 定制）
    missing: list[str] = []
    optional: list[str] = []
    raw_build = raw.get("build") or {}
    v2_sides = {
        side: raw_build.get(side)
        for side in ("host", "target")
        if isinstance(raw_build.get(side), dict)
    }

    if project_type in ("qt-qmake", "c-qmake", "linux-qmake") and v2_sides:
        # Profile v2：逐侧检查显式字段，不猜、不要求 v1 的 toolchain.path
        for side in ("host", "target"):
            cfg = getattr(prof, f"build_{side}", None)
            if cfg is None:
                continue
            if not cfg.qmake:
                missing.append(f"build.{side}.qmake (absolute qmake path)")
            elif not Path(cfg.qmake).exists():
                missing.append(f"build.{side}.qmake (not found: {cfg.qmake})")

            if not cfg.pro_file:
                missing.append(f"build.{side}.pro_file (.pro path)")
            else:
                pro = Path(cfg.pro_file)
                if not pro.is_absolute():
                    pro = prof.root / pro
                if not pro.exists():
                    missing.append(f"build.{side}.pro_file (not found: {pro})")

            if cfg.toolchain.path and not Path(cfg.toolchain.path).exists():
                missing.append(
                    f"build.{side}.toolchain.path (not found: {cfg.toolchain.path})"
                )
            if side == "target" and cfg.sysroot and not Path(cfg.sysroot).exists():
                missing.append(
                    f"build.target.sysroot (not found: {cfg.sysroot})"
                )

        if not prof.deploy.host:
            missing.append("deploy.host (board IP)")
        if not prof.deploy.target_dir:
            missing.append("deploy.target_dir (path on board)")
    elif project_type == "mcu-iar":
        cfg = prof.build
        if not cfg.exe:
            missing.append("build.exe (IarBuild.exe absolute path)")
        elif not Path(cfg.exe).exists():
            missing.append(f"build.exe (not found: {cfg.exe})")
        if not cfg.project:
            missing.append("build.project (.ewp path)")
        else:
            pro = Path(cfg.project)
            if not pro.is_absolute():
                pro = prof.root / pro
            if not pro.exists():
                missing.append(f"build.project (not found: {pro})")
        if not cfg.config:
            missing.append("build.config (Flash / Debuf_Flash)")
        if not prof.deploy.adapter:
            missing.append("deploy.adapter (jlink / openocd)")
    elif project_type == "mcu-keil":
        keil = (raw.get("build") or {}).get("keil") or {}
        cfg = prof.build
        uv4 = str(getattr(cfg, "exe", "") or keil.get("uv4_path") or "").strip()
        project = str(
            getattr(cfg, "project", "") or keil.get("project") or ""
        ).strip()
        if not uv4:
            missing.append("build.exe / build.keil.uv4_path (path to UV4.exe)")
        if not project:
            missing.append("build.project / build.keil.project (path to .uvprojx)")
    elif project_type in ("mcu-gcc", "mcu-iar", "mcu-platformio"):
        if not prof.deploy.adapter:
            missing.append("deploy.adapter (jlink / openocd / stlink)")
    elif project_type in (
        "linux-arm", "linux-generic-cmake", "linux-arm-make",
        "qt-cmake", "qt-qmake", "c-qmake",
    ):
        if not prof.build.toolchain.path:
            missing.append("build.toolchain.path (cross compiler bin dir)")
        if not prof.deploy.host:
            missing.append("deploy.host (board IP)")
        if not prof.deploy.target_dir:
            missing.append("deploy.target_dir (path on board)")
    else:
        # python / node / rust / unknown / generic-make：不强制
        # 可选提醒放 optional，不参与 fully_ready/退出码。
        if not prof.deploy.host:
            optional.append("deploy.host (board IP, if remote deploy needed)")

    # 能跑什么命令：只列缺项为 0 的 build/deploy，避免“Ready 可 deploy”自相矛盾。
    can_run: list[dict[str, str]] = []
    if prof.build.adapter and not any(m.startswith("build.") for m in missing):
        build_commands = []
        if getattr(prof, "build_host", None) is not None:
            build_commands.append(f"aiflow build --profile {profile_path} --host")
        if getattr(prof, "build_target", None) is not None:
            build_commands.append(f"aiflow build --profile {profile_path} --target")
        for command in (build_commands or [f"aiflow build --profile {profile_path}"]):
            can_run.append({
                "command": command,
                "adapter": prof.build.adapter,
                "kind": "build",
            })
    if (
        prof.deploy.adapter
        and not any(m.startswith("deploy.") for m in missing)
        and not any(o.startswith("deploy.") for o in optional)
    ):
        can_run.append({
            "command": f"aiflow deploy --profile {profile_path}",
            "adapter": prof.deploy.adapter,
            "kind": "deploy",
        })
    can_run.append({
        "command": "aiflow measurement --instrument <name> --target <x> [--task-id <id> --db <path>]",
        "adapter": "n/a",
        "kind": "measurement",
    })

    caps = raw.get("capabilities") or {}
    unknowns = []
    for item in (caps.get("unknown") or []):
        text = str(item)
        if text.startswith("build.target") and getattr(prof, "build_target", None) is not None:
            continue
        if text.startswith("deploy.host") and str(prof.deploy.host or "").strip():
            continue
        if text.startswith("deploy.target_dir") and str(prof.deploy.target_dir or "").strip():
            continue
        unknowns.append(item)

    # Profile v2 只声明 host 时，target 缺失是“未配置”而不是“字段错误”：
    # 放进 unknown 提示，不阻断 host-only 项目的 fully_ready。
    if (
        getattr(prof, "version", 1) == 2
        and getattr(prof, "build_target", None) is None
        and getattr(prof, "build_host", None) is not None
        and not any(str(u).startswith("build.target") for u in unknowns)
    ):
        unknowns.append("build.target (not configured; --target unavailable)")

    raw_ws = raw.get("workspace")
    if (
        isinstance(raw_ws, dict)
        and not prof.workspace.write_paths
        and not prof.workspace.allow_modify_outside_write_paths
    ):
        unknowns.append(
            "workspace.write_paths is empty (developer edits denied; add source dirs)"
        )

    raw_run = raw.get("run")
    if isinstance(raw_run, dict):
        host_run = raw_run.get("host") or {}
        if not str(host_run.get("command") or "").strip() and not any(
            str(u).startswith("run.host") for u in unknowns
        ):
            unknowns.append("run.host.command (not configured)")
    fully_ready = len(missing) == 0
    notes: list[str] = []
    if any(str(c.get("kind") or "") == "build" for c in can_run) and not fully_ready:
        notes.append(
            "build command is listed, but target/deploy/toolchain may still be incomplete"
        )
    if (
        getattr(prof, "version", 1) == 2
        and getattr(prof, "build_target", None) is None
        and getattr(prof, "build_host", None) is not None
    ):
        notes.append("only host build is configured; --target is unavailable")
    report.ready = {
        "can_run": can_run,
        "missing": missing,
        "optional": optional,
        "unknown": unknowns,
        "fully_ready": fully_ready,
        "notes": notes,
        # fully_ready 只表示 profile 字段齐全；环境 warn/fail 仍会让
        # ready_ok=False。列出阻断项，避免 JSON 看起来自相矛盾。
        "blocked_by": report.blocking_items,
    }


# ---------------------------------------------------------------------------
# 目标板检查
# ---------------------------------------------------------------------------

def _run_quick(cmd: list[str], timeout: int = 5) -> tuple[int, str, str]:
    try:
        p = run_capture(cmd, capture_output=True, timeout=timeout)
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

    rc, _, err = _run_quick(["ping", "-c", "1", "-W", "2", host])
    if rc == 0:
        report.add("target_ping", "ok", f"ping {host} ok")
    else:
        report.add("target_ping", "fail", f"ping {host} failed: {err}")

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

    # W4-3：加载内置 adapter，把 capability descriptor 纳入报告（doctor 消费）
    try:
        from aiflow.core import registry
        from aiflow.tools.adapters import load_adapters

        load_adapters()
        report.adapters = registry.capabilities()
    except Exception as e:
        report.add("adapters", "warn", f"failed to load adapter capabilities: {e}")

    if profile_path:
        check_project(report, profile_path)
        _check_profile_contract(report, profile_path)
        if check_target_host:
            check_target(report, profile_path)
        # 阶段 8：项目识别 + 就绪检查（有 profile 才做）
        detect_project_info(report, profile_path)
        compute_ready(report, profile_path)
    return report


def _check_profile_contract(report: DoctorReport, profile_path: str | Path) -> None:
    """把 validate_profile 的结构问题纳入 doctor 报告。"""
    try:
        from aiflow.core.profile import validate_profile_file

        validation = validate_profile_file(profile_path)
    except Exception as e:  # noqa: BLE001 - check_project already reports load errors
        report.add("profile_contract", "warn", f"cannot validate profile: {e}")
        return
    for issue in validation.issues:
        status = {"error": "fail", "warning": "warn"}.get(issue.severity, "info")
        report.add(f"profile_contract.{issue.field}", status, issue.message)
