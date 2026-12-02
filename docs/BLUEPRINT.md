# aiflow 蓝图（L0 锚点）

> 版本：v4.2 最终蓝图｜2026-11-27
> 层级：L0 锚点｜状态：✅ 当前有效｜必读：是｜修改权限：仅指挥官批准
> 本文回答：**aiflow 为什么存在、要长成什么样、绝不做哪些。**
> **本文是 Target（v4 目标态）**；Current 实现状态见 `docs/STATUS.md` §0。
> 详细设计见：`CONDUCTOR.md`（主 CC 流程）、`ROLES.md`（角色契约）、`PLAYBOOKS.md`（剧本）、`VAULT.md`（状态/交接/记忆）、`ARCHITECTURE.md`（分层与红线）。
> 旧文档只作历史证据；与本文冲突时以本文为准；与 `WHAT_IT_IS.md`（宪法）冲突时以宪法为准，仍不能解决则问指挥官。

---

## 1. 一句话定义

**aiflow 是一个个人跨公司、跨项目的“项目操作系统”：**

> **主 CC 指挥 + 角色子对话干活 + 项目资产库记忆 + 交接协议协作 + aiflow 执行层动手 + 可选看板观测。**

它不是通用 agent 框架，不是 workflow DSL，不是 RAG 系统。它是你随身携带、按你的思维方式工作、不污染公司项目的一套个人工作系统。

### 1.1 为什么需要它

- 换公司/换项目时，最大的浪费是：重复读文档、重复理解背景、重复说需求、重复摸索工具链。
- 通用 AI 的总结不是你的思维；你需要的是**按你的结构、你的问题、你的证据标准**形成的理解。
- 公司项目不能被污染；工具、角色、记忆必须能带走。
- AI 上下文有限；关键内容必须外置到文档/数据库，可追溯、可恢复。

### 1.2 你要的 8 个结果

> **适用范围**：只做嵌入式相关公司（Linux/驱动/MCU/汽车/制造/消费/工业）；不做互联网/Web 通用。

1. **快速接管任何项目**：有文档/没文档、有代码/没代码，都能建立可用的心智模型。
2. **用你的方式理解**：输出结构、提问方式、证据标准符合你的习惯。
3. **不重复说背景**：项目记忆、规范、技术栈、约束持久化。
4. **角色覆盖全流程**：项目分析、需求、开发、调试、架构、评审、测试。
5. **角色可靠交接**：换角色、换会话、隔天继续都能接上。
6. **无痕、可移植、可离线**：不污染公司项目；本体包小；大包放云/U 盘。
7. **可控、可追溯、有看门狗**：不黑箱、不失控、每个结论有证据、每个决定有记录。
8. **职业进阶**：任务 + 学习并重；从开发到架构/Tech Lead 到经理；能力地图、复盘、跨行业对比可积累。

### 1.3 明确不做

- 不做自治 Agent 蜂群（多角色自主投票/互相协商）。
- 不做全自动写代码/全自动修复（关键决定由你确认）。
- 不替代你思考（用 teach-back 逼你自己理解）。
- 不污染公司项目（未授权零写入；授权后 gate + manifest + rollback）。
- 不做重型 GUI（先做只读看板，编辑器后置）。

### 1.4 约束

- 单人使用；只去嵌入式相关公司；2-3 年换一次；技术判断依赖 AI 但保留控制权；可全职投入直到下一份工作。

### 1.5 术语速查

| 术语 | 一句话 |
|---|---|
| **Skill** | Claude Code 的“工作手册”（文件夹 + `SKILL.md`）；CC 加载后照做，不是程序。 |
| **Conductor** | 主 CC 的指挥角色：读状态/剧本、派角色、收交接、处理回退。 |
| **Role** | 一个角色的契约（`role.yaml`）+ 视角/检查表（`SKILL.md`）。 |
| **Subagent** | 主 CC 开的独立上下文工位；执行一个角色任务后返回报告。 |
| **MCP tool** | aiflow 暴露的外部函数（build/deploy/serial/debug 等）。 |
| **Playbook** | 声明式流程（阶段/角色/产物/转移）；主 CC 读取并建议，不是执行器。 |
| **Vault** | 你的资产库：角色、剧本、项目记忆、个人知识、导出。 |
| **State** | 项目当前状态：阶段、目标、约束、开放问题、活跃任务。 |
| **Handoff** | 任务级交接目录：需求/影响/diff/评审/测试/总结。 |
| **Teach-back** | 你用自己的话复述理解，系统记录并对比，确保你真的懂。 |
| **Mode** | 项目级配置：`mode/industry/role`，决定默认剧本/角色/数据策略；不是硬编码。 |

