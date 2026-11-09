"""全局路径与目录管理。
位置：aiflow/core/paths.py —— 统一管理工具数据资产（模型、工作区记忆）。
依赖：pathlib。
被依赖：init.py、profile.py、embedder.py、indexer.py、retriever.py。
"""
from pathlib import Path

# 工具根目录：aiflow/core/paths.py 往上三层
TOOL_ROOT = Path(__file__).parent.parent.parent

# 数据统一存放在工具目录下的 data/ 中（绿色便携架构）
DATA_DIR = TOOL_ROOT / "data"
MODELS_DIR = DATA_DIR / "models"
WORKSPACES_DIR = DATA_DIR / "workspaces"

def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
