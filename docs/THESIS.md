# THESIS：aiflow 的价值主张（唯一产品单源）

> 层级：L0 锚点｜状态：✅ 当前有效｜最后更新：2026-12-09
> 修改权限：仅指挥官批准。旧版定位见 `docs/archive/2026-12-09-reset/WHAT_IT_IS.md`、`BLUEPRINT.md`。

---

## 1. 一句话

**aiflow 是一个随身的、无痕的个人项目工作台：把“重复获取项目上下文”的成本外置，
让每一次新的 CC 对话更快接上、更少重复问、更针对项目地干活。**

它不是通用 agent 框架，不是自治蜂群，不是通用 RAG 平台，也不是“让模型更聪明”的工具。

## 2. 它要解决的痛点

1. 换公司/换项目/新对话时，重复读文档、重复扫代码、重复问板子/工具链/烧写/调试信息。
2. CC 每次都要从零理解“这个项目怎么构建、怎么运行、怎么烧写、怎么调试、环境是什么”。
3. 上下文一断，之前的决定、风险、看过的代码、踩过的坑就丢了。
4. 公司项目不能被污染；工具、记忆、流程必须能带走。
5. 嵌入式/硬件现场需要真实证据（串口、日志、core、GDB、JLink），不能靠猜。

## 1.1 外部现实（2026-12 调研）