### 1.6 项目模式（v4.2）

每个项目在 `state.yaml` 选三个维度：

```yaml
mode: lite | standard | field | architecture | compliance | consulting | personal
industry: linux | mcu | automotive | manufacturing | consumer | industrial
role: project-analyst | requirement | developer | debugger | reviewer | architect | tech_lead | mentor | manager | tester | product | user | git
```

- `role` = 当前工作角色/帽子；`roles_used` = 历史，不要混用。
- 默认 `standard`；强合规默认 `compliance`；嵌入式默认 `field`。
- `lite` 是逃生舱：任何模式都可临时降级，避免流程压过任务。
- 模式只影响默认角色/剧本/预算/数据策略，不改变执行层能力。
- 变更记录到 `state.route_overrides` / `knowledge/decisions.md`。
- 详见 ADR-069 与 `docs/VAULT.md` §2；剧本选择见 `docs/PLAYBOOKS.md` §2。

---

## 2. 运行模型

### 2.1 一个工作流 = 一个主 CC 对话

- 主 CC 是主路线、主流节点；它有一条剧本/工作流的思考方式。
- **主 CC 选的是“剧本/路线”，不是单个工具**；工具由角色按契约使用。
- 你提出需求（可以很长、很口语）。
- 主 CC 识别当前阶段和角色，**自己开一个角色子对话/子 agent**。
- 角色子对话：读记忆/文档/规范 → 经主 CC 批量问你 → 复述确认 → 写交接/产出 → 退出。
- 主 CC 推进下一节点；失败按分类回退；结束汇总并更新记忆。

### 2.2 分层

```text
L4  UI / 观测（可选，后置）：只读看板
L3  Conductor（主 CC + conductor skill）：流程/派角色/回退
L2  Roles（角色子对话）：分析/需求/开发/评审/git/...
L1  Vault + State + Handoff：角色/剧本/项目记忆/交接
L0  Substrate（aiflow 执行层）：build/run/deploy/serial/debug/logs/collect/RAG
```

### 2.3 职责边界

| 层 | 负责 | 不负责 |
|---|---|---|
| 主 CC（Conductor） | 流程、派角色、汇总、回退、更新状态 | 不读全仓库、不做具体分析、不直接改代码 |
| 角色子对话 | 自己的分析/需求/开发/评审/测试 | 不直接问用户、不直接写项目、不决定流程 |
| Vault | 角色/剧本/项目记忆/个人知识/导出 | 不执行、不推理 |
| aiflow | 执行、证据、存储、校验、渲染 | 不思考、不编排角色 |
| 你 | 目标、判断、确认、回答 | 不重复背景（记忆负责） |

---

## 3. 核心原则（不可违背）

1. **主 CC 不是状态源**：状态在 `state.yaml`，交接在 `handoffs/`；主 CC 可 checkpoint/重启。
2. **角色是契约，不是 prompt**：输入/输出/工具/停止条件/交接物必须明确。
3. **角色不直接问你**：子 agent 返回问题，主 CC 批量中转；最多 3 轮；不能继续就重开带 Q&A。
4. **角色不直接写公司项目**：开发角色返回 patch；主 CC 过 policy 后应用；复审看权威 diff。
5. **编译/运行通过才进复审**：代码改完必须先用 aiflow build/run/debug。
6. **复审独立**：只读需求/diff/规范/code-notes，不基于开发角色的口头描述。
7. **记忆以决策为中心**：摘要 + 详情 + 锚点 + 来源；主 CC 汇总，你确认；不存聊天全文。
8. **剧本是建议，不是执行器**：路线可协商、可中途改；aiflow 不调度角色。
9. **aiflow 是手，不是大脑**：执行/证据/存储/校验；不做思考、不做编排。
10. **无痕**：已有项目未授权零写入；新建项目 scaffold 显式授权 + dry-run + manifest + rollback。
11. **可解释**：你解释不了的机制，不进核心；每个决定有记录。
12. **决定归属**：重大改动必须用你自己的话写理由、服务阶段/角色、证据、撤回条件。

