# 剧本（Playbooks）：建议的流程，不是执行器

> **Reference，非路线**：基础 3 模式见 `docs/SCENARIOS.md`；playbook 是可选检查清单，
> 不按“剧本数量”扩张。当前目标见 `docs/FOCUS.md`。

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-12-03
> **`vault/playbooks/` 已有 9 条剧本（均通过 validate）；第一批 5 条 + `architecture_review` + `feature_development_reviewed` + `small_change` + `quick_change` 均已落地。**
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（主 CC 怎么执行）、`ROLES.md`（角色契约）、`VAULT.md`（state/handoff）
> **角色/复审顺序目标设计（2026-12-07）**：见 `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md`；reviewer 支持 `mode=requirement|code`，playbook 可选加 `requirement_review` stage（2026-12-08 已支持角色/mode；默认仍用 `feature_development`）。

---

## 1. 原则

- 剧本是**声明式**的：阶段、推荐角色、产物、转移条件。
- 主 CC 读取并建议；**aiflow 只校验/渲染，不调度节点**。
- 用户可以选、改、加/减阶段、中途换路线。
- 前期默认 5 条；后期再加动态/可视化/模块化。
- 不做通用 workflow DSL/执行器；旧 YAML 引擎只保留为确定性证据链库。

---

## 2. 第一批 5 条 + 后续 2 条

| 剧本 | 用途 | 主要阶段 | 状态 |
|---|---|---|---|
| `project_onboarding_docs` | 只有文档 | 文档清点 → 产品/架构分析 → rules → 术语 → teach-back → 记忆 | ✅ 已落地 |
| `existing_code_onboarding` | 有代码无需求 | brief/doctor → 代码结构/栈/入口 → rules → profile → 记忆 → teach-back | ✅ 已落地 |
| `feature_development` | 日常开发 | 需求 → 开发 → build/run → 复审 → git → 记忆 | ✅ 已落地 |
| `small_change` | 小改动（带需求/验证） | 需求 → 开发 → 验证（3 stage） | ✅ 已落地；多轮延续可用 `conductor start --reuse-requirement-from <上一轮task>` 复制已批准需求并跳过 requirement |
| `quick_change` | 单 stage 快速改动 | 主 CC 直接做，只留 `change-notes.md`；完成用 `stage finish --status done`（无复审） | ✅ 已落地（`conductor start --quick`；跳过 brief/doctor/analyze/UI） |
| `debug_crash` | 排错 | 澄清 → 证据 → 假设 → 修复 → build/flash → 验证 → 复审 → case | ✅ 已落地 |
| `new_project_architecture` | 从零新项目 | 产品 → 架构 → 选型 → scaffold → 文档/git | ✅ 已落地 |
| `architecture_review` | 现有系统架构评审 | 读代码/文档 → 架构图/边界/接口/权衡/风险/选项 | ✅ 已落地 |
| `feature_development_reviewed` | 日常开发 + 可选需求/用户评审 | 需求 → 产品评审 → 开发 → build/run → 复审 → 用户评审 → git → 记忆 | ✅ 已落地 |
| `career_learning` | 职业进阶 | 能力地图/学习计划/复盘/出题/设计评审模拟 | Career CLI 已落地；无独立剧本文件 |

> **Phase 0 纸面 5 条** = ADR-052 第一批五条：`project_onboarding_docs` / `existing_code_onboarding` / `feature_development` / `debug_crash` / `new_project_architecture`。`architecture_review` / `feature_development_reviewed` / `small_change` / `quick_change` 是后续追加的 4 条，vault 内共 9 个 playbook 文件。
> **`career_learning`** 由 Career CLI（`career due/mentor/review`）承载，目前没有独立 `playbook.yaml`；见 §11.6。
> **主闭环**：`existing_code_onboarding` + `feature_development` 是 Phase 1 的两条主路径；其余按真实项目触发。

**模式 → 默认剧本（Target）**：

