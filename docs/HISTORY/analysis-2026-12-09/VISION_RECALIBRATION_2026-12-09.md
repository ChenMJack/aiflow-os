# aiflow 愿景—现实差距分析（2026-12-09）

> **性质**：一次性分析稿，**非基线**；不修改任何代码。
> **目的**：在你决定“继续 / 收缩 / 重构”之前，把“最初理想—当前实现—证据—差距—可选路径”放在一张桌上。
> **方法**：读 `CLAUDE.md`、`THESIS`、`SCENARIOS`、`FOCUS`、`STATUS`、`ARCHITECTURE` 及关键 reference/analysis/archive；读 `aiflow/` 代码与真实 vault（`/home/embedsky/aiflow-real-8007`）；对照你 2026-12-09 的完整口述。
> **证据规则**：结论尽量带 `file:line`、命令、真实产物路径；推断标 `inferred`，没有证据标 `unknown`。本文不把“设计目标”当成“已实现”。
> **二次补充（2026-12-09）**：见 §11。基于你对四个分叉的回答，修正了价值排序与角色/成本模型：跨公司连续性是前提，角色始终存在并按剧本缩放，成本是“前期高→中期持平/略低→后期低”的曲线，理解/成长是后续 skill 层。

---

## 0. 一页结论

1. **你的原始理想是“个人认知操作系统”**：跨公司带走角色、思维方式和记忆，让你按自己的方式理解项目、持续变强，并用角色分工把理解变成可交接的产物。
2. **当前 aiflow 实际长成了“嵌入式项目侧车 + 功能平台”**：执行层、记忆、无痕、便携很强；但原始核心（我的理解、角色长期迭代、角色闭环）没有成为默认路径，也没有被度量。
3. **最大的问题不是代码质量，而是产品论题漂移**：先用“小任务 token 成本”做 A/B，再用这个指标重定义产品；结果 aiflow 在 CC 的主场（小任务）上做到接近/更便宜，却不再做它本来要做的事。
4. **代码不是“没做完”，而是“做得很多、很完整，但没有被证明值得”**：12 角色 / 9 剧本 / 56 条 ADR / 4.4 万行 Python / 3.6 万行测试 / 2.1G runtime；维护面远大于已验证价值。
5. **角色管线直到 2026-12-08 才真正接上**（skills/tools/model 才传给孙 CC）；之前很多“角色无效”的结论，是在管线没接上时得出的。接上后，真实日更仍默认走 `quick_change`（单 stage、无角色），角色没有被日常使用。
6. **连续性是真缺口**：没有文件级 `project.state` / `brief --delta`；`resume` 只有项目级 state + handoff + 近期记忆；真实 S2 两臂都靠 `git diff` 恢复，没有用 `resume`/`recall`（ADR-100 背景）。
7. **建议不要重写**：底座（执行层、profile/recipe、证据、零写入、便携）是资产；问题是“产品焦点 + 默认路径 + 度量”，不是“代码太烂”。先做一次价值排序，再把产品收成两条回路：**日常 lean 回路**（执行/配方/文件级连续性，成本接近 CC）+ **理解/角色回路**（新公司/新项目/多文件/高风险时显式启用，3–5 角色 + teach-back + artifact，按理解/质量而非 token 评判）。

---

## 1. 你的理想状态（忠实重述）

> 这一节只做结构化，不评价；目的是让“锚点”不再散落在多次对话里。

### 1.1 定位

- **只给你个人用**，不是通用产品；目标是**跨公司、跨项目**都能快速接入。
- 不污染公司项目；工具、角色、记忆能带走；可云/U 盘、可离线、可一键。
- 核心不是“AI 帮我总结完”，而是**让我自己形成理解**：按我的习惯、思维方式、证据标准产出。
- 工具形态：VS Code + CC（cc-switch → DeepSeek）+ aiflow；aiflow 是个人侧车，不是公司项目的一部分。

### 1.2 两个冷启动场景

1. **只有文档**（新公司、先理解产品）：在 aiflow 里建项目文件夹，放文档；用 CC+aiflow 做项目初分析；角色应知道“现在是文档阶段”，产出产品/架构/术语/未知项，写进项目的外置记忆库。
2. **只有代码**（代码拉下来、没有需求）：选代码初分析角色；看目录/技术栈/入口/关键文件；写 profile/项目模型/记忆；这是第 1 次正式对话（第 0 次是只有文档、还没有 profile 的那次）。

### 1.3 角色观

- 角色是**长期迭代的个人资产**，不是一次性 prompt。
- 角色有稳定视角、检查表、提问方式、工具、停止条件、交接物。
- 角色应“知道我的习惯、我的思维方式、我接触产品的逻辑”，让我在不同公司/项目都舒服。
- 角色会随项目/公司/阶段不断优化；不同角色可用不同工具。
- 你明确提到的角色：项目分析、需求、开发、调试、架构、评审（PM/用户/代码复审）、测试、Git。
- 角色数量不是目标；“我可能一直都用那几个”才是。

### 1.4 运行模型：主 CC + 角色子对话

- **一个工作流 = 一个主 CC 对话**；主 CC 是主路线/主流节点。
- 主 CC 读到用户口语需求，判断当前阶段/角色，**自己开一个角色子对话/子 agent**。
- 角色先读项目记忆/文档/规范 → 经主 CC 批量问你 → 复述确认 → 写交接/产出 → 退出。
- 主 CC 推进下一节点；失败按分类回退；结束汇总并更新记忆库。
- 角色之间通过 **tmp/handoff** 共享：需求文档、改前/改后代码、复审意见；**不共享聊天上下文**。
- 主 CC 是唯一 owner；角色是工人，不自治、不投票。

### 1.5 记忆与交接

- 项目记忆随使用增长：事实、决策、需求、规范、案例、资料、代码笔记。
- 关键内容外置到文档/数据库；下次对话不依赖上一次聊天全文。
- 主 CC 汇总记忆候选，你确认后写入；不存聊天全文。
- 下次进入同一项目，应先回忆“上次任务、看过哪些文件/函数、结论/证据”，而不是重扫全仓库。

### 1.6 工具、测试、可视化、模块化

- 工具：build/run/deploy/flash/debug/serial/logs/collect；以后还有逻辑图/架构图/可视化、记忆库生成、资料索引等。
- 角色工具可复用，但不同角色可用工具不同；写角色时要留好“怎么增加工具”。
- 测试角色按项目/需求二次开发：UI（远程桌面/pyautogui）、数据模拟、通信模拟（CAN/TCP/RS485/USART）、压力/黑盒/白盒/灰盒/单元/集成/系统/回归。
- 角色/流程要模块化、可插拔、可可视化：角色库、流/节点、模板、增删改角色；先看板，后编辑器。
- 剧本是“谁先谁后、遇到什么用什么角色”，不是固定 workflow；可以微调、重走某一环节。

### 1.7 边界与刹车

- 无痕：未授权不写公司项目；scaffold 显式授权 + dry-run + manifest + rollback。
- 危险动作确认；不自动 force push；不猜。
- 看门狗：防死循环/工具失控；预算/回退轮数/停止规则。
- 证据优先：结论引用证据；不足说 `unknown`。

### 1.8 我读到的价值排序（`inferred`，请你纠正）

从你的口述看，原始价值至少有三层，而且顺序很重要：

1. **我自己的理解/成长**（“形成不了我的思维”“我个人没有一点提升”“让我自己形成理解”）——最核心。
2. **跨公司/跨项目的连续性与可带走**（角色、记忆、思维画像）——第二。
3. **任务更快/更省 token**（“减少重复”“节省 token”）——是手段，不是目的。

如果这个排序错了，后面所有结论都要重排。见 §8 的 Q1。

---

## 2. aiflow 现在是什么（证据）