- **通用层已被原生 CC 覆盖**：CLAUDE.md + auto memory（约 200 行/25KB）、Skills、
  Subagents、Hooks、MCP、Plugins。([memory docs](https://code.claude.com/docs/en/memory))
- **Skills 优先于 Subagent**：SKILL.md 按需加载、可复用；subagent 只用于上下文隔离/并行，
  为“本该用 Skill 的事”开子 agent 是额外开销。
  ([Agent Skills](https://www.anthropic.com/research/equipping-agents-for-the-real-world-with-agent-skills))
- **编码任务不适合多 agent**：Cognition 指出编码上下文高度耦合，子 agent 共享上下文困难；
  研究类任务才适合 orchestrator-worker。([Don't Build Multi-Agents](https://cognition.com/blog/dont-build-multi-agents))
- **记忆不是越复杂越好**：Letta 实测简单文件系统记忆在 LoCoMo 上 74%，不输专门系统；
  Mem0/Zep 的 benchmark 争议大（49%–94%）。([Letta](https://www.letta.com/blog/benchmarking-ai-agent-memory/))
- **自动生成的长上下文可能有害**：AGENTS.md 实证研究显示，开发者手写上下文约 +4% 成功率；
  LLM 自动生成的长上下文不提升且成本 +20%。([arXiv 2602.11988](https://arxiv.org/html/2602.11988v1))
- **长上下文会退化**：context rot 研究显示所有模型随输入变长而下降；选择性检索优于塞满窗口。
  ([Chroma](https://www.trychroma.com/research/context-rot))
- **spec/流程框架有先例也有批评**：Spec Kit/BMAD/Agent OS 存在，但对简单任务是额外开销。
  ([Spec Kit](https://github.com/github/spec-kit)、[BMAD](https://github.com/bmad-code-org/bmad-method))
- **代码检索已有成熟层**：Aider repo map、Repomix、Serena（LSP）；**硬件侧**已有
  SEGGER/Embedder、jlink-mcp 等。([Serena](https://github.com/oraios/serena)、[SEGGER](https://www.segger.com/news/260910-partnership-embedder-segger/))

**推论**：aiflow 不重造通用记忆/skill/subagent/hook，不做通用 RAG/代码索引；
只做原生 CC 和通用工具没有的 **项目经验层**：嵌入式工具配方 + 可携带结构化记忆 + 零写入/审计。

## 3. 为什么它会**在某些方面**优于纯 CC

**不是全面超过纯 CC。** 一次性、单文件、无硬件、无重复的任务，纯 CC 更简单，应该直接用纯 CC。
aiflow 只在“重复 + 多会话 + 项目/硬件上下文重 + 需要审计/无痕”时才有价值：

| 价值 | 机制 | 什么时候值得 | 什么时候不值得 |
|---|---|---|---|
| **流程复用** | playbooks/checklists（3 个基础模式 + 项目专用流程） | 重复任务、多人/多轮、容易漏步 | 一次性小改动 |
| **角色 skill** | **SKILL 优先（主 CC 加载）**；只有需要上下文隔离/长复审才开 subagent；3–4 个角色足够 | 需要专门视角（分析/复审/调试）、上下文隔离 | 单文件小改、无需复审；为小事开 subagent |
| **项目工具配方**（最强差异化） | build/run/flash/debug/collect 的项目专用命令与脚本；首次确认，之后复用；CC 按项目/公司脚本适配 | 有板子/交叉编译/公司脚本/内核/设备树 | 纯 x86 单文件 |
| **记忆/图谱** | 项目模型 + 决策/风险/code-map/环境/板子 + 选择性检索 | 跨会话、上下文会断、需要少重复问 | 一次会话内能读完的项目 |
| **可移植/无痕** | 绿色 runtime + 安装器 + vault/data 分离 | 换公司/换机器/公司项目零写入 | 只在一台机器、随便改的环境 |

### 3.1 初期成本模型

允许第一次接手比纯 CC 贵：`onboard` / 项目模型 / 工具配方 / 角色 skill 是一次性投资。
**要求**：到第 2–3 次会话必须回本；否则这个价值不成立。

衡量的是**多会话累计**，不是单任务：

- 到第一次有用下一步的时间；
- 重复背景提问次数；
- 重复读同一文件/配置的次数；
- 重复摸索构建/烧写/调试命令的次数；
- 累计 token / tool calls（对比“纯 CC + 自己的 NOTES/git”）；
- 质量（验收/复审）、公司项目零写入。

## 4. 明确不做什么

- 不替用户思考、不做自治多 Agent 投票/协商。
- 不写未授权项目；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
- 不做通用 RAG 平台；RAG 只作为记忆/手册的 opt-in 补充。
- 不把 UI/安装器/角色/剧本做成必须经过的仪式。
- 不用“功能存在”冒充“用起来更省”。
- **不重造原生 CC 已覆盖的通用层**：CLAUDE.md/auto memory/Skills/Subagents/Hooks/MCP。
- **不重造成熟代码/硬件工具**：Aider repo map、Repomix、Serena、J-Link/SEGGER 等；
  aiflow 做它们的“项目配方/记忆/守卫”层，不做替代品。
- **不做通用 RAG/图谱平台**：文件 + 索引 + 生命周期优先；向量/图谱只在测出瓶颈后 opt-in。

## 5. 设计原则（借已有成熟思想）

- **机制与策略分离（Linux）**：核心只提供记忆/工具/检索/守卫机制；项目流程、角色 skill、工具配方放 vault，可随项目演进。
- **文本、可组合（Unix）**：state/memory/recipe 用 Markdown/YAML/JSONL，可读、可 diff、可手工修。
- **幂等 + dry-run/apply（Ansible/Terraform）**：`onboard`、工具执行、记忆写入默认安全、可预演。
- **侧车而不是主子（git）**：aiflow 不规定你怎么写代码；它记录、召回、守卫、复用。
- **缓存/增量（Bazel/LSP）**：项目模型、索引、记忆增量更新，不每次全量重建。
- **有界上下文（角色子对话）**：角色只拿职责相关的输入，返回结构化产物；主 CC 只做编排/应用。
- **证据账本（事件日志）**：命令、exit code、日志、产物可追溯；没有证据写 unknown。
- **一个焦点（OODA/PDCA）**：每个 session 一个目标、一个假设、一个停止条件；新想法进 backlog。

## 6. 成功/失败判据（kill criteria）

在**一个真实项目、连续 2–3 次会话**上验证（不是单次 A/B）：

- **对照基线不是裸 CC，而是“CC + 原生 auto memory + 一份好的 AGENTS.md/CLAUDE.md”**；
  这是 2026 年的现实对手。
- 成功：第 2 次起，恢复时间/重复提问/重复文件读取明显低于该基线；质量不低于；
  总 token 不超过其 1.2 倍；公司项目零写入；工具配方被复用。
- 失败：做不到上述任一条，或必须靠大量手工维护才有记忆 → **冻结 aiflow 功能开发**，
  只保留 vault 作为个人笔记/证据库。

**不允许**再用“功能完成”或单次测试指标代替这条判据。

## 7. 文档关系

- 场景与最小路径：`SCENARIOS.md`
- 当前唯一目标/假设/复查：`FOCUS.md`
- 每个 CC 的开工/收工纪律：`SESSION_CONTRACT.md`
- 分层与红线：`ARCHITECTURE.md`
- 决策与撤回条件：`DECISIONS.md`
- 当前证据/状态：`STATUS.md`
- 想法与触发条件：`BACKLOG.md`

旧 `WHAT_IT_IS`/`BLUEPRINT`/`EVOLUTION`/`PERSONAL_USE_SPEC` 只作历史，不再作为接手依据。