| mode | 默认剧本 | 阶段 |
|---|---|---|
| `lite` | 无固定剧本（tool-first；必要时临时组合） | Phase 1 |
| `standard` | `existing_code_onboarding` / `feature_development` | Phase 1 |
| `field` | `debug_crash`（+ `collect`/`serial`/`debug`/`logs`） | Phase 1-2（先用 developer debug 帽子） |
| `architecture` | `architecture_review`；从零新项目再走 `new_project_architecture` | Phase 1-2（review）/ Phase 3（new project） |
| `compliance` | `standard` + 合规策略（无云/无复制/审计/export/purge） | Phase 2-3 |
| `consulting` | `existing_code_onboarding` + `feature_development` + export/purge | Phase 2-3 |
| `personal` | 全量（可按需组合） | Phase 1-2 |

后期：`review_only`、`test_campaign`、`user_review`。

### 2.1 用户怎么说 → 选哪个剧本（自然语言优先）

> 用户**不需要**说“用 aiflow 的 conductor start --intent change”。主 CC 从目标/现象判断路线，最多问一句澄清，然后加载选中的剧本。
> **边界**：选哪个剧本是主 CC 的判断；aiflow 只提供索引和状态，不做关键词/意图分类。`conductor suggest` 只根据 state/brief 输出机械的下一步（可含当前状态对应的 playbook/role 字段），不读用户原话；它不是基于自然语言的推荐，最终路线仍由主 CC 决定。

| 用户说法 | 首选剧本 | 备注 |
|---|---|---|
| “帮我接管这个项目 / 先看看这个代码” | `existing_code_onboarding` | 有代码无需求 |
| “公司只给了文档，先帮我建立产品理解” | `project_onboarding_docs` | 文档为主 |
| “加个功能 / 改造这里 / 按这个需求做” | `feature_development` | 需要需求确认 |
| “这里有个 bug / 崩溃 / 串口没输出 / 服务起不来” | `debug_crash` | 先证据，后假设 |
| “评估一下现有架构 / 设计一个方案” | `architecture_review` | 只读评审 |
| “从零做一个新项目 / 选型” | `new_project_architecture` | 新产品 |
| 需求/用户评审也要走 | `feature_development_reviewed` | 可选 |
| 没有具体需求 | 留在 onboarding / `code_init` | 不编需求 |

**可选角色 stage（按项目/公司需要加，不默认全开）**：
- `feature_design`（architect）：新功能/改造先给 2–3 方案与代价；架构/高风险时用。
- `test`（tester）：Qt/UI 优先的 test-plan/脚本；主 CC 执行，tester 只读。
- `requirement_review`（reviewer `mode=requirement` 或 product）：需求复审；公司无复审时可跳过。
- `user_review`（user）：首次使用/误操作/反馈/恢复；GUI/高风险时用。
- `deliver`（git）：commit/branch/push/PR 计划；主 CC 执行，用户确认。
- `tech_decision`（tech_lead）/`learning`（mentor）/`management`（manager）：职业/管理角色，按用户要求或阶段使用，不默认。

**索引/懒加载规则**：

- 先读紧凑索引（名称、何时用、stage 链、角色、产物、不适用），**不要每次读全部 `playbook.yaml`**。
- 选中后再读该剧本全文 + 当前 stage 的 `role.yaml` / `SKILL.md`。
- 不应为了“了解有哪些剧本”而扫描整个 `vault/playbooks/` 或 `vault/roles/`。
- `aiflow playbook list` 已输出 `description/stage_ids/roles`（排除 conductor）；`aiflow role list` 已输出 `purpose/stages/read_only`。把它们作为紧凑索引数据源，不要读全文；选择由主 CC 做。

**修改后是否重启**：

- 改 `vault/playbooks/*.yaml`、`vault/roles/*`：**不需要**重启 MCP/CC；CLI 每次调用重新读取。
- 改 CC skills（`~/.claude/skills/aiflow-*`）：需要重新 `aiflow setup --install-cc-skills --force`，并开新 CC 会话。
- 改 aiflow Python 代码：需要 Reload Window/新会话/重启 MCP（`serve --check` 会显示 stale）。
- 改文档：不需要重启。
- **开发 aiflow 时**：改 `vault_seed/playbooks/*` 是“发行默认”，要同步到 live `vault/`（`aiflow setup --seed-vault --force` 或手动复制）才生效；改 live `vault/` 立即生效。提交/推送仍按用户确认。

