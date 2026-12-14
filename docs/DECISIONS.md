# DECISIONS：当前有效决策

> 层级：L2 决策账本｜状态：✅ 当前有效｜最后更新：2026-12-10
> 规则：只保留仍约束当前行为的决策；每条 ≤10 行；新决策必须注明服务 `docs/PURPOSE.md` 哪一条。
> 历史 ADR（001–102）在 `docs/HISTORY/DECISIONS_ARCHIVE_2026-12-10.md`，默认不读；ADR-101/102 的原则仍有效，细节以本页为准。

---

## ADR-103：Purpose-first 文档体系（2026-12-10）

- **背景**：新 CC 反复走歪；analysis 被 CLAUDE 指定先读、又被 READING_MAP 标为默认不读；THESIS/FOCUS/STATUS/PROFILES/ARCHITECTURE 多套事实源冲突。
- **决策**：默认只读 3 份（`CLAUDE.md`/`PURPOSE`/`NOW`）；`ARCHITECTURE`/`OPERATIONS`/`PROFILES` 按需；`DECISIONS`/`BACKLOG` 账本；`HISTORY` 不进接手路径。PURPOSE 用户签字；NOW 唯一当前状态。
- **否决**：5 份默认入口；handoff/analysis 当入口；继续新增分析文档。
- **后果**：旧文档移入 `docs/HISTORY/`；加 doc lint + 7 行推理契约 + 新 CC 冷启动演练。
- **服务 PURPOSE**：证据/可追溯；不机械执行任务清单。

## ADR-104：角色始终存在、按剧本缩放（保留 ADR-102 原则）

- **背景**：THESIS 说默认单 CC/quick；ADR-102 说角色始终存在；两套默认冲突。
- **决策**：角色是“SKILL + 契约 + artifact + 预算”；执行形态由剧本决定：`hat`（主 CC 戴帽子，算有角色）/ `agent`（子 CC）。简单任务用 L1 `single_change`（developer hat）；L0 `quick_change` 只作显式逃生，不作默认。**chain 部分已被 ADR-121 取代；执行形态不再包含 chain。**
- **否决**：0 角色默认；1 行任务强制开子 CC；12 角色全默认。
- **后果**：角色检查表进上下文，但不默认付子 agent 成本；角色数量按真实使用迭代。
- **服务 PURPOSE**：角色是长期资产；连续性；成本曲线。

## ADR-105：Lean 默认，角色/剧本按风险升级

- **背景**：完整流程约 2.2× tokens、3× calls、4.4× 时间，且无稳定质量优势；日常必须接近 CC。
- **决策**：仅授权 lab/副本/个人项目根内，小改动直接做（但至少戴 developer hat/检查表）；公司/未授权项目只读分析、返回 patch；多文件/高风险/新项目才升级 requirement/reviewer/architect；不默认全套 handoff。
- **否决**：所有任务都走完整角色链；为了流程而流程。
- **后果**：L1/L2/L3 阶梯；角色只在能捕获问题/阻止假完成时保留。
- **服务 PURPOSE**：成本曲线；角色缩放。

## ADR-106：文件级连续性；state.yaml 与 project.state.json 分工

- **背景**：项目级 state 只能回答“哪个任务/阶段”，不能回答“哪些文件读过/理解/下次只读哪几个”；S2 两臂曾靠 git diff 恢复。
- **决策**：`state.yaml` = 项目生命周期/任务/playbook；`project.state.json` = 文件 hash/已读/理解/session/next；`resume/brief --delta` 只读变更/未知/建议（≤5 文件）；`state update` 只处理 git 变更。
- **否决**：重扫全仓；把聊天全文塞进记忆；把 build 命令塞进 state。
- **后果**：下一次会话不靠 git diff 恢复；delta 启动包 ≤2k tokens。2026-12-10 起 `recipes` 字段与 `--recipe` 已删除，旧 JSON 数据保留但忽略。
- **服务 PURPOSE**：跨公司连续性；文档驱动/可追溯。

