# Conductor：主 CC 的流程手册

> **Reference，非路线**：conductor 是可选编排；先用 `aiflow onboard` + 3 模式，
> 不默认上角色/多 stage。当前目标见 `docs/FOCUS.md`。

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-12-02
> **conductor skill、`state.yaml`/`handoffs`、`conductor start/context/stage` 均已落地；残留 Target 见 `STATUS.md` §0。**
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`ROLES.md`（角色契约）、`PLAYBOOKS.md`（剧本）、`VAULT.md`（state/handoff）

---

## 1. 先解释：skill 是什么

Claude Code 的 skill = 一个文件夹 + `SKILL.md`：

```markdown
---
name: aiflow-conductor
description: 主 CC 的个人项目流程指挥官：读 state/playbook，派角色子对话，收交接，更新状态。
---
# 指令正文
```

- CC 按 `description` 判断是否加载；加载后把正文当作“工作手册/检查表”遵守。
- 可以被显式调用（`/aiflow-conductor`），也可以按任务自动加载。
- **它不是程序、不是后台服务、不会自己运行**；运行的是 CC。
- 源在 `cc_skills/conductor/SKILL.md`；通过 `aiflow setup --install-cc-skills` 装到 `~/.claude/skills/`（opt-in），不写公司项目。

---

## 2. Conductor 是什么

**主 CC 的流程 SOP。** 它规定主 CC：

1. 读 `state.yaml`（含 `mode`/`industry`/`role`）+ `playbook.yaml` + 用户意图。
2. 用一行话提路线，等用户确认；允许用户改阶段/角色/跳过/换路线。
3. 每个 stage：
   - 读 `role.yaml`；
   - 用 Agent 工具开角色子 agent，传入 role.yaml + 输入文件 + 输出契约 + 提问协议 + 预算；
   - 收报告，校验 `handoffs/`；
   - 有 questions → 批量问用户 → 发回/重开；
   - 更新 state，写 events。
4. 复审失败：按失败分类回退；最多 3 轮。
5. 结束：汇总 + 提议记忆归档（用户确认）。

**子 agent 权限（已实现）**：默认只读 + 返回报告；写只允许 `vault/`/`handoffs/`；公司项目写只能由主 CC 过 policy 后应用 patch。P4-6 PreToolUse write guard 已安装（仅注册项目内生效），CC 原生 `Write`/`Edit` 被硬拦；Bash 为 best-effort。

**conductor 子 agent 例外（2026-12-07）**：如果主 CC 本身是子 agent（三层测试），用 `aiflow hooks install --conductor-root <project_root>` 显式授权；只有 `agent_type=general-purpose` 的 conductor 能写该根并跑构建/本地 git，`Explore`/`Plan` 角色仍只读，`deploy`/`systemctl`/`scp` 等系统/远端命令仍拒绝。默认 `conductor_roots=[]`，不授权时行为不变。

**不做**：不读全仓库、不做具体分析、不直接改代码、不替角色做决定。

---

## 3. 它不是什么

- 不是 Python 程序、不是后台服务；
- 不是 MCP 工具；
- 不是 subagent 本身；
- 不是 workflow engine；
- 不包含领域知识（领域知识在角色/剧本/记忆里）。

**为什么用 skill 而不是 Python**：

- conductor 需要判断（下一步找谁、问什么、怎么返工），自然语言更合适；
- 你可以直接编辑、版本化、评估，不用改代码；
- aiflow 保持确定性（执行/证据/校验），conductor 保持灵活；
- 避免把 aiflow 做成通用 workflow 引擎。

---

## 4. 最小 skill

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

## 5. 状态机

```text
docs_only → code_init → requirement → development → review → test → done
任意状态 → blocked（缺信息/权限/硬件）
done/maintenance → requirement（新需求/回归）
```

| 状态 | 入口 | 推荐角色 | 出口 |
|---|---|---|---|
| `docs_only` | 只有文档 | project-analyst | 代码到位 / 用户确认 |
| `code_init` | 有代码无需求 | project-analyst | profile Ready / 用户确认 |
| `requirement` | 有具体需求 | requirement | requirement.md 确认 |
| `development` | 需求确认 | developer | patch + build/run 通过 |
| `review` | 开发完成 | reviewer | approved |
| `test` | 复审通过（可选） | tester | test-run 完成 |
| `done` | 全部通过 | git（主 CC 帽子） | 记忆归档 |
| `blocked` | 缺信息/权限/硬件 | — | 用户补齐 |