---

## 3. 剧本 schema

```yaml
# vault/playbooks/feature_development.yaml
name: feature_development
version: 1
description: 日常功能开发：需求→开发→编译运行→复审→git
stages:
  - id: requirement
    role: requirement
    entry: phase == "requirement"
    outputs: [handoffs/<task>/requirement.md, handoffs/<task>/summary.md]
  # 可选 A（Phase 2）：product/PM 需求评审
  # - id: requirement_review
  #   role: product
  #   entry: requirement.status == "draft"
  #   outputs: [handoffs/<task>/requirement-review.md]
  # 可选 B：reviewer 需求复审（mode=requirement；公司无复审时不用）
  # - id: requirement_review
  #   role: reviewer
  #   mode: requirement
  #   entry: requirement.status == "approved"
  #   outputs: [handoffs/<task>/requirement-review.md]
  - id: development
    role: developer
    skills: [docs-first]   # 可选：本 stage 额外 skill（role.yaml.skills 之外）
    entry: requirement.status == "approved"
    outputs: [handoffs/<task>/impact.md, handoffs/<task>/diff.patch, handoffs/<task>/code-notes.md]
  - id: verify
    role: conductor
    entry: development.status == "ready_for_review"
    outputs: [handoffs/<task>/verify.md]
  - id: review
    role: reviewer
    mode: code
    entry: verify.build_ok == true
    outputs: [handoffs/<task>/review.md]
  - id: git
    role: conductor          # Phase 1：主 CC 的 Git 帽子；独立 git 角色 Phase 3
    entry: review.status == "approved"
    outputs: [handoffs/<task>/git-notes.md]
budgets:
  max_review_loops: 3
  max_questions_per_role: 8
# 可选：剧本结束后的路由建议（ADR-084）。只是建议，不自动执行。
next:
  default: "没有具体需求就留在 code_init，不编需求"
  routes:
    - {intent: change, playbook: feature_development, phase: requirement, note: "先写 requirement.md"}
```

**注意**：`role: conductor` 表示主 CC 执行副作用（patch/build/run），不是子 agent。

`next` 的 `playbook` 必须指向同目录已存在剧本，`phase` 必须是状态机合法阶段；`aiflow playbook validate` 会检查。主 CC 仍需向用户确认后才 `aiflow state set`。

---

**新建/删除**：`aiflow edit create playbook <name> [--from <yaml>] [--yes]`；`aiflow edit delete playbook <name> [--yes]`（移到 `.history/trash`；stage 锁新鲜时拒绝）。UI：`/new/playbook`。

**输出唯一性**：同一输出文件名不能出现在两个 stage 的 `outputs` 中；否则前一 stage 写出的文件会让后一 stage 被误判完成（2026-12-07 日更暴露：requirement 与 git 共用 `summary.md` 导致 commit 未执行）。`tests/contract/test_playbook_schema.py` 会检查 seed playbooks。

## 4. 路线协商与中途变更

### 4.1 提议

主 CC 读意图 + state + playbook，提 1-2 条路线：

- 阶段列表；
- 推荐角色；
- 每阶段产物；
- 预计时间/成本；
- 需要你确认的点。

### 4.2 你可改

- 选一条；
- 改阶段（跳过测试、加复审、加架构）；
- 加/减角色；
- 换路线；
- 中途改（暂停 → 重新提 → 保留 handoff → 记录 decisions）。

### 4.3 记录

- `state.playbook` + `state.route_overrides`；
- 变更写 `knowledge/decisions.md`；
- 不隐式改路线。

---

## 5. 失败分类与回退

失败分类、回退上限与换帽子规则以 `docs/CONDUCTOR.md` §9 为唯一源；本节不再复制。

---

## 6. `feature_development` 细节

1. **requirement**
   - 读记忆/规范/决策；
   - 批量提问（默认值/持久化/边界/异常/兼容/日志）；
   - teach-back；
   - 写 `requirement.md`（原话 + 二次澄清 + 范围/非目标 + 验收 + 开放问题）。
