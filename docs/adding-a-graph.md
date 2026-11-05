# Adding a workflow graph

一个 workflow 是"节点列表 + 人工 gate"。当前有两个：`debug_crash` / `git_merge`。

> ⚠️ **本文档讲的是当前实现**（`runner._WORKFLOWS` 私有 dict）。
> 阶段 9 会把 workflow 架构重写为 `@register_node` 装饰器 + `workflows/*.yaml` + 动态选链，
> 届时本文档会重写。新架构的设计方向见 `ARCHITECTURE.md` §5。
> **现在加 workflow 照本文做；阶段 9 之后照新文档做。**

---

## 1. 节点函数约定

```python
def node_xxx(state_dict: dict) -> dict:
    """节点函数。state_dict 包含：
       - db_path: sqlite 路径
       - task_id: 任务 id
       - params: 用户传入的 {profile, local_log_path, symptom, ...}
       - completed_nodes: 已完成的节点名列表（只读，不要改）
       - gates: {gate_id: answer_dict}（gate 答案已提交时）
       - 其他业务字段（前序节点写入的）
    """
```

**返回值三种形态**：

| 返回 | 含义 |
|---|---|
| 普通 dict | 合并进 state，节点加入 `completed_nodes` |
| `{"_gate": {...}}` | 触发 gate 挂起，`completed_nodes` **不**加入本节点 |
| `{}` | 跳过本节点（gate 已答过时的信号） |

**不要修改 `state_dict["completed_nodes"]`** —— runner 会负责维护。

---

## 2. 最小图示例

新建 `aiflow/graphs/my_workflow.py`：

```python
from pathlib import Path

from aiflow.core import state


def node_step1(state_dict):
    # 做点事，写 artifact
    art_dir = Path(state_dict["db_path"]).parent / "artifacts" / state_dict["task_id"]
    art_dir.mkdir(parents=True, exist_ok=True)
    p = art_dir / "step1.txt"
    p.write_text("hello")
    state.write_artifact(
        state_dict["db_path"], state_dict["task_id"],
        node="step1", type="runtime_log", path=str(p),
    )
    return {"step1": {"done": True}}


def node_gate(state_dict):
    if state_dict.get("gates", {}).get("g-main"):
        return {}  # 已答过，跳过
    return {
        "_gate": {
            "gate_id": "g-main",
            "gate_type": "review_diff",
            "question": {"text": "继续吗？"},
            "options": [
                {"value": "accept", "label": "继续"},
                {"value": "reject", "label": "终止"},
            ],
        }
    }


def node_finish(state_dict):
    return {"finish": {"ok": True}}
```

---

## 3. 注册到 runner

`aiflow/core/runner.py` 的 `_WORKFLOWS` 加一段：

```python
from aiflow.graphs import my_workflow

_WORKFLOWS["my_workflow"] = [
    ("step1",  my_workflow.node_step1),
    ("gate",   my_workflow.node_gate),
    ("finish", my_workflow.node_finish),
]
```

节点**按列表顺序执行**，每个节点执行前检查：

- 已在 `completed_nodes` 里 → 跳过
- `event.is_set()`（用户 cancel）→ 直接 cancelled

---

## 4. 运行

```bash
aiflow start my_workflow --db /tmp/x.db --project test
# 会在 g-main gate 挂起，等你 submit

aiflow submit <task_id> g-main --answer '{"value":"accept"}' --db /tmp/x.db
# 继续跑到 finish
```

---

## 5. 加测试

新建 `tests/unit/test_my_workflow.py`，参考 `tests/unit/test_graphs.py`：

```python
import time
import pytest

from aiflow.core import runner, state


def test_my_workflow(tmp_path):
    db = str(tmp_path / "test.db")
    state.init_db(db)
    r = runner.start_workflow(db, "my_workflow", "proj")
    tid = r.data["task_id"]

    # 等 gate
    for _ in range(100):
        t = state.get_task(db, tid)
        if t.data["status"] == "awaiting_input":
            break
        time.sleep(0.05)
    assert t.data["current_node"] == "gate"

    # 提交
    runner.submit_gate(db, tid, "g-main", {"value": "accept"})

    # 等 succeeded
    for _ in range(100):
        t = state.get_task(db, tid)
        if t.data["status"] == "succeeded":
            break
        time.sleep(0.05)
    assert t.data["status"] == "succeeded"
```

---

## 6. 注意事项

- **不要 import runner 内部的 `_WORKFLOWS`**：这是模块级私有，加图只能改 runner.py
- **节点必须幂等**：submit_gate 后会从断点恢复，已完成节点会跳过，但半截节点会重跑
- **失败自动落 failed**：节点抛异常时 runner 会 `status=failed` + `current_node=error`，需自己看 state 排查
- **摘要自动生成**：任务成功时 runner 会自动调 `summary.write_summary_artifact`，除非要自定义摘要格式，否则无需手动

---

## 7. 当前限制（阶段 9 会解决）

| 限制 | 影响 | 阶段 9 的解决 |
|---|---|---|
| 加图必须改 `runner.py` | 违反 README "新增优于修改"原则 | `@register_node` 装饰器 + `workflows/*.yaml` 自动加载 |
| 节点只能线性执行 | 不能分支、不能并行 | workflow_engine 支持 `next` / `on_fail` 字段 |
| 无法根据 `profile.type` 自动选链 | CC 必须显式指定 `name="xxx"` | `select_workflow(profile, intent)` 自动选 |
| 节点不能声明 `skill` | prompt 硬编码在 Python 里 | workflow.yaml 里 `skill: analyze_crash` |

**现在加 workflow 用 §1-§6 的老方式，阶段 9 后照新文档（待写）。**
