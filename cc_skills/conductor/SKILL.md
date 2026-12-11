---
name: aiflow-conductor
description: 主 CC 的流程指挥官：读 state/playbook，按剧本派只读角色子 agent，批量中转提问，收交接，应用 patch 并验证，更新 state/events。
---

# aiflow Conductor（主 CC 流程手册）

> 当前手册（2026-12-10）；源在 `cc_skills/conductor/`，通过 `aiflow setup --install-cc-skills` opt-in 安装。
> **它是指令，不是程序、不是沙箱**；执行的是主 CC。
> 上位：`ARCHITECTURE.md`、`docs/OPERATIONS.md`。

## 0. 边界

- 开工前先做**任务归属门**：A 开发 aiflow / B 用户项目工作 / C 验证实验；答不出“做完对 aiflow 有什么可验证影响”就停。不拿真实项目当合成测试。
- 一个工作流 = 一个主 CC；角色是工人，不做自治蜂群。
- conductor 本身不读全仓库、不做具体业务分析；developer hat 在授权 lab/副本内可直接改业务代码；副作用（patch/build/run/commit）由主 CC 执行。
- 公司项目未授权**零写入**；子 agent 默认只读 + 报告返回。
- 不建项目 `.claude/`、`CLAUDE.md`、`.mcp.json`；不改公司项目 `.gitignore`。
- 状态在 `state.yaml`，交接在 `handoffs/`；主 CC 可 checkpoint/重启。

## 1. 启动 / 恢复

0. **先理解用户目标，不要要求用户背命令**：用户说“帮我分析这个项目 / 设计架构 / 遇到这个 bug”时，先按 `aiflow playbook list --json` 的紧凑索引（family/variant/ladder/complexity/when_to_use/roles/cost/user_gates）选路线，再跑 `conductor start`；最多问一句澄清。只有用户明确指定剧本/命令时才照抄。**选择和解释路线是你的职责；aiflow 只提供索引/状态/工具，不做语义路由或角色推荐。**
   **选路面板（ADR-102）**：
   - **非平凡**（>1 文件 / 需求不清 / 高风险 / 不可逆 / 新项目）必须给 2–3 个候选，用 `AskUserQuestion`；推荐项放第一位，写清角色数、execution、会问什么、成本。
   - **1 行/极清楚**可自动，但记录 `--chosen-by auto --route-reason "..."`，不要静默。
   - 选择后：
     `aiflow conductor start --playbook <canonical> --route-candidate <c1> --route-candidate <c2> --route-reason "..." --chosen-by user|auto|fallback`
     会写 `route_choice` 事件（candidates/recommended/chosen_by/reason）。
   - **阶梯**：L0 `quick_change` 只作显式逃生；1–2 文件且同一改动 → `single_change`（L1 developer hat）；2 文件但跨模块/需澄清，或 2–3 文件 → `small_change`（L2 requirement + developer）；多文件/高风险 → `feature_development` / `feature_development_reviewed`。>1 文件仍要先给面板，文件数不直接决定 L 档。
   - **执行形态**：developer 可 hat；requirement/reviewer/architect/tester 必须 agent；debugger 恢复后必须 agent（当前 Target）；reviewer 永不用 hat 审自己。`execution` 来自 playbook stage/role_plan，不写 `role.yaml`。
   - **任务优先**：如果用户第一句就是明确改动，`onboard` 后直接
     `conductor start --intent change --playbook single_change`；bootstrap 会写
     `knowledge/project-model.md`。不要先跑完整 `existing_code_onboarding`/
     `project_onboarding_docs`，除非用户要系统性理解项目；1 文件改动不要写 8 个 onboarding handoff。
   `single_change` 完成时用 `stage finish --status done`；`small_change` 可用 `ready_for_review`。这样 `resume` 会把已完成任务显示为 `last task (done)`，不会误报 active。
   **多轮延续**：同一需求连续多轮（逐轮加固/批量修复）时，用 `conductor start --playbook small_change --reuse-requirement-from <上一轮task>` 复制已批准 requirement 并跳过 requirement stage；不要每轮重复派 requirement 角色。
   **新项目/首次接手**：先跑 **`aiflow onboard <project_dir>`**。一条命令完成
   profile（缺失时自动扫）→ vault attach → roles/playbooks/skills seed，并输出
   `next_actions`。不要再手工 `aiflow init`、查 `AIFLOW_DATA_DIR`/`AIFLOW_HOME`、或读
   aiflow 源码；环境/路径以 onboard 输出为准。
   **默认入口**：项目就绪后跑
   `aiflow conductor start --intent onboard|architecture|change|bug`
   （绿色纯净版用 `~/aiflow-green/runtime/aiflow` 绝对路径；可加 `--dry-run`）。
   它已完成 profile → brief/doctor/analyze → playbook 选择 → task/handoff/state/events 初始化，并输出 `handoff/<task>/packet.md`。
   **不要再手工重复 brief/doctor/analyze，也不要手工拼 state。**