**1b. requirement_review（可选；Phase 2 默认关闭）**
   - 两种用法：`product` 角色从产品角度审需求；或 `reviewer` 角色 `mode=requirement` 从需求清晰度/可测性/范围审需求；
   - 写 `requirement-review.md`：approved / changes_requested；不通过回 requirement；
   - 公司没有复审流程时可以不加这个 stage；不要默认阻塞。
2. **development**
   - 读规范/需求/决策/code-map；
   - **若公司规范缺失/过时**：显式问你是否补充；是 → `project-analyst`（或 `architect`）提取并更新 `standards/` → 再开发；否 → 按默认规范；
   - 检索代码；读相关文件；
   - 写 `impact.md`（文件/风险/回滚）；
   - 返回 `diff.patch` + `code-notes.md` + 验证建议。
3. **verify（主 CC）**
   - 过 policy；应用 patch；
   - 生成权威 `git diff`；
   - `build`/`run`/`debug`；
   - 写 `verify.md`；
   - **通过才进复审**；失败回 developer（最多 3 次）。
4. **review（code 模式）**
   - `reviewer` 角色 `mode=code`；只读需求 + 权威 diff + 规范 + 决策/记忆 + code-notes；
   - **只针对少量文档 + diff，成本低**；
   - 检查需求符合、边界/异常、并发/资源、回滚、测试覆盖、规范；
   - 写 `review.md`：approved / changes_requested；
   - **可选**：公司没有复审流程时可以跳过/不加 stage；不要默认阻塞。
**4b. user_review（可选；Phase 2-3，UI/交互变更时）**
   - `user` 角色读场景/截图/使用文档，从用户角度检查 UI、引导、文案、误操作；
   - 写 `user-review.md`；不改代码，问题回 requirement/developer。
5. **git（Phase 1：主 CC 的 Git 帽子；独立 git 角色 Phase 3）**
   - 模板驱动；commit（可选 push/PR）；
   - 你确认；不 force、不推保护分支。
6. **memory**
   - 主 CC 生成候选；你确认；写 requirements/decisions/code-map/session。
   - 不存聊天全文。

### 6.7 Git 角色与模板

> Git 角色是**动态的**：不同公司/项目规则不同，不能写死。
> **Phase 1**：Git 由主 CC 以帽子执行（`role: conductor`）；独立 `git` 角色 Phase 3。

- 模板：`standards/git.md` 或 `git_profile.yaml`，声明：
  - 平台（GitHub/GitLab/Gitee/自建）；
  - 分支命名；
  - commit message 格式；
  - 保护分支；
  - push 策略；
  - PR/MR 流程；
  - merge 策略；
  - hooks/检查。
- 选项：
  1. 只生成 commit message + 文件清单，不执行；
  2. commit（你确认）；
  3. commit + push（你确认，过 policy）；
  4. 分支 + PR/MR（有 `gh`/`glab` 等 CLI 时）。
- 冲突：只给策略（ours/theirs/manual），不自动合并；你确认后主 CC 执行。
- 安全：不 force、不推保护分支；推送前展示 diff/文件清单/目标分支。
- 公司禁止 push 时，只 commit/生成 patch。

---

## 7. `debug_crash` 细节

> **Phase 1**：用 `developer` 的 debug 帽子（独立 `debugger` 角色 Phase 2 评估）。
> 调试帽子必须先证据、后假设、再修复；禁止“看代码猜”。

1. **澄清**：频率、环境、最近改动、复现条件、串口全文。
2. **证据**：`collect`/`serial`/`debug`/`logs`；读相关代码；形成 2-3 个假设（带证据）。
   - 常见假设清单：泄漏/死锁/硬件/多进程/多线程/并发/野指针/空指针/偶发多条件；按证据筛选，不硬套。
3. **物理证据**：需要时请你拍照/测量；存 reference；分析。
4. **修复**：developer 返回 patch；主 CC 应用；build/flash；串口/日志验证；循环。
5. **复审**：检查是否解决症状 + 是否回归。
6. **case**：症状/证据/根因/修复/验证/回归；更新记忆。
7. **证据不足**：返回 `unknown`，明确要什么证据，不猜。

