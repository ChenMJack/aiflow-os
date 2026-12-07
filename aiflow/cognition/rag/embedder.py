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
_MIN_FREE_MB_DEFAULT = 4000
_THREAD_KEYS = (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)


def _min_free_mb() -> int:
    """加载模型前要求的最低可用内存（MB）；0 关闭护栏。"""
    raw = os.environ.get("AIFLOW_RAG_MIN_FREE_MB")
    if raw is None:
        return _MIN_FREE_MB_DEFAULT
    try:
        return max(0, int(raw))
    except ValueError:
        return _MIN_FREE_MB_DEFAULT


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
    """内存不足时在导入 torch/模型前拒绝，避免把整机拖入 swap/卡死。"""
    minimum = _min_free_mb()
    if minimum <= 0:
        return
    available = _available_mb()
    if available is None or available >= minimum:
        return
    raise RuntimeError(
        f"内存不足：MemAvailable={available}MB，低于安全阈值 {minimum}MB；"
        "为避免系统卡死，已拒绝加载 bge-m3。请关闭 VS Code/QtCreator 等大程序，"
        "或改用 `aiflow resume` / 词法 recall（不加载模型）。"
        "如确认要加载，可设置 AIFLOW_RAG_MIN_FREE_MB=0。"
    )


def _configure_threads() -> None:
    """限制 OpenMP/MKL 线程，降低模型加载/编码时的 CPU 峰值。"""
    default = str(os.environ.get("AIFLOW_RAG_THREADS") or "2")
    for key in _THREAD_KEYS:
        os.environ.setdefault(key, default)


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
    _configure_threads()
    _check_memory()
    try:
        from sentence_transformers import SentenceTransformer
    except ModuleNotFoundError:
        raise RuntimeError(
            "当前环境缺少 RAG 依赖包 (sentence-transformers 等)。\n"
            "【安装】在绿色纯净版根目录运行: ./aiflow runtime add-rag --from <rag-addon> --model-from <models> --yes；\n"
            "或使用安装器第 2 步选择在线/离线 RAG 包。"
        ) from None
    try:
        import torch

        threads = int(os.environ.get("AIFLOW_RAG_THREADS") or "0")
        if threads > 0:
            torch.set_num_threads(threads)
    except Exception:  # noqa: BLE001 - thread cap is best-effort
        pass

    # 本地模型优先（MODELS_DIR 与 ~/.aiflow/models 同源解析）
    from aiflow.core.paths import MODELS_DIR
    from aiflow.core.rag_env import find_rag_model

    model_path = find_rag_model()
    if model_path is None:
        # 默认不联网；只有显式 AIFLOW_RAG_ALLOW_DOWNLOAD=1 才允许下载。
        if os.environ.get("AIFLOW_RAG_ALLOW_DOWNLOAD") != "1":
            raise RuntimeError(
                "bge-m3 模型未找到；为避免意外联网/数 GB 下载，已拒绝加载。"
                "请用安装器安装离线模型，或显式设置 AIFLOW_RAG_ALLOW_DOWNLOAD=1 后再重试。"
            )
        local_model = MODELS_DIR / "bge-m3"
        try:
            from modelscope import snapshot_download
            print("⏳ 已显式允许下载：正在使用 ModelScope 下载 bge-m3 模型...")
            local_model.parent.mkdir(parents=True, exist_ok=True)
            local_model.mkdir(parents=True, exist_ok=True)
            snapshot_download("BAAI/bge-m3", local_dir=str(local_model))
        except ImportError:
            print("⚠️ 未安装 modelscope，回退到 HuggingFace 镜像下载...")
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        except Exception as e:
            print(f"⚠️ ModelScope 下载失败: {e}，回退到 HuggingFace 镜像...")
            os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        model_path = find_rag_model()
        if model_path is None:
            raise RuntimeError(
                "bge-m3 下载后仍未找到模型；请检查网络/安装器，或改用词法 recall。"
            )
    return SentenceTransformer(str(model_path), device="cpu")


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