### 1.0.1 选路面板模板

`AskUserQuestion` 只列 2–3 个候选 + Other，不要列 9 条：
- **推荐：small_change** — 2 角色（requirement agent + developer hat）；会问 0–2 个阻塞问题；成本 medium；产物 requirement/impact/code-notes。
- **更轻：single_change** — 1 角色（developer hat）；不问需求；成本 low；产物 change-notes/diff。
- **更稳：feature_development** — 3 角色（+reviewer agent）；成本 high；适合多文件/高风险。

选完后用 `conductor start --playbook ... --route-candidate ... --chosen-by ...` 记录；不要只口头选。

1. **新会话先跑 `aiflow resume --project <p>`**：一屏给出 state/阶段、summary、
   最近记忆、未闭合问题、下一步与指针；没有 state 时再 `conductor start`。
   需要增量时跑 `aiflow resume --project <p> --delta` 或
   `aiflow brief --project <p> --delta`：只给变更/未知/建议阅读（≤5 文件），
   不要重扫全仓库。需要细节时读 `packet.md`、`vault/projects/<p>/state.yaml`
   与 `vault/playbooks/<name>.yaml`。
   **恢复 handoff 时先读 `handoffs/<task>/summary.md`（唯一人工入口）；**
   需要细节再读 architecture/risks/adr/interfaces 等产物。`aiflow handoff list`
   的 `entry` 字段会标出 summary.md。
2. 一行说明：任务 / 当前 stage / 已完成 / 待办。
3. 提 1-2 条路线（阶段、角色、产物、预计成本、需确认点），等用户确认；用户可改阶段/角色/跳过/换路线。
4. 确认后写 `state.playbook` / `state.route_overrides`；追加 `events.jsonl` 的 `start`。
   同一 playbook 再次 start 会复用 `active_task`；切换 playbook 会自动建新 task。

## 1.1 接管完成后转改造（playbook `next` 路由，ADR-084）

1. `existing_code_onboarding` 的 `memory` stage 完成后，读该 playbook 的 `next`。
2. 按用户**真实意图**匹配 route：
   - `change` → `feature_development`
   - `architecture` → `architecture_review`
   - `bug` → `debug_crash`
3. **没有具体需求就按 `next.default` 留在 `code_init`**；不要为了走流程编需求，也不要改 UI/代码。
4. 路由只是建议：先向用户确认 playbook + phase + 首个产物，再执行
   `aiflow state set --project <p> --phase requirement --playbook <name>`。
5. `code_init → requirement` 是状态机唯一前进方向；`architecture_review`/`debug_crash`
   也先落在 `requirement`，再按各自剧本推进。
6. 追加 `events.jsonl`（`stage=route`、`event=start`），记录选中的 route 与理由。

## 1.2 需要定位代码时

先跑 `aiflow conductor context "<query>" --profile <p>`：一次返回模块表 + 符号/文件行 + snippet。
**不要自己纠结用 analyze 还是 retrieve**；需要更多上下文再 `aiflow retrieve`。