阶段显式；`brief` 只给建议，不自动切换。接管剧本（`existing_code_onboarding`）在 `memory` 后读取 playbook 的 `next` 提路由建议（ADR-084）；仍需用户确认后才 `aiflow state set`。

**phase vs stage**：`state.project.phase` 只表示项目生命周期（docs_only/code_init/requirement/development/review/test/done）；playbook 的当前 stage 用 `state.project.active_stage` 记录。`architecture_review` 等任务型剧本不会把 phase 改写成 requirement。

---

## 6. 路线协商

### 6.0 自动建议（只读）

`aiflow conductor suggest --profile <p> [--vault-root <v>]` 读取 profile/brief/state，输出：

- `recommended`：action（start/resume）、playbook、role、reason、command；
- `alternatives`：change/architecture/bug 三条备选与理由；
- `needs_user_confirmation: true`。

它**不写 state、不自动切换 stage/playbook**。主 CC 先展示建议，用户确认后再 `conductor start`。

`aiflow conductor status [--project <p>] [--profile <p>] [--vault-root <v>]` 是只读状态摘要（与 `aiflow dashboard` 同源）：当前 phase/playbook/task/stage/角色/下一个 stage；不写 state。省略 `--project` 时按 profile/cwd 自动解析已 attach 的项目，解析不到会给出下一步命令。

### 6.1 提议

**主 CC 选的是剧本/路线，不是单个工具；工具由角色按契约使用。** 主 CC 读意图 + state + playbook，提 1-2 条路线：

- 阶段列表；
- 推荐角色；
- 每阶段产物；
- 预计时间/成本；
- 需要用户确认的点。

例：

> “路线 A：需求 → 开发 → 编译运行 → 复审 → git；预计 4 个角色、40-60 分钟。  
> 路线 B：跳过复审，直接 git；更快但风险高。  
> 选 A / B / 改阶段？”

### 6.2 用户可改

- 选一条；
- 改阶段（跳过测试、加复审、加架构）；
- 加/减角色；
- 换路线；
- 中途改（暂停 → 重新提 → 保留 handoff → 记录 decisions）。

### 6.3 记录

- 确认后写 `state.playbook` + `state.route_overrides`；
- 变更写 `knowledge/decisions.md`；
- 不隐式改路线。

### 6.4 接管完成后的路由

- 读 `existing_code_onboarding.next` 的 `routes` / `default`，按用户真实意图提 route；
- 没有具体需求按 `default` 留在 `code_init`，不为了流程编需求；
- 用户确认后才 `aiflow state set --phase requirement --playbook <name>`，并追加 `events.jsonl` 的 route 事件。

---

## 7. 派角色

### 7.1 角色 prompt 组成

1. `role.yaml`（契约）+ `vault/roles/<role>/SKILL.md`（角色视角）；`role start` 返回 `skill_paths`（含 `role/<role>`）和 `role_contract`；
2. 输入文件/artifact 列表（只给需要的，不给全仓库；含 profile/standards/公司 overlay）；
3. 输出契约（写哪些 handoff 文件）；
4. 提问协议（批量、编号、最多 8 个/轮、最多 3 轮）；
5. 预算（tool calls/wall time/文件数）；
6. 禁止项（授权项目外不写、不部署、不提交）；
7. 返回格式（status/artifacts/questions/summary/evidence/confidence）；
8. 模型/工具/子 agent 类型：`role_contract.model`/`model_hint`（strong/default/fast）、`tools`/`recommended_tools`、`agent_type`（`Explore` 只读 / `general-purpose` 可写）；harness 支持模型覆盖时按项目 model policy 映射，否则继承并在报告说明。

### 7.2 执行方式

| 方式 | 适用 |
|---|---|
| 同会话换帽子 | 小任务、快速分析 |
| 子 agent / 隔离会话 | 需求、开发、复审（默认） |
| 主 CC 代执行副作用 | patch/build/deploy/commit |
| 人 | 决策、确认、物理事实 |

