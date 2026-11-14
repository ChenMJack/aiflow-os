"""全局路径与目录管理。
位置：aiflow/core/paths.py —— 统一管理工具数据资产（模型、工作区记忆）。
依赖：pathlib、hashlib。
被依赖：init.py、profile.py、embedder.py、indexer.py、retriever.py、cli.py、mcp_server.py。
"""
import hashlib
import os
from pathlib import Path

# 工具根目录：aiflow/core/paths.py 往上三层
TOOL_ROOT = Path(__file__).parent.parent.parent

# 数据统一存放在工具目录下的 data/ 中（绿色便携架构）
# 允许通过环境变量覆盖（主要用于 pytest 隔离，防止测试写脏真实 data 目录）
_env_data = os.environ.get("AIFLOW_DATA_DIR")
if _env_data:
    DATA_DIR = Path(_env_data)
else:
    DATA_DIR = TOOL_ROOT / "data"
MODELS_DIR = DATA_DIR / "models"
WORKSPACES_DIR = DATA_DIR / "workspaces"


def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)


def default_workspace_dir(cwd: str | Path | None = None) -> Path:
    """无痕架构：项目工作区目录 data/workspaces/<name>_<hash>/。

    <hash> 规则与 init.py 的 workspace 目录规则一致：md5(项目绝对路径)[:8]。
    所有项目级资产（DB、policy、profile、索引）都应放在此目录下，不在项目目录。
    """
    cwd_path = Path(cwd or os.getcwd()).resolve()
    h = hashlib.md5(cwd_path.as_posix().encode("utf-8")).hexdigest()[:8]
    return WORKSPACES_DIR / f"{cwd_path.name or 'unnamed'}_{h}"


def default_db_path(cwd: str | Path | None = None) -> str:
    """无痕架构：默认 DB 路径在 data/workspaces/<name>_<hash>/aiflow.db，不在 CWD。"""
    return str(default_workspace_dir(cwd) / "aiflow.db")