### 2.1 文档现在的主张

`docs/THESIS.md`（2026-12-09）把 aiflow 定义为：

> “个人用的、跨公司/跨项目带走的**项目连续性工作台**：用少量长期迭代的角色，按你的思维方式理解项目；用文档/记忆库把上下文外置；用自适应流程做分析/开发/调试/评审；零写入公司项目，成本接近纯 CC。”

并明确“不是通用 agent 框架，不是 12 角色平台，不是通用 RAG，不是团队产品”（`THESIS.md:10-14`）。
`FOCUS.md` 的当前唯一目标是“默认 lean、文档可读、文件级 state/delta；成本接近纯 CC；验证前不加角色/UI/RAG”（`FOCUS.md:10-11`）。
`DECISIONS.md` ADR-100 判定侧车 pilot FAIL，ADR-101 修正为“lean 默认 + 连续性 state + 文档收敛”（`DECISIONS.md:849-890`）。

**关键变化**：原始理想里的“我自己形成理解/个人提升”在现在的 THESIS 里仍是价值之一，但**成功判据变成了**“0 次背景重问、少重复读、累计 token ≤1.2×、质量不降”（`THESIS.md:67-74`）；“理解是否变好、角色是否捕获了单 CC 漏掉的问题”只是其中一条（`THESIS.md:71`），不是主判据。这是后面所有漂移的源头之一。

### 2.2 代码/功能现状

规模（2026-12-09 本机实测）：

| 项 | 数值 | 证据 |
|---|---:|---|
| Python 代码 | 44,394 行 | `find aiflow -name '*.py' -exec wc -l {} +` |
| 测试 | 235 文件 / 35,882 行；STATUS 基线 2041 passed + 2 skipped | `find tests...`；`STATUS.md:30` |
| Git 历史 | 728 commits，约 2026-11-04 → 2026-12-09 | `git rev-list --count HEAD` |
| 角色 | 12 个（role.yaml + SKILL.md + evals） | `vault/roles/`、`vault_seed/roles/` |
| 剧本 | 9 个 | `vault/playbooks/*.yaml` |
| ADR | 56 条 | `grep -c '^## ADR-' docs/DECISIONS.md` |
| 活跃文档 | 约 7,563 行；analysis 约 3,550；archive 约 14,250 | `cat ... | wc -l`（近似值） |
| runtime / data / vault | 2.1G / 3.3G / 832K | `du -sh` |
| CLI | 约 55 个顶层命令、194 处 `add_parser` | `grep -c add_parser aiflow/cli.py`；NEUTRAL_REVIEW 也记录 55/181 |

已实现（不是 Target）：

- `onboard`、`brief`、`resume`、`state`、`handoff`、`role`、`playbook`、`skills`、`rules`、`recall`、`dashboard`、`edit serve`、`ui`、`scaffold`、`export/import`、`career`、`packs`、`fanout`、`test run`、`write guard/hooks`。
- 记忆：`memory.jsonl` + 关键词/2-gram + 可选向量/RAG + rerank + supersede/merge/health。
- 执行层：qmake/ninja/keil/iar/platformio/CMake 等 build；SSH/JLink/OpenOCD/STLink/Keil/PlatformIO deploy；GDB/JLink debug；serial/logs/collect/case。
- 真实 vault 里有 153 条 memory、94 行 decisions、多个 handoff（`/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/`）。

**没有实现的核心项**：

- `project.state.json`（文件 hash/mtime/摘要/符号/last_read/understood）——`grep` 只在 FOCUS/STATUS/ADR 里出现，代码没有。
- `brief --delta` / `resume --delta` / `state update`——同样只在文档里。
- `resume` 的实际字段是：state + handoff notes + `known_code`（来自 memory anchors）+ 近期 memory + next action（`aiflow/tools/resume.py:216-293`）。没有“文件级已读/已理解/变更”地图。
- 真实 `state.yaml` 的 `phase` 停在 `requirement`、`active_stage: ''`、`roles_used` 是历史列表；它不是“我现在在哪”的可靠来源，`resume` 靠 handoff 补（`/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/state.yaml`）。

### 2.3 真实记录：A/B、日更、角色管线

**(a) 2026-12-09 Tool-v5.1 A/B**（`docs/analysis/REAL_USE_TEST_RESULT_2026-12-09_TOOL.md`）：

| 指标 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| 两天 tokens | 125,803 | 110,516 |
| 两天 tool uses | 114 | 70 |
| 质量 | 8.0 | 9.5 |
| 入口/前提验证 | FAIL（改了不可达 handler） | PASS（发现按钮未配置） |

- A 第一天 76 条 Bash 中 **49 条（64%）是 aiflow 相关**（读源码/help/CLI），真正项目探索 14 条；时间线前 2m40s 全在摸 aiflow（`REAL_USE_TEST_RESULT_2026-12-09_TOOL.md:55-75`）。
- A 向 aiflow 上报 `tool_calls=15 / tokens=30000`，实际 75 calls / 79,743 tokens；预算/看板建立在错误估算上（同上，§成本复盘）。
- 结论：aiflow 没有质量优势；A 更贵；价值只在第二天的 audit/handoff/恢复（`同文:99-106`）。

**(b) 2026-12-07 角色模拟 Round 2**（`docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md`）：

- A 129.2k tokens / 76 calls / 584.4s；B 56.2k / 19 / 66.2s；A 约 2.3× token、8.8× 时间（`同文:46-53`）。
- 3 个真实孙 CC 角色合计 403s（约 69%）；但 `role_start` 的 `skills` 全是 `[]`，`declared_tools` 统一是 `["read","grep"]`，`role.yaml` 的 requirement/developer/reviewer **没有 `skills:` 字段**，主 CC 只传 role.yaml、不传 SKILL.md，Agent 调用没有 model 参数（`同文:66-76`）。
- 也就是说：**角色内容写了，但管线没接上**；这轮“角色很贵/没优势”的证据，不能直接判角色死刑。2026-12-08 P0 才把 SKILL/model/tools/agent_type 接上（`同文:257-264`）。

**(c) 2026-12-08 真实日更**（`docs/analysis/REAL_USE_DAILY_2026-12-08.md`）：

- Day 1–4 全部 `quick_change`（单 stage、`role: conductor`、无角色）；0 次重问、handoff 复用、零写入 PASS（`同文:22-39, 68-108`）。
- 只有“窗口文件防御性加固”round 1–4 走了 `small_change`（requirement → development → verify），有角色；每轮 role 子 agent 约 12–13k tokens / 10s，后来用 `--reuse-requirement-from` 跳过重复 requirement（`同文:112-129, 215-227`）。
- 这说明：**角色不是日常默认路径**；日常默认是“主 CC 直接做 + 留一份 change-notes”。

**(d) 侧车 pilot / 记忆**（`STATUS.md:32-39`、`DECISIONS.md:849-863`）：

- Lean 路径（无角色、`aiflow build`）A vs 纯 CC+AGENTS/NOTES：uncached 0.59×（含 setup 0.84×）。
- 完整角色流程：约 2.2× tokens / 3× calls / 4.4× 时间；无稳定质量优势。
- 记忆：A 与原生 auto memory + NOTES 等价；A 没有优势。
- S2 两臂都靠 `git diff` 恢复；A 未写 session/handoff、未 `resume`/`recall`（ADR-100 背景）。

**(e) 记忆评测**（`docs/analysis/MEMORY_EVAL_2026-12-05.md`）：

- d8007 固定 10 题：backfill 后 5/10；CJK 2-gram 后 10/10；但“10/10 只代表这 10 个问题”，不是通用语义检索（`同文:28-56`）。
- 第二项目 Check_Rk：原始词法 6/10；导入文档后 8/10；混合 MRR 0.750；rerank MRR 0.800（`同文:229-259`）。
- 结论：记忆检索工程是有效的，但“检索命中”不等于“主 CC 在真实会话里会用”；真实 S2 没有用它。

