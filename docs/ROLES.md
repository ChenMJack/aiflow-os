# 角色系统：契约、执行、评估

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-11-27
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（主 CC 怎么派角色）、`PLAYBOOKS.md`（角色怎么编排）、`VAULT.md`（交接/记忆）

---

## 1. 角色是契约，不是 prompt

一个角色 = 一个**稳定的输入/输出契约** + 一份视角/检查表。手写一个越来越长的 prompt 不是角色。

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

`SKILL.md` 放视角、检查表、提问方式、输出模板；`role.yaml` 放机器可校验的契约。

---

## 2. 执行方式

| 方式 | 上下文 | 成本 | 适用 |
|---|---|---|---|
| **A. 主 CC 自己戴帽子** | 共享 | 低 | 小任务、快速分析 |
| **B. 角色子对话/子 agent** | 只带交接文件 | 中 | 需求、开发、复审、测试 |
| **C. 主 CC 代执行副作用** | — | 低 | patch 应用、build/deploy/commit |
| **D. 人** | — | — | 决策、确认、物理事实 |

**规则**：默认 B；小任务 A；副作用 C；关键决定 D。不做自治蜂群。

---

## 3. 提问协议

- 角色一次返回一组问题：`id / question / context / options / default / blocking`。
- 主 CC 一次性问用户。
- 答案写回，主 CC 发回/重开角色。
- 最多 3 轮；之后角色必须带假设继续，或标 `unknown`。
- **兜底**：子 agent 返回问题后不能继续时，主 CC 重开角色，带“原任务 + Q&A + 已产出文件”；最多 2-3 轮。
- 禁止问记忆里已有的背景问题。
- 问题必须与当前任务相关；阻塞性问题优先。

---

## 4. 输出契约

每个角色必须输出：

1. **已验证（证据）**：引用 `evidence_id` / 文件 / 日志。
2. **推断（置信度）**：verified / inferred / unknown。
3. **假设**：这次分析依赖哪些前提。
4. **2-3 个选项与代价**（适用时）。
5. **待确认问题**（没有则写“无”）。
6. **交接物**：下一角色读什么。

**禁止**：只给结论、只给总结、不给证据、不给选项。

---

## 5. Teach-back

| 阶段 | 你要做什么 | 产出 |
|---|---|---|
| 项目分析后 | 用自己的话回答 5 个问题（产品/用户/模块/职责/风险） | `knowledge/my-understanding.md` |
| 需求确认后 | 复述需求的关键行为 | `requirements/REQ-xxx-confirmation.md` |
| 架构评审后 | 解释架构的边界/数据流/选型 | `knowledge/architecture-understanding.md` |

角色对比你的回答与证据，差异写 `open_questions.md`。

---

## 6. 角色清单

### 6.1 第一批（4 个）

| 角色 | 阶段 | 核心问题 | 主要输出 | 禁止 |
|---|---|---|---|---|
| `project-analyst` | docs_only / code_init | 项目是什么、怎么运转、我该先理解什么 | 架构/术语/入口/开放问题/我的理解 | 不写项目 |
| `requirement` | requirement | 需求是什么、边界在哪、怎么验收 | requirement.md（原话+澄清+验收） | 不设计代码 |
| `developer` | development / debug | 怎么在证据上做最小改动、怎么验证 | impact.md / diff.patch / code-notes.md / 验证结果 | 不直接提交、不越权 |
| `reviewer` | review | 是否合规、是否考虑边界、是否可回滚 | review.md（findings/status） | 只读 |

`git` 可由主 CC 兼任，或作为第 5 个角色。

### 6.2 后续（Phase 3）

| 角色 | 阶段 | 核心问题 | 主要输出 |
|---|---|---|---|
| `git` | deliver | 提交什么、怎么提交、冲突怎么处理 | commit plan / branch / message |
| `architect` | architecture | 新项目怎么分层、选型、落地 | architecture.md / dir plan / doc plan |
| `tester` | test | 怎么证明能用/会坏 | test-plan.md / test-script.py / test-run.json |
| `product` / `user` | requirement/review | 需求真伪、场景、UX | 评审意见/问题清单 |

**规则**：一个角色必须有稳定输入/输出 + 5 个评估场景 + 明确的“不做什么”，否则不建。
**注意**：`conductor` 不是子 agent 角色；它是主 CC 本身（见 `docs/CONDUCTOR.md`）。剧本里的 `role: conductor` 表示“主 CC 执行副作用”，不是派一个子对话。

---

## 7. 模型与成本

- `role.yaml` 支持 `model: strong | default | fast`。
- 需求/开发用 `strong`；复审/摘要/检索用 `fast`；其他 `default`。
- Phase -1 测量 token/时间；如成本过高，调整角色粒度（更小的角色、更少的重读）。
- 小任务用同会话换帽子，不启子 agent。

---

## 8. 工具权限

- `recommended_tools`：建议使用；
- `forbidden_actions`：明确禁止（如 review 禁止写项目/部署）；
- `read_only`：只读模式；
- 副作用（patch/build/deploy/commit）由主 CC 执行；角色只建议；
- 默认是建议，不是硬限制；硬边界由 aiflow policy 保证。

---

## 9. 角色评估

每个角色 5 个场景，评分：

- 是否先读 `state` / `decisions` / `my-understanding`？
- 是否引用证据？
- 是否漏关键风险？
- 是否越权？
- 输出是否可执行（有选项/问题/交接物）？
- 提问是否批量、相关、不过量？

每次改角色跑一遍，记录版本/分数/原因。

---

## 10. 角色与工具示例

### 10.1 `project-analyst`

- 读：state、docs、brief/analyze/retrieve；
- 写：architecture/glossary/open_questions/my-understanding/summary；
- 问：产品/用户/模块/职责/风险/先深入哪块；
- 禁止：写项目、部署。

### 10.2 `requirement`

- 读：state、decisions、glossary、standards、用户原话；
- 写：requirement.md（原话 + 二次澄清 + 范围/非目标 + 验收 + 开放问题）；
- 问：默认值/持久化/边界/异常/兼容/日志；
- 禁止：设计代码、写项目。

### 10.3 `developer`

- 读取顺序：**规范 → 需求 → 决策/记忆 → 代码**；
- 写：impact.md（文件/风险/回滚）、diff.patch、code-notes.md、验证建议；
- 做：检索代码、读相关文件、最小改动；
- 禁止：直接提交、越权写、跳过 build/run。

### 10.4 `reviewer`

- 读：requirement、权威 diff、standards、decisions、code-notes；
- 写：review.md（findings/severity/evidence/suggestion/status）；
- 做：检查需求符合、边界/异常、并发/资源、回滚、测试覆盖、规范；
- 禁止：改代码、写项目、部署。

---

## 11. 角色文件布局（Phase 1）

```text
vault/roles/<name>/
├── role.yaml
├── SKILL.md
└── evals/
    └── scenarios.md
```

`cc_skills/roles/*` 是旧的薄视角，Phase 1 迁移后归档。

---

_最后更新：2026-11-27｜v4 文档地基重构。_