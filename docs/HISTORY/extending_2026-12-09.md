> 📋 层级：L3 记录｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-27
> **用途**：加角色/剧本/工具/adapter 的扩展指南。
> **上位文件**：`docs/BLUEPRINT.md`、`ARCHITECTURE.md`（红线 4）、`docs/ROLES.md`、`docs/PLAYBOOKS.md`。
> **v4 扩展顺序**：① 角色/剧本（`vault/roles`、`vault/playbooks`）→ ② adapter（工具链差异）→ ③ 工具（执行原语）。
> **v4 重要变化**：角色/剧本是第一等扩展点；YAML workflow 节点为 **legacy**（确定性证据链库），不再扩。新增角色/剧本不应改 Python 核心。

# aiflow 扩展指南：加角色 / 剧本 / 工具 / adapter

---

## 0. 通用原则（三种扩展共享，必须优先理解）

无论加工具、加工作流、还是加 adapter，以下四条是共同的底线：

### 0.1 知识外置，代码只做加载/调度/执行
**绝不在核心代码里写死领域知识**：行业词汇、芯片型号、项目类型、目录约定、症状标签、路径、工作流选择规则——全部外置到 `profile.yaml` / `skills/` / `workflows/` / adapter 配置。

**判断标准**：这次改动改的是"加载/调度/执行"，还是"知识"？如果是知识，它就不该进 Python。见 `ARCHITECTURE.md` §2 红线 4。

### 0.2 扩展只加文件，不改核心
- 加工具：`aiflow/tools/<name>.py` + 在 `mcp_server.py` / `cli.py` 登记
- 加工作流：`aiflow/nodes/<name>.py` + `aiflow/workflows/<name>.yaml` + `nodes/__init__.py` import
- 加 adapter：`aiflow/tools/<category>_<name>.py`，**不改派发器**

**反例**：绝不能在 `build.py` 里写 `if adapter == "keil"` 这种分支。一切派发必须依赖 registry 的自动发现机制。

### 0.3 所有工具必须在入口处做 policy 检查
`policy.ActionContext` + `policy.check` + `make_denied`，见 `CONVERSATION_RULES.md` R-Meta-1 和 `ARCHITECTURE.md` 红线 1。

### 0.4 绝不用 `print()` 打日志
污染 stdout 会让 MCP server 崩溃。日志走 `ToolResult` 的 `raw_tail` / `warnings`，或写 artifact 文件。

---

## 0.5 v4 角色/剧本扩展（第一等扩展点）

> `vault/` 已建。角色/剧本是知识，不是 Python 核心；新增不应改 `aiflow/`。Current/Target 见 `docs/STATUS.md` §0。

### 0.5.1 加一个角色

```
vault/roles/<name>/
├── role.yaml          # 机器可校验契约
├── SKILL.md           # 视角/检查表/提问方式/输出模板
├── CHANGELOG.md       # 版本/改动/评估分数/回滚条件
└── evals/scenarios.md # 5 个评估场景
```

`role.yaml` 最小字段：

```yaml
name: <name>
version: 1
purpose: <一句话>
stages: [<stage>]
model: strong | default | fast
inputs: [state.yaml, thinking-profile.md, ...]
outputs: [handoffs/<task>/<file>.md]
read_first: [state.yaml, thinking-profile.md, standards/]
do_not_read: [.git/, build outputs]
tools: [brief, knowledge, reference, retrieve]   # 允许白名单（Target）
recommended_tools: [...]                          # advisory
forbidden_actions: [write_project, deploy, commit]
question_protocol: {max_rounds: 3, max_questions_per_round: 8, batch: true}
stop_rules: {max_tool_calls: 15, max_wall_minutes: 20}
handoff: {to: [<next-role>], files: [...]}
eval: {scenarios: [R1..R5]}
```

规则：
- 没有稳定输入/输出 + 5 个评估场景 + 明确“不做什么”，不建角色。
- 角色不直接问你；问题批量返回主 CC。
- 角色默认只读；写只允许 `vault/`/`handoffs/`；公司项目写由主 CC 应用 patch。
- `conductor` 不是子 agent 角色；它是主 CC 本身（`role: conductor` 表示主 CC 执行副作用/帽子）。

### 0.5.2 加一个剧本

```
vault/playbooks/<name>.yaml
```