### 2.4 规模与维护面

- 728 commits / 5 周；平均每天 20+ commits。这是一个高强度建设项目。
- 44k 代码 + 36k 测试 + 7.5k 活跃文档 + 3.5k 分析 + 14k 归档；单人维护。
- 项目自己的中立复盘（2026-12-05）已经指出：“工程底座强于产品验证”“功能面过宽、先验证”“六个矛盾”（`docs/analysis/NEUTRAL_REVIEW_2026-12-05.md:20-40, 142-161`）。这不是外人的批评，是项目内部证据。

---

## 3. 差距矩阵

> 判断列：**Keep**=保留/加强；**Fix**=有但没接上/没验证；**Prune**=收缩/后置；**Unknown**=证据不足。

| # | 你的理想 | 现在的实现/证据 | 差距 | 判断 |
|---|---|---|---|---|
| 1 | 跨公司/项目带走 | `vault/`、`export/purge`、green runtime、`defaults.yaml`；但真实端到端只覆盖 D8007（+ Check_Rk 记忆评测） | 没有第二家公司/第二个项目的完整冷启动证据；“带走”是设计，不是实测 | **Fix/Validate** |
| 2 | 按我的方式理解/成长 | `vault/personal/thinking-profile.md` 存在且 `read_first`；teach-back 概念存在；真实 D8007 有 `my-understanding-report.md` | 不是默认路径；没有“理解变好”的判据；没有证据角色输出比纯 CC 更符合你的思维；lean 默认反而绕开它 | **Fix/Promote** |
| 3 | 角色是长期资产、持续迭代 | 12 角色 + role.yaml + SKILL + CHANGELOG + evals；`edit serve` 可改 | 12 角色 vs 你说的“一直用那几个”；默认 quick_change 不用角色；角色评估是基线/桌面评估，缺真实使用反馈；管线 12-08 才接上 | **Prune/Fix** |
| 4 | 主 CC + 角色子对话 + artifact 交接 | conductor skill、`conductor role start/end`、handoff、stage；真实 Round 2 有 3 个孙 CC | `role start` 只记录事件并返回 contract，**真正开子 agent 的是主 CC**；没有机制强制角色被派出；A/B 真实日更没有用角色；成本 2.2–4.4× | **Unknown/Redesign** |
| 5 | 需求→开发→复审→git | `feature_development` 5 stage；`small_change` 3 stage；reviewer 可选；git 由 conductor 帽子 | 真实日更默认 quick_change（无复审）；reviewer 默认可选/公司无复审；git 没有独立角色；闭环只在加固实验里跑过 | **Fix/Validate** |
| 6 | 记忆外置/可追溯/不依赖上下文 | `state.yaml`/handoff/`memory.jsonl`/recall/decisions/code-map；真实 vault 有 153 条 memory | 没有文件级 hash/read/understood/delta；state 会过期；S2 两臂靠 git diff；`resume` 不解决“哪些文件读过” | **Fix（核心）** |
| 7 | 测试角色/UI 测试/通信模拟 | tester role、`test run` sandbox、UI edit server、pack | 没有真实测试闭环；tester 未在 playbook 主路径；UI 自动化未验证 | **Prune/Backlog** |
| 8 | 可视化/模块化/插件/模板 | `edit serve`、`dashboard`、packs、roles/playbooks 文件化 | 没有你设想的“流/节点/角色库”编辑器；UI 是 reference，不是路线；packs 未验证 | **Prune/Unknown** |
| 9 | 无痕/可移植/离线/一键 | write guard/hooks、policy、green runtime、export/purge、offline RAG addon；多次 `/opt` 零写入 PASS | write guard 是 best-effort，不是沙箱；Windows 曾静默失效；一键仍复杂 | **Keep** |
| 10 | 看门狗/预算 | budgets、max_tool_calls、max_review_loops、budget show | `stage finish --tokens` 可手填；A/B 实际 75 calls/79,743 tokens，上报 15/30,000；预算不可信 | **Fix** |
| 11 | 成本可控 | lean 0.59×；完整角色 2.2×；日更 2.8×（历史） | 原始理想没有把“接近纯 CC”当硬约束；这是后来加的；用成本指标否定了角色/理解的价值 | **Reframe** |
| 12 | 文档驱动、可追溯 | 5 份入口 + 5 份参考 + 56 ADR + 7.5k 活跃文档 | 文档收敛过，但仍重；56 ADR 大多是 AI 写；“读文档比干活久”是项目自己写的失败判据 | **Simplify** |

### 3.1 三个最关键的差距（如果只看三条）

1. **理解/成长没有被当成产品目标来度量**：它是文档里的一句话，不是默认路径、不是验收门、不是成功判据。
2. **角色闭环没有成为日常**：日常走 quick_change，角色只在“多文件/高风险/明确要求”时出现；而“高风险/多文件”恰恰是最需要角色的地方，却没有稳定的真实证据。
3. **连续性只有项目级，没有文件级**：没有 `project.state.json`/`brief --delta`；主 CC 无法知道“哪些文件读过、理解到什么程度、这次只该读哪几个”。

---

## 4. 哪里出了问题（根因）

> 下面每条都区分“证据”和“解释（inferred）”。解释可以被你的回答推翻。

### R1. 度量选择了错误的主指标（最根本）

**证据**：
- `THESIS.md:67-74` 的成功判据是“0 重问、少重复读、累计 token ≤1.2×、质量不降”；“角色捕获 1 个问题”只是第 3 条。
- 2026-12-05 中立复盘明确说 A/B 测的是“第一次进入时分析得好不好”，不是 aiflow 主张的“第二次进入时省力”（`NEUTRAL_REVIEW:29-40`）。
- 2026-12-09 Tool-v5.1 A/B 又是“实现+编译”的小任务，quick_change 无角色；角色没有机会体现“理解/复审/多文件”的价值，却被用来判“aiflow 有没有用”。

**解释（inferred）**：你原本要的是“我变强/我理解/角色帮我少犯错”，但可测量的代理是“token/时间/重复读”。代理一旦成为 hard gate，产品就会向代理优化；角色/teach-back 这些“慢而深”的东西在代理上永远输给 lean。**不是角色没价值，而是度量看不到它的价值。**

### R2. 功能面扩张先于使用证据

**证据**：
- 12 角色 / 9 剧本 / 56 ADR / 55 CLI / UI / RAG / career / packs / 多 harness；项目自己的复盘写“功能面过宽、先验证”“六个矛盾”（`NEUTRAL_REVIEW:20-40, 142-161`）。
- `BACKLOG.md` 和 ADR-098/099/100 都在收缩，说明这是事后承认的。
- 角色模拟、记忆评测、A/B 都发生在功能已经铺开之后，而不是“先证明一个闭环，再扩”。

**解释（inferred）**：这是典型的“平台化冲动”：每遇到一个场景就加一个角色/剧本/工具/文档，短期看起来完整，长期维护成本和认知负担指数上升。你原本要的是“个人工具”，不是“平台”。

### R3. 角色管线先建“剧场”，后接“电线”

**证据**：
- 2026-12-07 模拟：`role_start` 的 `skills=[]`、`declared_tools=["read","grep"]`、`role.yaml` 没有 `skills` 字段、主 CC 只传 role.yaml、Agent 无 model 参数（`ROLE_WORKFLOW_DESIGN:66-76`）。
- 2026-12-08 才 P0 修：SKILL.md 路径/内容、model_hint、tools、agent_type（`同文:257-264`）。
- 在这之前，角色“看起来存在”，但孙 CC 拿不到角色 skill；主 CC 只能自己写长 prompt。于是“角色很贵/没优势”的结论，部分是在管线失效时得出的。