## ADR-107：build/run 只走 aiflow 工具 + profile

- **背景**：v6 S1 因 fresh profile 只有 host、target 缺失，手跑 qmake/make 并写项目根脚本；`aiflow build --host/--target` 本来存在，target 走 Profile v2 `build.target`。
- **决策**：profile 是执行层唯一来源；build/run/deploy 只用 `aiflow build/run/deploy`；target 缺失时停下问用户补 `build.target`，不手跑 qmake/make、不建项目根脚本、不手改生成 Makefile。
- **否决**：`project.state.recipes` 作为 build 执行通道；项目根 `build-*.sh`；用 shell 旁路替代工具。
- **后果**：onboard/doctor/conductor 必须提示 target 缺失；qmake adapter 只支持 profile 字段，不新增自定义 make 通道（除非有可复现案例）。
- **服务 PURPOSE**：工具-first；零写入；成本曲线。

## ADR-108：零写入与授权边界（唯一口径）

- **背景**：ARCHITECTURE 说角色只读，ROLES/developer SKILL 说授权根可写；CLAUDE 说“项目/仓库零写入”，文档未定义“授权”。
- **决策**：公司/未授权项目零写入，只读分析、返回 patch；个人 lab/明确授权的项目根内 developer 可直接改，受 profile `write_paths` 与 write guard 约束；公司项目默认 patch-only；guard 拦截即停。
- **否决**：未授权写公司项目；guard 拦截后换 shell/python/heredoc。
- **后果**：写权限只有这一种解释；角色/主 CC 行为按此校验。
- **服务 PURPOSE**：不对公司项目产生影响；可带走。

## ADR-109：不重造原生 CC

- **背景**：aiflow 曾重建 memory/skills/subagents/hooks，维护面过大；项目复盘多次指出“平台吸收”风险。
- **决策**：原生 CC 已覆盖的 memory/skills/subagents/hooks 不重造；aiflow 只做可带走的 purpose/角色/项目证据/硬件执行/零写入。
- **否决**：通用 agent 框架、通用 RAG/图谱、多 harness、自治多 Agent。
- **后果**：新功能先问“原生 CC 是否已覆盖”；覆盖则不建。
- **服务 PURPOSE**：个人工具；可移植；维护成本。

## ADR-110：两条回路、两套 scorecard，禁止单一 proxy gate

- **背景**：token/成本/S2 单点 bug 曾被当成产品判据，角色/理解/零写入退到背景。
- **决策**：回路 1 日常 lean（token/延迟/重复读/0 重问/build/零写入）；回路 2 理解/角色（teach-back、捕获问题、artifact 复用、决策质量）；不混成一个总分。
- **否决**：用单次 A/B、单点 bug、token 数字定义产品价值。
- **后果**：任何指标先问“代表什么用户价值”；代理指标不得成为唯一 gate。
- **服务 PURPOSE**：成本是曲线；理解是最终目的。

## ADR-111：证据优先，禁止假成功/假指标/绕过

- **背景**：曾出现手填 15 calls/30k tokens（实际 75/79,743）、未 build 就宣称完成、guard 拦截后换工具。
- **决策**：结论必须带 file:line/命令/exit code/日志；无证据写 `unknown`；不手填 tokens；guard 拦截即停；单次结果不能证明产品价值。
- **否决**：用 stage finish 手填数字做结论；用“功能存在”证明价值。
- **后果**：NOW 的基线必须带 fast/full 与日期；预算/看板只用真实 usage。
- **服务 PURPOSE**：证据/可追溯；反幻觉。

## ADR-112：方向由用户拍板，AI 只提案

- **背景**：用户原话：“AI 说的感觉又没问题……我也不懂一些东西，就感觉 AI 说的是对的”；多次 pivot 由 AI 主导。
- **决策**：PURPOSE 和重大方向由用户用自己的话确认；AI 起草/分析/给选项；ADR 短、可复评；AI 不单独改 PURPOSE。
- **否决**：AI 单独决定产品方向；把“AI 觉得对”写成用户决策。
- **后果**：新 CC 先复述 PURPOSE；方向问题用 AskUserQuestion 给 2–4 选项。
- **服务 PURPOSE**：让我自己形成理解；个人工具。