**生命周期记录（P0）**：派子 agent 前
`aiflow conductor role start --project <p> --stage <id> --role <role> [--tool <cap> ...]`；
收报告后
`aiflow conductor role end --project <p> --stage <id> --role <role> --status done --tool-calls <n> --artifact <path>`。
`aiflow dashboard` 据此显示当前角色、role 时间线、下一个 stage/角色与产物；不要手写 `events.jsonl`。
`role start` 返回 `skills`/`skill_paths`（角色自己的 `SKILL.md` + `role.yaml.skills` + stage `skills`）和 `role_contract`（purpose/inputs/outputs/read_first/do_not_read/question_protocol/stop_rules/model/model_hint/agent_type/tools/recommended_tools/forbidden_actions），主 CC 把它们和规则来源一起传给子 agent；不要把上一角色聊天贴进去。

**派发门禁**：`role start` 已接入 role guard——role.yaml 必须存在；派发角色必须等于 stage 角色，跨角色帽子需显式 `--allow-hat`；声明 `--tool` 时每个能力必须在 role.yaml 的 `tools` 白名单内，否则拒绝派发。返回的 `role_contract` 就是给子 agent 的权限边界。

**写权限（2026-12-08）**：developer 在授权项目根内可以直接改，但必须遵循 `standards/`/公司 overlay；未授权/公司项目只返回 patch。`commit/push/deploy` 仍由主 CC/用户确认。reviewer 可选；`mode=requirement` 审需求、`mode=code` 审 diff；公司无复审时可跳过。

**reviewer modes（2026-12-08）**：playbook stage 可声明 `mode: requirement|code`；`role_start` 把它放进 `role_contract.mode`；reviewer 的 `model_by_mode` 决定 `model_hint`（requirement=strong、code=fast）。主 CC 按 harness 支持映射模型，否则继承并记录。

### 7.3 提问中转

- 子 agent 返回问题（`id/question/context/options/default/blocking`）；
- 主 CC 一次问用户；
- 答案发回/重开；
- 最多 3 轮；之后带假设继续或标 `unknown`；
- **兜底**：子 agent 不能继续时，重开带“原任务 + Q&A + 已产出文件”，最多 2-3 轮。

### 7.4 产物写入与权限

- **默认**：角色子 agent 在报告里返回结构化内容/文件内容，主 CC 写入 `handoffs/` 和 `vault/`（避免并发写冲突）。
- 如果子 agent 有 tool-side 写权限，可直接写 `vault/`/`handoffs/`；**不得写公司项目**。
- **公司项目文件只能由主 CC 过 policy 后应用 patch**；子 agent 不直接碰项目。
- **强制机制现状**：P4-6 PreToolUse write guard 已实现并安装（仅注册项目内生效），CC 原生 `Write`/`Edit` 被硬拦；Bash 为 best-effort。子 agent 仍默认只给只读工具 + 报告返回。
- 任何写入都要 frontmatter + 原子写；失败不留下半成品。

### 7.5 只读 fan-out（P4-5）

适用：大型项目/多模块/多文档的**只读分析**耗时；不用于写、构建、部署、提交。

```bash
aiflow fanout plan --project <p> --vault-root <v> \
  --input src --input docs --max-agents 3 --max-files 8
```

规则：

1. 只给每个 agent **有界输入**（`agents[].inputs`），不给全仓库；
2. `max_agents`/`max_files_per_agent` 是硬上限；超限截断并警告，不静默；
3. 默认跳过 `.git/build/dist/__pycache__`、二进制/大文件（>2MB）；
4. 子 agent **只读**、不嵌套派工；问题/报告回主 CC，由主 CC 合并；
5. 单一 conductor 汇总；任何 agent 超预算/丢证据 → 取消该组，不并发写；
6. 若已安装 write guard，子 agent 写公司项目会被 PreToolUse 拒绝；
7. 合并后写一份 `handoffs/<task>/analysis-summary.md`，引用各 agent 的证据。

---

## 8. 产物校验

每个 stage 结束，主 CC 检查：

- `handoffs/<task>/` 是否有必需文件；
- frontmatter 是否完整；
- status 是否正确；
- 证据/置信度是否标注；
- 下一角色是否能只靠这些文件继续。

缺失 → 要求补/重跑；不通过不进入下一 stage。

`stage finish` 还会生成 `knowledge/candidates/<task>-<stage>.yaml`（pending）；主 CC 用 `aiflow project candidates list/confirm` 让你确认，默认 dry-run，`--yes` 才写入 sessions/decisions；偏薄/已被最终候选替代的条目用 `aiflow project candidates discard --file <f> --yes` 标记丢弃——不自动写记忆。

