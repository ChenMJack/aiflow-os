# Adding a tool

> 开发对话硬规则见 `CONVERSATION_RULES.md`（20 条硬规则 + 每轮自查清单）。本文档只讲"怎么加工具"。

一个 aiflow 工具 = 一个函数 + policy 检查 + ToolResult 返回。工具被 CLI 和 MCP 双入口共用。

## 1. 最小工具模板

新建 `aiflow/tools/my_tool.py`：

```python
from __future__ import annotations
import time
from aiflow.core import policy
from aiflow.core.result import ToolResult, make_denied, make_success

TOOL_NAME = "my_tool"

def my_tool(arg1: str, arg2: int = 0) -> ToolResult:
    t0 = time.monotonic()

    # 1) 入口处 policy 检查（必做）
    ctx = policy.ActionContext(action=TOOL_NAME, command=arg1)
    decision = policy.check(ctx)
    if decision.action == "deny":
        return make_denied(TOOL_NAME, message=decision.reason, policy_decision=decision)

    # 2) 业务逻辑
    result_data = {"arg1": arg1, "arg2": arg2}

    # 3) 返回 ToolResult（make_success / make_failure / make_denied）
    return make_success(
        TOOL_NAME,
        data=result_data,
        policy_decision=decision,
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
```

## 2. 登记到 MCP 和 CLI

### MCP（`aiflow/mcp_server.py`）

```python
from aiflow.tools.my_tool import my_tool as my_tool_fn

@server.tool(description="Describe what my_tool does in one line.")
def my_tool(arg1: str, arg2: int = 0) -> dict:
    return my_tool_fn(arg1, arg2).to_dict()

_TOOL_NAMES.append("my_tool")
```

注意：`_TOOL_NAMES.append` **必须**加，否则 `aiflow serve --check` 看不到。

### CLI（`aiflow/cli.py`）

在 `_build_parser` 里加子命令：

```python
sp_my = sub.add_parser("my-tool", help="...")
sp_my.add_argument("arg1")
sp_my.add_argument("--arg2", type=int, default=0)
```

在 `main()` 里加分支：

```python
if args.cmd == "my-tool":
    from aiflow.tools.my_tool import my_tool
    r = my_tool(args.arg1, args.arg2)
    print(r.to_json())
    return 0 if r.ok else 1
```

## 3. 加测试

新建 `tests/unit/test_my_tool.py`：

```python
from aiflow.tools.my_tool import my_tool

def test_success():
    r = my_tool("x", 1)
    assert r.ok
    assert r.data == {"arg1": "x", "arg2": 1}

def test_denied(monkeypatch):
    from aiflow.core.result import PolicyDecision
    from aiflow.tools import my_tool as mod
    fake = PolicyDecision(action="deny", mode="deny", reason="test")
    monkeypatch.setattr(mod.policy, "check", lambda ctx: fake)
    r = my_tool("x")
    assert r.status.value == "denied"
```

同时在 `tests/unit/test_mcp_server.py` 的 `EXPECTED_TOOLS` 里加 `"my_tool"`，
在 `tests/contract/test_ping_cli_mcp.py` 里把 `"25 tool(s)"` 改成 `"26 tool(s)"`。

## 4. 常见错误

- ❌ 忘记入口 policy 检查
- ❌ 忘记 `_TOOL_NAMES.append`
- ❌ 返回裸 dict 而不是 `ToolResult`
- ❌ 直接抛异常而不是 `make_failure`
- ❌ 用 `print()` 打日志（污染 stdout，MCP 会崩）

