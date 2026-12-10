# aiflow 最终蓝图 v4：个人项目操作系统

> 版本：v4（最终蓝图，2026-11-27）
> 取代：v1 / v2 / v3（同一路径的历史版本）
> 来源：指挥官完整口述 + 2026-11-27 的 8 条回答 + 9 条推荐确认
> 方法：以你的目标为第一性；旧 aiflow/旧文档只作“现状证据”，不作需求约束。
> 状态：候选 L0/L1 设计基线；**未改代码、未改现有 L0/L1 文档**。
> 说明：文档重构时可改名为 `BLUEPRINT.md`；当前保留本路径，避免链接失效。

---

## 1. 定义与目标

### 1.1 一句话定义

**aiflow 是一个个人跨公司、跨项目的“项目操作系统”：**

> **主 CC 指挥 + 角色子对话干活 + 项目资产库记忆 + 交接协议协作 + aiflow 执行层动手 + 可选看板观测。**

它不是通用 agent 框架，不是 workflow DSL，不是 RAG 系统。它是你随身携带、按你的思维方式工作、不污染公司项目的一套个人工作系统。

### 1.2 你要的 7 个结果

1. **快速接管任何项目**：有文档/没文档、有代码/没代码，都能建立可用的心智模型。
2. **用你的方式理解**：输出结构、提问方式、证据标准符合你的习惯，不是 AI 的通用总结。
3. **不重复说背景**：项目记忆、规范、技术栈、约束持久化，下个对话/下个项目直接复用。
4. **角色覆盖全流程**：项目分析、需求、开发、调试、架构、评审、测试。
5. **角色可靠交接**：换角色、换会话、隔天继续都能接上。
6. **无痕、可移植、可离线**：不污染公司项目；本体包小；大包放云/U 盘。
7. **可控、可追溯、有看门狗**：不黑箱、不失控、不无限循环；每个结论有证据，每个决定有记录。

### 1.3 明确不做

- 不做自治 Agent 蜂群（多角色自主投票/互相协商）。
- 不做全自动写代码/全自动修复（关键决定由你确认）。
- 不替代你思考（用 teach-back 逼你自己理解）。
- 不污染公司项目（未授权零写入；授权后 gate + manifest + rollback）。
- 不做重型 GUI（先做只读看板，编辑器后置）。

### 1.4 你的约束

- **单人使用**：不需要多用户、团队协作、企业部署。
- **跨公司**：工具、角色、记忆必须能带走；公司数据必须能清。
- **非全职工具开发者**：维护成本要低；复杂运行时是负担。
- **技术判断依赖 AI，但保留控制权**：系统必须可解释、可否决、可回滚。
- **全职投入**：在去下一家公司之前，可以持续开发维护，直到满意。

---

## 2. 术语表（先统一语言）

| 术语 | 含义 |
|---|---|
| **Skill** | Claude Code 的“工作手册”：一个文件夹 + `SKILL.md`，CC 加载后照做；不是程序，不会自己运行。 |
| **Conductor** | 主 CC 的角色：读状态/剧本，派角色，收交接，处理回退。 |
| **Conductor skill** | 主 CC 的流程 SOP：怎么当指挥官。 |
| **Role** | 一个角色的契约：输入/输出/工具/停止条件/交接物。 |
| **Role skill** | 一个角色的工作手册：视角、检查表、提问方式、输出模板。 |
| **Subagent** | 一个独立上下文的 CC 工位，由主 CC 启动，执行一个角色任务后返回报告。 |
| **MCP tool** | aiflow 暴露给 CC 的外部函数（build/deploy/serial/debug 等）。 |
| **Playbook** | 一份流程声明：阶段、推荐角色、产物、转移条件；主 CC 读取并建议，不是执行器。 |
| **Vault** | 你的资产库：角色、剧本、项目记忆、个人知识、导出包。 |
| **State** | 项目当前状态：阶段、目标、约束、开放问题、活跃任务。 |
| **Handoff** | 任务级交接目录：需求/影响/diff/评审/测试/总结。 |
| **Teach-back** | 你用自己的话复述理解，系统记录并对比，确保你真的懂。 |

---

## 3. 运行模型：主 CC + 角色子对话

### 3.1 核心

**一个工作流 = 一个主 CC 对话。**

- 主 CC 是主路线、主流节点；它有一条剧本/工作流的思考方式。
- 你提出需求（可以很长、很口语）。
- 主 CC 识别当前阶段和角色，**自己开一个角色子对话/子 agent**。
- 角色子对话：
  1. 先读项目记忆/文档/规范；
  2. 向主 CC 提问，主 CC 转问你；
  3. 你回答；角色可继续问，直到双方确认；
  4. 复述确认（teach-back）；
  5. 写交接文件/产出；
  6. 退出；主 CC 收到“该节点完成”。
- 主 CC 推进下一节点；失败时按分类回退；结束时汇总并更新记忆。

### 3.2 一次完整流程（feature 示例）

```text
你：开发 xxx 功能（长需求）
  ↓
主 CC：读 state + playbook；提路线（需求→开发→编译运行→复审→git）；你确认
  ↓
主 CC：开 requirement 子对话
  角色：读记忆/文档 → 返回 6 个问题
  主 CC：一次问你 → 把答案发回
  角色：复述确认 → 写 requirement.md + summary.md → 退出
  ↓
主 CC：开 developer 子对话
  角色：读规范/需求/决策 → 检索代码 → 写 impact.md →
        返回 diff.patch + code-notes.md + 验证建议 → 退出
  主 CC：过 policy → 应用 patch → build/run/debug →
        通过后才进复审
  ↓
主 CC：开 reviewer 子对话
  角色：读需求 + 权威 diff + 规范 + code-notes → 写 review.md →
        approved / changes_requested → 退出
  ↓
若 changes_requested：
  主 CC：按失败分类回 requirement 或 developer；最多 3 轮
若 approved：
  主 CC：git 角色/自己执行 commit（可选 push）→ 完成
  ↓
主 CC：汇总 + 提议记忆归档（你确认）
```

### 3.3 必须坚持的原则

