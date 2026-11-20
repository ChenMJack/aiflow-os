"""RAG 向量化模型加载器。
位置：aiflow/cognition/rag/embedder.py —— 负责加载 bge-m3 并生成向量。
"""
from __future__ import annotations
import os
import threading
from pathlib import Path
from typing import Any

# P1-7：进程内单例缓存。加载失败不写入，下次调用重试。
_MODEL_CACHE: dict[str, Any] = {}
_MODEL_LOCK = threading.Lock()
_CACHE_KEY = "bge-m3"


def _load_model() -> Any:
    """真实加载模型（不含缓存），缺少依赖时抛出明确异常。"""
    try:
        from sentence_transformers import SentenceTransformer
    except ModuleNotFoundError:
        raise RuntimeError(
            "当前环境缺少 RAG 依赖包 (sentence-transformers 等)。\n"
            "【有网环境】请在 aiflow 根目录运行: ./install.sh 重新安装依赖\n"
            "【无网环境】请使用辅助离线包安装。"
        ) from None

    # 优先检查离线模型目录
    root = Path(__file__).resolve().parent.parent.parent.parent
    local_model = root / "data" / "models" / "bge-m3"
    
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
