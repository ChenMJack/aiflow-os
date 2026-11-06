> 📋 层级：L5 手册｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-06

# Adding a workflow

本文档讲如何基于 **workflow_engine + YAML + @register_node** 添加新工作流。
（已废弃旧的 `runner._WORKFLOWS` 手写 dict 方式，见 `adding-a-graph.md`。）

## 1. 整体机制

- **节点（Node）**：单个函数，定义在 `aiflow/nodes/` 下，用 `@register_node("name")` 注册。
- **工作流（Workflow）**：YAML 文件，定义在 `aiflow/workflows/<name>.yaml`，按顺序引用节点名。
- **执行引擎**：`core/runner.py` 读取 YAML，按序执行节点，负责 gate 挂起、回退循环、token 预算刹车。

## 2. 定义节点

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

## 3. 定义工作流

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

目前支持的元数据（部分功能未来接入）：
- `nodes`：节点名列表，严格按序执行
- `requires`：启动前的预检条件，供 `detect_gaps` 使用

## 4. 测试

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

## 5. 常见错误
- ❌ 节点未在 `nodes/__init__.py` 中导入，导致 `get_workflow` 报 `unregistered node(s)`。
- ❌ 返回非 dict（必须返回 dict）。
- ❌ 修改了 `state_dict["completed_nodes"]`（runner 负责维护，不要去动）。