`stage start/finish` 会刷新 `packet.md` 的 state/✅/next/下一动作，保留 `conductor start` 时的项目快照；resume 不会重复写 `conductor_start` 事件。

空 vault 首次 `conductor start` 会自动从 `vault_seed` 补齐 `roles/`、`playbooks/`、`skills/`；在 start 之前直接跑 `playbook list` / `role list` 可能为空，这是预期行为。

小改动用 `aiflow conductor start --quick`：自动选 `quick_change`（单 stage，主 CC 直接做），默认跳过 brief/doctor/analyze/UI；只留一份 `change-notes.md`。需要需求/验证的“小改动”用 `--playbook small_change`（3 stage）。

多轮延续任务（如逐轮加固/批量修复）：`aiflow conductor start --playbook small_change --task <新task> --reuse-requirement-from <上一轮task>`。它把上一轮**已批准**的 `requirement.md`（及 `summary.md`）复制到新 task，frontmatter 改为新 task_id、`status: approved`，追加 `reused-from:<上一轮task>` 证据；`next_stage` 直接是 development。源 requirement 未批准/不存在会失败；目标已存在 requirement.md 则跳过。`--dry-run` 只预览（不复制）。

---

## 9. 失败分类与回退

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

**上限**：每个回退环最多 3 轮；超过 → `blocked`，把问题摆给用户。`stage finish --status changes_requested` 已按 playbook 的 `max_review_loops` 硬校验；超过会被拒绝，需改 `--status blocked` 或显式 `--allow-loop`。

**子角色失败**：超时/崩溃/报告不完整 → 重试 1-2 次（带失败信息）；仍失败 → 主 CC **显式换帽子**做该角色（记录 `route_overrides` 与原因），或 `blocked` 问你；不无限重开。换帽子是降级模式，不改变主 CC 本体“不越界”的默认边界。

---

## 10. 预算与看门狗

| 层级 | 预算 | 超限 |
|---|---|---|
| 工具 | timeout/retry | 失败 + next_actions |
| 角色 | 问题数/tool calls/文件数/时间 | 停 + 假设/unknown |
| 任务 | 回退轮数/子角色数/总时间 | 停 + 问你 |
| 项目 | token/磁盘 | 提示/清理 |

- 检测“无进展”：同一错误 3 次、同一文件改 3 次仍失败 → 停；
- 超限写 checkpoint，emit `budget_exceeded`，停下来问；
- 先靠指令 + aiflow policy；P4-6 PreToolUse write guard 已作为硬限制安装（仅注册项目内生效）。
- **预算硬门禁已接线**：`stage finish --tool-calls` / `--tokens` 按 task+role 累计，超限默认拒绝，`--allow-budget` 放行并留 warning/event。`--tool-calls` 指**当前 stage 角色自己的调用数**（不含子 agent；子 agent 的调用由其角色/产物单独记录）。首次超限仍需显式放行；同一 task+role 接受后，后续 stage 继承该决定（event 记 `budget_accepted`，warning 标 `inherited`），不再重复要求 flag。
- 生效预算是**最严格上限**：`min(role.yaml stop_rules.max_tool_calls, mode 默认, budgets.yaml 的 mode/industry 覆盖)`；token 取 mode/industry 的最小值。
- 内置 mode 默认：lite 15 calls/80k tokens、standard 30/200k、field 40/250k、architecture 60/400k、compliance 50/350k、consulting 40/300k、personal 20/150k。
- 覆盖文件：`vault/personal/budgets.yaml`，例如 `modes.lite.max_tokens: 5000`、`industries.mcu.max_tool_calls: 20`；只读，不自动写。
- 查看生效值：`aiflow budget show --project <p> [--role <role>] [--mode <m>] [--industry <i>]`；打印每个 role 的 `min(role, mode, industry)` 与来源（built-in / personal override），不需要读代码。
- 未上报 `--tokens` 时 token 预算不强制（`token_budget_enforced=false`）；时间统计仍按事件时间戳展示，不做硬预算。

---

## 11. 事件与看板

**UI 是独立进程（两进程：主 CC / 看板）**：主 CC 写 `events.jsonl` + `state.yaml`，看板只读；UI 崩了不影响流程。

主 CC 在 stage start/finish、role start/end、question/artifact/error 写 `events.jsonl`：