```yaml
name: <name>
version: 1
description: <一句话>
stages:
  - {id: requirement, role: requirement, entry: phase == "requirement", outputs: [...]}
  - {id: development, role: developer, entry: requirement.status == "approved", outputs: [...]}
  - {id: verify, role: conductor, entry: development.status == "ready_for_review", outputs: [...]}
  - {id: review, role: reviewer, entry: verify.build_ok == true, outputs: [...]}
  - {id: git, role: conductor, entry: review.status == "approved", outputs: [...]}
# 可选：显式回退/跳转；没有 edges 时按 stages 顺序
edges:
  - {from: review, on: changes_requested, to: development}
budgets: {max_review_loops: 3, max_questions_per_role: 8}
```

规则：
- 剧本是声明式建议；主 CC 读取/协商，aiflow 不调度角色。
- 节点只能引用 `vault/roles/` 里存在的角色（`conductor` 例外）。
- 失败分类/回退见 `PLAYBOOKS.md` §5；最多 3 轮。
- 新增剧本先写 `FUTURE_BACKLOG.md` 或 ADR，确认后再进活跃文档。

### 0.5.3 给角色加工具

1. 先按 §1 实现工具（CLI/MCP 双入口 + policy + `ToolResult` + 测试）。
2. 在 `role.yaml` 的 `tools` 白名单加入工具名；`recommended_tools` 只写建议。
3. 副作用工具（build/deploy/commit）由主 CC 执行；角色只建议。
4. 子 agent 默认只读；若必须写，只允许 `vault/`/`handoffs/`。
5. 加测试：工具 entry policy、角色白名单、零写入（见 `TESTING.md` §10 V-10）。

---

## 1. 加一个新工具（Tool）

一个 aiflow 工具 = 一个函数 + policy 检查 + `ToolResult` 返回。工具被 CLI 和 MCP 双入口共用。

### 1.1 最小工具模板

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

### 1.2 登记到 MCP（`aiflow/mcp_server.py`）

```python
from aiflow.tools.my_tool import my_tool as my_tool_fn

@server.tool(description="【精确触发条件】什么时候调这个工具，需要什么参数，千万别让 CC 自己猜。")
def my_tool(arg1: str, arg2: int = 0) -> dict:
    return my_tool_fn(arg1, arg2).to_dict()

_TOOL_NAMES.append("my_tool")
```

- `_TOOL_NAMES.append` **必须**加，否则 `aiflow serve --check` 看不到。
- `description` **必须**精准描述工具能力，因为这是 CC 决定是否调用的唯一依据。描述里写"【精确触发条件】"是为了强制作者想清楚"何时该调、何时不该调"。

### 1.3 登记到 CLI（`aiflow/cli.py`）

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

### 1.4 加测试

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

同时在 `tests/unit/test_mcp_server.py` 的 `EXPECTED_TOOLS` 里加 `"my_tool"`，并更新对应的工具数断言（当前工具数以 `docs/STATUS.md` 为准）。

> **v4 注意**：MCP 执行工具面保持 10 个。新增能力优先走 CLI；只有“CC 必须高频直接调用”的能力才加 MCP，并需要更新 STATUS/测试。

---

## 2. 加一个新工作流（Workflow，legacy）

> **v4 说明**：角色/剧本编排已移到 `vault/playbooks/` + 主 CC conductor；本节的 YAML 节点机制**只保留给确定性证据链库**，不再扩。不要用 YAML 节点编排角色。

### 2.1 整体机制

- **节点（Node）**：单个函数，定义在 `aiflow/nodes/` 下，用 `@register_node("name")` 注册。**必须是纯函数式的状态流转**。
- **工作流（Workflow）**：YAML 文件，定义在 `aiflow/workflows/<name>.yaml`，按顺序引用节点名。
- **执行引擎**：`core/runner.py` 读取 YAML，按序执行节点，负责 gate 挂起、自动回退循环（`_retry_from`）、token 预算刹车。

### 2.2 定义节点

在 `aiflow/nodes/my_nodes.py` 中：

```python
from aiflow.core.workflow_engine import register_node

@register_node("my_step1")
def step1(state: dict) -> dict:
    # state 包含 db_path, task_id, params, completed_nodes, gates 等
    # 业务逻辑写在这里
    return {"my_key": "value"}  # 返回的 dict 会合并进 state

@register_node("my_gate")
def gate_step(state: dict) -> dict:
    if state.get("gates", {}).get("g-1"):
        return {}  # 已提交 gate 答案，跳过
    return {
        "_gate": {
            "gate_id": "g-1",
            "gate_type": "review_diff",
            "question": {"text": "可以继续吗？"},
            "options": [{"value": "accept", "label": "继续"}, {"value": "reject", "label": "终止"}]
        }
    }
```