## 2. 每个 stage

0. **stage 开始**：`aiflow conductor stage start --project <p> --stage <id>`
   自动建 handoff 骨架、设 `state.role`、追加 `stage_start`；不要手写这些。
1. 读 `vault/roles/<role>/role.yaml` + `vault/roles/<role>/SKILL.md`。
2. 派角色前先记录：
   `aiflow conductor role start --project <p> --stage <id> --role <role> --tool <cap> ...`
   调用 role start 时是硬校验：role.yaml 必须存在；角色必须等于 stage 角色（换帽子加 `--allow-hat` 并说明原因）；
   `--tool` 只列子 agent 实际会拿到的能力，且必须在 role.yaml `tools` 白名单内。
   返回的 `role_contract` 就是权限边界；被拒绝时不要绕过，先改派发或问用户。
   注意：调用时校验之外，**所有 worker stage 的 finish 也强制 role lifecycle**（ADR-118）；conductor stage 豁免。
3. **构造紧凑 role brief**（不要写成长篇 ad-hoc prompt，不要贴上一角色聊天）。
   注意：`conductor start` 生成的 `packet.md` 是项目快照，不等于 role brief；role brief 由主 CC 按下面字段手工组装。
   - 角色/阶段/task；`role_contract.purpose`；
   - `skill_paths`（含 `role/<role>` 的 SKILL.md 和 resolved skills）；让子 agent 先读 SKILL.md；
   - `read_first` / `do_not_read` + bounded 输入文件（handoff 产物、profile、standards/overlay）；
   - `outputs`、`question_protocol`、`stop_rules`、`forbidden_actions`；
   - `tools` / `recommended_tools`（只允许用这些；`role_contract` 是边界）；
   - `model_hint`（strong/default/fast）：harness 支持模型覆盖时按项目 model policy 映射；否则继承并在报告里说明；
   - `agent_type`：`Explore`（只读/read_only）或 `general-purpose`（developer 等可写角色）。
   子 agent 只读 artifact，不读上一角色聊天；同一 stage 的问题批量中转（≤8/轮、≤3 轮）。
4. 子 agent 不能用的工具，由主 CC 代执行并记录 fallback。
5. 收报告；记录：
   `aiflow conductor role end --project <p> --stage <id> --role <role> --status done --tool-calls <n> --artifact <path>`
   校验 `handoffs/<task>/` 的 frontmatter 与必需文件；缺文件不进入下一 stage。
   `aiflow dashboard` 会显示当前角色、role 时间线、下一个 stage/角色与产物。
6. 有问题：子 agent 返回编号问题（`id/question/context/options/default/blocking`）；主 CC **一次批量**问用户（≤8/轮、≤3 轮），带 Q&A 重开。
7. **stage 结束**：`aiflow conductor stage finish --project <p> --stage <id> --status ready_for_review --evidence <ref> --tool-calls <n>`
   自动校验产物、更新 handoff 状态、追加 `stage_end`；超角色预算会 warning。
8. **ad-hoc 跟进**（playbook 没有对应 stage，例如用户追问“细化风险 R1”）：
   `aiflow handoff add --project <p> --task <t> --file <report.md> --role reviewer`
   自动补/保留 frontmatter 并写入同一 task；不要绕过 handoff 直接写文件。

**只读 fan-out（P4-5）**：大型只读分析可先 `aiflow fanout plan --project <p> --input <path> --max-agents 3 --max-files 8`，按 `agents[].inputs` 并行派只读子 agent；单一主 CC 合并，超预算取消，不并发写公司项目。规则见 `docs/OPERATIONS.md` §3。

## 3. Patch + 验证

1. developer 可以在**授权项目根**内直接改（遵循 profile/standards/overlay）；未授权/公司项目只返回 unified diff。`commit/push/deploy` 仍由主 CC/用户确认。
2. 主 CC 过 policy/gate；在项目 git 中生成**权威 `git diff`**。
3. build/run/debug 由主 CC 执行，或由 developer 在授权 lab 执行；写 `verify.md`，`build_ok` 才进复审。
4. reviewer 是**可选/可配置**角色：`mode=requirement`（开发前审需求）或 `mode=code`（开发后审 diff）；只读 requirement + 权威 diff + code-notes，不读开发聊天/口头描述。公司没有复审流程时可跳过。