## ADR-113：没有真实场景/触发不施工；文档预算

- **背景**：12 角色/UI/RAG/recipes 在验证前扩张；文档膨胀到约 30k 行，读文档比干活久。
- **决策**：新功能必须写 BACKLOG 并满足触发（真实场景/2 项目/2 会话）；默认 3 份 + 按需 3 份 + 账本 2 份 = 8 份；新增文档必须先合并/删除一份；analysis/archive 不进默认。
- **否决**：为看起来完整加功能；新增分析编年史；单次评测调参。
- **后果**：每个新功能先问“哪个真实场景/证据”；不达标就回 BACKLOG。
- **服务 PURPOSE**：个人工具；成本/维护；文档不膨胀。

## ADR-114：Phase 6 收口（recipes/debugger/delta/policy ask/target 发现性）

- **背景**：文档重构后，代码仍保留把 `state` 当构建通道、悬空 `debugger` 角色、全局 GUI 检查表；policy `ask` 被工具忽略。
- **决策**：删除 `--recipe`/`state.recipes` 写入与展示（旧数据忽略）；移除 `debugger`，`bug` 映射 developer；delta 只给 changed/unknown/suggested/next；所有工具把 policy `ask` 当阻断并给 `policy set` 确认路径；onboard/doctor/conductor/build 提示 `build.target` 缺失。
- **否决**：recipes 作为执行通道；新增空角色；ask 只警告不阻断；手跑 qmake/make 绕过 profile。
- **后果**：首次 commit/push 需显式授权；旧 lab 脚本使用 `--recipe` 会 fast-fail；Windows 修复待真机验收。
- **服务 PURPOSE**：工具-first；零写入；成本曲线；证据优先。

## ADR-115：文档作为推理界面（2026-12-10）

- **背景**：文档能约束行为，但新 AI 只会照清单，答不出“为什么这样设计、改动边界、怎样证明理解”；Current/Target 混写导致把目标当事实。
- **决策**：8 份文档按“一个问题一个 owner”分层；新增 `[Current]/[Target]/[Decision]/[Hypothesis]` 标签；`ARCHITECTURE` 放概念模型与强制执行矩阵（唯一“强制”声明）；`OPERATIONS` 放选路 rubric、扩展 recipe、证据协议、接手 6 问；drift guard 测试守章节/术语/注册一致性。
- **否决**：新增第 9 份分析文档；把未实现承诺写成事实；靠长文教程代替 checklist。
- **后果**：说“aiflow 强制 X”前必须查矩阵 `[Current]`；`[Target]` 必须在 BACKLOG 有触发；新 AI 接手需通过 8 题演练。
- **服务 PURPOSE**：证据/可追溯；让我自己形成理解；反幻觉。

## ADR-116：debugger 窄恢复（Target；部分推翻 ADR-114）

- **背景**：`docs/original.md` 原话明确需要调试角色（泄漏/死锁/硬件/并发/断点/日志/内核/偶发）；ADR-114 按“悬空枚举”删除了它。
- **决策**：恢复为 **agent-only、read-only** 诊断角色，只做“证据→竞争假设→判别性验证”，放入 `debug_crash` 的 `hypothesis` stage 替换 developer；`fix` 仍 developer；不新增 stage/剧本。当前状态：`[Target]`，代码阶段实施；在此之前 `bug` 仍映射 developer。
- **否决**：debugger 可 hat（失去独立性）；单独新剧本；空角色占位。
- **后果**：debug_crash 唯一 worker 角色 3→4，仅影响 debug 路径；kill criterion：连续 2 个真实 debug 任务没有捕获 developer 漏掉的假设/假修复 → 撤回。
- **服务 PURPOSE**：角色是长期资产；证据优先；不同公司/项目的调试场景。

## ADR-117：stage finish 失败释放锁（2026-12-10）