**注意**：新增的 node 文件必须在 `aiflow/nodes/__init__.py` 中 `import` 一次，确保装饰器被执行。

**gate_type 选择**：必须用语义相符的类型（`review_diff` / `conflict_strategy` / `push_approval` / `gap_answer` / `hardware_anomaly` / `workspace_override`）。不要把所有 gate 都塞进 `review_diff`（历史 P1-9 见 `docs/archive/DECISIONS_PRE_V4.md`）。

### 2.3 定义工作流 YAML

在 `aiflow/workflows/my_workflow.yaml` 中：

```yaml
version: 1
name: my_workflow
display_name: "我的测试流程"
requires:
  project_type: [linux-arm]
  profile_fields: [deploy.host]
nodes:
  - my_step1
  - my_gate
```

- `nodes`：节点名列表，严格按序执行。
- `requires`：启动前的预检条件。**注意**：`requires` 的消费逻辑（`workflow_requires` 的调用）已接线到 `start_workflow`（P1-10，2026-11-16）：`start_workflow` 创建任务前校验 `project_type` 和 `profile_fields`，不满足返回 `env` 错误、不创建任务。YAML 不存在时跳过校验（由后续 `_resolve_workflow` 报错）。`project_type` 不匹配或 `profile_fields` 缺失时，仍可通过节点内的 `_gate` 动态向用户提问补信息。

### 2.4 加测试

新建 `tests/unit/test_my_workflow.py`：

```python
import pytest
from aiflow.core import state, runner
from aiflow.core.workflow_engine import get_workflow

def test_my_workflow_loaded():
    wf = get_workflow("my_workflow")
    assert wf is not None
    assert len(wf) == 2
    assert wf[0][0] == "my_step1"

def test_run_my_workflow(tmp_path):
    db = str(tmp_path / "test.db")
    state.init_db(db)
    r = runner.start_workflow(db, "my_workflow", "test-proj")
    assert r.ok
    # ... 根据是否挂起 gate 去调 submit_gate 继续
```

---

## 3. 加一个新适配器（Adapter）

adapter 是"某类动作的具体实现"。

**当前已注册的 adapter 类别以 `aiflow/core/registry.py` 的 `ADAPTER_CATEGORIES` 为准**，以代码为准（`CONVERSATION_RULES.md` R19）。本文档的"五类（build / deploy / debug / telemetry / vcs）"是设计意图，其中 `debug` / `telemetry` / `vcs` 的 adapter 化状态需在代码中确认。

**核心底线**：加一个新 adapter **只新增一个文件**，不改核心代码。绝不能在 `build.py` 里写 `if adapter == "keil"` 这种分支。

### 3.1 示例：加一个 `meson` build adapter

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
    # W4-3：声明能力与必需字段；detect/validate 由基类提供
    required_fields = {"build": ("toolchain", "build_dir")}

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

### 3.2 用户侧怎么用

在 `profile.yaml` 里改一行：

```yaml
build:
  adapter: meson
```

然后 `aiflow build --profile path/to/profile.yaml`。CC 通过 MCP 调 `build` 工具也一样生效，无感。

### 3.3 注册表自动发现机制

`tools/build.py` 里的派发逻辑：

```python
def _ensure_adapter_loaded(adapter_name):
    importlib.import_module(f"aiflow.tools.build_{adapter_name}")
    # ModuleNotFoundError 会静默忽略
```

所以你只需要：

- 文件名是 `aiflow/tools/build_<adapter_name>.py`
- 文件里用 `@registry.register_adapter("build", "<adapter_name>")` 装饰类

**注意**：`_ensure_adapter_loaded` 当前的 `except ModuleNotFoundError: pass` 会同时吞掉"adapter 文件不存在"和"adapter 内部 import 失败"两种情况（历史 P2 记录见 `docs/archive/DECISIONS_PRE_V4.md`）。如果你的 adapter 加载后没生效，先检查文件内是否有 import 错误。

### 3.4 加测试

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

### 3.5 其他类别的 adapter

- `deploy` adapter：放在 `aiflow/tools/deploy_<name>.py`，装饰器用 `"deploy"` 类别，并继承 `aiflow.tools.deploy` 中定义的 `DeployAdapter` 基类。
- 其他类别：同样模式，文件名 `<category>_<name>.py`，装饰器用对应类别，继承对应基类。

**加新类别时的步骤**：

1. 在 `aiflow/core/registry.py` 的 `ADAPTER_CATEGORIES` 里加类别名
2. 在 `aiflow/tools/<类别>.py` 里定义 `XXXAdapter` 基类
3. 写对应的派发函数（参考 `build()`）
4. 加 CLI / MCP 入口

