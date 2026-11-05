"""project.yaml 认知数据的加载、保存与校验。
位置：aiflow/core/project_knowledge.py —— 解析 .aiflow/project.yaml，与 profile.yaml 分离。
依赖：pyyaml、标准库。被依赖：cognition/analyze.py、cognition/retrieve.py（阶段 9）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


def _expand(p: str) -> str:
    """展开 ~ 和 ${ENV}（与 profile.py 保持一致）。"""
    import os
    return os.path.expandvars(os.path.expanduser(p))


@dataclass
class ModuleInfo:
    """项目中的一个模块/目录的认知元信息。"""
    path: str
    files: int = 0
    symbols_count: int = 0
    source_available: bool = True


@dataclass
class ProjectInfo:
    """project.yaml 的 project 段：类型与硬件标识。"""
    type: str = "unknown"
    chip: str = ""
    board: str = ""


@dataclass
class ProjectKnowledge:
    """project.yaml 的完整认知数据（元信息部分，符号明细存索引文件）。"""
    version: int
    scanned_at: str
    fingerprint: str
    project: ProjectInfo
    modules: list[ModuleInfo] = field(default_factory=list)
    symbols_count: int = 0
    index_path: str = ""
    raw: dict = field(default_factory=dict)


def _load_yaml(p: Path) -> dict:
    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError("project.yaml root must be a mapping")
    return data


def load_project(path: str | Path) -> ProjectKnowledge:
    """读取 project.yaml 并返回 ProjectKnowledge 对象。校验风格同 load_profile。"""
    p = Path(_expand(str(path))).resolve()
    if not p.exists():
        raise ValueError(f"project.yaml not found: {p}")

    data = _load_yaml(p)

    if data.get("version") != 1:
        raise ValueError(f"unsupported project version: {data.get('version')}")

    if not isinstance(data.get("project"), dict):
        raise ValueError("project.yaml must contain a 'project' mapping")

    proj_raw = data.get("project", {})
    project = ProjectInfo(
        type=proj_raw.get("type", "unknown"),
        chip=proj_raw.get("chip", ""),
        board=proj_raw.get("board", ""),
    )

    modules: list[ModuleInfo] = []
    for m in data.get("modules", []) or []:
        if not isinstance(m, dict) or "path" not in m:
            raise ValueError("each module must be a mapping with 'path'")
        modules.append(ModuleInfo(
            path=m["path"],
            files=int(m.get("files", 0)),
            symbols_count=int(m.get("symbols_count", 0)),
            source_available=bool(m.get("source_available", True)),
        ))

    return ProjectKnowledge(
        version=1,
        scanned_at=str(data.get("scanned_at", "")),
        fingerprint=str(data.get("fingerprint", "")),
        project=project,
        modules=modules,
        symbols_count=int(data.get("symbols_count", 0)),
        index_path=str(data.get("index_path", "")),
        raw=data,
    )


def _to_dict(k: ProjectKnowledge) -> dict:
    return {
        "version": k.version,
        "scanned_at": k.scanned_at,
        "fingerprint": k.fingerprint,
        "project": {
            "type": k.project.type,
            "chip": k.project.chip,
            "board": k.project.board,
        },
        "modules": [
            {
                "path": m.path,
                "files": m.files,
                "symbols_count": m.symbols_count,
                "source_available": m.source_available,
            }
            for m in k.modules
        ],
        "symbols_count": k.symbols_count,
        "index_path": k.index_path,
    }


def save_project(knowledge: ProjectKnowledge, path: str | Path) -> Path:
    """把 ProjectKnowledge 写成 project.yaml，返回写入路径。"""
    p = Path(_expand(str(path))).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(
        _to_dict(knowledge), allow_unicode=True, sort_keys=False, default_flow_style=False
    )
    p.write_text(text, encoding="utf-8")
    return p
