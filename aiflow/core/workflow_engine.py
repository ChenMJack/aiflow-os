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

# 选链规则：(intent, type_prefixes or None, workflow_name)，按序匹配
_SELECT_RULES: list[tuple[str, tuple[str, ...] | None, str]] = [
    ("debug_crash", ("mcu-",), "mcu_debug_crash"),
    ("debug_crash", ("linux-", "qt-"), "qt_debug_crash"),
    ("git_merge", None, "git_merge"),
]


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


def select_workflow(profile_type: str, intent: str) -> str | None:
    """按 profile.type + intent 选链；未识别返回 None（让 CC 显式指定）。"""
    t = (profile_type or "").strip()
    for rule_intent, prefixes, wf_name in _SELECT_RULES:
        if intent != rule_intent:
            continue
        if prefixes is None:
            return wf_name
        if any(t.startswith(p) for p in prefixes):
            return wf_name
    return None