---

## 8. `project_onboarding_docs` 细节

1. **文档放哪读哪**：原路径，或你手动放 `vault/projects/<p>/docs/`；aiflow 不自动复制。文档清点 + 索引（大 PDF 用 RAG）。
2. project-analyst 分析产品/架构/术语/入口/开放问题。
3. **rules stage**：docs-first，把规范/限制/权限/流程提取到 `rules.md`；无文档则显式“用个人默认 + 行业包”。用户确认后主 CC 写 `standards/`，角色不直接写公司项目。
4. 批量提问。
5. teach-back：你用自己的话回答 5 个问题；写 `my-understanding.md`。
6. 差异进 `open_questions.md`。
7. 记忆归档；项目目录零写入。

---

## 9. `existing_code_onboarding` 细节

1. **代码不动**：代码在 git 克隆处；VS Code + CC + aiflow 在原目录打开；aiflow 可放任意位置。
2. `brief`/`doctor`/`init`/`analyze`/`retrieve`；目录/技术栈/入口/关键模块。
3. **rules stage**：docs-first，项目有文档就读文档，提取规范/限制/权限/流程到 `rules.md`；无文档显式“用个人默认 + 行业包”。用户确认后主 CC 写 `standards/`，角色不直接写公司项目。
4. 生成 profile 草稿；标未知；一次性问你物理事实（IP/串口/探针/目标目录/规范）；`doctor` 到 Ready。
5. **项目指示**：`PROJECT.md` + `state.yaml` + `vault/projects/index.yaml`；`workspace.code_root` 指向原代码，**不复制**；profile 留 `data/workspaces`。
6. **文档**：默认读原路径（`references/index.json`）；你也可以放 `vault/projects/<p>/docs/`；aiflow 不自动复制。
7. teach-back；写 `my-understanding.md`。
8. 记忆归档；项目目录零写入。
8. **接管后路由（ADR-084）**：memory 完成后读本剧本 `next`，按用户真实意图提 `change→feature_development` / `architecture→architecture_review` / `bug→debug_crash`；没有具体需求按 `default` 留在 `code_init`。路由只是建议，确认后才 `state set --phase requirement`。

---

## 10. `new_project_architecture` 细节

1. intake：读草稿/资料。
2. product 角色：用户/场景/边界。
3. architect 角色：模块/数据流/接口/技术选型（2-3 方案 + 代价）。
4. 你决定关键取舍。
5. 产出（vault working docs）：product-brief / architecture / tech-selection / directory-plan / doc-plan。
   - 团队项目可选：人员分工/协作说明/文档限制。
6. **scaffold gate（已实现；Phase 3）**：dry-run → 你确认 → `aiflow scaffold` 写项目 → manifest + rollback → git init。
7. vault 保留 working copy；项目里写最终文档/目录。
8. 之后进入 `feature_development`。

---

## 11. 后期剧本

### 11.1 `review_only`

- 输入：需求 + 权威 diff + 规范 + code-notes；
- reviewer 只读；输出 review.md；
- 不改代码、不提交。

### 11.2 `user_review`（Phase 2-3）

- `user` 角色读场景文档/截图；
- 输出 UX/引导/文案/误操作问题；
- PM/需求评审清单：伪需求、设计合理性、场景覆盖、思路、验收标准、风险；
- 需求变更：回 requirement（可加 product/PM 视角）→ 更新 `requirements/`/`decisions` → 再开发；
- 不改代码。

### 11.3 `test_campaign`（Phase 3）

**Phase 3 前的骨架（先定义，不实现）**：
- `vault/roles/tester/{role.yaml,SKILL.md,CHANGELOG.md}`；
- `test-plan.md` frontmatter：范围/环境/前置/步骤/预期/证据/豁免；
- `test-run.json`：用例 id/结果/日志/截图/失败分类；
- 模板：UI（pyautogui）/数据模拟/通信模拟（CAN/TCP/RS485/USART）三选一；
- 脚本只写 `vault/`，执行需确认；失败回 developer。