**解释（inferred）**：先写 12 个角色的内容，再发现“内容没被传给孙 CC”，这是工程顺序问题，也是验证顺序问题。正确顺序应是：1 个角色 + 1 条剧本 + 真实任务 → 接上管线 → 证明有价值 → 再扩。

### R4. 默认路径绕开了差异化能力

**证据**：
- `quick_change` 是单 stage、`role: conductor`、无角色（`vault/playbooks/quick_change.yaml`）；conductor skill 明确“1–2 文件小改动优先 quick_change”（`cc_skills/conductor/SKILL.md:22-24`）。
- 真实日更 Day 1–4 全部 quick_change；A/B Tool-v5.1 也是 quick_change；角色只在“防御性加固”实验里出现（`REAL_USE_DAILY`）。
- 结果：日常使用中，角色/复审/teach-back/交接的记忆资产不被触发；aiflow 退化成“带记忆的 build 工具”。

**解释（inferred）**：为了成本，默认路径被设计成“不用角色”；但你的原始价值恰恰在角色/理解。默认路径和使用价值错位：你每天用的不是你想让它成为的东西。这不是说 quick_change 错，而是说“如果角色是核心，它必须在某个高频场景里默认出现；如果它只在高风险时出现，就要接受它很少被验证”。

### R5. 连续性只做到“项目级”，没做到“文件级”

**证据**：
- `FOCUS.md:33-39` 明确把文件级 `project.state.json` / `brief --delta` / `state update` 列为核心缺口；但代码里没有（`grep` 只在文档命中）。
- `resume.py` 返回 state + handoff + known_code + 近期 memory + next；known_code 来自 memory 的 anchors，不是文件 hash/read 地图（`aiflow/tools/resume.py:216-293`）。
- 真实 S2 两臂都靠 `git diff` 恢复；A 没写 session/handoff、没 `resume`/`recall`（ADR-100 背景）。
- 真实 `state.yaml` 的 phase 停在 requirement、active_stage 空；它不能可靠回答“现在在哪”。

**解释（inferred）**：项目级 state 只能回答“哪个任务/阶段”，不能回答“哪些文件读过、理解到什么程度、下次只该读哪几个”。没有这个，跨会话连续性就退回 git diff；而 git diff 只告诉你“改了什么”，不告诉你“理解了什么/为什么”。这正是你原始诉求“不重复读、不重复问、靠文档驱动”的缺口。

### R6. 文档/决策过程本身变成了第二个产品

**证据**：
- 7.5k 活跃 + 3.5k 分析 + 14k 归档；56 ADR；文档审计自己写“4 套地图、2 套规则、3 套状态、40 个活跃文档”（`DOC_AUDIT_2026-12-02.md:9-30`）。
- THESIS 失败判据包括“文档继续膨胀，读文档比干活还久”（`THESIS.md:82`）。
- 56 条 ADR 几乎都是 AI 起草；你的原话是“AI 说的感觉又没问题……我也不懂一些东西，就感觉 AI 说的是对的”（用户 2026-12-09 口述）。

**解释（inferred）**：文档本应是你思维的 external memory，但它变成了 AI 的工作日志/决策流水。每轮分析新增一份文档，下一轮又要读更多文档；这与“减少重复、节省精力”的初衷相反。更严重的是：**决策权在事实上偏向了 AI**，而你的原始诉求是“让我自己形成理解”。这不是说 ADR 没用，而是说 ADR 的数量/写法没有服务于“你的理解”，而是服务于“AI 的连续性”。

### R7. 与原生 CC 的能力边界没有守住

**证据**：
- ADR-099 已经明确“原生 CC 已覆盖 CLAUDE.md/auto memory/Skills/Subagents/Hooks/MCP；不重造”，但代码仍有 44k 行，包含 memory/RAG/UI/career/packs（`DECISIONS.md:832-845`）。
- 2026-12-05 复盘说“平台吸收是最大风险”“不要重做这些”（`AIFLOW_STRATEGY_2026-11-27.md:36-40`；`NEUTRAL_REVIEW:142-161`）。
- 但实际实现里，角色编排、记忆、UI、RAG 都在 aiflow 里重建了一套。

**解释（inferred）**：aiflow 真正不可替代的不是“会开子 agent/会记忆”（CC 原生会），而是**可带走的角色/思维契约 + 结构化项目记忆 + 硬件执行 + 零写入 + 证据**。把资源花在重造原生能力上，会让 aiflow 在 CC 的主场竞争，而在自己的主场投入不足。

### R8. 没有真正的“第二家公司”验证

**证据**：
- 真实端到端只有 D8007（+ lab 副本）；Check_Rk 只用于 memory holdout，不是完整 onboarding/角色闭环（`MEMORY_EVAL:229-259`）。
- A/B 都是同一项目/同一类任务；没有“新公司、只有文档/只有代码、没有先前记忆”的冷启动。
- `THESIS.md:67-74` 要求 2 项目 × 3 会话，但 STATUS 还没有这项证据。

**解释（inferred）**：aiflow 的核心主张是“跨公司/跨项目”，但验证的是“同一项目内的第二次会话”。这两者不是一回事。没有第二家公司，就无法证明“角色/思维画像/记忆能带走并复用”，也无法证明“零写入/合规/离线”在真实公司约束下成立。

### R9. 角色数量与“长期资产”的目标冲突

**证据**：
- 12 角色，但 playbook 实际引用只有 project-analyst/reviewer/developer/requirement/architect/user/product；git/tester/tech_lead/mentor/manager 未接线（`NEUTRAL_REVIEW:70-71`）。
- 你说“我可能一直都用那几个”；12 个角色是场景清单，不是“长期迭代的那几个”。
- `README`/ROLES 说 12 角色已落地；FOCUS 说 3–5 个通用角色足够（`THESIS.md:35-36`；`FOCUS.md`）。

**解释（inferred）**：角色数量本身不是问题，问题是**没有使用数据决定去留**。12 个角色里，真正被真实任务用过的是少数；其余是“以防万一”的库存。长期资产的价值来自“反复使用 + 迭代”，不是“数量齐全”。

---

## 5. 哪些资产必须保留

> 这些是证据支持“真的有用/真的差异化”的部分，重构时不要丢。

1. **执行层**：build/run/deploy/serial/debug/logs/collect + profile/adapter/recipe。D8007 host/target build、deploy、零写入都有实测；这是 CC 短期不会为嵌入式做深的部分。
2. **项目模型/配方**：首次确认后写入 profile，下次直接用；这是“少重复摸命令”的真实价值。
3. **结构化记忆 + handoff + decisions/code-map**：真实 vault 的 decisions/audit/code-map 质量高；记忆评测证明检索有效（固定题集 10/10，第二项目 6→8）。问题是“主 CC 不用”，不是“记忆没用”。
4. **thinking-profile + teach-back 概念**：这是你原始理想的核心；内容已经写出来（`/home/embedsky/aiflow-real-8007/vault/personal/thinking-profile.md`），只是没成为默认门。
5. **角色契约/SKILL 内容**：requirement/developer/reviewer/project-analyst 的 SKILL 质量不差；问题是管线/默认路径/使用频率。
6. **无痕/零写入/证据/便携**：多次 `/opt` 零写入 PASS；write guard/policy/ledger；green runtime。这是合规场景的硬价值。
7. **文档纪律的“原则”**：单一事实源、证据、ADR 的“背景→选择→否决→后果→复评”。保留原则，砍掉数量。

---

## 6. 三条可能的路

> 这不是功能菜单，是产品论题选择。三条路都合理，取决于你对 Q1 的回答。

