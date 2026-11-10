"""向量化模型封装。
位置：aiflow/cognition/rag/embedder.py —— 懒加载 bge-m3，提供批量编码接口。
依赖：sentence-transformers。
被依赖：indexer.py、retriever.py。
"""
from __future__ import annotations
import os
import threading
from pathlib import Path

_model = None
_lock = threading.Lock()
_MODEL_NAME = "BAAI/bge-m3"
_DIM = 512  # 降维优化：截取前 512 维，精度损失极小，存储和搜索速度提升


def get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                
                # 优先检查本地离线模型目录 (~/.aiflow/models/bge-m3)
                from aiflow.core.paths import MODELS_DIR
                local_model_dir = MODELS_DIR / "bge-m3"
                if local_model_dir.exists():
                    print(f"📦 发现本地离线模型，正在加载（首次启动需从硬盘载入 2.2GB 权重，请稍候）: {local_model_dir}")
                    os.environ['HF_HUB_OFFLINE'] = '1'
                    try:
                        _model = SentenceTransformer(str(local_model_dir), device="cpu")
                    except Exception as e:
                        print(f"⚠️ 本地模型加载失败（可能是文件损坏或软链接失效）: {e}")
                        print("🔄 自动降级为在线下载模式...")
                        os.environ['HF_HUB_OFFLINE'] = '0'
                        _model = SentenceTransformer(_MODEL_NAME, device="cpu")
                else:
                    print("🌐 未发现本地离线模型，将从 HuggingFace (或镜像源) 下载...")
                    _model = SentenceTransformer(_MODEL_NAME, device="cpu")
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量编码，返回 512 维向量列表。"""
    model = get_model()
    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v[: _DIM].tolist() for v in vecs]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
