# Adding an adapter

> 开发对话硬规则见 `CONVERSATION_RULES.md`（20 条硬规则 + 每轮自查清单）。本文档只讲"怎么加 adapter"。

adapter 是"某类动作的具体实现"。当前五类：`build` / `deploy` / `debug` / `telemetry` / `vcs`。

**这是 aiflow 扩展性的核心机制**：加一个新 adapter **只新增一个文件**，不改核心代码。

## 1. 示例：加一个 `meson` build adapter

新建 `aiflow/tools/build_meson.py`：

```python
from __future__ import annotations
import subprocess
from aiflow.core import registry
from aiflow.core.result import ToolResult, make_failure, make_success
from aiflow.tools.build import BuildAdapter


@registry.register_adapter(
    "build", "meson",
    version="0.1.0",
    description="Meson build adapter",
)
class MesonAdapter(BuildAdapter):
    name = "meson"

    def build(self, profile, timeout: int = 600) -> ToolResult:
        try:
            p = subprocess.run(
                ["meson", "compile", "-C", "builddir"],
                cwd=str(profile.root),
                capture_output=True, text=True, timeout=timeout,
                start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            return make_failure("build_meson", errors=[{"type": "timeout", "message": "meson timed out"}])
        if p.returncode != 0:
            return make_failure(
                "build_meson",
                errors=[{"type": "build", "message": "meson failed"}],
                exit_code=p.returncode,
                raw_tail=p.stdout + p.stderr,
            )
        return make_success("build_meson", data={"adapter": "meson"})
```

**不需要改 `aiflow/tools/build.py`。** 派发器会自动 import `aiflow.tools.build_meson` 触发注册。

## 2. 用户侧怎么用

在 `profile.yaml` 里改一行：

```yaml
build:
  adapter: meson
```

然后：

```bash
aiflow build --profile path/to/profile.yaml
```

CC 通过 MCP 调 `build` 工具也一样生效，无感。

## 3. 注册表自动发现机制

`tools/build.py` 里的派发逻辑：

```python
def _ensure_adapter_loaded(adapter_name):
    importlib.import_module(f"aiflow.tools.build_{adapter_name}")
    # ModuleNotFoundError 会静默忽略
```

所以你只需要：

- 文件名是 `aiflow/tools/build_<adapter_name>.py`
- 文件里用 `@registry.register_adapter("build", "<adapter_name>")` 装饰类

## 4. 加测试

新建 `tests/unit/test_build_meson.py`：

```python
from unittest.mock import patch, MagicMock
import pytest
from aiflow.core import registry

@pytest.fixture(autouse=True)
def import_adapter():
    import aiflow.tools.build_meson  # noqa

def test_meson_registered():
    assert "meson" in registry.list_adapters("build")

def test_meson_runs(tmp_path):
    from aiflow.tools.build import build
    # 造一个 profile.build.adapter=meson 的临时 profile
    # 用 mock subprocess 验证命令是 ["meson", "compile", "-C", "builddir"]
    ...
```

## 5. 其他类别的 adapter

- `deploy` adapter：放在 `aiflow/tools/deploy_<name>.py`，装饰器用 `"deploy"` 类别。**需要先创建一个 `DeployAdapter` 基类**（当前只有 `BuildAdapter`，deploy 类还没抽象）
- `vcs` adapter：类似，需要先有 `VcsAdapter` 基类（当前只有 git 实现，没有抽象）

**加新类别时的步骤**：

1. 在 `aiflow/core/registry.py` 的 `ADAPTER_CATEGORIES` 里加类别名
2. 在 `aiflow/tools/<类别>.py` 里定义 `XXXAdapter` 基类
3. 写对应的派发函数（参考 `build()`）
4. 加 CLI / MCP 入口

## 6. 测试“验收”清单

加完 adapter，确认：

- [ ] `python -m pytest -q` 全绿
- [ ] `aiflow serve --check` 工具数不变（adapter 不是 tool，不影响 tool 计数）
- [ ] 改 `profile.build.adapter: <新名字>` 后 `aiflow build` 走新 adapter
- [ ] 删掉 adapter 文件后 `aiflow build` 返回 `AdapterNotFoundError`（不是崩溃）