- **背景**：finish 校验失败会提前 return，锁留 45 分钟；只能等过期或手工删锁文件。
- **决策**：finish 在 finally 释放 **stage id 匹配**的锁；新增 `conductor lock status/release`；dry-run 不碰锁；不匹配的锁不删。
- **否决**：失败保留锁等过期；静默删任意锁文件。
- **后果**：失败可立即修复后重试；这是单用户重试语义，不是并发安全承诺；45 分钟仍是兜底。
- **服务 PURPOSE**：证据优先；工具不卡人；单用户个人工具。

## ADR-118：全 worker stage 强制 role lifecycle（2026-12-10）

- **背景**：之前只有声明 `execution` 的 stage 强制 role start/end；实际只有 `single_change` 声明，其他剧本可跳过角色。
- **决策**：strict adherence 改为 `role != conductor`；所有 worker stage finish 要求同 task/stage/role 的 role_start + role_end；`execution` 只表达 hat/agent（缺省 agent）；`role end --artifact` 必须指向存在的文件；roles_used 只从 role/conductor 事件统计，不用 stage_start。
- **否决**：用 `execution` 字段决定是否强制；允许无 role start 的 review/架构 stage。
- **后果**：旧脚本/测试需补 role start/end；`lean_escape --lean-reason` 是唯一跳过方式；debugger 恢复后同样强制。
- **服务 PURPOSE**：角色始终存在；反 role theater/假完成。

## ADR-119：packet 自包含 role brief 素材（2026-12-10）

- **背景**：`packet.md` 只有项目快照/阶段表；子角色需要的 SKILL、inputs、预算、禁止项靠主 CC 手拼，容易漏。
- **决策**：packet 增加“角色包”段：stage/role/execution/agent_type、role.yaml、SKILL 路径、read_first、bounded inputs（存在/缺失）、前置产物、预算/model、forbidden_actions、证据规则；packet 仍不是 prompt，主 CC 负责 compact brief。
- **否决**：把 packet 当角色 prompt；在 packet 里塞全文件内容。
- **后果**：packet 有界增长（列表截断）；缺 role.yaml 时显示 MISSING。
- **服务 PURPOSE**：有界上下文；证据优先；减少重复读。

## ADR-120：user_gates 运行时阻断（2026-12-10）

- **背景**：`user_gates` 只校验声明，blocking gate 不阻断，stage 可以绕过用户确认。
- **决策**：blocking gate 映射到 stage（requirement_clarification→requirement；irreversible_action→git/scaffold/docs_git/deploy/flash；environment_facts→brief_doctor/profile/inventory）；`stage start` 未批准即拒；新增 `conductor gate status/approve`，写 `gate_approved` 事件；非 blocking 仍由主 CC 询问。
- **否决**：把非 blocking gate 也硬阻断；自动批准。
- **后果**：requirement/git 等 stage 需先 approve；旧脚本会失败；memory_confirmation 仍是 `[Partial]`（只生成 pending candidates）。
- **服务 PURPOSE**：用户 gate；反假完成。

## ADR-121：删除 chain 执行词表（2026-12-10）

- **背景**：`EXECUTIONS` 声明 `chain`，但没有运行时执行器；文档/剧本可能误以为支持。
- **决策**：从 `EXECUTIONS` 与 playbook schema 删除 `chain`；保留术语解释为“未支持/历史”；部分取代 ADR-104 的 chain 部分。
- **否决**：保留死词表；为词表补一个未验证的执行器。
- **后果**：声明 `execution: chain` 的剧本会被校验拒绝；真正需要多角色顺序时先走 hat/agent 链式 stage。
- **服务 PURPOSE**：反功能幻觉；工具-first；证据优先。

## ADR-122：init 冷启动正确性（2026-12-10/11）

