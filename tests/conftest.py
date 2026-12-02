"""全局测试隔离：强制所有测试的 AIFLOW_DATA_DIR/AIFLOW_HOME 指向临时目录，
防止写脏开发机 data/ 与 ~/.aiflow/defaults.yaml。

环境变量必须在收集阶段（任何 aiflow 模块导入前）设置，否则 paths.DATA_DIR
会按真实 defaults.yaml 解析。
"""
import os
import shutil
import tempfile
from pathlib import Path

import pytest

_SANDBOX = tempfile.mkdtemp(prefix="aiflow_pytest_")
_OLD_DATA_ENV = os.environ.get("AIFLOW_DATA_DIR")
_OLD_HOME_ENV = os.environ.get("AIFLOW_HOME")
os.environ["AIFLOW_DATA_DIR"] = _SANDBOX
os.environ["AIFLOW_HOME"] = str(Path(_SANDBOX) / ".aiflow")


@pytest.fixture(autouse=True, scope="session")
def isolate_aiflow_data():
    # 动态修改已加载的 paths 模块，确保路径指向沙盒
    try:
        from aiflow.core import paths
        paths.DATA_DIR = Path(_SANDBOX)
        paths.MODELS_DIR = paths.DATA_DIR / "models"
        paths.WORKSPACES_DIR = paths.DATA_DIR / "workspaces"
        paths.ensure_dirs()
    except ImportError:
        pass

    yield

    # 测试结束后，清理沙盒并恢复环境变量
    if _OLD_DATA_ENV is None:
        os.environ.pop("AIFLOW_DATA_DIR", None)
    else:
        os.environ["AIFLOW_DATA_DIR"] = _OLD_DATA_ENV
    if _OLD_HOME_ENV is None:
        os.environ.pop("AIFLOW_HOME", None)
    else:
        os.environ["AIFLOW_HOME"] = _OLD_HOME_ENV
    shutil.rmtree(_SANDBOX, ignore_errors=True)
