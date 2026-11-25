"""全局测试隔离：强制所有测试的 AIFLOW_DATA_DIR 指向临时目录，防止写脏开发机数据。"""
import os
import shutil
import tempfile
import pytest

@pytest.fixture(autouse=True, scope="session")
def isolate_aiflow_data():
    # 1. 在系统临时目录创建一个沙盒
    sandbox = tempfile.mkdtemp(prefix="aiflow_pytest_")
    
    # 2. 强制设置环境变量（必须在任何 aiflow 模块导入前生效，或者动态生效）
    old_env = os.environ.get("AIFLOW_DATA_DIR")
    os.environ["AIFLOW_DATA_DIR"] = sandbox
    
    # 3. 动态修改已加载的 paths 模块，确保路径指向沙盒
    try:
        from aiflow.core import paths
        paths.DATA_DIR = __import__("pathlib").Path(sandbox)
        paths.MODELS_DIR = paths.DATA_DIR / "models"
        paths.WORKSPACES_DIR = paths.DATA_DIR / "workspaces"
        paths.ensure_dirs()
    except ImportError:
        pass
        
    yield
    
    # 4. 测试结束后，清理沙盒并恢复环境变量
    if old_env is None:
        os.environ.pop("AIFLOW_DATA_DIR", None)
    else:
        os.environ["AIFLOW_DATA_DIR"] = old_env
    shutil.rmtree(sandbox, ignore_errors=True)


@pytest.fixture(autouse=True)
def block_real_llm(request, monkeypatch):
    """默认测试禁止创建真实 OpenAI 客户端；需要真实 LLM 的测试标 @pytest.mark.llm。"""
    if request.node.get_closest_marker("llm"):
        return
    try:
        import aiflow.core.llm as llm
    except ImportError:
        return

    def _blocked(*args, **kwargs):
        raise RuntimeError(
            "real LLM client disabled in tests; mock aiflow.core.llm.* "
            "(or mark the test with @pytest.mark.llm for opt-in)"
        )

    monkeypatch.setattr(llm, "OpenAI", _blocked)