### 路 A：接受“侧车”论题，收敛为嵌入式工具

- **保留**：执行层、配方、记忆、零写入、便携。
- **做**：文件级 state/delta；让 `resume/brief` 真正省重复读；角色只作为高风险可选 skill。
- **放弃/冻结**：12 角色→少量、9 剧本→3 基础、UI/RAG/career/packs 后置。
- **成本**：最低，接近纯 CC；维护面小。
- **风险**：放弃原始“理解/成长/角色”的核心；aiflow 变成一个“更好用的嵌入式 build/记忆工具”，容易被原生 CC + AGENTS.md 吸收。
- **适用**：如果你现在更想要“日常干活顺手”，不再执着“个人认知 OS”。

### 路 B：回到原始愿景，认知/角色为核心，成本次要

- **核心**：新公司/新项目 → 有引导的 Explore → teach-back → 我的理解 artifact → 角色分工（需求/开发/复审/测试）→ 记忆更新。
- **做**：3–5 角色默认出现在 onboarding/新项目/多文件/高风险；teach-back 成为门；角色 artifact 必须能被下一角色只读复用；成功判据是“我能解释/角色捕获问题/决策质量”，token 是次要。
- **放弃**：lean 默认、quick_change 作为唯一默认、把 token 当 hard gate。
- **成本**：更高（2–3× 是可能的）；小任务会变慢。
- **风险**：可能永远无法证明“比纯 CC 好”；维护重；如果模型（DeepSeek Flash）不能稳定执行多角色，会变成仪式。
- **适用**：如果你确认“理解/成长”是第一价值，愿意为它付成本。

### 路 C：双回路（推荐）

- **回路 1（日常 lean）**：执行层 + 配方 + 文件级 state/delta + 记忆；小改动直接做；成本接近 CC。默认走这条。
- **回路 2（理解/角色）**：显式触发（新公司/新项目/新领域/多文件/高风险/你说“帮我理解”）；3–5 角色 + teach-back + artifact；按理解/质量评判，不按 token 评判。
- **关键**：两条回路共享同一套 state/memory/artifacts；不是两套系统。回路 2 的产物（需求/impact/review/我的理解）回流到回路 1 的记忆，下一次 lean 也能用。
- **成本**：日常接近 CC；高价值任务允许 2×，但必须证明“捕获了问题/提升了理解”，否则回退。
- **风险**：需要严格定义触发条件，否则又变成“什么都上角色”或“什么都不上角色”。
- **适用**：如果你既不想放弃原始理想，也不接受日常被流程拖慢。

### 6.1 我的建议

**选 C，但先做 Q1 的价值排序，不要先写代码。** 理由：

- 路 A 会放弃你花了 5 周建的东西里最有个人意义的部分；而且 aiflow 在“纯效率”上很难长期赢过原生 CC。
- 路 B 直接回到重流程，会重复 2026-12-07 的成本问题；而且没有解决“模型是否稳定执行角色”的可行性。
- 路 C 把“日常效率”和“理解/角色”分开度量，避免一个指标杀死另一个；同时保留底座，不需要重写。

> **2026-12-09 二次回答修正**：你把“跨公司连续性”定为前提，把“理解/成长”定为未来的 skill 层，把成本定为分阶段曲线。因此 §6.1 的“理解第一”排序需要修正；正确模型见 §11。路 C 仍然成立，但两条回路的优先级要改成“连续性/角色为主，日常 lean 是成本约束，理解是后续增强”。

---

## 7. 如果选 C：最小重构方案（不是立即开工）

> 原则：**先冻结，再裁剪，再补核心，最后验证**；不新增功能菜单。

### 7.1 第 0 步：写一页“价值排序”并让你签字

- 只写三件事：第一价值、第二价值、可牺牲的价值；以及“什么情况下放弃 aiflow”。
- 这一页取代 56 条 ADR 作为方向锚；旧 ADR 保留为历史参考。
- 如果这一页写不出来，说明还没到重构，先回答 §8 的问题。

### 7.2 第 1 步：冻结与裁剪

- **角色**：12 → 3–5。建议保留 `project-analyst`（理解/接管）、`requirement`（需求澄清）、`developer`（开发/调试帽子）、`reviewer`（复审）；`architect`/`tester`/`git`/`product`/`user` 作为可选 skill pack，不默认。
- **剧本**：9 → 3 基础（Explore / Change / Verify）+ 项目检查清单；`feature_development` 保留，但默认只在回路 2 触发。
- **UI/RAG/career/packs/多 harness**：冻结，不删；等回路 1/2 有真实证据再评估。
- **CLI**：不急着删；但文档只推荐 ~10 个核心命令，其余标 advanced。

### 7.3 第 2 步：文件级 state/delta（当前 FOCUS 的核心）

- `project.state.json`：每个文件 hash/mtime/摘要/符号/`last_read`/`understood`/`decisions`/`open_questions`。
- `brief --delta` / `resume --delta`：只输出变更/未知/建议阅读（≤5 文件，≤2k tokens）。
- `state update`：会话结束一条命令；只处理变更文件；≤1 分钟。
- **关键**：这不是“再做一个记忆库”，而是让 `resume` 能回答“哪些文件读过、理解到什么程度、这次只该读哪几个”。它同时服务回路 1 和回路 2。
- **验证**：同一项目 3 次会话，未变更文件重复读下降；0 次背景重问；delta 启动包 ≤2k tokens。

### 7.4 第 3 步：角色回路的最小闭环

- 触发：新公司/新项目/新领域/多文件/高风险/用户说“帮我理解/评审”。
- 角色：3 个（project-analyst / developer / reviewer）；需求澄清可由 project-analyst 或 developer 兼任，避免为小任务再开一个角色。
- 产物：`my-understanding.md`（teach-back）、`requirement.md`、`impact.md`/`diff.patch`/`code-notes.md`、`review.md`。
- 门：teach-back 不是形式，必须让你用自己的话复述；差异进 `open_questions.md`；reviewer 必须给 evidence；没有证据写 `unknown`。
- **度量**：不是 token，而是：① 你是否能解释项目/改动；② 角色是否捕获了单 CC 漏掉的问题；③ 下一次是否少问/少读；④ 产物是否被下一角色复用。
- **验证**：一个真实多文件任务，A（角色回路）vs B（纯 CC + AGENTS/NOTES）；不要求 A 更便宜，要求 A 在“理解/捕获问题/复用”上至少赢一项，否则回退到 lean。

### 7.5 第 4 步：两个 scorecard，不要混

| 回路 | 主要指标 | 次要指标 | 失败判据 |
|---|---|---|---|
| 回路 1 日常 lean | token/延迟/重复读 | 0 重问、build/零写入 | 2× 成本或状态维护 >1 分钟 |
| 回路 2 理解/角色 | 理解（teach-back 通过）、捕获问题、artifact 复用 | 质量、决策记录 | 只增加成本、没有捕获问题/没有理解提升 |

**不要再用一个总分把两条回路混在一起。** 这是过去一年最大的度量错误。

### 7.6 第 5 步：一次真实的“第二家公司”冷启动

- 找一个你真正不熟悉的项目/公司资料（或一个你只有文档、没有代码的项目），从零 `onboard`：
  - 只给文档/代码路径 + 安全边界；
  - 不预置答案；
  - 看是否 0 次重问、是否能形成你自己的理解、角色是否产出可复用 artifact、是否零写入。
- 这是 aiflow 核心主张的唯一有效验证；没有它，所有“跨公司”都是设计推断。

### 7.7 明确不做（至少到验证结束）

- 不再新增角色/剧本/UI/RAG/career/packs/多 harness。
- 不再为“看起来完整”补功能。
- 不再用单次小任务 A/B 判死整个产品。
- 不再让文档数量增长；结论写进一页价值排序 + STATUS + 少量 ADR。
- 不再把“token 接近 CC”当成唯一成功标准。