- **背景**：d8007 冷启动发现 profile.name 与 `onboard --name` 不一致；非标准源目录（COMMON/FIRMWARE）导致 `write_paths=[]`；`scan.gaps` 被渲染成 `gaps: []`，doctor 也不提示空 write_paths。
- **决策**：`init_project` 接受 `name` 并由 onboard 传入；渲染 `scan.gaps`；无标准写目录时按“含源码的顶层目录”推断 write_paths（≤5）；doctor 对显式 workspace 但空 write_paths 给 unknown。
- **否决**：默认把项目根整体设为可写；继续丢弃 gaps。
- **后果**：非标准嵌入式布局可直接被 developer 使用；仍需用户确认 target/board；空 write_paths 会显式提示。
- **服务 PURPOSE**：跨项目快速接手；零写入边界仍由 profile/policy 控制。

## ADR-123：冷启动 polish（2026-12-11）

- **背景**：d8007 冷启动 4/5，缺口是入口推断证据弱、run 未声明、`can_run` 与 `fully_ready` 难解释、packet 不显示 brief gaps。
- **决策**：brief 的 entry 若在 `.pro SOURCES` 中出现则 why 标 “+ .pro SOURCES”；qmake v2 profile 加 `run.host` 空骨架；doctor 对空 run / 空 write_paths 给 unknown，并输出 `ready.notes`（host build 与 target/deploy 的关系）；packet 显示 brief gaps、inferred why、doctor notes。
- **否决**：猜 run 命令；把 host build 标成 fully_ready。
- **后果**：冷启动时新 AI 能看到“能构建但还不能部署/运行”的原因；run/debug 仍需用户配置。
- **服务 PURPOSE**：证据优先；快速接手；不假成功。

## ADR-124：memory_confirmation 运行时 gating（2026-12-11）

- **背景**：stage finish 在 ready/verified/approved/done 时自动写 memory，即使 playbook 声明了 memory_confirmation；与用户 gate 语义冲突。
- **决策**：playbook 声明 memory_confirmation 且未 `gate approve` 时，finish 仍成功但**不写 memory**；仍生成 pending candidates，并在 warnings/data 标记 `memory_confirmation_pending`；approve 后才按原逻辑写 memory。
- **否决**：未确认也自动写；finish 直接失败。
- **后果**：记忆写入需要显式确认；旧行为（自动写）只在未声明该 gate 的 playbook 保留。
- **服务 PURPOSE**：用户 gate；反噪音记忆；可追溯。

## ADR-125：去掉非 onboard 的隐式剧本路由（2026-12-11）

- **背景**：`_PLAYBOOK_BY_INTENT` 让 `conductor start --intent change/bug/architecture` 自动选剧本，`chosen_by=fallback`，与“主 CC 给面板、用户选”冲突。
- **决策**：`onboard` 与显式 `--quick` 保留 intent 默认；其他 intent 未给 `--playbook` 时返回失败 + 候选提示，不创建 task、不自动选。
- **否决**：所有 intent 都强制显式（含 onboard）；保留 fallback 只警告。
- **后果**：CC 必须先给 2–3 候选面板；脚本需显式 `--playbook`。`chosen_by=user` 成为非 onboard 的正常路径。
- **服务 PURPOSE**：用户参与选路；反隐式路由；证据可追溯。

## ADR-126：预算硬限制暂关闭（2026-12-11）

- **背景**：d8007 真实 `code_structure` 用了 86 tool calls，但 role 预算 30 取 min，导致必须 `--allow-budget`；预算数字来自早期小样本，未用真实项目校准。
- **决策**：`vault/personal/budgets.yaml` 支持 `enabled: false`；个人 vault 当前关闭硬限制。代码默认仍为开启（测试/未来），关闭是配置选择，不是删除机制。
- **否决**：继续用未校准数字硬拦真实分析；直接删除预算代码/测试。
- **后果**：真实任务不再被预算卡住；`--allow-budget` 暂不需要；等真实数据后再校准并启用。手填 token 仍标 `unknown`，不作为结论。
- **服务 PURPOSE**：不拿 proxy metric 当 gate；证据优先；工具不卡人。

## ADR-127：任务归属门（2026-12-11）

