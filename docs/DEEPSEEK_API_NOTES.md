> 📋 层级：L3 记录｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-14

# DeepSeek API 知识备忘

> **用途**：记录 DeepSeek API 的当前状态，避免每次换对话重新搜索、或用错模型名。
> **信息时效**：2026-11-05 联网搜索 + 本地真调验证。API 可能变化，**标 ✅ 的是实测通过，标 📄 的是官方文档所述但本项目未验证**。
> **代码里的实际行为以 `aiflow/core/llm.py` 为准。**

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
| **JSON 模式** | `response_format={"type": "json_object"}` | `analyze_crash_logs`、`classify_symptom` 语义路由（已用） |
| **前缀续写** | Beta 端点 + `messages` 里 assistant 加 `{"content": "```diff\n", "prefix": true}` + `stop=["```"]`，输出即裸 diff | `propose_fix`（已用） |
| **reasoning_effort** | `reasoning_effort="low"` 参数，轻任务省思考 token | `analyze_crash_logs`（已用 low） |
| 前缀续写输出质量 | 实测返回合法 unified diff（`--- a/`、`+++ b/` 齐） | — |

---

## 3. 📄 官方文档所述，本项目未验证（用到前先真调确认）

| 能力 | 说明 | 潜在用途 |
|---|---|---|
| **1M 上下文 / 384K 输出** | 超大项目可一次进 | 超长运行日志的根因提取 |
| **视觉进主模型** | `deepseek-flash` 支持图片输入，每图 ≤384 token | 物理证据闭环（截图→DS 分析波形/报错） |
| **上下文硬盘缓存** | 默认开启，命中价极低。 | 在长任务中，固定 system prompt 做前缀，极大节省多轮交互成本。 |
| **Tool Calls strict 模式** | JSON schema 强约束函数调用 | 确保 CC 和 aiflow 之间传递结构化的 `SymptomProfile` 不出现幻觉。 |
| **思考强度 low/high/max** | 分级调思考深度 | 简单分析 low、复杂修复 max |

---

## 4. 对 aiflow 的映射（现状）

| 节点/工具 | 模型 | 特殊参数/策略 | 实现状态 |
|---|---|---|---|
| `analyze_crash` | deepseek-flash | JSON 模式 + reasoning_effort=low | ✅ 已实现 |
| `propose_fix` | deepseek-flash | Beta 前缀续写 + stop=["```"]，失败退回普通调用 | ✅ 已实现 |
| `classify_symptom` | deepseek-flash | **JSON 模式**，将用户原话转化为标准化标签 | ✅ 已实现；schema 校验 + validate-repair-retry 已接线（P1-4 ✅，2026-11-16） |
| 视觉分析 | deepseek-flash | 图片输入，附加置信度约束（防幻觉） | ✅ 已实现；`evidence_quality` 的 enforcement 已由 P1-17 完成（2026-11-16，`vision.py` 后置校验：oscilloscope + conclusive → suggestive） |

---

## 5. 成本与预算控制

- 单次任务 5 次 DS 调用量级：几千到几万 tokens，费用几毛到几块。
- **token 预算**：`runner` 的**目标行为**是超 `params.token_budget`（默认 50000）挂 `g-token-budget` gate；`llm` 层不做预算判断，由 runner 统一管。
- **当前实现状态（P1-1 已修复，2026-11-14）**：`tasks.token_used` 的数据累加已完全接线——`analyze_crash` / `propose_fix` / `generate_breakpoint_script` / `collect_physical` 四个 LLM 节点全部通过 `state.update_task(..., token_used_delta=...)` 累加。`g-token-budget` gate 的数据前提已满足；gate 的集成触发测试待补（`TESTING.md` T-3.2）。

---

## 6. 变更记录

- **2026-11-05**：初次创建。联网搜索 + 实测 4 项，其余标 📄 待验证。
- **2026-11-11**：全面对齐阶段 16 的语义解析架构，明确 JSON 模式在意图路由中的核心地位。
- **2026-11-12**：对齐九轮审计结果。§2 表格"未来 classify_symptom"改为"已用"；§4 表格"阶段16"改为"已实现（schema 校验和重试待补）"；§5 补"当前实现偏差"说明 token 预算未完全接线（P1-1）；新增本文的"实现状态"列。

- **2026-11-14**：P1-1 完成，§5 "当前实现偏差"改为"当前实现状态（已修复）"——4 个 LLM 节点（`analyze_crash` / `propose_fix` / `generate_breakpoint_script` / `collect_physical`）全部接线 `token_used_delta`。

**文档结束。模型行为以 `aiflow/core/llm.py` 和真调为准。**
