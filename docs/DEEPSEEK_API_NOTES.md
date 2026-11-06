> 📋 层级：参考｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-06

# DeepSeek API 知识备忘

> **用途**：记录 DeepSeek API 的当前状态，避免每次换对话重新搜索、或用错模型名。
> **信息时效**：2026-11-05 联网搜索 + 本地真调验证。API 可能变化，**标 ✅ 的是实测通过，标 📄 的是官方文档所述但本项目未验证**。
> **搜索只开放了这一次**，所以这份文档是唯一快照。代码里的实际行为以 `aiflow/core/llm.py` 为准。

---

## 1. 模型与端点

| 项 | 值 | 状态 |
|---|---|---|
| 当前模型 | `deepseek-flash`（V4.1-Flash-1017）、`deepseek-v4-pro`（V4-Pro-0813） | 📄 |
| 旧别名 | `deepseek-chat`、`deepseek-reasoner` → 指向 `deepseek-flash` | ✅ 实测 `deepseek-chat` 返回 `model=deepseek-flash` |
| OpenAI 兼容端点 | `https://api.deepseek.com/v1` | ✅ |
| Beta 端点（前缀续写等） | `https://api.deepseek.com/beta` | ✅ |
| Anthropic 格式端点 | `https://api.deepseek.com/anthropic`（`claude-opus*` 映射 v4-pro） | 📄 |

**aiflow 用法**：`llm.py` 的 `_MODEL_DEFAULT = "deepseek-flash"`，`_get_client(beta=True)` 走 Beta 端点。不再用 `deepseek-chat` 别名。

---

## 2. ✅ 已实测通过的能力

| 能力 | 用法 | aiflow 用在哪 |
|---|---|---|
| **前缀续写** | Beta 端点 + `messages` 里 assistant 加 `{"content": "```diff\n", "prefix": true}` + `stop=["```"]`，输出即裸 diff | `propose_fix`（已用） |
| **reasoning_effort** | `reasoning_effort="low"` 参数，轻任务省思考 token | `analyze_crash_logs`（已用 low） |
| **JSON 模式** | `response_format={"type": "json_object"}` | `analyze_crash_logs`（已用） |
| 前缀续写输出质量 | 实测返回合法 unified diff（`--- a/`、`+++ b/` 齐） | — |
| 中文输出 | 默认返回中文假设（符合用户偏好） | — |

---

## 3. 📄 官方文档所述，本项目未验证（用到前先真调确认）

| 能力 | 说明 | 潜在用途 |
|---|---|---|
| **1M 上下文 / 384K 输出** | 超大项目可一次进 | 阶段 11+ 大日志/多文件 |
| **视觉进主模型** | `deepseek-flash` 支持图片输入，每图 ≤384 token | **VISION 物理证据闭环**（阶段 11 拍照/截图→DS） |
| **上下文硬盘缓存** | 默认开启，命中价 ~0.02 元/百万 token（未命中 ~1 元），便宜约 50 倍 | 固定 system prompt + 检索代码块做前缀，多轮省 token |
| **Tool Calls strict 模式** | Beta，JSON schema 强约束函数调用 | 阶段 11+ 节点 function calling |
| **搜索 API** | Search/Fetch，约 5 元/1000 次 | 查芯片手册、报错信息 |
| **思考强度 low/high/max** | 分级调思考深度 | 简单分析 low、复杂修复 max |

**注意**：缓存"便宜 50 倍"是官方价格页数字，实际命中率取决于 prompt 前缀稳定性，**用前要实测账单**。

---

## 4. 对 aiflow 的映射（现状）

| 节点/工具 | 模型 | 特殊参数 |
|---|---|---|
| `analyze_crash_logs` | deepseek-flash | JSON 模式 + reasoning_effort=low |
| `propose_fix` | deepseek-flash | Beta 前缀续写 + stop=["```"]，失败退回普通调用 |
| 未来视觉分析 | deepseek-flash | 图片输入（阶段 11） |
| 未来工具调用 | deepseek-flash | strict 模式（阶段 11+） |

---

## 5. 成本参考（实测）

- `analyze_crash_logs`（短日志 + 症状）：约 557 tokens
- `propose_fix`（1 个代码片段）：约 313 tokens
- 单次任务 5 次 DS 调用量级：几千到几万 tokens，费用几毛到几块

**token 预算**：`runner` 已有刹车（超 `params.token_budget` 默认 50000 挂 gate），`llm` 层不做预算判断，由 runner 统一管。

---

## 6. 变更记录

- **2026-11-05**：初次创建。联网搜索 + 实测 4 项（模型名/前缀续写/reasoning_effort/JSON），其余标 📄 待验证。

**文档结束。模型行为以 `aiflow/core/llm.py` 和真调为准；本文只是快照与备忘。**
