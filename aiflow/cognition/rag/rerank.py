"""可选 reranker（cross-encoder）：对 `recall` 融合后的 top-k 做二次排序。

设计边界：
- **只排序，不扩候选**：候选集由词法+向量融合决定，rerank 不增删；
  这样 `--strategy rerank` 不会改变 recall@k，只改善 MRR/precision@1。
- 本地模型、不联网、不调 LLM；模型不进基础包，路径为
  `AIFLOW_RERANK_MODEL` 或 `data/models/bge-reranker-base`。
- 未安装/加载失败返回 None，`recall` 回退到融合顺序并 warning。

2026-12-08 本机实验（bge-reranker-base，CPU）：只重排融合 top-5 时
20 题 recall@5 保持 15/20，MRR 0.520→0.677、precision@1 0.40→0.65，
约 1.5s/问。全候选并集 rerank 反而掉 recall（p3 的 doc 证据看不到全文），
因此这里固定“只重排已选结果”。
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

_MODEL_CACHE: dict[str, Any] = {}
_MODEL_LOCK = threading.Lock()
_MODEL_NAME = "bge-reranker-base"
_MIN_FREE_MB_DEFAULT = 2000


def _is_model_dir(path: Path) -> bool:
    if not (path / "config.json").is_file():
        return False
    return (path / "model.safetensors").is_file() or (path / "pytorch_model.bin").is_file()


def model_path() -> Path | None:
    """定位 reranker 模型；未安装返回 None（不加载模型）。"""
    raw = os.environ.get("AIFLOW_RERANK_MODEL")
    if raw:
        path = Path(raw).expanduser()
        return path if _is_model_dir(path) else None
    from aiflow.core.paths import MODELS_DIR

    for base in (
        Path(MODELS_DIR) / _MODEL_NAME,
        Path.home() / ".aiflow" / "models" / _MODEL_NAME,
    ):
        if _is_model_dir(base):
            return base
    return None


def available() -> bool:
    """模型与依赖都就位才可用；不触发模型加载。"""
    if model_path() is None:
        return False
    from aiflow.core.rag_env import module_available

    return module_available("sentence_transformers")


def _available_mb() -> int | None:
    """Linux 读 /proc/meminfo；其他平台返回 None（不阻塞）。"""
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        return None
    return None


def _check_memory() -> None:
    raw = os.environ.get("AIFLOW_RERANK_MIN_FREE_MB")
    try:
        minimum = max(0, int(raw)) if raw is not None else _MIN_FREE_MB_DEFAULT
    except ValueError:
        minimum = _MIN_FREE_MB_DEFAULT
    if minimum <= 0:
        return
    free = _available_mb()
    if free is None or free >= minimum:
        return
    raise RuntimeError(
        f"内存不足：MemAvailable={free}MB < {minimum}MB，拒绝加载 reranker；"
        "可关闭大程序或设置 AIFLOW_RERANK_MIN_FREE_MB=0。"
    )


def _get_model(path: Path):
    key = str(path)
    with _MODEL_LOCK:
        cached = _MODEL_CACHE.get(key)
        if cached is not None:
            return cached
        _check_memory()
        from sentence_transformers import CrossEncoder

        model = CrossEncoder(str(path), device="cpu", max_length=512)
        _MODEL_CACHE[key] = model
        return model


def _candidate_text(candidate: dict) -> str:
    parts = [
        str(candidate.get("title") or ""),
        str(candidate.get("summary") or candidate.get("snippet") or ""),
        " ".join(str(a) for a in (candidate.get("anchors") or [])),
    ]
    return " \n ".join(p for p in parts if p)[:4000]


def rerank(
    query: str,
    candidates: list[dict[str, Any]],
    *,
    top_k: int | None = None,
) -> list[float] | None:
    """返回与 candidates 等长的相关性分数；不可用/失败返回 None。

    分数是 cross-encoder logits（不是概率），只用于排序；调用方不得据此改写候选集。
    """
    if not candidates:
        return []
    path = model_path()
    if path is None:
        return None
    try:
        model = _get_model(path)
        pairs = [(query, _candidate_text(candidate)) for candidate in candidates]
        scores = model.predict(pairs, batch_size=8)
        return [float(score) for score in scores]
    except Exception:  # noqa: BLE001 - 可选能力失败必须降级，不影响 recall
        return None