1. **主 CC 不是唯一状态源**：状态写 `state.yaml`，交接写 `handoffs/`；主 CC 可 checkpoint/重启。
2. **角色不直接问你**：子 agent 返回问题，主 CC 批量中转；最多 3 轮；不能继续就重开带 Q&A。
3. **角色不直接写公司项目**：开发角色返回 patch；主 CC 过 policy 后应用；复审看权威 diff。
4. **编译/运行通过才进复审**：代码改完必须先用 aiflow 工具 build/run/debug，结果写入 handoff。
5. **复审独立**：复审只读需求/diff/规范/code-notes，不改代码，不基于开发角色的口头描述。
6. **记忆由主 CC 汇总、你确认**：只归档结构化内容，不归档聊天全文。

---

## 4. Phase -1：可行性验证（正式开发前）

> 这是 v4 新增的**前置工作**。不先验证，就只是空想。

### 4.1 目标

用 3-5 天，验证以下机制在真实 Claude Code 环境中**能不能实现**，不写正式产品代码：

1. 主 CC 能加载 conductor skill，按剧本开角色子 agent。
2. 子 agent 能独立读文件、调 aiflow CLI/MCP、返回结构化报告。
3. 子 agent 问问题时，主 CC 能中转并让它继续；不能继续时，重开成本可控。
4. 主 CC 能应用 patch、生成权威 `git diff`、让复审读。
5. `state`/`handoff` 能在主会话重启后恢复。
6. `events.jsonl` + 只读看板能工作。
7. token/时间可接受。
8. 项目目录零写入（除授权 patch）。

### 4.2 环境与场地（已定）

- **环境**：优先 **VS Code 扩展**（你的当前环境）；同时记录 CLI 差异。
- **场地**：
  - `test_camera_qt` 的**副本**（安全，可随便改）；
  - 一个**临时小项目**（验证脚手架/新项目流程）；
  - 可选：一个真实小任务（验证真实 token/时间）。

### 4.3 Go / No-Go 标准

| 项 | 通过标准 |
|---|---|
| 主 CC 读 skill/state/playbook | 能按步骤执行，不跑偏 |
| 子 agent 独立上下文 | 只靠传入文件+prompt 工作，不依赖主对话 |
| 子 agent 工具访问 | 能调 CLI 或 MCP；不能则主 CC 代执行 |
| 提问中转 | 批量问、能发回；不能则重开成本可接受 |
| patch 应用 + 权威 diff | 主 CC 能应用并生成 diff；复审能读 |
| state/handoff 恢复 | 重启主会话后能继续 |
| events/看板 | 能显示阶段/角色/时间/产物 |
| 零写入 | 项目 `git status` 干净（除授权 patch） |

**Go**：至少 6/8 通过，且“零写入”“state 恢复”“patch+diff”必须通过。
**No-Go**：调整架构（主 CC 多做一些、子 agent 少做一些；或某些角色改为手动会话；或放弃子 agent，改用同会话换帽子）。

### 4.4 产出

- 一个临时 `spike/` 目录（不进入正式代码）；
- 一份 `FEASIBILITY.md`：通过/不通过项、token/时间数据、发现的问题、对正式架构的修正；
- 一个最小 conductor skill 草稿 + 1 个 role 草稿 + 1 条 playbook 草稿；
- **不改 aiflow 核心代码**；不改公司项目。

### 4.5 明确不做

- 不在 Phase -1 重构 aiflow。
- 不在 Phase -1 做 UI 编辑器、测试自动化、RAG 打包。
- 不在 Phase -1 追求完整角色/完整剧本；只验证机制。

---

## 5. 架构分层与职责

```
┌──────────────────────────────────────────────────────────────┐
│ L4  UI / 观测（可选，后置）                                  │
│     只读看板：阶段/角色/时间/token 估算/产物/待办              │
├──────────────────────────────────────────────────────────────┤
│ L3  Conductor（主 CC + conductor skill）                     │
│     读 state/playbook → 提路线 → 派角色 → 收报告 → 校验 →     │
│     更新状态 → 回退 → 汇总                                    │
├──────────────────────────────────────────────────────────────┤
│ L2  Roles（角色子对话/子 agent）                             │
│     project-analyst / requirement / developer / reviewer /    │
│     git / architect / tester / product                        │
├──────────────────────────────────────────────────────────────┤
│ L1  Vault + State + Handoff（资产与协议）                    │
│     roles/ playbooks/ projects/ personal/ exports/            │
│     state.yaml / handoffs/<task>/ / events.jsonl              │
├──────────────────────────────────────────────────────────────┤
│ L0  Substrate（aiflow 执行/证据层）                          │
│     build/run/deploy/serial/debug/logs/collect/RAG/policy     │
└──────────────────────────────────────────────────────────────┘
```

| 层 | 负责 | 不负责 |
|---|---|---|
| **主 CC（Conductor）** | 流程、派角色、汇总、回退、更新状态 | 不读全仓库、不做具体分析、不直接改代码 |
| **角色子对话** | 自己的分析/需求/开发/评审/测试 | 不直接问用户、不直接写项目、不决定流程 |
| **Vault** | 角色/剧本/项目记忆/个人知识/导出 | 不执行、不推理 |
| **aiflow** | 执行、证据、存储、校验、渲染 | 不思考、不编排角色 |
| **你** | 目标、判断、确认、回答 | 不重复背景（记忆负责） |

---

## 6. Conductor skill：主 CC 的“流程工作手册”

### 6.1 它是什么

Claude Code 的 skill = 一个文件夹 + `SKILL.md`，里面是给 AI 看的指令/检查表。CC 按 description 加载它，然后照着做；它不会自己运行。

Conductor skill 规定主 CC：

1. 读 `state.yaml` + `playbook.yaml` + 用户意图。
2. 用一行话提路线，等你确认；你可以选、改、加/减阶段。
3. 每个 stage：
   - 读 `role.yaml`；
   - 用 Agent 工具开角色子 agent，传入 role.yaml + 输入文件 + 输出契约 + 提问协议 + 预算；
   - 收报告，校验 `handoffs/`；
   - 有 questions → 批量问你 → 发回/重开；
   - 更新 state，写 events。
4. 复审失败：按失败分类回退；最多 3 轮。
5. 结束：汇总 + 提议记忆归档（你确认）。

### 6.2 它不是什么

- 不是 Python 程序、不是后台服务；
- 不是 MCP 工具；
- 不是 subagent 本身；
- 不是 workflow engine；
- 不包含领域知识（领域知识在角色/剧本/记忆里）。

### 6.3 为什么用 skill 而不是 Python

- conductor 需要判断（下一步找谁、问什么、怎么返工），自然语言更合适；
- 你可以直接编辑、版本化、评估，不用改代码；
- aiflow 保持确定性（执行/证据/校验），conductor 保持灵活；
- 避免把 aiflow 做成通用 workflow 引擎。