### 3.1 反模式（不要重犯）

| 反模式 | 症状 | 对策 |
|---|---|---|
| 主 CC 漂移 | 忘记阶段/遗漏交接 | state/checkpoint/重启 |
| 角色剧场 | 角色多、输出长、无法交接 | 契约/评估/先 4 个 |
| 提示词漂移 | 越改越长、像通用 prompt | 版本/评估/changelog |
| 上下文污染 | 后一角色被前一角色带偏 | 隔离会话/子 agent/handoff |
| 提问拖沓 | 一问一答来回 | 批量/轮数上限 |
| 复审振荡 | 来回改不过 | 失败分类/轮数上限 |
| 记忆幻觉 | 主 CC 写错总结 | 结构化 + 你确认 |
| token 爆炸 | 子 agent 太多 | 预算/小角色/hat switching |
| UI 过度 | 做编辑器花太多时间 | 只读看板先 |
| 测试脆弱 | UI 自动化误报 | 分级/人工确认 |
| 无痕例外 | 写着写着污染项目 | patch gate/scaffold 授权 |
| 合规 | 公司数据进云 | company/purge/脱敏 |
| 文档膨胀 | 又写 10 份状态 | 单一事实源/doc-lint |
| AI 替你做决定 | 你说不清为什么 | 决定归属（§3 原则 12） |

---

## 4. Phase -1：先验证，再开发

正式开发前，必须用 3-5 天验证机制可行：

- **一次性草稿**：临时 conductor SKILL/state/handoff 放 `/tmp` 或 `docs/analysis/feasibility-drafts/`；不建 `vault/`、不写正式 Phase 0 文件、不提交。
- 环境：VS Code 扩展优先；记录 CLI 差异。
- 场地：`test_camera_qt` **只读** + 自建/个人临时小项目 + 可选真实小任务；**不复制公司代码**。
- 验证 8 项：conductor skill / 子 agent 独立上下文 / 工具访问 / 提问中转 / patch+权威 diff / state 恢复 / events 看板 / 零写入。
- Go/No-Go：至少 6/8 通过；“零写入”“state 恢复”“patch+diff”必须通过。
- 产出 `docs/STATUS.md` 的 Phase -1 记录 + 一份 `docs/FEASIBILITY.md`；**Phase -1 结束提交 FEASIBILITY.md，草稿不提交**。
- 不改 aiflow 核心代码；不改公司项目。

详见 `CONDUCTOR.md` §Phase -1 与 `STATUS.md`。

---

## 5. 文档地图（下一对话按这个读）

| 文档 | 回答什么 | 何时读 |
|---|---|---|
| `BLUEPRINT.md` | 为什么、要什么、不做什么 | **第一个读** |
| `STATUS.md` | 现在做到哪、下一步、已知缺口 | 接手时读 |
| `EVOLUTION.md` | 理想与现实、当前进化路线、Phase A–D 与 gate | 战略复盘/路线变更时读 |
| `ARCHITECTURE.md` | 分层、边界、红线、关键契约 | 设计/改代码前读 |
| `CONDUCTOR.md` | 主 CC 怎么指挥、状态机、回退、预算 | 做流程/角色调度时读 |
| `ROLES.md` | 角色契约、提问协议、角色清单、评估 | 加/改角色时读 |
| `PLAYBOOKS.md` | 7 条剧本、阶段、失败回退、路线变更 | 做流程/剧本时读 |
| `VAULT.md` | vault/state/handoff/memory schema、导出、合规 | 做记忆/交接/存储时读 |
| `../CONVERSATION_RULES.md` | CC 在本仓库的工作规则、边界、文档纪律 | 接手/提交前读 |
| `PROFILES.md` | 执行层 Profile v2 | 接新项目/加 adapter 时读 |
| `EVIDENCE_AND_RAG.md` | 证据、知识、RAG | 做证据/检索时读 |
| `../TESTING.md` | 测试策略、Phase -1、角色评估 | 改代码/验收时读 |
| `PLAYBOOK_NEW_COMPANY.md` | 用户视角：新公司从零到日常 | 实际使用前读 |
| `DECISIONS.md` | 活跃 ADR | 改架构/推翻旧决定时读 |
| `FUTURE_BACKLOG.md` | 后置/待评估 | 想加功能前读 |
| `extending.md` | 加角色/剧本/工具/adapter | 扩展时读 |
| `environment.md` | 环境/多系统/跨平台 | 按任务 |
| `PORTABLE_DISTRIBUTION.md` | 便携/离线包 | 安装/换公司 |
| `WINDOWS_ACCEPTANCE.md` | Windows 验收 | Windows 时 |
| `analysis/VISION_AND_GAP_2026-11-27.md` | 分析稿（非基线） | 追溯差距时 |
| `analysis/AIFLOW_STRATEGY_2026-11-27.md` | 战略稿（非基线） | 场景/行业包/Career/路线时 |
| `docs/schema/` | state/role/playbook/handoff/pack schema | Phase 0 建 |