- **背景**：AI 用“验证角色流程”作为理由，提议分析真实项目 d8007 的显示链接；该工作没有 aiflow 交付物，属于跑歪。
- **决策**：任何任务先分 A 开发 aiflow / B 用户项目工作 / C 验证实验；A 才改 aiflow，B 只产出项目结论/patch，C 必须说明验证哪个能力；答不出“做完 aiflow 有什么可验证影响”就停。
- **否决**：拿真实项目当合成测试；用“验证”包装项目分析；为多跑一轮造任务。
- **后果**：新 AI 开工前先说 why/impact；NOW 不再列“为验证而做”的项目任务。
- **服务 PURPOSE**：反流程表演；证据优先；不跑歪。

## ADR-128：debugger 窄恢复实现（2026-12-11）

- **背景**：ADR-116 决定恢复 agent-only/read-only debugger，放在 `debug_crash/hypothesis`；此前只有计划。
- **决策**：新增 `vault_seed/roles/debugger`（role.yaml/SKILL/evals），注册到 `ROLES`/state schema；`debug_crash` hypothesis 改用 debugger，`fix` 仍 developer；`bug` 意图映射 debugger；debug_crash 唯一 worker 角色 3→4。
- **否决**：debugger 可 hat；新增独立 debug 剧本；让 debugger 改代码。
- **后果**：debug 路径多一个独立诊断角色；kill criterion 见 ADR-116（连续 2 次没捕获 developer 漏掉的假设则撤回）。
- **服务 PURPOSE**：角色是长期资产；证据优先；真实调试场景。

## ADR-129：vault seed 升级/漂移（2026-12-11）

- **背景**：`ensure_vault_seeded` 只补缺失目录，不补新文件/不更新；d8007 前真实 vault 的 developer SKILL 残留旧 `--recipe`，只能手工同步。
- **决策**：vault 根写入 `.seed-manifest.json` 记录 seed 哈希；`seed_status` 区分 missing/current/outdated/modified/drift-unmanaged；`setup --seed-upgrade --yes` 只复制 missing 与未改动的 outdated，modified 需 `--force`；`ensure_vault_seeded` 额外补缺失文件（不覆盖）。
- **否决**：自动覆盖用户改过的资产；无 manifest 时猜测是否安全。
- **后果**：seed 变更可安全同步；用户改动不会被静默覆盖；legacy vault 首次需 `--force` 或先记录 manifest。
- **服务 PURPOSE**：可带走资产不漂移；证据优先；不破坏用户修改。

## ADR-130：test_run 剧本与 transcript usage 归因（2026-12-11）

- **背景**：`FAMILIES` 已允许 `test`/`deliver`，但 `vault_seed/playbooks/` 没有对应剧本，`tester`/`git` 角色从未被派发；下一次真实测试缺结构化证据。同时 token 仍靠手填或旁路 `usage import`，无法回答“这次测试花了多少、花在哪个 stage/role”。
- **决策**：新增 `test_run` 剧本（family=test，variant=run；plan=tester，execute/report=conductor；execute 用 `aiflow test run` 归一化 `test-run.json`）；`INTENTS` 增加 `test`，映射 `test_run`/`tester`，phase 不改写；`usage import` 支持 `--latest`（按 CC 项目目录发现最新 transcript）、`--cc-project-root`、`--since/--until` 时间窗、`--force` 重导、默认并入 `<session>/subagents/*.jsonl`（`--no-subagents` 可关），并按 transcript/task/stage/role 去重；`conductor stage finish --usage-*` 从最近一次 `stage_start` 时间戳起自动归因到当前 task/stage/role。
- **否决**：自动 hook 读取每个会话（需改 hooks 安装面，先不扩大）；手填 token 当真实成本；同一刀顺手做 deliver/git 接线。
- **后果**：下一次真实测试可走 `test_run` 并有 stage 级 token 账；usage 仍是显式参数（不传不导），跨会话 stage 需分别导入；deliver/git 仍 `[Target]`。
- **服务 PURPOSE**：角色按剧本缩放；连续性（测试证据外置）；成本曲线可度量；证据优先。