### 6.4 可靠性边界

skill 是指令，不是沙箱；可能被忽略、被上下文带偏、被写得太长。缓解：

- 只写流程，不写领域细节；
- 每步有产物校验（`handoffs/`/`state`）；
- 小步走，每 stage 写 checkpoint；
- 事件日志；
- 角色评估；
- 需要硬限制的，放 aiflow policy 或 CC hook（Phase -1 验证后再加）。

### 6.5 最小示例

```markdown
---
name: aiflow-conductor
description: 主 CC 的个人项目流程指挥官：读 state/playbook，派角色子对话，收交接，更新状态。
---
# Conductor
1. 读 vault/projects/<p>/state.yaml 和 vault/playbooks/<name>.yaml。
2. 用一行话提路线，等用户确认；允许用户改阶段/角色。
3. 每个 stage：
   - 读 vault/roles/<role>/role.yaml；
   - 用 Agent 工具启动子 agent，传入 role.yaml + 输入文件 + 输出契约 + 提问协议 + 预算；
   - 收报告；校验 handoffs/<task>/；
   - 有问题 → 批量问用户 → 发回/重开；
   - 更新 state；写 events.jsonl。
4. 复审失败：按失败分类回退；最多 3 轮。
5. 结束：汇总；提议更新 decisions/requirements/code-map/session；用户确认后写。
```

---

## 7. 角色系统

### 7.1 角色是契约，不是 prompt

```yaml
# vault/roles/<name>/role.yaml
name: requirement
version: 1
purpose: 把用户的口语需求变成可开发、可验收的需求
stages: [requirement]
model: strong                 # strong | default | fast
inputs:
  - state.yaml
  - projects/<p>/knowledge/decisions.md
  - projects/<p>/knowledge/glossary.md
  - projects/<p>/standards/*.md
  - 用户原话
outputs:
  - handoffs/<task>/requirement.md
  - handoffs/<task>/summary.md
read_first: [state.yaml, decisions.md, glossary.md, standards/]
do_not_read: [.git/, build outputs, node_modules/]
recommended_tools: [brief, knowledge, reference, retrieve]
forbidden_actions: [write_project, deploy, flash, commit]
question_protocol:
  max_rounds: 3
  max_questions_per_round: 8
  batch: true
stop_rules:
  max_tool_calls: 15
  max_wall_minutes: 20
handoff:
  to: [developer]
  files: [requirement.md, summary.md]
eval:
  scenarios: [R1, R2, R3, R4, R5]
```

### 7.2 执行方式

| 方式 | 上下文 | 成本 | 适用 |
|---|---|---|---|
| **A. 主 CC 自己戴帽子** | 共享 | 低 | 小任务、快速分析 |
| **B. 角色子对话/子 agent** | 只带交接文件 | 中 | 需求、开发、复审、测试 |
| **C. 主 CC 代执行副作用** | — | 低 | patch 应用、build/deploy/commit |
| **D. 人** | — | — | 决策、确认、物理事实 |

**规则**：默认 B；小任务 A；副作用 C；关键决定 D。不做自治蜂群。

### 7.3 提问协议

- 角色一次返回一组问题：`id / question / context / options / default / blocking`。
- 主 CC 一次性问你。
- 答案写回，主 CC 发回/重开角色。
- 最多 3 轮；之后角色必须带假设继续，或标 `unknown`。
- **兜底**：如果子 agent 返回问题后不能继续，主 CC 重开角色，带“原任务 + Q&A + 已产出文件”；最多 2-3 轮。
- 禁止问记忆里已有的背景问题。

### 7.4 输出契约

每个角色必须输出：

1. 已验证（证据）
2. 推断（置信度）
3. 假设
4. 2-3 个选项与代价（适用时）
5. 待确认问题（没有则写“无”）
6. 交接物（下一角色读什么）

**禁止**：只给结论、只给总结、不给证据、不给选项。

### 7.5 角色清单

| 角色 | 阶段 | 核心问题 | 主要输出 | 禁止 |
|---|---|---|---|---|
| `project-analyst` | docs_only / code_init | 项目是什么、怎么运转、我该先理解什么 | 架构/术语/入口/开放问题/我的理解 | 不写项目 |
| `requirement` | requirement | 需求是什么、边界在哪、怎么验收 | requirement.md（原话+澄清+验收） | 不设计代码 |
| `developer` | development / debug | 怎么在证据上做最小改动、怎么验证 | impact.md / diff.patch / code-notes.md / 验证结果 | 不直接提交、不越权 |
| `reviewer` | review | 是否合规、是否考虑边界、是否可回滚 | review.md（findings/status） | 只读 |
| `git` | deliver | 提交什么、怎么提交、冲突怎么处理 | commit plan / branch / message | 不 force push、不推保护分支 |
| `architect` | architecture（Phase 3） | 新项目怎么分层、选型、落地 | architecture.md / dir plan / doc plan | 不在未授权时写项目 |
| `tester` | test（Phase 3） | 怎么证明能用/会坏 | test-plan.md / test-script.py / test-run.json | 不把一次通过写成全面验证 |
| `product` / `user` | requirement/review | 需求真伪、场景、UX | 评审意见/问题清单 | 不假装懂市场 |

**第一批做 4 个**：`project-analyst / requirement / developer / reviewer`；`git` 可由主 CC 兼任；`architect/tester/product` 后置。

### 7.6 模型与成本

- `role.yaml` 支持 `model: strong | default | fast`。
- 需求/开发用 `strong`；复审/摘要/检索用 `fast`；其他 `default`。
- Phase -1 测量 token/时间；如成本过高，调整角色粒度（更小的角色、更少的重读）。

### 7.7 角色评估

每个角色 5 个场景，评分：

- 是否先读 state/decisions/my-understanding？
- 是否引用证据？
- 是否漏关键风险？
- 是否越权？
- 输出是否可执行（有选项/问题/交接物）？
- 提问是否批量、相关、不过量？

每次改角色跑一遍，记录版本/分数/原因。

---

## 8. Vault 资产库

### 8.1 结构