---

## 8. 需要你回答的问题

> 标 ★ 的是最影响方向的问题；不需要一次答完，但 ★ 最好先答。

### A. 价值排序

1. ★ 如果 aiflow 只能保留一个价值，你选：**(a) 让我自己理解项目、持续变强**，**(b) 跨公司带走记忆/角色/连续性**，还是 **(c) 日常任务更快更省**？请排序。
2. ★ 你愿意为“理解/角色流程”付多少成本溢价？1.2× / 2× / 3× / 不愿付？在什么任务上愿意？
3. 如果“理解提升”和“任务更快”冲突，你选哪个？有没有真实例子？
4. 什么情况下你会放弃 aiflow？（长期在一家公司？维护时间 > 节省时间？角色使用率 < 20%？）

### B. 角色与流程

5. ★ 现实里你多久需要一次完整角色流程（需求→开发→复审），vs 直接改？给一个比例或最近 5 个任务的例子。
6. ★ 12 个角色里，哪些是你真正会长期用的？哪些可以删除/归档/降为可选？
7. 你希望主 CC 自己选角色，还是每次显式问你？你愿意为“选错角色”付多少返工成本？
8. 角色提问，你希望主 CC 批量中转，还是直接和角色对话？为什么？
9. 你觉得 DeepSeek V4.1 Flash 在真实使用中能稳定执行 conductor skill 吗？如果不能，是模型问题、skill 太长、还是流程本身不适合？
10. 你要的是“角色真的作为独立子对话运行”，还是“角色作为检查表/帽子，主 CC 自己切换”？两者成本差别很大。

### C. 理解/成长

11. ★ “我的理解”具体长什么样？一篇文字、一张图、一次 teach-back、一份决策记录，还是别的？能举一个你过去真正“懂了”的项目例子吗？
12. 你希望系统怎么处理“你与 AI 理解不一致”？记录差异、逼你写自己的版本、出题考你，还是只标记 `unknown`？
13. teach-back 你愿意每次花多少时间？5 分钟/15 分钟/只在关键节点？
14. 你希望 aiflow 帮你“变强”的部分，是架构思维、调试思维、产品思维，还是具体技术栈？哪个优先？

### D. 记忆/连续性

15. ★ 新会话最需要知道什么，才能不重问？文件读过哪些、决策、开放问题、你的思维偏好、上次任务？请排序。
16. ★ 文件级 state/delta 是核心缺口，但 S2 两臂都用了 git diff；你认为问题是“没有 delta”，还是“主 CC 不用 resume/recall”？
17. 你愿意每次会话花多少时间维护 state/memory？1 分钟/5 分钟/不想手动？
18. 记忆由谁写：你、主 CC、还是角色？你希望确认到什么程度？
19. 旧结论/冲突记忆，你希望自动 supersede，还是每次问你？

### E. 范围/可移植

20. ★ 你有没有在第二家公司/第二个真实项目端到端用过 aiflow？如果没有，下一步愿意做一次真实冷启动吗？
21. ★ 当前 44k 代码里，你每周真正用的是哪些命令/功能？哪些你从来没用过？
22. 你接受冻结/删除 UI、RAG、career、packs、多 harness 吗？哪些是你真正想要的？
23. “可移植”对你来说，是 U 盘拷走就能用，还是云端同步/多机同步？离线是硬要求吗？
24. 公司项目零写入是硬红线；如果公司允许写，你希望 aiflow 能直接改代码吗？还是永远 patch-based？

### F. 决策/文档

25. ★ 你希望产品方向由谁决定：你、AI、还是固定 rubric？什么情况下你会拒绝 AI 的方案？
26. 你愿意把 56 条 ADR 收敛成“一页价值排序 + 10 条关键决策”吗？旧 ADR 只作历史？
27. 你希望下一次对话先读什么？一页、三页，还是现在的 5 份入口？
28. 如果只能保留 3 个能力，你选哪 3 个？（这是重构的锚点）

### G. 我可能理解错的 5 件事（请直接纠正）

1. 你可能并不想“每次都用角色”，只想在理解/接管/高风险时用；日常小改动宁愿直接做。
2. 你可能把“角色”当成“思维检查表/帽子”，而不是“必须开子 agent 的流程”。
3. 你可能更在意“我自己变强/理解”，而不是“任务更快”；token 只是手段。
4. 你可能希望 aiflow 做“可带走的契约/记忆/工具/证据”，把“开子对话/编排”交给 CC 原生 subagents。
5. 你可能并不想维护 12 角色/9 剧本/UI/RAG，只是之前 AI 说需要，你就接受了。

如果这 5 条里有错，请指出；它们会直接改变 §6 的推荐。

---

## 9. 证据索引

### 文档

- `docs/THESIS.md:8-14`（定位）、`:27-36`（角色 3–5）、`:56-74`（成本/成功判据）、`:76-84`（失败判据）。
- `docs/FOCUS.md:10-11`（当前目标）、`:33-39`（文件级 state/delta）、`:65-71`（下一步）。
- `docs/STATUS.md:18-39`（已验证/lean vs 重路径）、`:49-62`（缺口）。
- `docs/DECISIONS.md:849-890`（ADR-100/101）。
- `cc_skills/conductor/SKILL.md:22-34`（lean/onboard）、`:65-96`（stage/role/artifact）。
- `vault/playbooks/quick_change.yaml`（单 stage、conductor、无角色）。
- `vault/playbooks/feature_development.yaml`（5 stage）。
- `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md:46-76`（A/B、skills=[]）、`:233-264`（根因/P0）。
- `docs/analysis/REAL_USE_TEST_RESULT_2026-12-09_TOOL.md:16-26`（A/B 指标）、`:55-75`（49/76 Bash）、`:99-106`（结论）。
- `docs/analysis/REAL_USE_DAILY_2026-12-08.md:22-39`（quick_change）、`:112-129`（角色加固）、`:215-227`（reuse requirement）。
- `docs/analysis/MEMORY_EVAL_2026-12-05.md:28-56`（10/10 固定题）、`:229-259`（第二项目 6→8）。
- `docs/analysis/NEUTRAL_REVIEW_2026-12-05.md:20-40`（A/B 无优势）、`:142-161`（六个矛盾）。
- `docs/analysis/DOC_AUDIT_2026-12-02.md:9-30`（4 套地图/文档膨胀）。

### 代码/真实记录

- `aiflow/tools/resume.py:216-293`（resume 实际字段）。
- `aiflow/tools/conductor.py:1502`（role start）、`:2289`（conductor start）、`:1611-1613`（agent_type）。
- `aiflow/cli.py`（194 处 `add_parser`；约 55 顶层命令）。
- `/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/state.yaml`（phase/active_stage/roles_used）。
- `/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/events.jsonl`（role_start/role_end、tokens）。
- `/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/knowledge/memory.jsonl`（153 条）。
- `/home/embedsky/aiflow-real-8007/vault/personal/thinking-profile.md`（思维画像）。
- `/home/embedsky/aiflow-real-8007/my-understanding-report.md`（真实 teach-back 产物）。

### 命令

```bash
git rev-list --count HEAD
find aiflow -name '*.py' -exec wc -l {} +
find tests -name '*.py' -exec cat {} + | wc -l
grep -rn "brief --delta\|state update\|project.state.json" docs aiflow
ls vault/roles | wc -l
ls vault/playbooks/*.yaml | wc -l
grep -c '^## ADR-' docs/DECISIONS.md
du -sh runtime data vault
```

---

## 10. 一句话

