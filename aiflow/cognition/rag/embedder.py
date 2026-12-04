"""RAG 向量化模型加载器。
位置：aiflow/cognition/rag/embedder.py —— 负责加载 bge-m3 并生成向量。
"""
from __future__ import annotations
import json
import os
import threading
from pathlib import Path
from typing import Any

# P1-7：进程内单例缓存。加载失败不写入，下次调用重试。
_MODEL_CACHE: dict[str, Any] = {}
_MODEL_LOCK = threading.Lock()
_CACHE_KEY = "bge-m3"
_MODEL_NAME = "bge-m3"
_FALLBACK_DIM = 1024


def model_signature() -> dict[str, Any]:
    """返回当前 embedding 模型签名（名称 + 维度），不加载模型。

    C6 迁移：旧索引可能来自 512 维模型。写入/比较 manifest 前先读本地
    `data/models/bge-m3/config.json` 的 hidden_size；缺失时回退 bge-m3 已知维度。
    """
    dim = _FALLBACK_DIM
    # 与 doctor / P4-10 安装器同一来源：尊重 AIFLOW_DATA_DIR，而不是写死 app/data。
    from aiflow.core.paths import MODELS_DIR

    cfg_path = MODELS_DIR / _MODEL_NAME / "config.json"
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        value = cfg.get("hidden_size")
        if isinstance(value, int) and value > 0:
            dim = value
    except (OSError, ValueError):
        pass
    return {"name": _MODEL_NAME, "dim": dim}


def _load_model() -> Any:
    """真实加载模型（不含缓存），缺少依赖时抛出明确异常。"""
    try:
        from sentence_transformers import SentenceTransformer
    except ModuleNotFoundError:
        raise RuntimeError(
            "当前环境缺少 RAG 依赖包 (sentence-transformers 等)。\n"
            "【安装】在绿色纯净版根目录运行: ./aiflow runtime add-rag --from <rag-addon> --model-from <models> --yes；\n"
            "或使用安装器第 2 步选择在线/离线 RAG 包。"
        ) from None

    # 优先检查离线模型目录（与 doctor 的 MODELS_DIR 同源）
    from aiflow.core.paths import MODELS_DIR

    local_model = MODELS_DIR / "bge-m3"
    
    # 如果本地没有，使用阿里云 ModelScope (魔搭) 高速下载
    if not local_model.exists():
        try:
            from modelscope import snapshot_download
            print("⏳ 正在使用 ModelScope (国内极速) 下载 bge-m3 模型...")
            local_model.parent.mkdir(parents=True, exist_ok=True)
            local_model.mkdir(parents=True, exist_ok=True)
            snapshot_download('BAAI/bge-m3', local_dir=str(local_model))
        except ImportError:
            print("⚠️ 未安装 modelscope，回退到 HuggingFace 镜像下载...")
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        except Exception as e:
            print(f"⚠️ ModelScope 下载失败: {e}，回退到 HuggingFace 镜像...")
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

    if local_model.exists():
        return SentenceTransformer(str(local_model), device="cpu")
    
    # 兜底
    return SentenceTransformer("BAAI/bge-m3", device="cpu")


def get_model() -> Any:
    """返回进程内单例模型；加载失败不缓存，下一次调用会重试。"""
    with _MODEL_LOCK:
        model = _MODEL_CACHE.get(_CACHE_KEY)
        if model is not None:
            return model
        model = _load_model()
        _MODEL_CACHE[_CACHE_KEY] = model
        return model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """把文本转化为向量。"""
    model = get_model()
    embeddings = model.encode(texts, normalize_embeddings=True)
    return embeddings.tolist()


def embed_query(query: str) -> list[float]:
    """把单条检索词转化为向量。

    C6 修复：search_code / search_datasheet 一直引用本函数，但实现缺失，
    导致代码 RAG 与 datasheet RAG 的检索入口直接 ImportError。
    与 embed_texts 共用同一模型、同一 normalize 设置，保证索引/查询同空间。
    """
    return embed_texts([query])[0]