```
aiflow/
├── aiflow/                     # 代码
├── vault/                      # 你的资产（本体包的一部分）
│   ├── roles/                  # 角色（全局，跨公司复用）
│   ├── playbooks/              # 剧本（全局）
│   ├── projects/               # 项目记忆（每个项目一个目录）
│   │   └── <project>/
│   │       ├── state.yaml
│   │       ├── knowledge/
│   │       ├── requirements/
│   │       ├── standards/
│   │       ├── handoffs/
│   │       ├── cases/
│   │       ├── references/
│   │       └── events.jsonl
│   ├── personal/               # 跨项目个人知识（调试套路/架构模式/角色心得）
│   └── exports/                # 导出包
├── data/                       # 运行时缓存/DB/RAG（可大，可外置）
└── ...
```

### 8.2 存储与备份

- `vault/` **git-ignored**，与代码分离；`git pull` 不覆盖资产。
- 单独私有仓库/U 盘备份 `vault/`；代码仓库保持干净。
- `data/` 是缓存，可删；`vault/` 是资产，不可丢。
- 大包（RAG 模型/wheels）放云/U 盘，按需挂载。

### 8.3 全局 vs 项目

- `vault/roles/`、`vault/playbooks/`：跨公司复用的个人资产。
- `vault/projects/<project>/`：公司/项目记忆，含公司规范与决策。
- `vault/personal/`：跨公司可复用的经验，必须显式“提升”，且不含公司机密。

### 8.4 版本化

- 角色/剧本有 `version` + `updated_at` + `changelog`。
- 项目 `state.yaml` 记录使用的角色/剧本版本。
- 改角色/剧本前评估；改后记录影响。

### 8.5 可移植

- 本体包 = 代码 + `vault/` + 文档（小）。
- `aiflow export <project>` 导出项目记忆（脱敏、可导入）。
- `aiflow import` 恢复。
- 大包按需从 U 盘/云盘挂载。

---

## 9. State 状态与事件

### 9.1 `state.yaml`

```yaml
version: 1
project:
  name: test_camera_qt
  company: X
  phase: code_init
  goals: []
  stack: [qt-qmake, cpp]
  constraints: [no-trace, company-standards]
  open_questions:
    - id: Q1
      text: 目标板 IP / 服务名是什么？
      owner: human
      status: open
  active_task: T-20261127-001
  roles_used: [project-analyst]
  playbook: feature_development
  git_profile: company-default
  model_policy: default
  updated_at: 2026-11-27
```

### 9.2 阶段机

```text
docs_only → code_init → requirement → development → review → test → done
任意状态 → blocked（缺信息/权限/硬件）
done/maintenance → requirement（新需求/回归）
```

阶段显式；`brief` 只给建议，不自动切换。

### 9.3 事件日志

`events.jsonl`：

```json
{"ts":"2026-11-27T10:00:00+08:00","task_id":"T1","stage":"requirement","role":"requirement","event":"start","duration_ms":null,"tokens_estimate":null}
{"ts":"...","event":"question","questions":[...]}
{"ts":"...","event":"artifact","artifacts":["handoffs/T1/requirement.md"]}
{"ts":"...","event":"end","status":"done","tokens_estimate":1200}
```

主 CC 写；UI 读；过程可追溯。

### 9.4 Checkpoint / 恢复

- 每个 stage 结束写 checkpoint（state + handoff）。
- 主 CC 上下文过长/中断：新主 CC 读 `state` + `handoffs/` 继续。
- 恢复时主 CC 先说：“恢复任务 T1，当前 stage=development，已完成 requirement，待办 X。”

### 9.5 路线协商与中途变更

- 主 CC 读意图 + state + playbook，提 1-2 条路线（阶段/角色/产物/预计时间）。
- 你可以：选一条、改阶段、加/减角色、跳过某阶段、换路线。
- 确认后写入 `state.playbook` + `state.route_overrides`。
- 中途改路线：主 CC 暂停，重新提路线；保留已有 handoff；记录变更到 `decisions.md`。
- 不隐式改路线；每次变更都要你确认。

---

## 10. Handoff 交接与变更记录

### 10.1 目录

```
handoffs/<task_id>/
├── requirement.md
├── impact.md
├── diff.patch
├── code-notes.md
├── review.md
├── test-plan.md
├── test-run.json
└── summary.md
```

### 10.2 Frontmatter

```yaml
---
task_id: T-20261127-001
author_role: developer
created_at: 2026-11-27T10:00:00+08:00
status: ready_for_review
evidence_refs: [collect_..., build_...]
confidence: verified
---
```

没有 frontmatter 的交接文件不算交接；下一角色可以拒绝读取。

### 10.3 质量门

- 需求完成：`requirement.md` + `summary.md`。
- 开发完成：`impact.md` + `diff.patch` + `code-notes.md` + **build/run 结果**。
- 复审完成：`review.md` + status。
- 测试完成：`test-plan.md` + `test-run.json`（Phase 3 后）。
- 提交前：复审通过 + 测试结果（或明确豁免）。

### 10.4 变更记录（patch vs direct）

**默认 patch-based：**

1. 开发角色读代码，写 `impact.md`；
2. 返回 `diff.patch` + `code-notes.md` + 验证建议；
3. 主 CC 过 policy/gate，应用 patch；
4. 主 CC 用 `git diff` 生成**权威 diff**（`handoffs/<task>/diff.patch` 以权威版本为准）；
5. 主 CC 执行 build/run/debug；结果写 `verify.md`；
6. 通过后才进复审；
7. 复审读权威 diff，不看开发角色的口头描述。

**后续可选 direct 模式：**

- 开发角色直接改代码；
- 主 CC 改前/改后捕获 `git diff`；
- 开发角色必须写 `code-notes.md`；
- 复审仍读权威 diff；
- 适用于：子 agent 有安全写权限、项目有 git、你允许直接改。

**无论哪种模式，变更记录都是硬要求**：没有权威 diff，不进复审。

### 10.5 代码中转记忆

开发角色写 `code-notes.md`：

- 改了哪些文件/函数；
- 依赖关系；
- 关键假设；
- 构建/运行/调试命令；
- 未覆盖/风险。

复审读它；后续任务可检索；可复用的提升为 `knowledge/code-map.md`。

### 10.6 上下文隔离

- 子对话只读 `handoffs/<task>/` + 角色 `read_first`。
- 不复用上一角色的聊天上下文。
- 需要更彻底隔离：新会话/子 agent。

---

## 11. Memory 记忆

### 11.1 以决策为中心