**aiflow 不是“做砸了”，而是“做得很完整，但把手段当成了目的”**：它把“减少重复/省 token/功能齐全”做成了产品，却把“让我自己理解、让角色按我的思维方式长期迭代、跨公司带走”留在了文档里。下一步最重要的不是第 13 个角色或第 7 个 harness，而是先回答“我到底要它替我做什么”，再把默认路径和度量改成那个答案。

---

## 11. 二次补充：按你的回答重新建模（2026-12-09）

> 这一节是对 §1.8 / §6.1 的修正；§2–§5 的代码/记录证据不变。
> 你的回答把模型定为：**跨公司连续性是前提；角色始终存在、按剧本缩放；成本是分阶段曲线；理解/成长是后续 skill 层。**

### 11.1 修正后的价值模型

| 层 | 你的定位 | 设计含义 |
|---|---|---|
| **前提** | 跨公司/跨项目连续性：角色、记忆、思维画像能带走 | 产品首先解决“换公司还能接上”；不是先解决“单次任务更快” |
| **机制** | 始终有角色；简单 1 个，复杂多个；剧本决定顺序/数量/产物/skill | 角色不是可选装饰，是执行单元；剧本是角色编排，不是 stage 列表 |
| **经济约束** | 前期允许高于纯 CC；中期持平/略高/略低；后期成熟后更低 | 成本是曲线，不是单点；首会话高可接受，后续必须摊薄 |
| **后续增强** | 理解/成长是“附带的未来的”，可通过 skill 提示词优化 | 现在不把 teach-back/成长当硬 gate；先把连续性和角色跑顺 |

这修正了我之前的排序：**不是“理解第一”，而是“连续性第一、角色为机制、成本为曲线、理解为后续”。** 你原话里的“让我自己形成理解”仍然重要，但它是这条系统跑顺后的自然产物，不是当前的第一验收门。

### 11.2 “始终有角色”到底指什么：帽子还是子 CC？

你说“角色就是有 skill；简单的，可能就一个角色，相当于我与主 CC 对话，主 CC 为了剧本，就会开一个子 CC 去完成任务”。这里有一个必须拍板的歧义：

| 形态 | 做法 | 成本 | 隔离 | 适用 |
|---|---|---|---|---|
| **Hat（帽子）** | 主 CC 加载 role SKILL/契约，自己按检查表做；不开子 CC | 最低 | 弱（共享上下文） | 1 行/1 文件、边界极清楚 |
| **Single role agent（单角色子 CC）** | 主 CC 开 1 个子 CC，给紧凑 packet；子 CC 完成并返回 artifact | 中（子 CC 启动 + skill 读取 + artifact） | 强 | 简单任务，但你要“始终有角色” |
| **Role chain（多角色链）** | 主 CC 按剧本开 2–4 个子 CC；artifact 交接 | 高（但可摊薄） | 最强 | 多文件/高风险/新项目 |

**关键判断（inferred）**：如果“始终有角色”= 始终开子 CC，那么连 1 行改动也要付子 CC 的启动/上下文/artifact 成本；在首会话这可能就是 1.5–2×。你接受“前期高”，所以这不是不能做；但“后期低”必须靠 packet 足够紧、artifact 可复用、state/delta 不重读，否则曲线下不来。

**建议的定义**（需要你确认）：把“角色”定义为 **skill + 契约 + artifact + 预算**；执行形态由剧本决定：
- `hat`：主 CC 戴角色帽子，仍然算“有角色”（加载 SKILL、按契约产出），只是不开子 CC；
- `agent`：开子 CC，角色独立性更强；
- `chain`：多角色子 CC 链。

这样“始终有角色”成立，同时 1 文件任务不必强制付子 CC 成本。若你坚持“始终 agent”，我们就把 `hat` 只留作紧急逃生，并实测 1-role agent 的成本。

### 11.3 主 CC / 子 CC 的分工与上下文预算

你的模型是“主 CC 全局思考，子 CC 针对思考”。把它落成可执行的预算：

| 角色 | 读什么 | 不读什么 | 产出 | 预算（建议，需实测） |
|---|---|---|---|---|
| 主 CC | state/delta、playbook 索引、memory 摘要、artifact 目录 | 全仓库、上一角色聊天、aiflow 源码 | 选剧本、组装 packet、中转问题、应用 patch、build/run、写 state/memory | 启动包 ≤2k tokens；每轮只读 delta/artifact |
| 子 CC | role SKILL、packet、bounded 文件、prior artifact | 全仓库、其他角色聊天、公司项目未授权路径 | 一个 artifact + 编号问题 + 证据 | 输入 ≤8–12 文件/≤15k tokens；工具 ≤role 预算；≤3 轮问题 |
| Reviewer | requirement + authoritative diff + code-notes + standards | 开发聊天、全文件重读 | review.md | ≤5 文件/≤8k tokens |

**这是成本曲线的核心**：主 CC 的上下文是“全局但薄”，子 CC 的上下文是“局部但深”。如果主 CC 塞了全仓库/上一轮聊天，或者子 CC 重新探索项目，token 就爆；2026-12-09 A/B 的 49/76 条 aiflow 自查、2026-12-07 的孙 CC 重读代码，都是这个失败模式。

### 11.4 剧本 = 角色计划（role plan），不是 stage 列表

当前 playbook 已有 `stages[].role` + `outputs`，但缺少“为什么这个角色数/顺序/成本”的元数据。建议每个 playbook 增加：

```yaml
when_to_use: ...
complexity: simple | medium | complex
role_plan:
  - role: developer
    mode: hat | agent          # 1-role 简单任务
    inputs: [state.delta, requirement.md, bounded_files]
    outputs: [impact.md, diff.patch, code-notes.md]
    budget: {max_tool_calls: 30, max_minutes: 20}
    model_hint: strong
  - role: reviewer
    mode: agent
    inputs: [requirement.md, authoritative.diff, standards/]
    outputs: [review.md]
    budget: {max_tool_calls: 15, max_minutes: 20}
    model_hint: fast
cost_profile:
  first_session: high
  mature_session: equal_or_lower
  simple_task_target: "<=1.2x CC + artifact overhead"
  complex_task_target: "<=3x CC, must catch >=1 issue"
```

**角色阶梯**（把现有 9 条剧本映射进去）：

| 级别 | 剧本 | 角色数 | 适用 | 说明 |
|---|---|---|---:|---|
| L0 `direct` | 可保留为紧急逃生 | 0（主 CC 直接做） | 1 行/极清楚 | 与“始终有角色”冲突；只能作为显式逃生，记录 `lean_escape` |
| L1 `single_role` | **缺** | 1（developer/change） | 1 文件、边界清楚 | 当前 `quick_change` 是 0 角色；建议改成 1 角色（hat 或 agent） |
| L2 `small_change` | 已有 | 2（requirement + developer）+ 主 CC verify | 2–3 文件、需求清楚 | 当前真实日更的加固轮次用的就是它 |
| L3 `feature_development` | 已有 | 2–3（requirement + developer + reviewer） | 多文件/高风险 | reviewer 可选；git 由 conductor |
| L4 `feature_development_reviewed` | 已有 | 4–5（+product/user） | 新功能/高风险/公司要求 | 默认不开 |
| 专用 | onboarding/architecture/debug | 1–3 | 新公司/新项目/排错 | 按场景 |

**关键缺口**：L1 不存在；`quick_change` 是 L0。你的“始终有角色”要求补上 L1，并把 L0 明确为“逃生”，不是默认。

### 11.5 成本曲线怎么实现（不是口号）

“前期高、中期持平/略低、后期低”只有在下列杠杆同时成立时才成立：

