"""自研 workflow engine：节点注册、YAML 加载、动态选链。
位置：aiflow/core/workflow_engine.py —— 编排层骨架，替代 runner 里写死的 _WORKFLOWS。
依赖：pyyaml、标准库。被依赖：core/runner.py（切片 7）、aiflow/nodes/*（自注册）。
"""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Callable

import yaml

NodeFn = Callable[[dict], dict]

# 默认 workflow 目录：aiflow/workflows/
_WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "workflows"

# 节点注册表：name -> fn
_NODES: dict[str, NodeFn] = {}

# 选链规则已外置到 workflows/*.yaml 的 selection 段（W4-2）。
# 本文件只负责加载与匹配，不写死任何项目类型前缀。


class WorkflowError(Exception):
    """workflow 定义或节点注册相关的错误。"""


def register_node(name: str) -> Callable[[NodeFn], NodeFn]:
    """装饰器：把节点函数注册到 engine。"""
    def deco(fn: NodeFn) -> NodeFn:
        _NODES[name] = fn
        return fn
    return deco


def list_registered_nodes() -> list[str]:
    """返回已注册节点名（测试与诊断用）。"""
    return list(_NODES.keys())


def discover_nodes() -> None:
    """触发 aiflow.nodes 包的自注册；包不存在时静默跳过（阶段 9 切片 4 时还没建）。"""
    try:
        importlib.import_module("aiflow.nodes")
    except ImportError:
        pass


def _workflow_path(name: str, search_dir: Path | None = None) -> Path:
    d = search_dir or _WORKFLOWS_DIR
    return d / f"{name}.yaml"


def list_workflows(search_dir: Path | None = None) -> list[str]:
    """返回所有可用 workflow 名（不含 .yaml 后缀），按名称排序。

    P1-14：start_workflow 在 workflow 不存在时用此列出可恢复选项。
    """
    d = search_dir or _WORKFLOWS_DIR
    if not d.exists():
        return []
    return sorted(p.stem for p in d.glob("*.yaml"))


def load_workflow_yaml(name: str, search_dir: Path | None = None) -> dict:
    """读并校验 workflows/<name>.yaml 的结构，返回原始 dict。"""
    p = _workflow_path(name, search_dir)
    if not p.exists():
        raise WorkflowError(f"workflow yaml not found: {p}")
    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise WorkflowError(f"workflow yaml root must be a mapping: {p}")
    if data.get("version") != 1:
        raise WorkflowError(f"unsupported workflow version in {p}: {data.get('version')}")
    if not data.get("name"):
        raise WorkflowError(f"workflow.name missing in {p}")
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise WorkflowError(f"workflow.nodes must be a non-empty list in {p}")
    for n in nodes:
        if not isinstance(n, str):
            raise WorkflowError(f"workflow.nodes entries must be strings in {p}: {n!r}")
    return data


def get_workflow(name: str, search_dir: Path | None = None) -> list[tuple[str, NodeFn]] | None:
    """解析 workflow 为 [(node_name, fn)]；文件不存在返回 None（兼容 runner 回退）。

    节点未注册时抛 WorkflowError —— 不静默跳过。
    """
    p = _workflow_path(name, search_dir)
    if not p.exists():
        return None

    discover_nodes()
    data = load_workflow_yaml(name, search_dir)

    out: list[tuple[str, NodeFn]] = []
    missing: list[str] = []
    for node_name in data["nodes"]:
        fn = _NODES.get(node_name)
        if fn is None:
            missing.append(node_name)
        else:
            out.append((node_name, fn))
    if missing:
        raise WorkflowError(
            f"workflow {name!r} references unregistered node(s): {missing}; "
            f"registered: {sorted(_NODES)}"
        )
    return out


def workflow_requires(name: str, search_dir: Path | None = None) -> dict:
    """读 workflow 的 requires 段（profile_fields 等），供 detect_gaps 使用。"""
    data = load_workflow_yaml(name, search_dir)
    req = data.get("requires", {})
    return req if isinstance(req, dict) else {}


def _field_present(raw: Any, dotted: str) -> bool:
    """按点路径检查 profile.raw 中字段是否存在且非空。"""
    val: Any = raw
    for part in str(dotted).split("."):
        if not isinstance(val, dict):
            return False
        val = val.get(part)
    return val not in (None, "", [], {})


def missing_required_fields(profile_raw: dict, requires: dict) -> list[str]:
    """返回缺失的 profile 字段。

    - `profile_fields`：AND，每一项都必须存在；
    - `profile_fields_any`：每组是 OR，组内任一存在即可，所有组均需满足。
    """
    if not isinstance(requires, dict):
        return []
    raw = profile_raw if isinstance(profile_raw, dict) else {}
    missing: list[str] = []

    for field_name in requires.get("profile_fields") or []:
        if not _field_present(raw, field_name):
            missing.append(str(field_name))

    for group in requires.get("profile_fields_any") or []:
        if not isinstance(group, list) or not group:
            continue
        if not any(_field_present(raw, str(f)) for f in group):
            missing.append("one of [" + ", ".join(str(f) for f in group) + "]")

    return missing


def select_workflow(
    profile_type: str, intent: str, search_dir: Path | None = None
) -> str | None:
    """按 workflow YAML 的 selection 段选链；未识别返回 None（让 CC 显式指定）。

    selection 结构：
        selection:
          intents: [debug_crash]
          project_types: [mcu-keil, ...]   # 省略 = 不限制类型

    遍历 workflows 目录下按名称排序的 YAML，返回第一个匹配项。
    """
    d = search_dir or _WORKFLOWS_DIR
    t = (profile_type or "").strip()

    for name in list_workflows(d):
        try:
            data = load_workflow_yaml(name, d)
        except WorkflowError:
            continue
        selection = data.get("selection")
        if not isinstance(selection, dict):
            continue
        if intent not in (selection.get("intents") or []):
            continue
        types = selection.get("project_types")
        if types and t not in types:
            continue
        return name
    return None