| 类型 | 内容 | 例子 |
|---|---|---|
| **facts** | 项目事实 | 技术栈、入口、构建命令、板子 IP |
| **decisions** | 决策与理由 | 为什么 qmake、排除什么、何时复评 |
| **requirements** | 需求与验收 | REQ-001、状态、验收标准 |
| **standards** | 规范 | 命名、错误码、提交格式、评审清单 |
| **handoffs** | 任务交接 | 需求/影响/diff/评审/测试 |
| **cases** | 案例 | 症状、证据、根因、修复、验证 |
| **references** | 资料 | PDF/日志/图片路径 + 元数据 |
| **personal** | 跨项目经验 | 调试套路、架构模式、角色心得（不含公司机密） |

### 11.2 每条记忆的结构（锚点 + 摘要 + 详情）

```yaml
---
id: DEC-003
type: decision
title: 目标构建使用交叉 qmake，不传 -sysroot
summary: sysroot 由 kit 的 mkspec/QT_SYSROOT 注入；不要向 qmake 传 -sysroot。
anchors:
  tags: [build, qmake, cross-compile, sysroot]
  symbols: [QT_SYSROOT, qmake]
  files: [profile.yaml, build_qmake.py]
  requirements: []
source: 文档 §3.2 + build 实测
confidence: verified
author_role: project-analyst
company: X
confidentiality: internal
created_at: 2026-11-26
review_at: 2027-02-26
---
（详情：背景、选项、代价、复评条件）
```

**原则**：

- **摘要短**（1-3 行，给检索/快速读）；
- **详情长**（背景/证据/选项/代价，给深读）；
- **锚点全**（tags/symbols/files/requirements），方便搜索和关联；
- **来源清**（谁写的、什么时候、什么证据）；
- **可复评**（review_at）。

### 11.3 检索顺序

`state` → `decisions` → `my-understanding` → `requirements` → `standards` → `handoffs` → `cases` → `references` → 代码/RAG → 网络。

**先读人做的决定，再读机器索引的片段。**

### 11.4 写入策略

- 任务结束时，主 CC 生成**记忆候选**（带 source/anchor/摘要），你确认后写。
- 不自动写聊天全文。
- 只归档本次需求相关、做过/查过/理解过的内容：
  - `requirements/REQ-xxx.md`（最终需求）
  - `knowledge/decisions.md`（决策+理由）
  - `knowledge/code-map.md`（开发角色的代码笔记，可复用部分）
  - `knowledge/sessions/<date>-<task>.md`（本次摘要）
  - `knowledge/my-understanding.md`（teach-back，若有）
  - `handoffs/<task>/review.md`、`test-run.json`（保留在 handoff，不升格）
  - `cases/`（如果是 bug）
- 该精简的精简（摘要/锚点），该详细的详细（决策/证据/复评条件）。

### 11.5 Teach-back

- 项目分析后：问你 5 个问题，你用自己的话回答，写 `knowledge/my-understanding.md`。
- 需求确认后：让你复述需求，写 `requirements/REQ-xxx-confirmation.md`。
- 架构评审后：让你解释架构，写 `architecture-understanding.md`。
- 差异进入 `open_questions.md`。

### 11.6 跨项目个人知识

- `vault/personal/` 存可复用经验（调试套路、架构模式、工具坑、角色心得）。
- 只有你显式“提升”才写入；默认不自动跨项目复制。
- 不含公司机密；导出时脱敏。

### 11.7 公司数据合规

- 默认只存**派生规则 + 路径引用**，不复制公司原文。
- 需要复制时显式 `--copy`。
- 每条记忆带 `company` / `confidentiality`。
- `aiflow company purge` 可清；默认不云同步。
- 导出按 `confidentiality` 脱敏。

### 11.8 导出/导入

- 按项目导出，不导出整个工具。
- 导入校验版本/角色依赖。
- 导出包含角色/剧本版本，保证可复现。

---

## 12. Playbooks 剧本与路线协商

### 12.1 原则

- 剧本是**声明式**的：阶段、推荐角色、产物、转移条件。
- 主 CC 读取并建议；aiflow 只校验/渲染，不调度节点。
- 你可以选、改、加/减阶段、中途换路线。
- 前期默认 5 条；后期再加动态/可视化/模块化。

### 12.2 第一批 5 条

| 剧本 | 用途 | 主要阶段 |
|---|---|---|
| `project_onboarding_docs` | 只有文档 | 文档清点 → 产品/架构分析 → 术语 → teach-back → 记忆 |
| `existing_code_onboarding` | 有代码无需求 | brief/doctor → 代码结构/栈/入口 → profile → 记忆 → teach-back |
| `feature_development` | 日常开发 | 需求 → 开发 → build/run → 复审 → git → 记忆 |
| `debug_crash` | 排错 | 澄清 → 证据 → 假设 → 修复 → build/flash → 验证 → 复审 → case |
| `new_project_architecture` | 从零新项目 | 产品 → 架构 → 选型 → scaffold → 文档/git |

后期：`review_only`、`test_campaign`、`user_review`。

### 12.3 路线协商

- 主 CC 读意图 + state + playbook，提 1-2 条路线：
  - 阶段列表、角色、产物、预计时间、需要你确认的点。
- 你可：
  - 选一条；
  - 改阶段（跳过测试、加复审、加架构）；
  - 换路线；
  - 中途改（暂停 → 重新提 → 保留 handoff → 记录 decisions）。
- 确认后写入 `state.playbook` + `state.route_overrides`。
- 不隐式改路线。

### 12.4 失败分类与回退

| 失败类型 | 回到 | 携带 |
|---|---|---|
| 需求缺失/歧义 | requirement | review.md + open questions |
| 设计缺陷 | developer（或 architect） | review.md + impact.md |
| 实现缺陷 | developer | review.md + 权威 diff |
| 规范违反 | developer | review.md + 规范条款 |
| 构建/运行失败 | developer | build/run 日志 + 证据 |
| 测试失败（规格错） | requirement | test-run + review |
| 测试失败（代码错） | developer | test-run |
| 环境/工具问题 | 主 CC/你 | 错误 + 证据 |

**上限**：每个回退环最多 3 轮；超过 → `blocked`，把问题摆给你。

### 12.5 feature_development 细节

1. requirement 子对话：读记忆/规范/决策 → 批量提问 → teach-back → 写 `requirement.md`。
2. developer 子对话：读规范/需求/决策/code-map → 检索代码 → 写 `impact.md` → 返回 `diff.patch` + `code-notes.md`。
3. 主 CC：过 policy → 应用 patch → 权威 diff → build/run/debug → 写 `verify.md`。
4. **build/run 通过才进复审**；失败回 developer（最多 3 次）。
5. reviewer 子对话：读需求 + 权威 diff + 规范 + code-notes → `review.md`。
6. approved → git；changes_requested → 按失败分类回退。
7. 主 CC 汇总 → 记忆候选 → 你确认 → 写入。

