"""向量化模型封装。
位置：aiflow/cognition/rag/embedder.py —— 懒加载 bge-m3，提供批量编码接口。
依赖：sentence-transformers。
被依赖：indexer.py、retriever.py。
"""
from __future__ import annotations
import threading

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
                _model = SentenceTransformer(_MODEL_NAME, device="cpu")
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量编码，返回 512 维向量列表。"""
    model = get_model()
    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v[: _DIM].tolist() for v in vecs]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