- tester 读需求/使用文档/产品场景，按用户行为设计测试；
- 生成 test-plan + test-script.py + test-run.json；
- 测试类型：黑盒/白盒/灰盒/单元/集成/系统/回归/压力（按项目选）；
- 模式：
  - **UI**：远程桌面 + pyautogui 模拟点击/输入/滑动/乱操作；
  - **数据模拟**：构造输入/第三方数据/报文；
  - **通信模拟**：CAN/TCP/RS485/USART；
- **测试角色通常按项目/需求二次开发，不是通用脚本**；
- 压力测试记录每 N 次操作/异常（如 100/200 次），便于定位闪退/卡死；
- 执行需确认；脚本放 vault；
- 失败回 developer。

### 11.4 角色库与流程图（部分实现；P4-2 已有基础 UI）

> 对应你的“支点/流/从角色库添加角色”想法；先定义数据模型，不先做 UI。

- **角色库**：`vault/roles/` 可枚举；每个角色带 `version/stages/tools/tags`，供流程图引用。
- **流程图**：`playbooks/*.yaml` 的 `stages` 就是节点；可选 `edges` 表达显式回退/跳转；没有 `edges` 时按 `stages` 顺序。
- **节点**：`id` + `role` + `entry` + `outputs`；`role: conductor` 表示主 CC 帽子。
- **边**：成功边按顺序；失败边按 `PLAYBOOKS` §5 的失败分类；最多 3 轮。
- **可视化**：UI 分阶段：只读看板已实现；编辑器/会话工作台按 `docs/UI_WORKBENCH.md`。
- **边界**：图只是声明式视图；主 CC 仍是执行者；不引入通用 workflow DSL/执行器。

### 11.5 `architecture_review`（Phase 1-2）

> 对应“未来 12 个月主线是架构”；不是从零建新项目，而是读懂现有系统。

1. **输入**：代码地图/入口/关键模块、文档、现有 profile、运行证据；只读。
2. **`architect` 帽子**：输出架构图（模块/依赖/数据流/接口）、边界、NFR（性能/可靠/功耗/实时/成本）、风险、2-3 个改进选项。
3. **评审**：`tech_lead`/reviewer 检查取舍、失败模式、可回滚、可测试性。
4. **学习**：每个选项写“为什么/代价/何时撤回”；差异进 `career/architecture/`。
5. **禁止**：不改代码、不部署、不把猜测写成事实；证据不足标 unknown。

### 11.6 `career_learning`（Phase 2）

> 对应“任务 + 学习并重”；不是每次任务都做重训练。

- **输入**：`vault/personal/career/competency-map.md`、`learning-plan.md`、最近 `reflections/`、`questions/`。
- **`mentor` 角色**：苏格拉底式提问、出题、模拟设计评审/面试、指出盲区；先问你，再给参考答案。
- **每次任务**：1-3 个 teach-back + 1 个架构视角 + 1 个跨行业对比；写 `reflections/`。
- **每周**：一次架构/管理小训练（设计评审、故障复盘、需求拆解、风险清单）。
- **每季度**：更新能力地图/学习计划；对比目标岗位要求。
- **CLI**：`career due` 看队列；`career mentor open` 生成 packet，mentor 写 `feedback.md` 后 `career mentor close`；`career review` 写季度复评；`career import` 从现有 Markdown 表格同步。
- **边界**：可选；Lite/紧急任务可跳过；公司机密不入 career。

---

## 12. 旧 workflow 的关系

- `aiflow/workflows/*.yaml`（collect→retrieve→analyze→locate→summarize、git_merge）保留为**确定性证据链库**，不再作为角色编排主路径。
- 新剧本是声明式；主 CC 执行。
- 旧节点包装（build_x86/build_cross/deploy/review_diff/verify）归档；底层 build/deploy 工具保留。
- 不要再扩 YAML 节点；新流程写 playbook。

---

_最后更新：2026-12-07｜vault 共 9 条剧本（含 `small_change`、`quick_change`）；`career_learning` 由 Career CLI 承载。_