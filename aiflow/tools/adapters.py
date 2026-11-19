"""加载内置 adapter 模块，触发 registry 自注册（W4-3）。

位置：aiflow/tools/adapters.py
依赖：importlib、pkgutil、aiflow.core.registry。
被依赖：doctor（能力清单）、tests/contract/test_adapter_contract.py。

约定：新增 adapter 只需新增 tools/build_<name>.py 或 tools/deploy_<name>.py，
本模块按前缀发现并 import，不需要维护名单。
"""
from __future__ import annotations

import importlib
import pkgutil

from aiflow.core import registry

_ADAPTER_PREFIXES = ("build_", "deploy_")


def load_adapters() -> dict[str, list[str]]:
    """import 所有内置 build_*/deploy_* 模块，返回 {category: [name, ...]}。"""
    import aiflow.tools as tools_pkg

    # cmake adapter 在 tools/build.py 本身，名字不带 build_ 前缀
    importlib.import_module("aiflow.tools.build")

    for mod in pkgutil.iter_modules(tools_pkg.__path__):
        if mod.name.startswith(_ADAPTER_PREFIXES):
            importlib.import_module(f"{tools_pkg.__name__}.{mod.name}")

    return registry.snapshot()