**归档**：`docs/archive/` 是历史记录，不是当前路线；按编号/关键词检索，不全文读。

---

## 6. 路线摘要

> 当前执行优先级与 gate 见 `docs/EVOLUTION.md`；本节保留 v4 蓝图阶段定义。

- **Phase -1**（3-5 天）：可行性验证；Go/No-Go。
- **Phase 0**（第 1 周）：纸面协议（vault/role/state/handoff/conductor skill/4 roles/5 playbooks = ADR-052 第一批五条；`packs/linux/` 目录 + `pack.yaml` 纸面契约；schema 放 `docs/schema/{state,role,playbook,handoff,pack}.schema.yaml`）。
- **Phase 1**（第 2-4 周）：行走骨架（CLI + conductor skill + 4 roles + 2 条主闭环 playbooks：`existing_code_onboarding` / `feature_development` + **Linux pack 第一优先** + `architect` 帽子/`architecture_review` + 最小 Career 闭环（teach-back + thinking-profile + 架构视角） + 一个真实 Linux 小功能）。`project_onboarding_docs` 先用 project-analyst 手工走，Phase 1-2 固化为剧本；`debug_crash` Phase 1-2。
- **Phase 2**（第 5-8 周）：`architect` 正式角色 + `tech_lead` + Career 层（competency-map/learning-plan/reflections/mentor）+ 文档生成/补全 + MCU pack + 复审回退/记忆/看板/第二个项目/角色评估/需求与用户评审/独立 debugger 评估。
- **Phase 3**（第 9-12 周）：`manager`/`mentor` 完整实现、汽车/制造/消费 pack、`new_project_architecture`/scaffold、测试计划/脚本、Git 模板、export/import、offline/air-gapped、文档重构。
- **Phase 4**（按需）：UI 编辑器、测试自动化、内嵌运行时、并行只读 agent。

详见 `STATUS.md` 与各专题文档。

---

## 7. 决定归属（防止再被 AI 带偏）

每个重大改动，必须有一段**用你自己的话写的**理由：

- 我要解决什么问题？
- 它服务哪个阶段/角色/剧本？
- 什么证据说明它现在需要？
- 什么情况下我会撤回它？

AI 可以起草，但你必须改写/批准。记录在 `DECISIONS.md`，带日期和复评条件。

---

## 8. 结论

**你要的不是“更复杂的 aiflow”，而是一个“以你的思维为中心、有记忆、有角色、有交接、有状态、能带走”的个人项目操作系统。**

**下一步不是继续加功能，而是按 `docs/EVOLUTION.md` Phase A：用真实项目按天验证“第二次进入是否更省力”（隔天恢复/重复解释/handoff 复用/零写入）。**

---

_最后更新：2026-12-02｜v4.2 蓝图（嵌入式范围 + Linux 优先 + 行业包×角色包 + Career 层）；当前执行路线见 `docs/EVOLUTION.md`；Current/Target 见 `docs/STATUS.md` §0。_