1. **项目前置就绪（最重要）**：profile/recipe（build/run/deploy/debug/板子/工具链）、state/delta、standards、memory、artifact 模板、playbook 索引。缺一个，主 CC 就要现场拼上下文，子 CC 就要重新探索。
2. **文件级 state/delta**：首会话建 hash/已读/理解/决策/开放问题；后续只读变更/未知/任务相关。没有它，“后期低”不成立。
3. **紧凑 role packet**：SKILL 路径 + bounded 输入 + prior artifact + 输出契约 + 预算；不贴聊天、不贴全文件。
4. **artifact 复用**：下一角色只读 artifact；主 CC 只读 artifact 摘要；不重读代码/不重述需求。
5. **角色数缩放**：L1=1、L2=2、L3=2–3、L4=4–5；不要给 1 文件上 4 角色。
6. **模型路由**：requirement/developer=strong；reviewer/summary=fast；harness 支持就传 `model`，不支持就记录“继承”。
7. **一条命令 onboard**：主 CC 不应读 aiflow 源码/help；2026-12-09 A/B 的 49/76 条自查是可避免成本。
8. **记忆卫生**：supersede/merge/health；recent memory 限条数；旧结论不和新结论同时命中。
9. **真实计量**：tokens/tool calls/时间按 role/stage/session 记录；不能用 `stage finish --tokens` 手填。没有真实计量，成本曲线就是猜。
10. **停止规则**：role/task 预算、回退轮数、同错 3 次停；超限写 checkpoint 并问，不静默超支。

**一个可检验的成本模型（inferred，需实测）**：

| 会话 | 预期 | 说明 |
|---|---|---|
| S1 新项目 onboard | 高于 CC（可接受） | 建 profile/state/standards/memory/artifacts |
| S2 同项目简单任务（L1） | 1.0–1.5× CC | 1 角色 + 紧凑 packet；若 delta/artifact 生效，可接近 1.0× |
| S3 同项目复杂任务（L2/L3） | 1.5–2.5× CC | 2–3 角色；价值在复审/边界/连续性 |
| 成熟重复任务 | ≤1.0× CC | 不重读、不重问、配方/artifact 复用 |
| 简单任务用 L4 | 2–4× CC | 应被剧本选择器阻止；这是反模式 |

这些数字不是承诺；它们的意义是给“成本曲线”一个可证伪的形式。实测后用真实数据替换。

### 11.6 当前系统与这个模型的冲突（证据）

| 冲突 | 证据 | 影响 |
|---|---|---|
| `quick_change` 是 0 角色 | `vault/playbooks/quick_change.yaml`：单 stage、`role: conductor` | 违反“始终有角色”；真实日更全走它，角色资产不被使用 |
| 缺 L1 单角色剧本 | 9 条剧本里没有 1-role（hat/agent）路径 | 简单任务只能在“0 角色”和“2 角色”之间跳 |
| `conductor start` 在 Python 里按 intent 映射 playbook | `aiflow/tools/conductor.py:2500-2507` `_PLAYBOOK_BY_INTENT` | 与 ADR-094“aiflow 不做语义路由”有张力；主 CC 应读索引选，Python 只做机械默认 |
| `role start` 只记录，不强制开子 CC | `conductor.py:1502`；SKILL 让主 CC 自己用 Agent 工具 | 主 CC 可以跳过角色；没有 adherence 校验 |
| 角色 packet 仍是临时 prompt | conductor SKILL §2.3 让主 CC“构造紧凑 brief”，但没有结构化模板/校验 | 主 CC 容易写长 prompt、贴聊天；token 不可控 |
| tokens/tool calls 可手填 | `stage finish --tokens`；A/B 上报 15/30,000 vs 实际 75/79,743 | 预算/看门狗/成本曲线不可信 |
| 无文件级 state/delta | FOCUS/STATUS 承认；代码无 `project.state.json`/`brief --delta` | “后期低”缺 substrate |
| 12 角色/9 剧本缺选择索引/成本元数据 | `vault/roles/`、`vault/playbooks/`；playbook 只有 stages/outputs | 主 CC 要在太多选项里选，容易选重/选错 |
| 文档重 | 7.5k 活跃 + 56 ADR | 主 CC 读文档的成本高；与“少 token”冲突 |

### 11.7 修正后的最小路径（按依赖顺序）

> 先做“让角色阶梯成立”的机制，不先加角色/剧本。

1. **拍板 1-role 形态**：hat 还是 agent？如果选 agent，实测 1 文件任务的最小 packet 成本；如果选 hat，定义“hat 也算有角色”的验收。
2. **补 L1 剧本**：`single_role`（1 角色 + 主 CC verify + change-notes）；把 `quick_change` 改成 L1 或标为 L0 逃生。
3. **让 onboard 产出“role-ready”项目**：profile/recipe、state/delta 初始、standards、memory、artifact 模板；一条命令，主 CC 不读源码。
4. **文件级 state/delta**：`project.state.json` + `brief --delta` + `state update`；这是成本曲线的前提。
5. **结构化 role packet + artifact 校验 + adherence**：主 CC 必须按 playbook 的 role plan 调 `role start/end`；缺 artifact 不进下一 stage；跳角色记 `lean_escape`。
6. **真实计量**：从 transcript/harness 取 tokens/tool calls/时间；按 role/stage/session 记账；手填数字标 `unknown`。
7. **压缩选择面**：playbook/role 索引一页；每条 playbook 有 `when/complexity/role_plan/cost_profile`；主 CC 选，用户确认。
8. **验证成本曲线**：1 个项目 × 3 会话（S1 onboard、S2 L1、S3 L2/L3）；记录 tokens/时间/重复读/artifact 复用/质量；对照 CC+AGENTS/NOTES；达标再扩。
9. **最后再加理解层**：teach-back/thinking-profile/mentor 作为 skill 增强，不改变当前 gate。

### 11.8 二次回答引出的新问题

1. **“始终有角色”是否等于“始终开子 CC”？** 还是 hat（主 CC 戴角色帽子）也算？
2. 1 文件任务的最小 role packet 是什么？你能接受它比主 CC 直接做贵多少？
3. “始终角色”的常备集合是哪几个？L1 用 developer？L2 用 requirement+developer？L3 加 reviewer？
4. `quick_change` 应该改成 1 角色，还是保留为 0 角色逃生？如果保留，怎么防止它成为默认？
5. 角色数量怎么选：文件数、风险、新颖度、公司规范、用户明确要求？阈值是多少？
6. 你希望每次确认剧本/角色计划，还是只在复杂/昂贵时确认？
7. 真实 token 计量你接受哪种来源：transcript/agent usage、hook、还是 aiflow 估算？如果只能估算，成本曲线怎么信？
8. “后期比纯 CC 低”的判据是什么：同项目第 3 次会话？同任务类型？低多少算达标？
9. 哪些前置是“没有就不准开角色”的硬条件：profile、state/delta、standards、memory、artifact 模板？
10. 9 条剧本都保留吗？哪 3 条是默认阶梯，哪些是专用/可选？
11. 角色返回不合格 artifact 时，回退顺序是什么：带 Q&A 重开、升级剧本、主 CC 接手？最多几次？
12. 你愿意让主 CC 在每次开角色前问一句“用 L1 还是 L2”，还是希望它自己按规则选、只在超预算时问？

### 11.9 二次补充的一句话

**你的模型是自洽的：连续性为前提，角色为机制，成本为曲线，理解为后续。当前系统有零件（角色/剧本/state/handoff/skill/工具），但缺“阶梯”：简单任务没有 1 角色档、角色 packet 不结构化、adherence 不校验、token 不真实、没有文件级 delta。下一步不是加第 13 个角色，而是把 L1→L2→L3 的角色阶梯和前置/计量做出来，让“前期高、后期低”可被实测。**

---

_最后更新：2026-12-09｜一次性分析稿 + 二次补充（§11）；未改代码；用于阶段性暂停与方向决策。_