### 12.6 debug_crash 细节

1. 需求/调试角色澄清：频率、环境、最近改动、复现条件、串口全文。
2. 调试角色用 `collect/serial/debug/logs` 取证；读相关代码；形成 2-3 个假设（带证据）。
3. 需要物理证据：请你拍照/测量 → 存 reference → 分析。
4. 修复：developer 返回 patch；主 CC 应用；build/flash；串口/日志验证；循环。
5. 复审：检查是否解决症状 + 是否回归。
6. 成功：写 case（症状/证据/根因/修复/验证/回归）；更新记忆。
7. 证据不足：返回 `unknown`，明确要什么证据，不猜。

### 12.7 new_project_architecture 细节

1. intake：读你的草稿/资料。
2. product 角色：问用户/场景/边界。
3. architect 角色：模块/数据流/接口/技术选型（2-3 方案 + 代价）。
4. 你决定关键取舍。
5. 产出（vault working docs）：product-brief / architecture / tech-selection / directory-plan / doc-plan。
6. **scaffold gate**：主 CC 给你看 dry-run（将创建哪些目录/文件）；你确认；`aiflow scaffold` 写入项目目录（**第一次授权写项目**）；manifest + rollback；git init。
7. vault 保留 working copy；项目里写最终文档/目录。
8. 之后进入 feature_development。

---

## 13. 执行层：aiflow 的定位

### 13.1 保留

- `brief/doctor/build/run/deploy/serial/debug/logs/collect`。
- Profile v2 / adapter / capability。
- policy / 无痕 / 原子部署 / ledger / 锁。
- knowledge/references/cases / optional RAG。

### 13.2 新增 CLI

- `aiflow state show/set`
- `aiflow handoff new/list/show/validate`
- `aiflow role validate/list`
- `aiflow playbook list/show`
- `aiflow event emit`
- `aiflow dashboard`
- `aiflow export/import`
- `aiflow apply-patch`（供 conductor 应用 patch，过 policy）

### 13.3 边界

**aiflow 不做思考、不编排角色。** 它做执行/证据/存储/校验/渲染。主 CC 做编排；角色做工作；你做判断。

### 13.4 角色与工具

- 角色子 agent 优先用 CLI（`aiflow ...`）；能用 MCP 就用 MCP。
- 副作用（patch/build/deploy/commit）由主 CC 执行，角色只建议；Phase -1 验证子 agent 能否安全直接执行，再决定是否放宽。
- 所有副作用过 policy；不可逆动作先确认。

---

## 14. Git 角色（模板化、动态适配）

### 14.1 原则

- 不同公司/项目规则不同；git 角色不能写死。
- 用 `standards/git.md` 或 `vault/playbooks/git_profile.yaml` 声明：
  - 平台（GitHub/GitLab/Gitee/自建）；
  - 分支命名；
  - commit message 格式；
  - 保护分支；
  - push 策略；
  - PR/MR 流程；
  - merge 策略；
  - hooks/检查。
- 你可以在模板上小改，适配公司/项目。

### 14.2 选项

1. 只生成 commit message + 文件清单，不执行；
2. commit（你确认）；
3. commit + push（你确认，过 policy，不 force、不推保护分支）；
4. 分支 + PR/MR（有 `gh`/`glab` 等 CLI 时）。

### 14.3 冲突

- git 角色只**提出策略**（ours/theirs/manual），不自动合并。
- 你确认后，主 CC 执行。
- 冲突解决记录到 `handoffs/<task>/review.md` 或 `summary.md`。

### 14.4 安全