```json
{"ts":"...","task_id":"T1","stage":"requirement","role":"requirement","event":"stage_start"}
{"ts":"...","task_id":"T1","stage":"requirement","role":"requirement","event":"role_start"}
{"ts":"...","event":"question","questions":[...]}
{"ts":"...","event":"artifact","artifacts":["handoffs/T1/requirement.md"]}
{"ts":"...","task_id":"T1","stage":"requirement","role":"requirement","event":"role_end","status":"done","tool_calls":9}
{"ts":"...","event":"stage_end","status":"ready_for_review","tokens":12345}
```

派角色前后用 CLI 记录，不要手写事件：

```bash
aiflow conductor role start --project <p> --stage <id> --role <role>
aiflow conductor role end   --project <p> --stage <id> --role <role> \
  --status done --tool-calls <n> --artifact <path> --report <path>
aiflow conductor stage finish --project <p> --stage <id> \
  --status ready_for_review --tool-calls <n> --tokens <n> --report <file>
```

- `--tokens` 是 CC 上报的本 stage 模型 token 总数；aiflow 只存储/展示，不读取模型用量。

UI（`aiflow dashboard --project <p>` / `--serve`）显示：当前剧本/阶段/当前角色、下一个 stage+角色、role 时间线、stage 工具调用/token、产物、待办、复审/测试状态、最近决策。
UI 只读；不控制 CC；UI 崩了不影响流程。
`stage start` 取项目级锁、`stage finish` 释放、`role start/end` 刷新心跳；`aiflow edit serve` 在锁新鲜时拒绝 apply 并保存 pending 草稿（`aiflow edit pending list/apply`）。
后期编辑器：加角色/改顺序/约束/版本/dry-run/角色库；主 CC 读取更新后的 playbook。

---

## 12. Checkpoint / 恢复

- 每个 stage 结束写 checkpoint（state + handoff）；
- 主 CC 上下文过长/中断：新主 CC 读 `state` + `handoffs/` 继续；
- 恢复时先说：“恢复任务 T1，当前 stage=development，已完成 requirement，待办 X。”

**一个工作流 = 一个主 CC 对话**，但允许 checkpoint/重启；不要求一个对话从头到尾。

---

## 13. 可靠性边界

skill 是指令，不是沙箱；可能被忽略、被上下文带偏、被写得太长。缓解：

- 只写流程，不写领域细节；
- 每步有产物校验；
- 小步走，每 stage 写 checkpoint；
- 事件日志；
- 角色评估；
- 硬限制放 aiflow policy 或 CC hook。

---

## 14. Phase -1 检查清单

> **Phase -1 已完成（Go 8/8，2026-11-27）**；本节保留为历史检查表，结论见 `docs/archive/acceptance/FEASIBILITY.md` 与 `STATUS.md` §2。
> **Phase -1 用一次性草稿**：临时 SKILL/state/handoff 放 `/tmp`（或 `docs/analysis/feasibility-drafts/`，需 gitignore 批准）；草稿不提交；不建 `vault/`、不写正式 Phase 0 文件。Phase -1 结束提交 `docs/archive/acceptance/FEASIBILITY.md`，Phase 0 才写正式契约。

1. 主 CC 能加载 conductor skill（草稿即可），按剧本开角色子 agent。
2. 子 agent **独立上下文**：只靠传入文件 + prompt 工作。
3. 子 agent **工具访问**：能调 aiflow CLI/MCP；不能则主 CC 代执行。
4. 子 agent 问问题，主 CC 能中转并继续；不能则重开成本可接受。
5. 主 CC 能应用 patch、生成权威 `git diff`、让复审读。
6. `state`/`handoff` 能在重启后恢复。
7. `events.jsonl` 能写入/读取；只读看板 Phase 2，不阻塞 Phase -1。
8. 项目目录零写入（除授权 patch）；子 agent 默认只读，写仅 `vault/`/`handoffs/`。

**Go**：至少 6/8 通过；“零写入”“state 恢复”“patch+diff”必须通过。
**观察项（不计入 8 项）**：token/时间成本；子 agent 工具权限（默认只读+报告）。
**No-Go**：调整架构（主 CC 多做一些、子 agent 少做一些；或手动会话；或同会话换帽子）。

---

_最后更新：2026-12-02｜v4.2：Current 收口（state/handoff/conductor 已落地、角色预算硬门禁已接线）；Phase -1 检查清单标记为历史。_