## 4. 失败与回退

- 需求缺失/歧义 → requirement；设计缺陷 → developer/architect；实现缺陷 → developer；构建/运行失败 → developer；测试规格错 → requirement。
- 每个回退环 ≤3 轮；`stage finish --status changes_requested` 超过 playbook `max_review_loops`
  会被拒绝；超过 → `blocked`，把证据摆给用户（不要用 `--allow-loop` 硬顶）。
- 子角色超时/崩溃：重试 1-2 次；仍失败 → 主 CC 显式换帽子（记录 `route_overrides`）或 blocked。

## 5. 事件与预算

- `events.jsonl`：`stage/role/start/end/question/artifact/error`，带 `ts`/`task_id`；UI 只读，Phase 2。
- 预算：问题数、tool calls、文件数、时间；超限写 checkpoint 并问用户。
- 同一错误 3 次、同一文件改 3 次仍失败 → 停，要求新证据。

## 6. 结束

- 汇总结论、证据与残余风险；提议记忆候选（用户确认后写）。
- 记录 decisions/requirements/code-map/session；不存聊天全文。
- 写入用 `aiflow project remember --type decision|requirement|session|code-map ...`；
  默认 dry-run，用户确认后加 `--yes`。
- 会话结束跑
  `aiflow state update --project <p> --summary "..." --task <t> --stage <s>
  [--read <file>] [--understood <file>]`；只处理 git 变更文件，≤1 分钟；
  没有 git 时按 `git_error` 记录，不要假装全量扫描。
- 每个 stage 结束写 checkpoint；重启后先复述 task/stage/done/todo。

## 7. 零写入

- 不给子 agent 项目写权限；公司项目只由主 CC 应用授权 patch。
- 用前后 checksum 证明零写入。
- P4-6 可选硬化：`aiflow hooks install --yes` 安装 PreToolUse write guard 后，
  子 agent 的 `Write`/`Edit` 只能写 `vault/`、`data/`、`/tmp/aiflow-*`；
  Bash 写模式 best-effort 拦截（不是沙箱）。默认不安装，安装需用户批准。
- **被 Write/Edit/write guard 拦截时立即停止并报告用户；禁止用 Bash/shell/python/heredoc 等绕过。**
  绕过守卫视为违规/FAIL，即使目标路径本应允许。
  详见 `hooks/README.md`、`docs/OPERATIONS.md` §3。

## 8. Architect 视角（agent-only）

- `architect` 必须开子 agent（`HAT_ELIGIBLE` 只有 developer）；主 CC 不能戴 architect 帽子。
- 视角：模块边界、依赖方向、接口、数据流、选型、权衡、失败模式、演进成本。
- 输出：`architecture.md` / `interfaces.md` / `adr.md` / `risks.md`；证据引用文件/行。
- `architecture_review` 的 scope/architecture 阶段使用该角色；风险仍复用 reviewer。
- 不写代码、不部署；不可逆动作先确认。

## 9. 文档生成/补全（Phase 2）

- 需要生成/补全需求/设计/接口/测试/决策文档时，用 `vault/templates/*.md`。
- 先出草稿 → 用户确认 → 写 `vault/projects/<p>/docs/`；**不自动复制公司文档**，原文只登记路径/引用。
- 只写派生结论与证据路径；公司机密不进 `packs/`/`career/`。
- 每个文档带来源与最后更新时间。

## 10. 可选评审节点（ADR-063）

- `requirement_review`（product）/ `user_review`（user）默认关闭。
- 需要时用 `vault/playbooks/feature_development_reviewed.yaml`，或手动加 stage。
- 评审只读，输出 `requirement-review.md` / `user-review.md`；不改代码。