### 3.6 验收清单

加完 adapter，确认：

- [ ] `python -m pytest -q` 全绿
- [ ] `aiflow serve --check` 工具数不变（adapter 不是 tool，不影响 tool 计数）
- [ ] 改 `profile.build.adapter: <新名字>` 后 `aiflow build` 走新 adapter
- [ ] 删掉 adapter 文件后 `aiflow build` 返回 `AdapterNotFoundError`（不是崩溃）

---

## 4. 统一测试要求

三种扩展的测试要求统一如下：

| 扩展类型 | 必测 | 备注 |
|---|---|---|
| 加工具 | 成功路径 + policy denied 路径 | 同时在 `EXPECTED_TOOLS` 中登记 |
| 加工作流 | YAML 能加载 + 节点链正确 + 端到端跑通一次 | gate 挂起时用 `submit_gate` 继续 |
| 加 adapter | 注册成功 + 实际命令正确 + 文件删除后优雅失败 | `aiflow serve --check` 工具数不变 |

**验收断言映射**：`TESTING.md` 中的对应类别（如 T-5.x 契约类），如无对应条目，应向 `TESTING.md` 追加。

---

## 5. 常见错误汇总

### 加工具
- ❌ 忘记入口 policy 检查
- ❌ 忘记 `_TOOL_NAMES.append`
- ❌ 返回裸 dict 而不是 `ToolResult`
- ❌ 直接抛异常而不是 `make_failure`
- ❌ 用 `print()` 打日志（污染 stdout，MCP 会崩）
- ❌ 试图在工具里写死特定业务关键词（必须依赖上游语义或配置驱动）

### 加工作流
- ❌ 节点未在 `nodes/__init__.py` 中导入，导致 `get_workflow` 报 `unregistered node(s)`
- ❌ 返回非 dict（必须返回 dict）
- ❌ 修改了 `state_dict["completed_nodes"]`（runner 负责维护，不要去动）
- ❌ 在节点内部写死业务硬逻辑，且不留配置/证据接口
- ❌ gate_type 全部用 `review_diff`（应按语义选择，见 §2.2）

### 加 adapter
- ❌ 在派发器里写 `if adapter == "<name>"` 分支（应依赖 registry）
- ❌ 忘记 `@registry.register_adapter(<category>, <name>)` 装饰器
- ❌ 忘记 `_ensure_adapter_loaded` 的 import 约定（文件名必须 `<category>_<name>.py`）
- ❌ adapter 内部 import 错误被 `_ensure_adapter_loaded` 静默吞掉，误报"adapter not found"
- ❌ 用 `shell=True` + 用户可控输入（见 `ARCHITECTURE.md` 红线 1）
- ❌ 不检查 `subprocess.returncode`，失败时仍返回 `make_success`（P1-13 ✅ 已修复，2026-11-16；新工具必须检查）

---

## 6. 提交前的自检清单

任何扩展提交前，逐条确认：

- [ ] **知识外置**：改动的是"加载/调度/执行"，还是"知识"？如果是知识，它应该进配置，不进 Python。
- [ ] **不改核心**：加工具 / 工作流 / adapter 是否真的只新增了文件？如改了派发器或引擎，为什么不能通过注册机制？
- [ ] **policy 检查**：新工具有没有在入口处检查 policy？
- [ ] **无痕**：新扩展会不会在用户项目目录写文件？会不会改全局配置？
- [ ] **测试**：新增的测试断言，违约时是否会失败？（见 `TESTING.md` 的原则）
- [ ] **文档同步**：`docs/STATUS.md` 的关键指标（工具数/测试数）是否已更新？

---

## 7. Profile v2 / Capability / 新 adapter 契约（2026-11-19）

> v4 原则：能用 profile 表达就不写 adapter；能复用现有 adapter 就不改核心。见 `docs/PROFILES.md`、`docs/BLUEPRINT.md`。

### 7.1 先判断：profile 能不能表达？

| 维度 | 现有 adapter |
|---|---|
| 构建 | qmake / cmake / iar / keil / platformio / ninja / command（无 make adapter） |
| 运行 | host/target command / systemd service |
| 部署 | ssh / keil / jlink / openocd / stlink / platformio / scp |
| 调试 | gdbserver / jlink（函数式） / gdb / keil |
| 探针 | jlink（pyocd 未实现；OpenOCD/ST-Link 作为 deploy adapter） |
| 日志 | service_logs / dmesg / serial |

