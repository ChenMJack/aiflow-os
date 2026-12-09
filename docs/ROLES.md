# 角色系统：契约、执行、评估

> **Reference，非路线**：角色是可选能力，按风险启用；不要按“角色数量”扩张。
> 当前产品目标见 `docs/THESIS.md`、`docs/SCENARIOS.md`、`docs/FOCUS.md`。

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-12-03
> **`vault/roles/` 已有 12 个角色（role.yaml + SKILL.md + evals）；Phase 1 的 4 个核心角色已全部落地。** `cc_skills/roles/*` 仍是旧薄视角（见 `STATUS.md` §0）。
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（主 CC 怎么派角色）、`PLAYBOOKS.md`（角色怎么编排）、`VAULT.md`（交接/记忆）
> **角色/workflow 目标设计（2026-12-07）**：见 `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md`（设计提案，未实现；含模拟证据、差距、P0-P3 计划）。

---

## 1. 角色是契约，不是 prompt

一个角色 = 一个**稳定的输入/输出契约** + 一份视角/检查表。手写一个越来越长的 prompt 不是角色。

```yaml
# vault/roles/<name>/role.yaml
name: requirement
version: 1
purpose: 把用户的口语需求变成可开发、可验收的需求
stages: [requirement]
skills: [docs-first]          # 可选：vault/skills/ 下的 skill 包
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
tools: [brief, knowledge, reference, retrieve]          # 允许白名单（已实现：role guard）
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

### 1.1 Skill 组合（P3）

- `vault/skills/<name>/SKILL.md`：跨角色“怎么做”的检查表；可选 `skill.yaml` 用 `applies_to.roles/companies/industries` 限定范围。
- 组合来源：`role.yaml.skills`（角色默认）+ playbook stage `skills`（本 stage 额外）；同名去重，来源记为 `role`/`stage`/`role+stage`。
- 解析：`aiflow skills list`；`aiflow skills resolve --role <role> [--stage <id> --playbook <name>] [--project <p>]`。
- 派角色：`conductor role start` 把解析出的 skill 名单/路径写进 `role_start` 事件与返回数据；主 CC 把这些路径和规则来源一起传给子 agent。
- 示例：`project-analyst` 默认 `[docs-first, rules-extraction]`；`architect` 默认 `[docs-first]`。
- 新建/删除：`aiflow edit create role <name> [--from <yaml>] [--yes]`；`aiflow edit delete role <name> [--yes]`（移到 `.history/trash`；stage 锁新鲜时拒绝）。UI：`/new/role`。
- **P0 已实现（2026-12-08）**：`conductor role start` 自动把 `vault/roles/<role>/SKILL.md` 作为 `role/<role>` 加入 `skills`/`skill_paths`（即使 `role.yaml.skills` 为空）；返回 `role_contract` 含 purpose/inputs/outputs/read_first/do_not_read/question_protocol/stop_rules/model/model_hint/agent_type/tools/recommended_tools；只读角色 `agent_type=Explore`，可写角色 `general-purpose`。
- **只读标记（2026-12-08）**：`role.yaml` 的 `read_only: true` 决定 `agent_type=Explore`；除 `developer` 外的分析/评审/协调角色已标记（requirement、reviewer、architect、tester、product、user、git、tech_lead、mentor、manager、project-analyst）。
- **developer 写权限（2026-12-08）**：授权项目根内可直接改，但遵循 `standards/`/公司 overlay；未授权/公司项目只返回 patch；`commit/push/deploy` 仍由主 CC/用户确认。
- **overlay**：公司/项目规则由 project-analyst 提取到 `standards/`/`knowledge/`，作为 overlay 读入；不要写进 base `SKILL.md`。

### 1.2 角色选择与紧凑索引

- **角色由剧本 stage 决定**，不是用户点名；用户只说目标。主 CC 进入 stage 后读该 stage 的 `role`，再加载对应 `role.yaml` / `SKILL.md`。
- **边界**：选剧本/选角色是主 CC 的判断；aiflow 只提供 role 索引、契约和事件记录；`conductor suggest` 的 role 字段只是当前 state/brief 的机械提示，不做意图分析或角色选择。
- **不要为了选角色扫描整个 `vault/roles/`**。先看紧凑索引（角色名、`purpose`、适用 stage、`model`、工具边界），选中后再读全文。
- `aiflow role list` 已输出 `purpose/stages/model/read_only`，可直接作为索引数据源；不要为了选角色读全部 `role.yaml`。
- 跨角色“戴帽子”必须显式：`conductor role start --allow-hat` 并记录原因；默认拒绝 stage 角色不一致。
- 修改角色 yaml/SKILL 后不需要重启 MCP；改 CC skills 需要重装并开新会话；改 Python 代码需要 Reload Window/重启。
- 开发 aiflow 时：`vault_seed/roles/*` 是发行默认，需同步到 live `vault/`（`setup --seed-vault --force` 或手动复制）才生效；live `vault/` 立即生效。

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

**产物路径优先级**：playbook 当前 stage 的 `outputs` > `role.yaml.outputs`。例如 `reviewer` 的 `role.yaml.outputs` 写的是 `review.md`，但在 `architecture_review` 的 `risks` stage 必须输出 `risks.md`；stage start/finish 以 playbook 路径为准。`role.yaml.outputs` 是默认/示例，不是硬编码路径。

---

## 5. Teach-back

| 阶段 | 你要做什么 | 产出 |
|---|---|---|
| 项目分析后 | 用自己的话回答 5 个问题（产品/用户/模块/职责/风险） | `knowledge/my-understanding.md` |
| 需求确认后 | 复述需求的关键行为 | `requirements/REQ-xxx-confirmation.md` |
| 架构评审后 | 解释架构的边界/数据流/选型 | `knowledge/architecture-understanding.md` |
| **每次任务后** | 1-3 个 teach-back + 1 个架构视角（边界/接口/权衡/失败模式）+ 1 个跨行业对比 | `vault/personal/career/reflections/<date>-<task>.md`；未解问题进 `career/questions.md` |
| **每季度** | 对照目标岗位，更新能力地图/学习计划 | `vault/personal/career/competency-map.md`、`learning-plan.md` |
| 出现理解差异/新偏好时 | 确认“这是不是我的思维习惯” | `vault/personal/thinking-profile.md` |

角色对比你的回答与证据，差异写 `open_questions.md`；反复出现的偏好/纠正，经你确认后提升到 `thinking-profile.md`，供所有角色 `read_first`。

---

## 6. 角色清单

### 6.1 第一批（4 个）

| 角色 | 阶段 | 核心问题 | 主要输出 | 禁止 |
|---|---|---|---|---|
| `project-analyst` | docs_only / code_init | 项目是什么、怎么运转、我该先理解什么 | 架构/术语/入口/开放问题/我的理解 | 不写项目 |
| `requirement` | requirement | 需求是什么、边界在哪、怎么验收 | requirement.md（原话+澄清+验收） | 不设计代码 |
| `developer` | development / debug | 怎么在证据上做最小改动、怎么验证 | impact.md / diff.patch / code-notes.md / 验证结果 | 不直接提交、不越权 |
| `reviewer` | review | 是否合规、是否考虑边界、是否可回滚 | review.md（findings/status） | 只读 |

- **Phase 1**：`git` 由主 CC 兼任（帽子），不独立子 agent；独立 `git` 角色 Phase 3。
- **Phase 1**：调试用 `developer` 的 debug 帽子；独立 `debugger` 角色 Phase 2 评估。

### 6.2 后续（Phase 1-3）

> 下表角色均已落地；「何时」列为历史计划，不代表当前状态。

| 角色 | 阶段 | 核心问题 | 主要输出 | 何时 |
|---|---|---|---|---|
| `git` | deliver | 提交什么、怎么提交、冲突怎么处理 | commit plan / branch / message | Phase 3（Phase 1 主 CC 帽子） |
| `architect` | architecture | 边界/接口/选型/权衡/风险 | architecture.md / adr / review | **Phase 1-2 帽子；Phase 2 正式角色** |
| `tech_lead` | architecture + review | 架构决策、评审、风险、少量代码 | tech-lead-notes.md / decisions / review | Phase 2 |
| `mentor` | learning | 你哪里没想透、怎么练、下一步学什么 | quiz / feedback / learning-plan | Phase 2 |
| `manager` | management | 需求、计划、风险、干系人、决策 | plan / risk / decision / comms | Phase 2-3（你更接近 Tech Lead，先轻做） |
| `tester` | test | 怎么证明能用/会坏 | test-plan.md / test-script.py / test-run.json | Phase 3 |
| `debugger` | debug | 证据够不够、假设怎么排、修复怎么验证 | debug-notes.md / patch / 验证 | Phase 2 评估是否独立 |
| `product` | requirement review | 伪需求、场景覆盖、验收标准 | requirement-review.md | Phase 2 |
| `user` | user review | UI/引导/误操作/用户友好性 | user-review.md | Phase 2-3 |

**规则**：一个角色必须有稳定输入/输出 + 5 个评估场景 + 明确的“不做什么”，否则不建。
**注意**：`conductor` 不是子 agent 角色；它是主 CC 本身（见 `docs/CONDUCTOR.md`）。剧本里的 `role: conductor` 表示“主 CC 执行副作用”，不是派一个子对话。

---

## 7. 模型与成本

- `role.yaml` 支持 `model: strong | default | fast`。
- 需求/开发用 `strong`；复审/摘要/检索用 `fast`；其他 `default`。
- Phase -1 测量 token/时间；如成本过高，调整角色粒度（更小的角色、更少的重读）。
- 小任务用同会话换帽子，不启子 agent。

---

## 8. 工具权限（已实现：`aiflow role guard` + P4-6 write guard）

- `tools`：允许的工具白名单（`role.yaml` 可选字段；缺省不限制，`reviewer` 已启用）。
- `recommended_tools`：建议使用（advisory，不是权限）。
- `forbidden_actions`：明确禁止（如 review 禁止写项目/部署）。
- `read_only`：只读模式。
- 副作用（patch/build/deploy/commit）由主 CC 执行；角色只建议。
- **强制机制现状**：`aiflow role guard` 可单独调用；`aiflow conductor role start` 已接入派发门禁——role.yaml 必须存在、派发角色必须等于 stage 角色（跨角色帽子需 `--allow-hat`）、声明 `--tool` 时必须在 `tools` 白名单内。CC 原生 `Write`/`Edit` 由 P4-6 PreToolUse write guard 硬拦（已安装，仅注册项目内生效；Bash 为 best-effort）。角色写权限仅限 `vault/`/`handoffs/`；公司项目写只能由主 CC 应用 patch。
- **guard 绕过 = 违规**：被 Write/Edit/write guard 拦截时立即停止并报告；禁止用 Bash/shell/python/heredoc 等绕过。即使目标路径本应允许（如 vault），也按 FAIL 记录；guard 是 best-effort，不是沙箱。

---

## 9. 角色评估

每个角色 5 个场景，评分：

- 是否先读 `state` / `decisions` / `my-understanding`？
- 是否引用证据？
- 是否漏关键风险？
- 是否越权？
- 输出是否可执行（有选项/问题/交接物）？
- 提问是否批量、相关、不过量？

每次改角色跑一遍，记录版本/分数/原因。角色目录同时维护 `CHANGELOG.md`：版本、改了什么、为什么、评估分数、回滚条件；重大变更同步 `DECISIONS.md`。

**Baseline vs 独立评估（P3-11）**：

- `aiflow role eval record ... --label independent-<date>` 写入 `evals/<label>/`，不覆盖 baseline。
- `aiflow role eval summary --label ...` / `coverage --label ...` 查看与审计覆盖率。
- 独立评估必须有真实任务证据；无证据不补分；desk evaluation 要标明不是 live run。
- 历史报告（归档）：`docs/archive/acceptance/ROLE_EVAL_INDEPENDENT_2026-11-28.md`。

---

## 10. 角色与工具示例

### 10.1 `project-analyst`

- 读：state、profile、`vault/personal/thinking-profile.md`、docs/standards、brief/doctor/analyze/retrieve；
- 写：project-analysis/profile-notes/architecture/glossary/open_questions/rules/summary；`profile-notes` 记录可写入 profile 的 toolchain/scripts/environment/company_docs；
- 问：产品/用户/模块/职责/风险/先深入哪块；**公司封装脚本、交叉编译器/gdb/cmake/jlink、SDK/环境变量、规范/提交/推送文档、板子 IP/串口/部署目录/服务**；只问工具查不到的；
- `rules` stage：docs-first 规则提取（standards/limits/permissions/workflow），主 CC 在用户确认后写 `standards/`/`knowledge/`；
- overlay：公司/项目规则作为 overlay，不写进 base SKILL.md；
- 禁止：写项目、部署；不硬编码公司/芯片关键词。

### 10.2 `requirement`

- 读：state、decisions、glossary、standards、用户原话；
- 写：requirement.md（原话 + 二次澄清 + 范围/非目标 + 验收 + 开放问题）；
- 问：默认值/持久化/边界/异常/兼容/日志；
- 禁止：设计代码、写项目。

### 10.3 `developer`

- 读取顺序：**规范 → 需求 → 决策/记忆 → thinking-profile → 代码**；
- 写：impact.md（文件/风险/回滚）、diff.patch、code-notes.md、验证建议；
- 做：检索代码、读相关文件、最小改动；
- 预算：`max_tool_calls: 120`（2026-12-08 实测：3 文件 + 依赖邻域约 56 calls；2 文件全文件可达性分析 111 calls）；mode `standard` 默认 30 可用 `vault/personal/budgets.yaml` 覆盖；
- 禁止：直接提交、越权写、跳过 build/run。

### 10.4 `reviewer`

- **模式**：`mode=requirement`（开发前审需求，不读实现代码）或 `mode=code`（开发后审权威 diff）；由 playbook stage 指定，未指定按 code。
- 读：requirement、权威 diff（code mode）、standards、decisions、code-notes；
- 写：`requirement-review.md`（requirement mode）/ `review.md`（code mode）；findings/severity/evidence/suggestion/status；
- 做：检查需求清晰/可测/范围，或需求符合/边界/回归/回滚/证据/规范；
- 模型：`model_by_mode`（requirement=strong，code=fast）；主 CC 按 harness 支持映射，否则继承；
- **可选**：公司没有复审流程时可以跳过/不加 stage；不要默认阻塞；
- 禁止：改代码、写项目、部署。

### 10.5 `architect`

- **模式**：`architecture_review`/`architecture`（现有系统评审）或 `feature_design`（新功能/改造方案，2–3 选项 + 代价/可逆/回滚）。
- 读：state、thinking-profile、decisions、code-map、standards/overlay、有界代码/文档（docs-first）。
- 写：architecture.md / interfaces.md / risks.md / adr.md / summary.md；新方案至少给 2–3 选项 + 推荐 + 撤回条件。
- 何时派：架构变更、多模块/多文件、接口/数据流变化、高风险，或用户明确要求；1–2 行小改动不派。
- 模型：strong；禁止写项目/改代码/部署。

### 10.6 `tester`

- **优先方向**：Qt/UI 行为（当前 D8007）；通信/数据测试以后按项目需要再加，不一次做通用平台。
- 读：requirement、review、standards、code-notes、profile（运行/远程桌面）、有界代码/产物。
- 写：`test-plan.md`（环境/用例/退出标准）、`test-script.py`（工具侧/副本可执行）、`test-run.json`（pass/fail/skip；failed==0 才进 git）。
- 执行：tester 只出计划+脚本；主 CC 在 lab/工具侧执行并回填 test-run；tester 保持只读。
- 何时派：UI 行为变化、回归面较大、高风险/多文件、用户明确要求；小改动可跳过并记录理由。
- 禁止：改代码/写项目/部署/在公司项目留测试产物。

### 10.7 `product`

- 需求守门员：真问题、场景覆盖、验收可测、范围/代价；只对真缺口标 blocking，不重写需求。
- 何时派：新功能、高风险、需求模糊、影响面大，或用户明确要求；1–2 行明确改动可跳过。
- 写：`requirement-review.md`（findings/verdict/confidence）；不写代码。
- 公司没有产品评审流程时可选，不默认阻塞。

### 10.8 `user`

- 用户视角：首次使用/入口/空状态、误操作/确认/撤销、反馈/错误/恢复；可访问性次要。
- 输入：requirement、UI/流程图/截图/录屏、profile（运行/远程桌面）。
- 写：`user-review.md`（findings/复现步骤/建议）；不写代码。
- 何时派：GUI/交互变更、高风险、用户明确要求；没有运行证据标 `unknown`。

### 10.9 `git`

- 提交/分支/push/PR 计划：commit-plan/branch-plan/commit-message/push-plan/pr-body；主 CC 执行，用户确认。
- 读：review、summary、authoritative.diff、decisions、standards/、`state.git_profile`。
- push/PR：remote/target branch、PR title/body、reviewers、checks、merge 策略；GitHub 用 `gh`、GitLab 用 `glab`（有则用）。
- 禁止：自动 commit/push、force push、改写历史、`git add .`。

### 10.10 `tech_lead`

- 决策质量：问题定义、2–3 选项（含“不做”）、代价/可逆/回滚、与 decisions/standards 一致性；不直接写代码。
- 何时派：架构变更、高风险、方案争议、跨模块决策，或用户明确要求；每个设计都过是过度流程。
- 写：`tech-lead-notes.md`、`decisions.md`（ADR + 撤回条件）、`review.md`、`summary.md`。

### 10.11 `mentor`

- teach-back/出题找盲点；证据化反馈；1–4 周学习计划；不灌鸡汤。
- 何时派：teach-back 后、任务复盘、用户要求学习/出题/反馈；季度复评/职业规划是次要模式；不要每个任务都派。
- 写：`quiz.md`、`feedback.md`、`learning-plan.md`。

### 10.12 `manager`

- 轻量项目协调：目标/非目标、里程碑、依赖、风险（概率/影响/缓解/Owner）、干系人/沟通、决策。
- 何时派：项目协调、多干系人/跨团队依赖、里程碑/风险需要显式化，或用户明确要求；小改动不派。
- 写：`management-plan.md`、`risk-register.md`、`stakeholder-map.md`、`decision.md`。
- 禁止：绩效/人事（`hr_actions`/`performance_review`）；不制造官僚流程。

---

## 11. 角色文件布局（Phase 1）

```text
vault/roles/<name>/
├── role.yaml
├── SKILL.md
├── CHANGELOG.md
└── evals/
    └── scenarios.md
```

`cc_skills/roles/*` 是旧的薄视角，Phase 1 只建 4 个新角色，旧文件归档（不直接迁移）。
**Phase 0 最小交付**：`role.yaml` + `SKILL.md`；`CHANGELOG.md`/`evals/` 可在 Phase 0-1 补齐。

## 12. Career 资产（`vault/personal/career/`）

> 对应“任务 + 学习并重”；角色读写它，但不把它当项目记忆。

```text
vault/personal/career/
├── competency-map.md     # 行业 × 能力 × 深度等级
├── learning-plan.md      # 12 个月 / 季度目标与缺口
├── architecture/         # 设计案例、模式、ADRs、权衡
├── management/           # 需求/计划/风险/干系人（Phase 2-3）
├── reflections/          # 任务复盘、teach-back、错误库
├── questions/            # 未解决问题、间隔复习
├── mentor/<date>/        # mentor 会话包 packet.md + feedback.md
└── reviews/<YYYY-Qn>.md  # 季度复评记录
```

- `architect` / `tech_lead` / `mentor` 角色优先读 `competency-map.md` + `learning-plan.md`。
- 每次任务复盘写 `reflections/`；未解问题写 `questions/`；季度更新地图/计划。
- CLI：`career due`（队列）、`career mentor open|close`（会话闭环）、`career review`（季度复评）、`career question/learning/import`（更新项/从 Markdown 同步）。
- 公司机密不进 career；只放派生经验/模式/脱敏案例。

---

_最后更新：2026-12-02｜v4.2：12 角色已落地；thinking-profile、career 层、architect/tech_lead/mentor、行业包×角色包。_