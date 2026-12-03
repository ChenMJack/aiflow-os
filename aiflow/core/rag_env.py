"""RAG 可选能力状态（brief/doctor 共用同一事实与措辞）。

位置：aiflow/core/rag_env.py
依赖：标准库；MODELS_DIR 延迟导入（测试会 monkeypatch aiflow.core.paths）。
被依赖：aiflow/doctor/checks.py、aiflow/tools/brief.py。

RAG 是可选配件（ADR-056）：缺失只降级语义/手册检索，不影响 build/deploy。
因此两个命令必须用同一套事实和提示，并且缺失不应让 doctor 判为 not ready。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

OPTIONAL_NOTE = "RAG 为可选能力：缺失只影响语义/手册检索，不影响 build/deploy。"

_INSTALL_MODEL_HINT = (
    "安装: aiflow runtime add-rag --from <addon.tar.gz> "
    "--model-from <models.tar.gz> --yes，或放入 data/models/bge-m3"
)
_INSTALL_DEPS_RUNTIME_HINT = (
    "如需启用，请运行: aiflow runtime add-rag --from <addon.tar.gz> "
    "[--model-from <models.tar.gz>] --yes"
)
_INSTALL_DEPS_PIP_HINT = '如需启用，请手动执行: pip install -e ".[rag]"'


def module_available(name: str) -> bool:
    """模块是否可导入；优先 sys.modules（测试会注入 fake），否则 find_spec。"""
    if name in sys.modules:
        return sys.modules[name] is not None
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def find_rag_model() -> Path | None:
    """按 embedder 的真实顺序定位 bge-m3：工具侧 data/models 优先，旧 ~/.aiflow 回退。"""
    from aiflow.core.paths import MODELS_DIR

    candidates = [
        Path(MODELS_DIR) / "bge-m3",
        Path.home() / ".aiflow" / "models" / "bge-m3",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _in_runtime() -> bool:
    try:
        from aiflow.tools.rag_addon import detect_runtime_root

        return detect_runtime_root() is not None
    except Exception:  # pragma: no cover - 绿色运行时探测失败按非绿色处理
        return False


def rag_environment(*, in_runtime: bool | None = None) -> dict[str, Any]:
    """返回 RAG 依赖/模型状态与一条可直接展示的统一提示。

    status: ready | no_model | no_deps
    """
    deps = module_available("lancedb") and module_available("sentence_transformers")
    model = find_rag_model()
    if in_runtime is None:
        in_runtime = _in_runtime()

    if deps and model is not None:
        status = "ready"
        message = f"RAG 依赖已安装；bge-m3 模型已就位: {model}"
    elif deps:
        status = "no_model"
        message = f"缺少 bge-m3 模型；RAG 语义/手册检索不可用（可选，不影响 build/deploy）。{_INSTALL_MODEL_HINT}"
    else:
        status = "no_deps"
        hint = _INSTALL_DEPS_RUNTIME_HINT if in_runtime else _INSTALL_DEPS_PIP_HINT
        message = (
            "未安装 RAG 依赖 (lancedb, sentence-transformers)；"
            f"RAG 不可用（可选，不影响 build/deploy）。{hint}"
        )

    return {
        "available": status == "ready",
        "status": status,
        "deps_available": deps,
        "model_path": str(model) if model is not None else None,
        "optional": True,
        "message": message,
    }