**能表达 → 只写 profile；不能表达 → 加薄 adapter。** 不要为了一个新项目扩核心。

### 7.2 Adapter 契约

每个 adapter 至少：

- **`actions`**：声明的动作子集，取自 `registry.ADAPTER_ACTIONS`（`detect` / `validate` / `build` / `run` / `deploy` / `debug` / `collect`）。声明了动作就必须有同名方法；注册时校验，未知动作直接 `ValueError`。
- **`required_fields`**：`{action: (field, ...)}`，例如 `{"build": ("qmake", "pro_file")}`。`validate()` 用它返回缺失字段（点路径）。
- **`detect(profile)`**：识别项目/工具链，默认等价于"必需字段齐全"。
- **`validate(profile, side=...)`**：检查字段/版本，返回缺失字段列表；是 `validate_profile` 的实际来源（core 不再维护 adapter 字段表）。
- `build()` / `run()` / `deploy()` / `debug()` / `collect()`：只读自己需要的字段。
- **capability descriptor**：由 registry 从 `actions` / `required_fields` / 版本 / 描述生成；`doctor` 输出 `adapters` 段（`--json` 可机器读）。
- 失败返回 `ToolResult(status=failed, errors, next_actions)`，不猜、不静默。
- **不写项目、不改全局配置、不依赖硬编码路径。**

契约测试：`tests/contract/test_adapter_contract.py` 断言所有内置 adapter 声明了动作、动作有对应方法、descriptor 可序列化、doctor 能输出。

### 7.3 加一个 build adapter（IAR 示例）

1. 新建 `aiflow/tools/build_iar.py`，继承 `BuildAdapter`，声明 `required_fields`，`@registry.register_adapter("build", "iar", ...)`。
2. 读 `profile.raw["build"]["target"]` 的 `exe` / `project` / `config` / `artifact`。
3. 执行 `IarBuild.exe <project> -build <config>`；捕获 exit/log/artifact。
4. 错误：缺 exe/project、IAR 版本不匹配（如 9.2 缺 `core_cmFunc.h`）、超时；给 `next_actions`。
5. 测试：mock `subprocess`；真实硬件在 W2 验收。

### 7.4 加 run / deploy / debug adapter

- **run**：local / ssh / systemd；带 env/cwd/args；返回 stdout/exit；优先 service。
- **deploy**：ssh（scp+mv+service restart+is-active+settle）或 jlink（loadfile+reset+go）。
- **debug**：gdbserver + 交叉 gdb + sysroot；或 JLinkGDBServer + gdb/arm-none-eabi-gdb；返回栈/寄存器。
- 每个 adapter 都要声明"需要用户提供什么"（IP/串口/探针/服务/权限）。

### 7.5 Capability + fallback

- `doctor` 汇总 `can_run` / `missing` / `unknown`。
- 没有 adapter：`brief` + 原语（ssh/serial/run/collect）+ CC 自己分析；不硬编。
- `init` 的每个 `project_type` 必须映射到 adapter/workflow，或明确"无闭环"（否则会 `project_type mismatch`）。

### 7.6 测试

- 单元/契约测试用 mock；**不依赖真实硬件/公司项目**。
- 真实硬件验收由指挥官在实验室完成，记录在 `TESTING.md` W1-W3。
- 新增 adapter 加一条 `tests/contract/test_<adapter>_contract.py`（成功/失败/缺字段/超时）。

### 7.7 无痕

- profile/brief/case 在 `data/workspaces/`（Current）；Target 的项目记忆在 `vault/projects/`。不写项目。
- 不复制公司代码；文档读原路径或用户放 `docs/`；不改 `.ewp`/`.uvprojx`/公司项目 `.gitignore`。
- 不把密码/密钥写进 profile；用环境变量/SSH key。

### 7.8 检查清单

- [ ] profile 能表达吗？能就不写 adapter。
- [ ] adapter 只读自己字段？
- [ ] 缺字段有 `env` + `next_actions`？
- [ ] capability 声明了 can/missing/unknown？
- [ ] 没写项目/全局配置？
- [ ] mock 测试覆盖成功/失败/缺字段/超时？
- [ ] 文档同步：PROFILES / WORKFLOWS / ROUTE / TESTING？

---

_最后更新：2026-11-19｜W4-3：adapter 契约落地（actions / required_fields / detect / validate / capability descriptor；doctor 输出 adapters）；§7.1 现有 adapter 表更新。上一版：新增 §7 Profile v2 / Capability / adapter 契约。_