- 永不 force push。
- 永不推保护分支（main/master/release/*）。
- 推送前展示 diff/文件清单/目标分支。
- 公司有“绝对不能 push”的环境时，只做 commit/生成 patch。

---

## 15. 测试角色（Phase 3 后置，但保留路线）

### 15.1 第一版不做

- Phase 1/2 不实现测试角色；只保留接口和记录。
- 先让 feature/debug 流程稳定，再做测试。

### 15.2 未来范围

- 测试角色根据需求开发测试脚本；
- 模式：
  - **UI**：远程桌面 + pyautogui 模拟点击/输入/滑动；
  - **数据模拟**：构造输入/第三方数据；
  - **通信模拟**：CAN/TCP/RS485/USART；
- 产出：
  - `test-plan.md`（覆盖点/步骤/期望）；
  - `test-script.py` 骨架；
  - `test-run.json`（实际结果/日志/截图/通过失败）；
- 脚本放 `vault/handoffs/<task>/`，不写公司项目；
- 执行由你/主 CC 确认；后期自动 smoke/stress，不承诺全自动正确性验证。

### 15.3 现在要留的接口

- `test-plan.md`、`test-run.json` 模板；
- tester 的 `role.yaml` 占位；
- feature_development 剧本预留 `test` 可选阶段；
- `state.phase` 支持 `test`。

---

## 16. UI / 看板

### 16.1 第一版：本地只读看板

- 独立进程：本地静态 HTML + Python 标准库 HTTP server；
- 读 `events.jsonl` / `state.yaml`；
- 显示：
  - 当前剧本/阶段/角色；
  - 已用时间；
  - token 估算（明确标“估算”）；
  - 产物/交接文件；
  - 待你回答的问题；
  - 复审/测试状态；
  - 最近决策。
- 不控制 CC；UI 崩了不影响流程。

### 16.2 事件模型

见 §9.3。主 CC 在 stage start/end/question/artifact/error 写事件。

### 16.3 后期

- 剧本可视化编辑器（加角色、改顺序、改约束、dry-run、版本/diff）；
- 角色库 UI；
- VS Code 集成（可选）。
- 先做“看得见”，不做“点得动”。

---

## 17. 可靠性与成本

### 17.1 预算

| 层级 | 预算 | 超限 |
|---|---|---|
| 工具 | timeout/retry | 失败 + next_actions |
| 角色 | 问题数/tool calls/文件数/时间 | 停 + 假设/unknown |
| 任务 | 回退轮数/子角色数/总时间 | 停 + 问你 |
| 项目 | token/磁盘 | 提示/清理 |

### 17.2 看门狗

- 最多问题数、tool calls、wall time、回退轮数；
- 检测“无进展”：同一错误 3 次、同一文件改 3 次仍失败 → 停；
- 超限写 checkpoint，emit `budget_exceeded`，停下来问。
- 先靠指令 + aiflow policy；Phase -1 若发现漂移，再加 Claude Code hooks 做硬限制。

### 17.3 模型与 token

- `role.yaml` 的 `model`：strong/default/fast。
- 需求/开发 strong；复审/摘要 fast；其他 default。
- 主 CC 只读状态和报告；复审只读需求+diff+规范+code-notes；开发只读相关代码。
- 小任务用同会话换帽子，不启子 agent。
- Phase -1 测量 token/时间；不承诺精确计数，看板显示估算。

### 17.4 失败模式

- 主 CC 漂移 → state/checkpoint/重启；
- 角色跑偏 → 契约/评估/停止规则；
- 提问拖沓 → 批量/轮数上限；
- 复审振荡 → 失败分类/轮数上限；
- 子 agent 写冲突 → 串行/只读；
- 记忆幻觉 → 结构化 + 你确认；
- token 爆炸 → 预算/小角色/hat switching；
- UI 过度 → 只读看板先。

---

## 18. 无痕 / 安全 / 合规

### 18.1 已有项目

- 分析/开发阶段零写入；
- 角色返回 patch，主 CC 过 policy 后应用；
- 项目目录只出现 patch 的改动；
- `git status` 可查。

### 18.2 新建项目

- `aiflow scaffold` 显式授权；
- dry-run + manifest + rollback；
- 第一次写项目必须你确认。

### 18.3 公司数据

- 默认只存派生规则 + 路径引用；
- `--copy` 显式复制；
- 每条记忆带 `company` / `confidentiality`；
- `company purge` 清理；
- 默认不云同步；
- 导出脱敏。

### 18.4 密钥

- 不读、不打印、不写 profile；
- 不读 CC/CCswitch 配置；
- 不调用任何 LLM API（aiflow 不思考）。

### 18.5 离线

- 核心流程不需要网络；
- RAG 可选；模型可离线挂载；
- 公司禁网时，角色/记忆/执行仍可用（RAG 降级为代码检索）。

### 18.6 公司合规

- 使用前提：公司允许 CC 读取代码/文档；
- 若不允许，本工具不适用；不要绕过公司策略；
- 子对话不把公司代码写入项目；工具侧存储；可清理。

---

## 19. 旧 aiflow 的去留

> **“废弃/归档”≠“从来没用到”或“新蓝图用不上”。** 分五类。

### A. 继续用（底座）

| 项 | 现在 | 新蓝图 | 决策 |
|---|---|---|---|
| MCP 10 执行工具 | 已用 | 继续用 | 保留，按需扩 |
| build/deploy adapters | 已用/部分 mock | 继续用 | 保留 |
| Profile v2 / capability | 已用 | 继续用 | 保留 |
| policy / 无痕 / ledger / 锁 | 已用/有测试 | 更重要（子 agent 副作用） | 保留 + 加强 |
| knowledge/references/cases | 已用 | 扩展为 vault 项目记忆 | 保留 + 迁移 |
| RAG/datasheet | 已用（真实 PDF） | 可选能力 | 保留能力，打包可选 |
| gate 类型 + validate_answer | 已用 | 复审/审批 gate | 保留 |

### B. 保留但重构/降级

| 项 | 现在 | 新蓝图 | 决策 | 说明 |
|---|---|---|---|---|
| workflow engine + YAML | CLI/daemon/tests | 不做 conductor；可做确定性证据链 | 保留为库，停止扩展 | 不删；不再用它编排角色 |
| evidence-chain 节点（collect/retrieve/analyze/locate/summarize） | qt/mcu YAML 使用 | 可作为 debug playbook 的证据子链 | 保留为可选 | 不破坏现有调试能力 |
| apply_patch 节点 + text_patch | 旧 autonomous/tests | developer 需要“应用 patch”能力 | 保留能力，重构为 CLI/tool；节点包装可归档 | 这是安全写入机制，不要删 |
| build_x86/build_cross/deploy/review_diff/review_gate/verify 节点 | 旧 autonomous/测试注册 | 被角色 + 工具替代 | 归档节点包装；保留底层 build/deploy 与 review/verify 概念 | 不是“没用过”，是不在新主路径 |
| token budget | runner 使用；LLM 退役后无 token | 可改造为任务/会话预算（watchdog） | 保留机制，重构语义 | 不要当“只给 LLM 用”删掉 |
| autonomous workflow / daemon | CLI/daemon | 角色编排由 conductor 取代；确定性批处理仍可用 | 保留为可选，停止作为主路径 | 观察 1-2 个项目再决定去留 |
| 旧角色 skill（architect/developer/qa） | opt-in | 转为 vault/roles 契约 | 重构 | 视角有用，契约不足 |
| git_merge workflow | 旧流程/测试 | git 角色 + playbook | 保留为可选/参考 | 冲突处理可复用 |

### C. 归档（不在新主路径，保留历史）

| 项 | 说明 |
|---|---|
| 旧 ROUTE/PROGRESS/RESUME 快照 | 下一对话按本蓝图/STATUS |
| 重复状态数字 | 收敛到 STATUS.md |
| 旧 C/P/W 编号叙事 | 归档，不再当主线 |
| 未用的骨架节点（确认后） | 归档到 archive 分支，不维护 |

### D. 删除（死代码，确认无调用方）

| 项 | 依据 |
|---|---|
| `core/gate.py` 的 `create_gate/submit_gate` 存根 | 真实逻辑在 `runner.submit_gate`；无调用方 |
| `core/skill.py` 的 prompt 加载器 | LLM 退役后只有测试调用；新蓝图用 vault/roles |
| 其他确认无调用方的骨架节点 | 需先跑 grep + 测试 |

### E. 打包策略调整（不是废弃能力）

| 项 | 现在 | 新蓝图 |
|---|---|---|
| RAG 包（1.8G） | `make_bundle` 有模型时默认带 | 默认不带；RAG 作为独立可选包 |
| wheels/离线安装 | 可用 | 保留；本体包小，大包外置 |
| Windows 兼容 | 已验收 | 保留，但不再为假想用户扩 |

**结论**：底座继续用；编排层重构；旧 autonomous 节点归档；死代码删除；大包降级为可选。

---

## 20. 文档重构（让下一对话按蓝图开发）

### 20.1 单一事实源

- 状态数字/平台状态只写一处（`STATUS.md`）。
- 其他文档引用，不重复。
- 加 doc-lint：禁止旧术语/旧数字/旧路线。

### 20.2 新文档结构

```
BLUEPRINT.md            # 本文（L0 候选）
WHAT_IT_IS.md           # 修订：个人项目操作系统
ARCHITECTURE.md         # 修订：Conductor/Roles/Vault/State/Handoff/Substrate
CONDUCTOR.md            # 主 CC 的流程 skill/规则
ROLES.md                # 角色契约/清单/评估
PLAYBOOKS.md            # 剧本清单/状态机/回退
VAULT.md                # 资产库/版本/导出
PROFILES.md             # 保留
EVIDENCE_AND_RAG.md     # 保留
TESTING.md              # 保留
DECISIONS.md            # 新增 ADR：推翻/保留旧决定
STATUS.md               # 单一状态
```

**归档**：`ROUTE.md`（W0-W6）、`PROGRESS.md`、旧 `RESUME` 快照、C1-C6 路线、旧 P/W 编号。

### 20.3 下一对话入口

- `CLAUDE.md` 第一段改为“先读 BLUEPRINT.md，再读 ARCHITECTURE.md/ROLES.md/PLAYBOOKS.md”。
- 旧 P/W/C 编号不再是主线。
- 每个新功能必须引用“服务哪个阶段/角色/剧本”。

### 20.4 时机

- Phase -1 后、Phase 0 期间做文档重构；不要在验证前大改。
- 先冻结旧路线，再建新文档；避免两套叙事并行。

---

## 21. 路线图

> 全职投入，但每个阶段必须用真实项目验收；不验收不进入下一阶段。

### Phase -1：可行性验证（3-5 天）

- 环境：VS Code 扩展优先；记录 CLI 差异。
- 场地：`test_camera_qt` 副本 + 临时小项目 + 可选真实小任务。
- 验证 8 项、Go/No-Go、输出 `FEASIBILITY.md`。
- 不改 aiflow 核心；不改公司项目。

**Go 条件**：至少 6/8 通过；“零写入”“state 恢复”“patch+diff”必须通过。

### Phase 0：纸面协议（第 1 周）

- `vault/` 结构、`role.yaml`/`state.yaml`/`handoffs` 模板、5 条 playbook 草案。
- 4 个角色契约 + 5 个评估场景。
- 在 `test_camera_qt` 副本上纸面走“项目分析 → 需求 → 开发 → 复审”。
- 记录卡点。

**验收**：你能用模板说清“下一步谁做什么、交什么文件”。

### Phase 1：行走骨架（第 2-4 周）

- `aiflow state/handoff/role/playbook/apply-patch` CLI。
- conductor skill 初版。
- 4 个角色落地；`project_onboarding_docs` + `feature_development` 两条剧本可执行。
- 一个真实小功能：需求 → 开发 → build/run → 复审 → git。
- 记录：问题数、token 估算、时间、复审 findings。

**验收**：项目目录零写入（除 patch gate）；交接齐全；主 CC 可从 state 恢复。

### Phase 2：质量与观测（第 5-8 周）

- 复审回退分类 + 上限。
- 记忆结构化 + 锚点 + 你确认。
- `events.jsonl` + 只读看板。
- 第二个项目（不同领域）验证可移植。
- 角色评估集跑通。

**验收**：两个项目复用角色/剧本；重复提问下降；复审能抓到真实问题。

### Phase 3：能力扩展（第 9-12 周）

- `project-analyst` 文档批量分析 + teach-back。
- `architect` + `scaffold`（新项目，显式授权）。
- `tester` 测试计划/脚本（执行需确认；先 UI 或通信一种）。
- Git 模板化 + 冲突策略 + PR（有 CLI 时）。
- `export/import`。
- 看门狗预算/停止规则。
- 文档重构/归档。

**验收**：新项目 onboarding 用一条 playbook；测试/架构按需可用；文档单一事实源。

### Phase 4：后期优化（按需）

- 剧本可视化编辑器；
- 角色库 UI；
- 全自动 UI 测试（仅 smoke/stress）；
- 内嵌运行时（仅真实触发）；
- 多 agent 并行（仅只读/有界）。

---

## 22. 风险与反模式

| 风险 | 症状 | 对策 |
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
| AI 替你做决定 | 你说不清为什么 | 决定归属规则（§22.1） |

### 22.1 决定归属规则（最重要）

每个重大改动，必须有一段**用你自己的话写的**理由：

- 我要解决什么问题？
- 它服务哪个阶段/角色/剧本？
- 什么证据说明它现在需要？
- 什么情况下我会撤回它？

AI 可以起草，但你必须改写/批准。记录在 `DECISIONS.md`，带日期和复评条件。

这是防止蓝图再次被 AI 带偏的唯一可靠机制。

---

## 23. 结论

**你要的不是“更复杂的 aiflow”，而是一个“以你的思维为中心、有记忆、有角色、有交接、有状态、能带走”的个人项目操作系统。**

**最终架构**：

> **主 CC（Conductor）+ 角色子对话 + Vault + State + Handoff + aiflow 执行层 + 可选看板。**

**最关键的 8 条判断**：

1. 主 CC 是 conductor，不是状态源；状态在 `state.yaml`/`handoffs/`。
2. 角色是契约，不是 prompt；角色子对话是工人，不是自治 agent。
3. 开发默认 patch-based；主 CC 应用；复审看权威 diff；build/run 通过才复审。
4. 记忆以决策为中心；摘要+详情+锚点；主 CC 汇总，你确认。
5. 剧本是建议，不是执行器；路线可协商、可中途改。
6. aiflow 是手，不是大脑；执行/证据/存储/校验，不做编排。
7. 本体包小，资产在 `vault/`；大包外置；`vault/` git-ignored + 单独备份。
8. 先 Phase -1 验证机制，再正式开发；不验证就是空想。

**下一步**：Phase -1，不是写正式代码。用 `test_camera_qt` 副本 + 临时小项目，验证主 CC 能否开角色子对话、角色能否读记忆/提问/产出、主 CC 能否应用 patch/生成 diff、state 能否恢复、看板能否工作。Go/No-Go 通过后，再进入 Phase 0。

---

_记录完成：2026-11-27（v4 最终蓝图）｜本文未改代码与现有 L0/L1；旧文档仅作现状证据。_