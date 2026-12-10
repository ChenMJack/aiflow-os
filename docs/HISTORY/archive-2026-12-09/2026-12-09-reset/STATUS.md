# 当前状态（唯一状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-12-09
> 本文只写**当前真实状态**；历史快照在 `docs/archive/`。其他文档不重复测试数/平台状态。

---

## 0. 当前态 vs 目标态（先读）

> vault/角色/剧本/state/handoff 层已随 Phase 0-4 陆续落地；本表只保留**仍未实现**的残余项。
> **先看这张表，避免把已实现项误当 Target，或把 Target 当 Current。**

| 层 | Current（已实现） | Target（v4，未实现） |
|---|---|---|
| 执行层 | MCP 10 工具 + CLI（build/run/deploy/debug/serial/logs/collect/RAG/profile/adapter/policy/ledger；`project attach`、`state`、`handoff`、`role`、`playbook`、`edit`/`edit serve`、`test run`、`recall`、`audit`、`rules show`、`company init`、`skills list/resolve`、`deploy --preflight`、`fanout`、`dashboard --serve`、`export`/`scaffold`/`import`）；P4-4 Windows 绿色纯净版已 PASS（2026-11-28）；P4-10 RAG 运行时外挂包 Linux 真实构建/验收 PASS（2026-11-30）；P4-10 Windows 实机验收 PASS（2026-11-30；修复 F1/F2 后文档路径 + 功能链路均通过） | Windows RAG 其它实机场景（按需） |
| 记忆 | `vault/projects/<p>/` 存 `PROJECT.md`/`state.yaml`/记忆/docs；`vault/projects/index.yaml` 做项目注册表；`data/workspaces/<p>_<hash>/` 只留 profile/db/ledger/artifacts；`project attach/migrate/rollback` 已上线；`knowledge/memory.jsonl` + `aiflow resume` + `project memory backfill/index/supersede/due` + 向量混合检索（2026-12-05）；策略化检索 + 词法权威融合（2026-12-08） | 可选 cross-encoder rerank、查询扩展、冲突检测/合并、跨项目向量、长期清理（按需） |
| 角色/剧本 | `vault/roles/*` 12 角色 + `vault/playbooks/*` 9 剧本；onboarding 两个剧本含 `rules` stage；`vault/skills/*` + role/stage `skills` 组合已实现；`cc_skills/roles/*` 旧薄视角 | 角色包按阶段（按需） |
| 行业包/角色包 | `packs/{linux,mcu,automotive,manufacturing,consumer}` + `pack` 加载器；12 角色 + 9 剧本在 vault | 按需扩展 |
| 状态/交接 | `vault/projects/<p>/state.yaml` + `handoffs/<task>/` + `events.jsonl`；`state`/`handoff`/`stage` CLI；stage/task token 统计（`stage finish --tokens`）；角色/模式/行业预算硬门禁 | — |
| 学习层 | Career 完整：career.yaml/schema + 地图/计划/案例/管理（P2-4）+ P5-1 due/mentor 会话/季度复评（2026-11-30） | 长期季度使用后的提醒/看板（按需） |
| 模式 | `state.yaml` mode/industry/role 枚举 + state CLI；按 mode/industry 预算硬门禁（2026-12-05） | 模式自动建议（未做） |
| 看板/编辑器 | `aiflow dashboard` 文本/JSON/HTML/单多项目只读 serve（P2-9/P4-1/P4-8；含 role 时间线/当前角色/下一个 stage/Rules 段/stage 耗时与 token）；`aiflow edit serve` 中文工作台（P4-2）；`conductor role start|end` 角色生命周期事件（P0）；stage 锁/pending（P1）；`aiflow ui ensure/status/stop`（P1）；`conductor start` 自动拉起（`ui.autostart`）；角色/剧本新建/删除 + trash（P2）；`ui request/requests/accept` 请求文件 bridge（P3）；Session review/建议改动（P4）；可视化安装器（P4） | 其它 harness（Cursor/Workbuddy/Codebuddy/DeepSeek）；原生表单/VS Code 深链/规则 diff（按需） |

**规则**：本表是 Current/Target 的唯一判定处；出现在 Current 列即按已实现使用，只有仍在 Target 列且未标注“已实现”的才算未落地。`vault/`、`role.yaml`、`playbook.yaml`、`state.yaml`、`handoffs/`、`events.jsonl`、`aiflow export/scaffold/import`、`aiflow rules show`、conductor skill 均已在 Current 列。

**单一事实源**：阶段、交付物、测试范围以本文 §2/§3/§7 为准；其他文档只引用，不重复细节；发现冲突先改本文，再改引用。

**v4.2 统一存储模型（已实现；按需收敛）**：

- `vault/projects/<p>/`：`PROJECT.md`、`state.yaml`、`knowledge/`、`requirements/`、`standards/`、`handoffs/`、`cases/`、`references/`、`docs/`、`events.jsonl`。
- `vault/projects/index.yaml`：项目注册表（代码路径 → 项目目录）。
- `data/workspaces/<p>_<hash>/`：`profile.yaml`、`aiflow.db`、`ledger.jsonl`、`artifacts/`、`collect/`、`index/`、构建目录。
- **代码永不复制**：`workspace.code_root` 指向 git 克隆处；VS Code + CC + aiflow 在原项目打开。
- **文档读原路径或你放置的 `docs/`**：`references/index.json` 只登记路径；aiflow 不自动复制。
- 第一次项目对话创建 `PROJECT.md` + `state.yaml` + `index.yaml`；`state.yaml` 记录 `mode/industry/role`；`aiflow project attach` 已实现。
- `state.yaml` 只记录 `execution.profile` 路径，不在 vault 复制第二份 profile。
- `data/` 是缓存/执行配置；`vault/` 是资产。`clean --purge --global-cache` 只删 `data/`，永不删 `vault/`。
- `company purge` 同时清 `<data_root>/workspaces` 与 `vault/projects/<company>`；`export` 导出 vault 项目 + profile 引用（均已实现）。

---

## 1. 当前断点（2026-12-05）

### 1.0 最新断点（2026-12-05 晚；2026-12-07 补 Windows 复跑）

- **主线**：记忆闭环 P0/P1 + 生命周期已完成——`knowledge/memory.jsonl`、`aiflow resume`、`project memory backfill/index/supersede/due`、`recall`/`brief` 接入 + CJK 2-gram + bge-m3/LanceDB 混合检索。d8007-real 已 backfill 44 条并建向量索引；固定 10 题 10/10，改写 6 题词法 3/6→混合 4/6。
- **安全/系统**：3 个安全缺口已修；RAG 加载前要求 `MemAvailable>=4000MB`、线程默认 2；`scripts/sysmon.sh` 手动采样；snap 自动刷新已 hold。本机 swap 偏紧（约 1.2G/1.4G），**暂不跑 `project memory index`/`recall --rag`/全量重操作**。
- **A/B 结论**：aiflow vs 纯 CC 两阶段实测，质量打平，二次进入纯 CC 更省 tokens/calls；aiflow 的价值在零写入、角色分离、审计链、记忆/恢复，不在“分析更聪明”。详见 `docs/analysis/AB_TEST_2026-12-05.md`。
- **Phase 0 memory-first 正确性（2026-12-07）**：`known_code` 改为最新优先；`backfill` 按 code-map 分节并保留 file/symbol 锚点；`stage finish` 记忆锚点加入 artifacts；resume/recall/backfill 改用 GBK 兜底解码；缺 bge-m3 时不再自动联网下载（需 `AIFLOW_RAG_ALLOW_DOWNLOAD=1`）；`company purge` 同时清对应 RAG 索引。新增 4 条测试。
- **Phase 2 快速路径（2026-12-07）**：`conductor start --quick` 改为 `quick_change`（单 stage），默认跳过 brief/doctor/analyze/UI，只留 `change-notes.md`；`small_change` 仍可按需显式使用。
- **Phase 3 零写入闭环（2026-12-07）**：`doctor` 增加 `write_guard` 状态（installed/script/policy）；hook 命令改用当前解释器绝对路径，不再依赖 PATH `python3`；本机已重装 hook，doctor 显示 `ok`。
- **路线收敛（2026-12-07）**：个人场景/验收见 `docs/PERSONAL_USE_SPEC.md`；Now/Next/Not now **只看 `docs/EVOLUTION.md` §4.4**。新想法先写 `docs/FUTURE_BACKLOG.md`，再决定现在做/以后做。
- **真实使用 A/B（2026-12-05，V023b 两副本）**：主 CC 代用户开子 CC（aiflow+CC）+ 纯 CC 对照臂，各跑两天。质量打平（A 10/10、B 9.5→10/10）；B 总墙钟快 31%、tool uses 少 28%、tokens 持平；A 留下 11 handoff/20 事件/3 对 role，B 只有 2 份笔记。aiflow 价值仍在审计/角色/恢复。发现 7 条摩擦（init 根识别、`--dry-run` 不初始化、report frontmatter 冒号、角色预算跨 stage 累计等）。详见 `docs/analysis/REAL_USE_TEST_RESULT_2026-12-05_AB.md`。
- **真实日更模拟（2026-12-07，winOtherSetMenu KEY_DOWN 回绕，两天）**：A=aiflow+CC，B=纯 CC。A 两天 ~1148s/183 calls/362k tokens；B **359s/78 calls/131k**；两臂质量均 10/10、隔天 0 重问、`/opt` 零写入。A 胜在审计/角色/交接（Day2 指出板上仍是旧固件、target build 未做），B 胜在速度。发现两个真实缺陷：写守卫命令用子串匹配（`d8007-dayB` 被 `d8007` 误命中）、`git` stage 与 requirement 共用 `summary.md` 导致假完成/commit 未执行。两个缺陷已修；target build 成功（aarch64，md5 `7834f587…`），lab 本地提交 `3620602`；已部署并重启 `main_application`（远端 md5 一致，MainPID 38298，NRestarts=0），备份 `/userdata/D8007/Firmware/D8007.bin.bak-20261207-113508`；人工 AC1–AC5 待上板按键，未 push。详见 `docs/analysis/REAL_USE_DAILY_2026-12-07.md`。
- **记忆收口（2026-12-07）**：`stage finish`/`backfill` 的 memory summary 改为标题+首行（`lead_summary`），不再把整篇报告写进 memory；`append_memory` 增加 task+summary 去重；hash 去重只看 active（superseded 不阻塞重建）；`known_code` 按记录分组并跳过重复摘要。Linux **2000 + 1**（新增 4 条测试）。d8007-real 已重建：备份 `memory.jsonl.bak-20261207-164641`，63 条旧记录标 superseded，backfill 54 条 active；0 条坏摘要、1 组重复、resume 73 行/10.5KB（此前 122 行/15.3KB）。
- **角色/工作流设计分析（2026-12-07）**：D8007 模拟 Round 1/2 发现 `role_start` 的 `skills=[]`、`role.yaml` 无 `skills` 字段、`model`/`recommended_tools` 未传给孙 CC、主 CC 只传 `role.yaml` 不传 `SKILL.md`；用户已确认 requirement 规范化（原话保留+改写）/developer 依赖邻域分析/reviewer 需求复审+代码复审双模式/主 CC 按风险选路。设计、证据、差距与 P0-P3 计划见 `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md`。
- **角色 skill 管线 P0（2026-12-08）**：`conductor role start` 自动把 `vault/roles/<role>/SKILL.md` 作为 `role/<role>` 加入 `skills`/`skill_paths`；返回 `role_contract` 的 purpose/inputs/outputs/read_first/do_not_read/question_protocol/stop_rules/model/model_hint/agent_type/tools/recommended_tools；只读角色 `agent_type=Explore`，可写角色 `general-purpose`。requirement/developer `SKILL.md` 已按用户口述更新（原话保留+规范化 / 依赖邻域 / 授权直接写+公司 overlay）。Linux **2002 + 1**；reviewer/其它角色待做。
- **project-analyst/profile + overlay（2026-12-08）**：project-analyst `SKILL.md`/`role.yaml` 增加 `profile-notes.md`、公司封装脚本/工具链/SDK/规范文档追问、`company_docs`/`scripts`/`environment`；`docs/PROFILES.md` §2/§4 增加可选字段；`docs/COMPANY_CONTEXT_MODEL.md` §5.4.1 定义 base+overlay；`docs/ROLES.md` §10.1 同步。真实 vault 与 seed 已更新（旧文件备份 `.bak-20261208`）。
- **reviewer 双模式（2026-12-08）**：reviewer `role.yaml`/`SKILL.md` 支持 `mode=requirement|code`、`model_by_mode`（requirement=strong/code=fast）；playbook stage 可声明 `mode`，`role_start` 放进 `role_contract.mode`；`feature_development(_reviewed)` 的 review stage 标 `mode: code`；公司无复审时可跳过。schema 已加 `model_by_mode`/stage `mode`。Linux **2003 + 1**。
- **tester + architect（2026-12-08）**：tester 优先 Qt/UI（test-plan/脚本，主 CC 执行，test-run.json；小改动可跳过）；architect 支持 `architecture_review` + `feature_design`（2–3 方案/代价/回滚），只在架构/高风险/多模块/用户要求时派。`docs/ROLES.md` §10.5/§10.6、`docs/PLAYBOOKS.md` 可选 stage 已同步；seed/live/真实 vault 已更新（旧文件备份 `.bak-20261208`）。
- **product/user/git（2026-12-08）**：product 是需求守门员（真问题/场景/验收/范围/代价；高风险/新功能才用）；user 看首次使用/误操作/反馈/恢复（GUI/高风险）；git 出 commit/branch/push/PR 计划（commit-plan/branch-plan/message/push-plan/pr-body；主 CC 执行，用户确认，不 force/不改写历史）。`docs/ROLES.md` §10.7/§10.8/§10.9、`docs/PLAYBOOKS.md` 可选 stage 已同步；seed/live/真实 vault 已更新（旧文件备份 `.bak-20261208`）。
- **tech_lead/mentor/manager（2026-12-08）**：tech_lead 决策把关（问题/2–3 选项/代价/风险/回滚；架构/高风险/争议时派）；mentor teach-back/出题/证据化反馈/1–4 周计划（不在每个任务派）；manager 轻量项目协调（目标/里程碑/依赖/风险/干系人；不做绩效/人事）。`docs/ROLES.md` §10.10/§10.11/§10.12、`docs/PLAYBOOKS.md` 已同步；seed/live/真实 vault 已更新（旧文件备份 `.bak-20261208`）。**12 个角色全部更新完毕。**
- **角色 A/B 模拟 Round 1–3（2026-12-08）**：A/B 代码结果一致（host md5 `dec3d1cb…`）；A 合计 380.2k tokens/162 calls/1012s，B 172.7k/54/228s（A≈2.2× tokens、3× calls、4.4× 时间）；A 的角色只在明确要求时发生（R1 0 孙 CC，R2 3 个真实孙 CC）；B 有自写笔记、不是从零。Round 3 A 分两 commit（`61c4c26`/`ad428c0`），git stage/task done，target `58353abd…`；A 子 CC 正确拒绝协调者转述的部署授权，主 CC 在**用户面板直接确认**后部署：远端 md5 `58353abd…`、服务 active PID 15838、NRestarts 0、备份 `bak-20261208-091650`；`/opt` 零写入。详见 `docs/analysis/ROLE_SIM_2026-12-08.md`。
- **handoff add 摘要收口（2026-12-08）**：`handoff add` 写 memory 改用 `lead_summary`（标题+首行）+ `dedupe_summary`，不再把 runbook/result 全文写进 memory；新增 1 条测试。Linux **2004 + 1**。
- **旧长记忆清理（2026-12-08）**：3 条 601 字 followup（summary / deploy runbook / deploy result）用 `handoff add` 紧凑重写并 `memory supersede` 旧记录（`superseded_by` 已标）；d8007-real active 66 / superseded 66 / 多行摘要 0；resume 61 行 / 10.0KB。备份在 `~/.aiflow/backups/d8007-memory.jsonl.bak-*`。
- **公平对照 Round 4（2026-12-08）**：A `--quick` 61.2k tokens/40 calls/112.8s vs B 冷启动（无笔记）47.2k/34/137.3s；两臂 host md5 `dec3d1cb…` 相同；A 比完整角色流程（R2 129.2k/584s）便宜很多；B 冷启动无提问、自己从 `.pro` 找到 qmake/make。结论：小改动默认 `--quick`/纯 CC；完整角色只用于多文件/风险/审计。详见 `docs/analysis/ROLE_SIM_2026-12-08.md` §6。
- **真实日更 Day 1（2026-12-08）**：D8007 lab `quick_change` 宏重构；resume 0 次重问背景；host build exit 0 md5 `dec3d1cb…`；commit `4db0514`；git-notes + memory；`/opt` 零写入 PASS。摩擦：resume 对 quick_change 不展示 `change-notes.md`（summary 回退到 onboarding summary）；`git diff --check` 把 CRLF 当 trailing whitespace；quick task 的 change-notes 仍 ready_for_review。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md`。
- **resume quick_change（2026-12-08）**：`resume` 优先用 active task 的 `change-notes.md` 作为 summary，并把 change-notes 从 handoff notes 去重（git-notes 仍展示）；新增 1 条测试。真实 `resume` 已验证显示宏重构内容。Linux **2005 + 1**。
- **真实日更 Day 2（2026-12-08）**：新上下文子 CC `resume`：0 次重问；正确恢复 active task `T-menu-treeview-wrap-helper`、commit `4db0514`、下一步；handoff 复用 3；34.5k/20/65.8s。发现 packet profile 错误（`aiflow_b41f12e0` vs `d8007-real`）：`conductor start` 无 `--profile` 时只看 cwd；已改为**项目 state.execution.profile 优先**，dry-run 显示正确 profile，新增 1 条测试。Linux **2006 + 1**。
- **quick task 状态收口（2026-12-08）**：`resume` 对 `task.md=done` 显示 `last task: ... (done)`，next 建议 new task；conductor skill/PLAYBOOKS 明确 `quick_change` 完成用 `stage finish --status done`（无复审）；现有 change-notes 已置 done；新增 1 条测试。Linux **2007 + 1**。
- **真实日更 Day 3（2026-12-08）**：D8007 lab 第二个 `quick_change`——`winOtherSetMenu` 两行 wrap setter 换成 `TREEVIEW_SetWrapBoth` 宏；resume 0 次重问；host build exit 0、md5 `dec3d1cb…` 与基线一致；commit `d7b80f5`；handoff git-notes + memory；`/opt` 今日修改文件 0（零写入 PASS）；known_code 偏长观察项复现。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §6。
- **真实日更 Day 4（2026-12-08）**：同一任务跑 target（aarch64）build 验证；resume 0 次重问；exit 0，产物 md5 `58353abd…` 与 Round 3 基线一致；记录 `target-build.md` + memory；`/opt` 零写入 PASS；无新摩擦。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §7。
- **known_code 截断（2026-12-08）**：`known_code` 的 `anchors` 只保留前 3 个，新增 `anchor_count`；`resume`/`brief` 显示 "(+N more)"；真实 d8007-resume 已从全量 anchor 列表收窄。新增 1 条测试。Linux **2008 + 1**。
- **换形态真实任务：防御性加固 round 1（2026-12-08）**：用户原话要求逐轮给窗口文件补指针/异常防御。`small_change` 角色流程跑通（requirement Explore 子 agent + developer 只读返回 patch/清单 + 主 CC 应用并 verify）；完成 `winFilePath.c`/`winNetSet.c`/`winWifiSet.c` 3 文件 17 条守卫（+64/−7，commit `2e7e74c`，lab 未 push）；host build exit 0，SDL dummy+software 启动运行 6s 无崩溃；`/opt` 零写入 PASS。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §8。
- **本轮摩擦修复（2026-12-08）**：① developer `max_tool_calls` 30→60（3 文件实测 56；seed + 真实 vault，ROLES §10.3）；② `.diff/.patch` 不再要求/写入 frontmatter（stage start 建空文件，finish 跳过；新增 1 条测试）；③ 11 个只读角色加 `read_only: true`（developer 除外），`agent_type=Explore`；requirement/architect 测试同步。Linux **2009 + 1**。
- **防御性加固 round 2（2026-12-08）**：`winSecAdj.c`/`winCurveSet.c` 5 条守卫（+19/−0，commit `e752967`，lab 未 push）；host build exit 0，6s 启动无崩溃；`/opt` 零写入 PASS；requirement=Explore、developer 28/60、`.diff` 无 frontmatter 三个修复在流程中验证生效。下轮候选见 `T-defensive-windows-2/next-round.md`。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §9。
- **防御性加固 round 3（2026-12-08）**：同一 2 文件的回调/入口残余 11 条守卫（+31/−2，commit `2273ae8`，lab 未 push）；host build exit 0、6s 启动无崩溃、`/opt` 零写入 PASS。发现有效预算 = min(role 60, mode `standard` 30)=30；本轮 111 tool_calls 用 `--allow-budget` 接受（全文件可达性分析）。下轮候选见 `T-defensive-windows-3/next-round.md`。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §10。
- **预算调整（2026-12-08）**：`vault/personal/budgets.yaml` 覆盖 `modes.standard` → 120 calls / 400k tokens；developer `max_tool_calls` 60→120（seed + 真实 vault）；`effective_budget` 实测 120/400000。
- **防御性加固 round 4（2026-12-08）**：`winFilePath.c` 13 个判断点（`_close`/`ReDrawObject`/`_Initialize` 的 `hData==0`/h2p、`_Ok_kt` 的 `hData`/`hpText`、`LoadList*` 的 `hpText`；`+13/−0`，commit `05650cc`，lab 未 push）；host build exit 0、6s 启动无崩溃、`/opt` 零写入 PASS；developer 58 calls 在 120 预算内。用户随后暂停加固，下轮候选留在 `T-defensive-windows-4/next-round.md`。详见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §11。
- **多轮需求复用（2026-12-08）**：`conductor start --reuse-requirement-from <task>` 复制已批准 `requirement.md`/`summary.md` 到新 task（改 task_id、`status: approved`、追加 `reused-from` 证据），`next_stage` 直接到 development；源未批准/不存在失败，目标已存在跳过，`--dry-run` 只预览。新增 2 条测试。Linux **2011 + 1**。
- **known_code 再收口（2026-12-08）**：摘要上限 240→160 字、默认条数 12→8；真实 d8007 resume 从 61 行降到 45 行；新增 1 条测试。Linux **2012 + 1**。
- **预算可见性（2026-12-08）**：新增 `aiflow budget show --project <p> [--role] [--mode] [--industry]`；打印每个 role 的 `min(role, mode, industry)` 与来源（built-in / personal override），只读；新增 3 条测试。Linux **2015 + 1**。
- **Windows CRLF/写守卫修复（2026-12-08）**：frontmatter 解析统一先 `normalize_newlines`（resume/memory_store/conductor/handoff/knowledge/casefile/memory_candidates/handoff_gate），生成的 handoff/packet/memory 统一 LF；`write_guard.command_mentions_root` 支持 `C:/`、`C:\`、UNC 绝对路径。Windows full **1950 + 52，0 failed（168.82s）**；Linux 复跑 **2017 + 2，0 failed（56.06s）**；新增 CRLF `task.md`、CRLF 记忆去重、Windows 反斜杠受保护路径 3 条回归测试。
- **Windows 本体包重建/上传（2026-12-08）**：按当前 `main`（`638782d`）用现有 `runtime/python` 复用构建（不重下 python-build-standalone），`bundle_runtime.py --os windows --from-runtime ... --out dist` 产出 `aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip`（80,405,344 B，sha256 `0d1df96f…`，含 pytest/mcp/pyserial/pyyaml）；`accept_windows.ps1 -SkipTests` → `RESULT: PASS`；`gh release upload v0.1.0 ... --clobber` 已上传 zip/.sha256/`SHA256SUMS`，公网下载 sha256 一致；addon/models 未重建，对应行不变。
- **一键接手 `aiflow onboard`（2026-12-09）**：一条命令完成 profile（缺失时自动 init）→ vault attach → 补齐 roles/playbooks/skills → 输出 `next_actions`；幂等、不建 task、不改源码。Tool_App 真实拷贝实测 1 条命令完成。真实 A/B 中 A 的 **49/76 条 Bash 是 aiflow 自查**，onboard 直接消除这段；新增 2 条测试。Linux **2041 + 2**。
- **写守卫误判修复（2026-12-09）**：Bash 检测忽略 fd 前缀（`2>`）与 `/dev/null`，`make/qmake ... 2>/dev/null`、`echo x >/dev/null` 不再被拦；`> /etc/...`、`> ~/...` 仍拒绝；hook 已重装；契约测试覆盖（本次 A/B 共 6 次误拦）。Linux **2039 + 2**。
- **真实使用 A/B：Tool-v5.1（2026-12-09）**：A（aiflow+CC）两天 **476.7s/114/125,803 tokens**，B（纯 CC）**380.8s/70/110,516**；两臂 0 重问、0 全仓重扫、`/opt` 零写入、build PASS。质量 **A 8.0 / B 9.5**：B 发现 `function_1_4` 在 lab 的 `apppageconfig.cpp` 中未配置（入口不可达），A 走 `quick_change` 未识别；A 第二天修复 UI 阻塞/CPU 重复计数/磁盘 -1。摩擦：写守卫误拦普通命令（A 2 次、B 4 次，B 未用 aiflow 也受影响）。详见 `docs/analysis/REAL_USE_TEST_RESULT_2026-12-09_TOOL.md`。
- **文档导入 memory（2026-12-09）**：新增 `aiflow project memory import-docs --project <p> --path <file-or-dir> [--dry-run]`；按标题/编号标题切 section，summary 保留正文≤600 字，anchors=文件名+标题+代码/文件/标识符；`resume`/`brief` 的 recent memory 排除 `docs-import`。Check_Rk 10 题：只存“标题+首行”会 **6→3**（负结果），保留正文后 **6→8/10**（MRR 0.683、P@1 0.60），混合再提到 **MRR 0.750/P@1 0.70**，rerank 再提到 **MRR 0.800/P@1 0.80**（recall 均不变），`--expand` 同分；剩余 c8/c9。新增 2 条测试。Linux **2039 + 2**。
- **第二项目 holdout（2026-12-09）**：`/opt/App/Check_Rk/v1`（RK3568 Qt，临时 vault + 真实文档）10 题：原始文档词法 **6/10（MRR 0.483、P@1 0.40）**；`memory import-docs` 后 **8/10**；混合 **8/10（MRR 0.750、P@1 0.70）**，rerank **8/10（MRR 0.800、P@1 0.80）**，`--expand` 同分。仍低于 d8007（16/20），但差距主要来自记忆覆盖与问法差异；不以该集调参。详见 `docs/analysis/MEMORY_EVAL_2026-12-05.md` §6.10。
- **resume/brief 记忆健康行（2026-12-09）**：`resume` 文本/JSON 与 `brief`（有/无 profile）新增 `memory_health`：索引 stale/缺元数据、due、重复摘要、RAG/rerank 可用性；不加载模型。顺带修复 `doctor_memory` 读取 due 字段错误（此前一直显示 0）。真实 d8007 resume 显示 `metadata missing + 1 duplicate`。新增 1 条测试。Linux **2037 + 2**。
- **记忆冲突合并（2026-12-09）**：新增 `aiflow project memory merge --project <p> --from <旧id> --into <新id> [--reason] [--yes]`；默认 dry-run，写入时旧记录标 `superseded`（`superseded_by/reason/time`），新记录追加 `merged_from/merged_at`；拒绝自合并、缺失 id、已 superseded 的旧/新记录。新增 2 条测试。Linux **2036 + 2**。
- **记忆索引治理（2026-12-09）**：`memory index` 现在写入 `data/rag_db/<p>_memory/meta.json`（schema/project/model/dim/record_count/source_hash/built_at）；新增 `memory_index_status`；`memory doctor` 的 `rag.index_stale/index_reasons` 与 `recall --rag` warning 会提示“记忆已变/条数变了/元数据缺失”；缺元数据视为 unknown，不阻塞检索。新增 2 条测试。真实 d8007 旧索引显示 `index_stale: null`（metadata missing）；当前 MemAvailable 3931MB < 4000 护栏，未执行重建。
- **Linux 主包重建/上传（2026-12-08 晚）**：按 `4461cb8` 重建 `aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz`（55,278,910 B，sha256 `d0d37d54…`）；包内 `aiflow --version`、`serve --check`（10 工具）、`aiflow-installer --help` 通过；含 `--strategy`/rerank/`--expand` 与安装器 reranker 选项。Windows 包已按 `86d8711` 重建并上传（`e53be433…`，见下条）；`SHA256SUMS` Linux 行已更新。公网整包下载复验受本机 GitHub 下载通道限制（stream `PROTOCOL_ERROR`）；资产大小与 `.sha256`/`SHA256SUMS` 已通过 `gh` 核对。
- **安装器 reranker 选项（2026-12-08）**：安装向导第 2 步增加可选“语义重排模型”（离线包或在线 URL，复用 RAG 下载/进度/sha256），安装到 runtime `app/data/models/bge-reranker-base`；依赖 RAG 配件包（sentence-transformers/torch）；新增 5 条测试（离线安装、依赖校验、缺文件、在线下载、模型解压）。Linux **2032 + 2**。
- **可选 reranker 模型上传（2026-12-08）**：`aiflow-0.1.0-models-bge-reranker-base.tar.gz`（989,230,527 B，sha256 `9b616a03…`，MIT，含 README/LICENSE）已上传 release `v0.1.0`；模型为 safetensors+tokenizer，**Linux/Windows 通用**，解压到 `data/models/` 或设 `AIFLOW_RERANK_MODEL` 即可。`SHA256SUMS` 已更新为 6 行。**release 主包已更新**：Linux `4461cb8`、Windows `86d8711`，均含 `--strategy`/rerank/`--expand` 与安装器 reranker 选项。
- **记忆改写评测扩题 + 稳健融合（2026-12-08）**：paraphrase 题集 6→20（新增 p7–p20，`expect_any` token 已核对存在于 active memory）；`recall` 新增 `--strategy auto|lexical|hybrid|rerank`，向量不再 `score += vector_score*20`，改为词法序权威、向量只补空位/同分 tie-break，并对摘要完全相同的记忆去重；结果带 `lexical_score/vector_score/rerank_score/sources`。复测：词法 **13/20（MRR 0.520、P@1 0.45）**、混合 **15/20（MRR 0.545、P@1 0.45）**，p3/p13/p14 **零回退**；p12/p17 仍无词法交集。**可选 rerank 已集成**：本机 `bge-reranker-base`（1.06GB，`data/models/`，不进发布包）只重排融合后的 top-k；两阶段实验 15/20、MRR 0.677、P@1 0.65，约 1.5s/问；单进程同时加载 bge-m3+reranker 受内存护栏限制时退化为词法+重排（13/20、MRR 0.585）。**确定性同义/序数扩展（`--expand`）**：提交号→commit、统一写法→宏/helper、网络地址→ip、第四轮→round 4；词法 13→**16/20**、混合 15→**18/20**，MRR 0.735、P@1 0.65，零回退；旧锚点扩展拆为 `--expand-anchors`（20 题实测有害，默认关）。**holdout 10 题（未参与调参）**：词法 7/10 → 扩展 8/10、零回退；混合因当时内存 <4G 护栏未跑。详见 `docs/analysis/MEMORY_EVAL_2026-12-05.md` §6/§6.7/§6.8/§6.9。
- **Windows 主包本地重建（2026-12-09）**：按 `86d8711` 复用现有 `runtime/python` 构建 `aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip`（80,423,385 B，sha256 `e53be433224a2ef4bf110563f3fc0427c005ab0251a3da4b1048c431004768f0`）；包内关键文件（`cognition/rag/rerank.py`、`tools/recall.py`、`tools/installer_server.py`、`core/textio.py`、`write_guard.py`、新测试）与工作区 **CRLF 归一后内容一致**（Windows 包使用 CRLF）；`.sha256` 独立复算一致、zip 完整性通过；`accept_windows.ps1 -SkipTests` PASS；已用 `gh release upload v0.1.0 --clobber` 上传 zip/.sha256/`SHA256SUMS`，公网下载 sha256 一致。
- **下一步**：✅ dogfooding 摩擦已修（2026-12-05，Linux 1968 + 1；新增 9 条测试）；2026-12-07 两次修复后 A 臂复测（472.9s / 577.2s；9904 symbols），先后暴露 6 + 3 条小摩擦，均已修复（Linux 1996 + 1，新增 28 条测试）；写守卫子串误判与 `git` stage 假完成已修；conductor 子 CC 写权限已支持 `--conductor-root` 显式授权；小改动快速路径 `--quick` + resume 一屏恢复（上一 stage/构建部署笔记）已实现；部署自动备份 + 新 PID/NRestarts 已实现；`project memory doctor` 已加（10GB 下 guard_ok=true）；`project memory conflicts` 已加（只读合并建议）；`recall --expand` 默认关，过滤泛化 token 后 6 题改写仍 4/6 vs 4/6，暂不默认开；10GB 下记忆向量索引已建（50 条/2m43s/3.2GB），固定 10 题 10/10、改写 4/6→5/6，`--rag` 单次约 26.6s/2.1GB，保持 opt-in；低内存时 guard 会拒绝；code RAG 全量/受限索引在本机 CPU 上过慢（200 chunks >7min），暂不建，代码定位继续用符号索引/grep；datasheet RAG 已接入 brief/doctor（检测 PDF、提示索引、不自动建）；brief/resume 增加 known_code（看过哪些文件/函数），thinking-profile 进入 read_first；Windows 已复跑到 `9fa838f`+CRLF/write guard 修复（1950+52），Linux 2017+2，双平台 0 failed；发布包已重建；检索策略化 + 20 题扩题 + 稳健融合 + 同义扩展 + 可选 rerank + 安装器 reranker 选项已完成；Linux 2032+2、Windows 1965+52（0 failed）；之后真实项目日更、第二项目/holdout、冲突合并。
- **Git**：本地 `main` 跟踪 `origin/main`；最近提交见 `git log --oneline -3`；本轮文档收尾后 push。

### 1.1 历史断点（2026-12-02 ~ 2026-12-05）

> **历史数字/基线已作废**：当前状态与基线只看 §1.0/§3；本节只查“当时为什么”。

- **当前主线**：文档收敛 Phase 0-4 已提交（57c2109/c7244e0）；Phase 5 新对话演练通过（0 次背景重问，发现 2 处滞后已修）。唯一文档地图 `docs/READING_MAP.md`；`CLAUDE.md` 已瘦成 1 页路由；STATUS 历史在 `docs/analysis/STATUS_HISTORY_2026-12-02.md`。
- **Git 分支（2026-12-04）**：本地仅 `main`，跟踪 `origin/main`；`origin` = `https://github.com/ChenMJack/aiflow-os.git`；本地 bare 仓库已删除；Windows 同样从该远端 clone/pull。分支纪律见 `CONVERSATION_RULES.md` §3.10 / `CLAUDE.md` A3。
- **代码状态**：执行层/角色/剧本/vault/conductor 已落地；最近完成持久 defaults（ADR-085）、派生视图同步（PROJECT.md/profile.name/brief.txt）、真实使用测试 A-E（全 PASS）。
- **测试基线**：以 §3 为准（Linux 1996 passed + 1 skipped，2026-12-07 复测摩擦修复 + 2026-12-05 真实使用摩擦修复 + 安全修复 + 文档链接 + MCP/CLI 收口 + handoff add + 记忆闭环 P0/P1 + 向量记忆 + 生命周期 + RAG 护栏 + RAG addon 后；未装 RAG addon 为 1939 + 2；Windows 1905 + 51 为 `8ad7d7c` 基线（2026-12-07 复跑），此后日更修复 + conductor 写权限待复跑）。
- **下一步**：体验层已收口；重建发布包、真实项目日更或其它 harness（见 §7）。
- **Phase B 硬约束收尾（2026-12-03）**：`conductor role start` 接入 role guard（role.yaml 存在 / stage 角色一致 / `--tool` 白名单，`--allow-hat` 显式例外）；`conductor stage finish --status changes_requested` 接入 `max_review_loops` 门禁（`--allow-loop` 例外）；新增 6 条测试，Linux 基线 1853+1。
- **体验层方向澄清（2026-12-03）**：使用方式是“说目标”，由主 CC 理解原话、读索引、选剧本/角色，不要求用户背命令；aiflow 只提供索引/状态/工具/存储，不做语义分析或路线决策。体验层（CC 选路 + 紧凑索引、可视化自动拉起、记忆索引、可视化安装器、多 harness）当时写入 `docs/EVOLUTION.md` §4.1 为 Target；2026-12-05 已陆续实现，Current 见 §0/§5。硬红线不变；原“不做清单”改为“硬红线 + 阶段性不做”。
- **三层子 CC 测试（2026-12-03）**：总 CC → 子 CC → 孙 CC 协议 A/B/E PASS；项目零写入；E 真开 Explore 孙 CC 做 risks 复审，结论 changes_requested（F0：P5/P6 `fd` 未初始化就 close）；发现 `reviewer` outputs 与 stage 输出不一致（已补文档）、lab 副本非 git（协议改用文件哈希）。`brief` 已合并 vault 项目 knowledge（2026-12-03 修复）。后续 F0 收口、risks Round 2 approved、ADR-20261203-01 accepted、task done；5 条记忆候选已确认（`candidates_pending=0`，`knowledge=14`）。详见 `docs/analysis/REAL_USE_TEST_RESULT_2026-12-03.md` 追加节。
- **UX 收口（2026-12-03）**：`conductor status`（只读，与 dashboard 同源）、`case` 省略 `--profile` 时按 cwd 自动解析、brief/doctor 共用 RAG 状态提示（缺 RAG 记 `info`，不影响 doctor ok 与 build/deploy）已实现；新增 8 条测试。
- **体验层/安装器进度（2026-12-04）**：双启动器（`aiflow-installer` / `.cmd`）+ 引导式向导（检查/安装/卸载）；完整性门禁、git 在线修复、RAG 勾选+系统文件选择器/在线 URL 下载+进度+sha256、卸载清单/勾选移除；Linux 绿色纯净版重建并验证启动器/检查通过。镜像实测：华为云 PyPI 快（~1MB/s）、hf-mirror 可达（1MB ~377KB/s）、ModelScope/PyTorch CPU/codeload/API 可达、raw host 超时。GitHub release **`v0.1.0` 已发布绿色纯净版（2026-12-04/05）**：11 个资产（Linux/Windows 本体 + 双平台 RAG addon + 模型 + `.sha256` + `SHA256SUMS`），旧 core/runtime/wheels 已删除；公网抽检 200。Linux/Windows 包均含 pytest，开发/测试不再使用 `.venv`。安装器已预填 release 默认 URL（env/defaults 可覆盖），默认 URL 自动校验 SHA-256、自定义 URL 才显示可选 hash；镜像测速/失败切换已接入（候选 Range 1KB 探测，按延迟切换，不落半成品）。Windows 包已按 12-05 `main` 重建（§7.2 #43）；下一步真实项目日更 / 其它 harness。
- **体验层收口（2026-12-05）**：Codex MCP harness、stage token 上报/展示、跨项目全局索引、任务图谱（json/mermaid）、recall+RAG 融合、按 mode/industry 预算硬门禁已实现；v0.1.0 的 Linux 与 Windows 包均已按 12-05 `main` 重建/测试/验收/发布（Windows 见 §7.2 #43）。验证：当时 Linux 1881+2。
- **真实使用测试 2026-12-03**：A-E 全 PASS；A 123.9s/26 calls/0 重问，B 103.2s/25，C target build+备份+只读验收（用户选 A 不重启），D dry-run 后经确认写 2 条，E architect 9 calls + role 时间线。修了 dashboard Next 口径、`brief` 自动解析 profile、`handoff list --json`、`knowledge add` 落点 warning。结果见 `docs/analysis/REAL_USE_TEST_RESULT_2026-12-03.md`；deploy preflight 已实现；下一步 Windows / UX 收口。
- **中立复盘（2026-12-05，HEAD `25d699a`）**：全面只读分析（文档/代码/功能/测试 + 发布物核对）。结论：工程底座强、核心连续性价值未验证、状态层文档有矛盾、3 个安全缺口（Windows write guard `python3`、`qt_debug` `shell=True`、日志回传未脱敏）；本机 `runtime`/MCP/defaults 已漂移，但 release 包本身是新的。优先级调整为“先修安全缺口 + 环境对齐 → 真实日更 1–2 周”，暂停新增 harness/角色。本轮已修 3 个安全缺口并对齐 MCP/daemon（见 §7.1），下一步真实日更。详见 `docs/analysis/NEUTRAL_REVIEW_2026-12-05.md`。
- **A/B 实测（2026-12-05，D8007 V023b 两阶段）**：A=aiflow conductor，B=纯 CC；同任务、同模型、两份同哈希副本。首次分析 A 57k tokens/45 calls/223s，B 90k/51/208s，质量打平；隔天续接 A 66k/34/174s，B 52k/18/180s，B 更省、两臂都 0 重复提问且无需重扫。结论：aiflow 无稳定质量优势，价值在零写入/角色分离/审计/恢复入口；未证明“第二次进入更快”。dogfooding 发现并修复 `stage finish --report` 重复 frontmatter；发现 `architecture_review` 缺 ad-hoc 跟进 stage。详见 `docs/analysis/AB_TEST_2026-12-05.md`。
- **历史记录**：`docs/analysis/STATUS_HISTORY_2026-12-02.md`（Phase -1~P5-1、A/B、真实使用测试、修复记录）。新变更只在本节留 1 行摘要，详细进 history；不要继续把 §1 写成编年史。

---

## 2. Phase -1（历史）

Phase -1 可行性验证已完成（2026-11-27，Go 8/8）；三项强制项（零写入 / state 恢复 / patch+diff）通过。详细表与证据见 `docs/archive/acceptance/FEASIBILITY.md` 与 `docs/analysis/STATUS_HISTORY_2026-12-02.md`。

---

## 3. 当前代码/测试基线

- **测试基线（Linux）**：`scripts/test.sh full` → **2041 passed + 2 skipped**（2026-12-09，绿色纯净版开发 runtime + RAG addon；含 onboard 2 条 + 文档导入 2 条 + resume/brief 健康行 1 条 + 冲突合并 2 条 + 索引治理 2 条（过期检测/doctor）+ 安装器 reranker 5 条（离线/依赖/缺文件/在线下载/模型解压）+ 检索策略/稳健融合/rerank/扩展 10 条新测试：向量-only 补位、去重、strategy 路由、lexical 跳过向量、rerank 不可用回退、rerank 重排、rerank 运行时失败回退、MRR/P@1、同义映射、expand 端到端；其余含记忆收口 4 条 + 角色 P0 2 条 + reviewer mode 1 条 + handoff 摘要 1 条 + resume quick notes 1 条 + conductor profile precedence 1 条 + done-task display 1 条 + known_code 截断 2 条 + `.diff` frontmatter 1 条 + 需求复用 2 条 + budget show 3 条 + Windows CRLF/write guard 2 条新测试；2 skip = bootstrap `.cmd` 启动器仅 Windows + Windows 路径回归测试仅 Windows；未装 RAG addon 时为 **1947 + 3**（未单独复跑），多出的 skip 来自 `pymupdf` datasheet 模块；快速套件 `scripts/test.sh fast` → **1835 passed + 1 skipped + 189 deselected，≈31s**；2026-12-07 复测摩擦修复新增 4（handoff confidence 1 / brief --project 1 / report 相对路径 1 / profile 名自动对齐 1；seed skills 扩展现有测试）+ 日更暴露 bug 修复新增 5（write guard 路径匹配 1 / playbook 输出唯一性 1 / task_done 兜底 1 / conductor 写权限 2）+ 小改动快速路径新增 2（small_change 1 / resume 自动解析 1）+ 部署/恢复体验新增 2（自动备份 1 / 服务详情 1）+ 记忆体检 1（memory doctor）+ 冲突建议 1（memory conflicts）+ lexical 扩展 1（recall --expand）+ RAG workspace 解析 1 + code RAG 规模护栏 1 + datasheet RAG 接入 2 + 记忆优先恢复 2 + Phase 0 正确性 5 + Phase 3 零写入 1 + 2026-12-05 真实使用摩擦修复新增 9（init 跳过 build-* 产物 1 / init 窄根警告 1 / frontmatter 冒号 1 / conductor 自动 profile 3 / 预算继承 1 / task id 自动补前缀 2）+ 安全修复 8（telemetry 脱敏 3 / collect raw 1 / hook 平台入口 2 / qt native argv 2）+ 文档链接检查 3 + MCP stdio 3 + suggest 1 + doctor 2 + conductor start 1 + installer Host/Origin 3 + stage report frontmatter 1 + handoff add/summary 5 + memory/resume 10 + memory P1 9 + memory vector 5 + RAG guard 6 + memory lifecycle 6；含 installer online RAG 1 + runtime layout 1 + uninstall inventory 2 + RAG picker 2 + RAG offline 2 + online repair 2 + Phase1 6 + MVP 3 + project index 3 + stage timing/auto refresh 2 + session 编辑入口/锁提示 1 + UI autostart 2 + session 页/UI open 2 + guard_bypass 2 + candidates discard 2 + done task 复用 1 + candidate details 截断 1 + memory ID 唯一 1 + brief vault memory 1 + conductor 硬门禁新增 6（role start 契约 3/review loop 2/CLI 1）+ UX 收口新增 8（conductor status 3/case 自动 profile 2/RAG 提示 3）+ Phase 0 新增 103 + P1 新增 69 + P2 新增 63 + P3-1~P3-10 新增 55 + P4-6 新增 34 + P4-1 新增 10 + P4-8 新增 9 + P4-3 新增 13 + P4-7 新增 6 + P4-2 新增 10 + P4-2 UI 新增 18 + P4-4 新增 8 + P4-9 新增 6 + P4-5 新增 8 + P3-11 新增 4 + P4-10 新增 19 个契约测试 + runtime setup 1 + embedder 2 + doctor 1 + P5-1 10 + 真实项目 lab 修复 7 + F5 c-qmake 7 + F6 next 路由 12 + P0 conductor 32 + qmake 3 + context 4 + setup 3 + init output 1 + vault env 2 + CLI 信封 5 + doctor ready 5 + serve stale 3 + runtime skip-deps 1 + vault seed 7 + Phase B 一致性 5 + 第二批 4 + suggest 3 + memory candidates 3 + workbench 1 + packet refresh 1 + derived views 1 + session name 1 + defaults 5 + sync-profile 4 + role events 6 + rules 5 + company/rules stage 4 + skills 5 + rules inspector 1 + ui p1 6 + asset lifecycle 8 + ui bridge 5 + session review 1 + next-stage 1 + brief profile 1 + deploy preflight 3 + installer 默认 RAG URL 6 + installer 镜像测速 7 + installer remote HEAD 修复 1 + installer 自动 SHA 校验 2 + 绿色纯净版开发 runtime 3 + Windows 协作新增 8 + Codex harness 8 + stage token 上报 2 + 跨项目索引 3 + 任务图谱 2 + RAG 融合 2 + 模式预算 4；vault 角色/剧本与 packs 已由契约测试实校；当前文档 HEAD 见 `git log -1`，两者不是同一概念）。
- **Windows 复跑（2026-12-09）**：`86d8711` full → **1965 + 52, 0 failed（163.62s）**；覆盖 recall 策略/融合/expand/rerank、安装器 reranker 选项及新增 15 条测试；Windows 主包已按同一 HEAD 重建并上传，公网下载 sha256 一致。
- **已知偶发（Linux）**：`tests/contract/test_ui_daemon.py::test_ensure_status_stop` 在主机负载高时偶发超时（单跑/复跑通过；2026-12-05 全量观察到 1 次）。
- **测试基线（Windows）**：`scripts\test.ps1 full` → **1965 passed + 52 skipped, 0 failed**（2026-12-09，绿色纯净版 runtime（默认含 pytest），**163.62s**；HEAD `86d8711`；含 recall 策略/融合/rerank/expand 与安装器 reranker 选项新增 15 条测试；此前 `9fa838f`+CRLF/write guard 修复为 1950 + 52 / 168.82s，`8ad7d7c` 为 1905 + 51 / 157.89s）。绿色纯净版下 `test.ps1` 已补 pywin32 路径（`pylib\win32`、`pylib\win32\lib`、`pywin32_system32`）；测试统一同时隔离 `HOME`/`USERPROFILE`；8 条 `uninstall.sh` 契约测试按 POSIX-only 显式 skip，其余 skip 为 vault/POSIX 相关。此前 HEAD `ed61190`/`7c35513` 的 1794+54 基线为 `.venv` 时期记录，已作废。已知偶发：`tests/unit/test_host.py::test_localhost_run_timeout` 在主机满载时可能报 `unknown`（单独复跑 3/3 通过，全量复跑通过）。
- **Windows 本轮待复跑（2026-12-09）**：索引治理/合并/健康行/文档导入/onboard 共 9 条新测试尚未在 Windows 复跑；Windows 基线仍为 `86d8711` 的 1965 + 52。
- **Windows 复跑（2026-12-09）**：`86d8711` full → 1965 + 52, 0 failed（163.62s）；Linux 本轮 `86d8711` 基线记录为 2032 + 2（§3）。Windows 主包本地重建：`aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip`（80,423,385 B，sha256 `e53be433…`），`accept_windows.ps1 -SkipTests` PASS；包内 `rerank.py`/`recall.py`/`installer_server.py`/测试与工作区 **CRLF 归一后内容一致**（Windows 包使用 CRLF）；已上传 release，公网下载 sha256 一致。
- **跨平台门**：测试改动必须 Linux + Windows 双平台跑；Linux 全绿不等于完成。Windows 必须 0 failed（平台相关 skip 允许），详见 `docs/environment.md` §5.5。
- MCP：**10 个执行工具**（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
- 适配器：build 6（cmake/iar/keil/ninja/platformio/qmake）；deploy 6（jlink/keil/openocd/platformio/ssh/stlink）。
- RAG：可选；datasheet 已用 HC32L110/SI24R1 真实 PDF 验证（106 页/164 块/1024 维）。
- **文档基线**：文档收敛 Phase 0-4 已提交（57c2109/c7244e0）；`git status` 应为干净。当前 HEAD 以 `git log -1` 为准；不要用文档 HEAD 反推测试基线。

---

## 4. 活跃文档 / 归档

活跃文档以 `docs/READING_MAP.md` 为唯一地图（本节不再复制清单）。历史/Phase 报告在 `docs/archive/`，索引见 `docs/archive/README.md`。

---

## 5. 已知缺口 / 遗留（当前）

| 项 | 状态 | 处理 |
|---|---|---|
| 文档收敛 | ✅ Phase 0-4 已提交；2026-12-07 单源收敛第一批 | 顶层活跃文档 29→24；操作手册合并为 `docs/OPERATIONS.md`；`IDEAS.md` 并入 `FUTURE_BACKLOG` 附录并归档；修正剧本/CLI 计数、UI/公司文档状态、路线重复、红线/白名单/接手顺序的单源；链接检查通过 |
| UI 工作台 | ✅ P0-P4 已实现 | role 事件/时间线 + 锁/pending/daemon + 资产生命周期 + 请求文件 bridge + 会话回顾（`docs/UI_WORKBENCH.md`） |
| 公司规则/记忆分层 | ✅ P0-P4 已实现 | `rules show` + personal defaults + `company init` + `rules` stage + `skills` 组合 + dashboard Rules 段（`docs/COMPANY_CONTEXT_MODEL.md`） |
| `default_workspace_dir(cwd)` 命名 | 已知 | 仍是 `<name>_<hash>`；已落在持久 data 根下（ADR-085） |
| MCP 读新 defaults | 已知 | 已有 MCP 需重启/Reload Window；无自动重启 |
| deploy preflight | ✅ 已实现 | `deploy --preflight` 只读检查；policy ask/deny 已移到上传前，避免半部署 |
| Windows 全量测试 | ✅ 已复跑到 `86d8711`（1965+52，0 failed） | Windows `1965 passed + 52 skipped, 0 failed`（163.62s）；Linux `86d8711` `2032 passed + 2 skipped`；Windows 主包已重建并上传（`e53be433…`，accept PASS，公网校验一致） |
| 写守卫命令匹配/安装 | ✅ 已修（2026-12-07） | `command_hits_protected` 改为命令内绝对路径 token + `is_under` 路径段匹配；已安装到本机 hook；doctor 报告安装状态；hook 使用当前解释器绝对路径 |
| conductor 子 CC 写权限 | ✅ 已支持（2026-12-07） | `hooks install --conductor-root <root>` 显式授权；general-purpose conductor 可写该根并跑构建/本地 git，Explore/Plan 角色仍只读，deploy/systemctl 仍拒绝 |
| `git` stage 假完成 | ✅ 已修（2026-12-07） | git stage 改用独立 `git-notes.md`；seed/本机/真实 vault playbook 已更新；新增“同一输出不得跨 stage”契约测试；`task.md` done 作为旧任务兜底 |
| 角色工具白名单 | ✅ 已强制 | `conductor role start` 校验 role.yaml 存在、stage 角色一致（`--allow-hat` 例外）、`--tool` 白名单 |
| 循环/重试门禁 | ✅ 已实现 | `stage finish --status changes_requested` 超过 `max_review_loops` 拒绝；`--allow-loop` 例外 |
| 剧本/角色索引（CC 选路） | ✅ 数据层已提供 | `playbook list` 已含 description/stage_ids/roles；`role list` 已含 purpose/stages/read_only；aiflow 只提供数据，不做意图分类/语义推荐。`conductor suggest` 仅保留 state/brief 机械提示（`PLAYBOOKS.md` §2.1、`ROLES.md` §1.2） |
| 可视化自动拉起/实时指标 | 部分实现（2026-12-03） | `/session/<p>` 每 2s 刷新，显示 stage 耗时/工具调用；conductor 自动 ensure/open；编辑页同源 iframe 嵌入会话页 + stage 锁提示；原生表单仍 Target；token 已支持 CC 上报（`UI_WORKBENCH.md` §9.1/P5） |
| 记忆索引（需求→文件/文档/结论） | ✅ P0/P1/生命周期（2026-12-05）；扩题+融合（2026-12-08）；索引治理（2026-12-09） | `project index build --all` 汇总全局索引；`recall --all-projects` 跨项目；`project index graph` 任务图谱；`knowledge/memory.jsonl` + `aiflow resume` + `project memory backfill/index/supersede/due`；`recall`/`brief` + CJK 2-gram + bge-m3/LanceDB；`--strategy auto\|lexical\|hybrid\|rerank`，词法权威、向量补位/同分，摘要去重；`--expand` 同义/序数扩展后词法 16/20、混合 18/20、MRR 0.735、零回退；可选 `--strategy rerank`（bge-reranker-base 只重排融合 top-k，模型本地、不进发布包，内存不足自动回退）；reranker 模型已上传 release `v0.1.0`（`9b616a03…`，平台通用）；`meta.json` 记录 model/dim/count/source_hash/built_at，doctor/recall 提示 stale；`memory merge`（dry-run/--yes，superseded + merged_from）已实现；`resume`/`brief` 显示 `memory_health`（stale/due/duplicate/RAG/rerank，不加载模型）；`memory import-docs` 按 section 导入项目文档（Check_Rk 6→8/10，混合 MRR 0.750、rerank 0.800）；剩余跨项目向量、真实项目使用 |
| 可视化安装/卸载 | Phase 1 已实现（2026-12-04）；reranker 可选（2026-12-08） | 双启动器 + 引导式向导；git 在线修复；RAG 勾选+文件选择器/在线 URL 下载+进度+sha256；reranker 可选（离线/URL，装到 `app/data/models/bge-reranker-base`，依赖 RAG）；卸载清单/勾选移除；重克隆/Core 在线下载/其它 harness 仍 Target（`PORTABLE_DISTRIBUTION.md` §11） |
| 首次接手/新项目 | ✅ `aiflow onboard`（2026-12-09） | 一条命令完成 profile → attach → seed → `next_actions`；幂等、不建 task、不改源码；替代手工 init/查环境变量/读 aiflow 源码 |
| RAG 默认源/发布 | ✅ 已发布 + 默认 URL 已接入（2026-12-04） | `v0.1.0` 已收敛为 7 个绿色纯净版相关资产；安装器预填 release 默认 URL（env/defaults 可覆盖；addon 按平台选择，模型跨平台） |
| 镜像自动测速 | ✅ 安装器已集成（2026-12-04） | 在线下载候选 Range 1KB 探测、按延迟选择、失败切换；内置只有 release 官方源，其它镜像走 env/defaults 显式配置（`PORTABLE_DISTRIBUTION.md` §12） |
| 记忆优先恢复 | ✅ 已实现（2026-12-07） | `brief`/`resume` 展示 known_code（文件/函数+作用）；thinking-profile 进 read_first；CLAUDE.md B1 要求先 resume/recall 再扫代码。2026-12-07 收口：`lead_summary` + task/summary 去重 + known_code 按记录分组；d8007-real 旧记录待清理 |
| known_code 偏长 | ✅ 已修（2026-12-08） | `known_code` 每条只保留前 3 个 anchors + `anchor_count`；`resume`/`brief` 显示 "(+N more)"；摘要上限 240→160、默认条数 12→8（真实 resume 61→45 行）；共新增 2 条测试 |
| 窗口文件防御性加固 | ◐ round 1–4 完成（2026-12-08） | 用户原话要求逐轮补指针/异常防御；round 1 `winFilePath.c`/`winNetSet.c`/`winWifiSet.c`（17 条，`2e7e74c`），round 2 `winSecAdj.c`/`winCurveSet.c`（5 条，`e752967`），round 3 同两文件回调/入口（11 条，`2273ae8`），round 4 `winFilePath.c`（13 个判断点，`05650cc`）；下一轮候选见 `T-defensive-windows-4/next-round.md` |
| 有效预算 mode 上限 | ✅ 已调整（2026-12-08） | `vault/personal/budgets.yaml` 覆盖 `modes.standard` 120 calls / 400k tokens；developer role 60→120；实测 `effective_budget=120/400000`，round 3 的 111 calls 现在在预算内 |
| 多轮任务需求复用 | ✅ 已实现（2026-12-08） | `conductor start --reuse-requirement-from <task>`：复制已批准 `requirement.md`/`summary.md`、改 task_id/status、加 `reused-from` 证据并跳过 requirement stage；`--dry-run` 只预览；新增 2 条测试 |
| 预算可见性 | ✅ 已实现（2026-12-08） | `aiflow budget show --project <p> [--role] [--mode] [--industry]`：打印每个 role 的 `min(role, mode, industry)` 与来源（built-in / personal override）；只读；新增 3 条测试 |
| developer 3 文件预算 | ✅ 已修（2026-12-08） | 3 文件 + 依赖邻域实测 56 tool_calls；`max_tool_calls` 30→60（seed + 真实 vault）；ROLES §10.3 记录；更多文件拆轮 |
| 产物 frontmatter | ✅ 已修（2026-12-08） | `.diff/.patch` 由 stage start 建空文件、stage finish 不要求 frontmatter；新增 1 条测试 |
| 只读角色 agent_type | ✅ 已修（2026-12-08） | 11 个分析/评审/协调角色 `read_only: true`（developer 除外），`agent_type=Explore`；requirement/architect 测试已更新 |
| 角色 skill 管线 | ✅ P0 已实现（2026-12-08）；P1 部分 | `role_start` 自动附加 `role/<role>` SKILL.md 到 `skills`/`skill_paths`；`role_contract` 含 purpose/read_first/model/model_hint/agent_type/tools/mode；requirement/developer/project-analyst/reviewer/tester/architect/product/user/git/tech_lead/mentor/manager 内容已更新（12 角色全部更新）；reviewer 支持 `mode=requirement|code` + `model_by_mode`；tester Qt/UI 优先、architect 评审+方案；product 需求守门员、user 首次使用/误操作、git 含 push/PR 计划；tech_lead 决策把关、mentor teach-back、manager 轻量协调；profile 可选 `scripts`/`environment`/`company_docs`；overlay 见 COMPANY_CONTEXT_MODEL §5.4.1；设计见 `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md` |
| quick_change resume | ✅ 已修（2026-12-08） | `resume` 优先用 active task 的 `change-notes.md` 作为 summary，并从 handoff notes 去重；git-notes 仍展示；新增 1 条测试。见 `docs/analysis/REAL_USE_DAILY_2026-12-08.md` §4 |
| conductor start profile | ✅ 已修（2026-12-08） | 无 `--profile` 时优先用 `--project` 的 `state.execution.profile`，再回退 cwd；修复子 CC 从 aiflow 仓库 cwd 启动时 packet 指向错误 profile；dry-run 已验证，新增 1 条测试 |
| quick task 状态 | ✅ 已收口（2026-12-08） | `resume` 对 `task.md=done` 显示 `last task (done)`；`quick_change` 完成用 `stage finish --status done`（无复审）；现有 change-notes 已置 done；新增 1 条测试 |
| datasheet RAG 接入 | ✅ 已实现（2026-12-07） | `brief`/`doctor` 检测项目 `docs/`、`references/`、workspace `references/` 的 PDF；无索引时提示 `rag index-datasheet`，不自动建、不加载模型 |
| RAG/VM 内存安全 | ✅ 护栏已加（2026-12-05）；10GB 实测可用（2026-12-07） | bge-m3 约 2.2–2.5G；加载前要求 `MemAvailable>=4000MB`（`AIFLOW_RAG_MIN_FREE_MB`），线程默认 2；本机 10GB 下记忆索引 50 条/峰值 3.2GB，改写 4/6→5/6，`--rag` 单次约 26.6s/2.1GB，保持 opt-in；低内存实测 guard 拒绝；code RAG 在本机 CPU 上过慢（200 chunks >7min），暂不建；系统层见 `docs/environment.md` §10、`docs/analysis/MEMORY_RAG_10G_2026-12-07.md` |
| 多 harness | Codex MCP MVP（experimental，2026-12-05）；Cursor/Workbuddy/Codebuddy/DeepSeek 仍 Target | 安装器可勾选 Codex，写 `~/.codex/config.toml` managed block；不含 CC skills；模板 `docs/harness/codex/AGENTS.md` |
| `brief` 项目记忆 | ✅ 已修（2026-12-03） | `brief` 按 code_root 找到 vault 项目，合并 `vault/projects/<p>/knowledge` 为 `## Vault memory`；read_first 先 vault 后 workspace；新增 1 条测试 |
| write guard 绕过 | 已硬化（仍 best-effort） | 三层测试 adr 阶段 `summary.md` 被拦截后子 CC 用 shell 写入；ADR-095/协议定“绕过=FAIL”；Bash 模式已扩展；10 分钟窗口内同路径重试直接拒绝，后续写操作日志标 `bypass: true`（状态在 `~/.aiflow/logs/write-guard-state/`） |
| 写守卫误拦普通命令 | ✅ 已修（2026-12-09） | `_BASH_WRITE_RE`/`_BASH_DANGEROUS_RE` 忽略 fd 前缀与 `/dev/null`；`make/qmake ... 2>/dev/null` 放行，`> /etc/...`/`> ~/...` 仍拒绝；hook 已重装；契约测试覆盖 |
| 记忆 ID 同秒重复 | ✅ 已修（2026-12-03） | `memory.py` 同秒 decision/code-map 自动加 `-2/-3`；d8007 现有 3 条已改唯一；新增 1 条测试 |
| 候选 details 截断 | ✅ 已修（2026-12-03） | `memory_candidates.py` 改为按行截断并标注 `[truncated ... full text: <source>]`；d8007 ADR 决策条目已补全 N1/N2 并标源；新增 1 条测试 |
| done task 复用 | ✅ 已修（2026-12-03） | `conductor start` 不再复用所有 stage 已完成的 `active_task`；同秒新 task id 追加 `-2`；新增 1 条测试 |
| 候选丢弃 | ✅ 已实现（2026-12-03） | `project candidates discard --file <f> [--id] [--reason] --yes` 把 pending 标为 discarded 并保留文件；默认 dry-run；新增 2 条测试 |
| `manager`（People Manager） | Target | 先轻做 |
| 个人 thinking-profile | 模板 | `vault/personal/thinking-profile.md` 待用户逐项确认 |

---

## 6. 环境（简表）

- Linux：Ubuntu 22.04；`/opt/App` 真实项目；RK3568 `192.168.31.172`。
- Windows：`192.168.31.56`；IAR 7.3/9.2、Keil UV4、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。
- profile/DB/artifacts：工具侧 `data/workspaces/`；项目记忆：`vault/projects/`。
- 磁盘：约 34G 可用（2026-11-24 清理后）。

---

## 7. 下一轮操作

### 7.0 当前下一步（2026-12-08）

1. ✅ **Windows 全量复跑 + CRLF/写守卫修复**：Windows `1950 + 52, 0 failed`（168.82s）；Linux `507c285` `2017 + 2, 0 failed`（56.06s）；跨平台门双绿。
2. ✅ **发布包重建（只更新本体包）**：Linux 已重建并上传（55,278,910 B，sha256 `d0d37d54…`）；**Windows 已按 `86d8711` 重建并上传（80,423,385 B，sha256 `e53be433…`，accept PASS，公网下载 sha256 一致）**；`SHA256SUMS` 两行已更新，addon/models 行不变。构建避坑见 `docs/PORTABLE_DISTRIBUTION.md`（勿从 GitHub 重下 python-build-standalone）。
3. ◐ **真实日更续跑**：round 5+ 可用 `conductor start --reuse-requirement-from`；记录四指标；板上人工 AC2–AC5。
4. ✅ **混合检索稳健融合 + 可选 rerank + 查询扩展（2026-12-08 完成）**：词法序权威、向量只补空位/同分；`--strategy rerank` 接本地 `bge-reranker-base`（只重排融合 top-k）；`--expand` 做同义/序数扩展（词法 16/20、混合 18/20、MRR 0.735）。**下一步可选**：用当前 main 重建 release 主包（含安装器 reranker 选项；Linux 可本机重建，Windows 需真机或复用现有 runtime）并补 Windows 验收、第二项目/holdout 评测、冲突合并。
5. **Not now**：新 harness/角色/剧本、code RAG、重 UI。

### 7.1 历史下一步（2026-12-05）

1. ✅ **修 3 个安全缺口（2026-12-05 完成）**：Windows write guard 改用 `sys.executable`（不再硬编码 `python3`）；`qt_debug_nodes` 拒绝 shell 元字符并按 argv 执行（`shell=False`）；`telemetry` 模型可见日志默认脱敏，`collect` 本地 bundle 保留原文。安全修复新增 8 条测试，另补文档链接检查 3 条；Linux 基线见 §3（1959 + 1，含 RAG addon；无 addon 1902 + 2）；Windows 已按 `8ad7d7c` 复跑（1905 + 51，0 failed），且需重新安装 write guard hook（`aiflow hooks install --yes`）才会写入新的 `python.exe` 命令。
2. ◐ **对齐本机环境（2026-12-05 部分完成）**：MCP 已改指 `runtime/aiflow` + `AIFLOW_DEV_REPO=/home/embedsky/aiflow`（`setup --status` matches_expected=true）；已停掉遗留 UI demo daemon（pid 1023282 / 8766）。`~/.aiflow/defaults.yaml` 保留指向真实项目 vault（`aiflow-real-8007`，含 d8007-real 记忆，属有意配置，不改）。**需 Reload Window / 新开 CC 会话重启 MCP，stale 才会消失。**
3. ✅ **测试/CLI 收口（2026-12-05 完成）**：MCP stdio 真实客户端握手/工具清单/调用/错误信封 3 条；`conductor suggest --project` 从 `state.execution.profile` 解析；`doctor` 增加 `ready.blocked_by` 解释 warn/fail；空 vault `--dry-run` 读 seed 模板；`playbook/role/pack list --json` 接受；安装器 Host/Origin 防 DNS rebinding；PyYAML 提为硬依赖。Linux **1959 + 1**（含 RAG addon）；Windows 已按 `8ad7d7c` 复跑（1905 + 51，0 failed）。
4. ✅ **A/B 实测 + dogfooding（2026-12-05）**：D8007 V023b 两阶段 A/B（aiflow vs 纯 CC）；首次分析质量打平，隔天续接纯 CC 更省 tokens/calls；aiflow 无稳定质量优势，价值在零写入/角色分离/审计/恢复入口。修复 `stage finish --report` 重复 frontmatter；补 `handoff add`（ad-hoc 跟进，自动 frontmatter）与 `summary.md` 恢复入口（`handoff list` 的 `entry`）。详见 `docs/analysis/AB_TEST_2026-12-05.md`。
5. ✅ **记忆闭环 P0/P1（2026-12-05 完成）**：P0 自动记录 + `aiflow resume`；P1 `recall`/`brief` 接入 `memory.jsonl` + CJK 2-gram、`project memory backfill`、`project memory index`（bge-m3/LanceDB）+ `recall --rag` 混合检索、10 问题评测（d8007-real 10/10；改写 3/6→4/6）。另加 **RAG 内存护栏**（`MemAvailable>=4000MB`）+ 线程限 2 + `scripts/sysmon.sh` 现场采样；**生命周期**（`review_at`、`project memory supersede/due`，recall/resume 跳过 superseded）。下一步：rerank/查询扩展、扩题集与证据正确性。设计见 `docs/VAULT.md` §4.4.2、`docs/EVOLUTION.md` §4.3；评测见 `docs/analysis/MEMORY_EVAL_2026-12-05.md`；内存安全见 `docs/environment.md` §10。
6. ◐ **真实项目日更 1–2 周**（总 gate、Now/Next 见 `docs/PERSONAL_USE_SPEC.md` §6）：已完成 2026-12-05 两阶段 A/B 模拟 + 2026-12-07 修复后 A 臂复测（`docs/analysis/REAL_USE_TEST_RESULT_2026-12-05_AB.md`）+ 2026-12-07 两天日更 A/B（`docs/analysis/REAL_USE_DAILY_2026-12-07.md`：A 1148s/183 calls/362k，B 359s/78/131k，质量均达标、0 重问）；dogfooding 摩擦已修（`init` 跳过 build-* 产物、根级 `.pro` 引用 `../` 时自动提升 `project.root`、conductor 自动/干跑 profile、frontmatter 冒号、预算按 task+role 继承接受、task id 自动补前缀、packet 提示 `handoff add`、seed 补 `skills`、`brief --project`、report 相对路径、profile 名自动对齐、confidence 归一）；日更又暴露写守卫子串误判与 `git` stage 假完成，已修；target build 成功（aarch64，md5 `7834f587…`），lab 本地提交 `3620602`，已部署并重启（远端 md5 一致、NRestarts=0），人工 AC 待按键；仍缺真实公司项目日更，记录四指标（隔天恢复/重复解释/handoff 复用/真实公司零写入）；这是继续加功能的 gate。
7. **暂缓**：新增 harness（Cursor/Workbuddy 等）、新角色/剧本、backlog 扩展；先拿真实摩擦数据。

### 7.2 变更历史（2026-12-02 ~ 2026-12-05）

> **历史记录**：不要从本节取当前基线/下一步；当前只看 §3/§7.1。

1. ✅ Windows 全量已补测（2026-12-03）：1794 passed + 54 skipped, 0 failed；当时 Linux 1847+1，硬门禁后为 1853+1（历史基线，已作废；以 §3 为准）。
2. ✅ Phase B 硬约束收尾（2026-12-03）：role guard 接入 conductor 派发 + `max_review_loops` 门禁；Linux 1853+1；Windows 待补跑这 6 条。
3. **体验层 Target（2026-12-03 澄清）**：先做真实项目日更 1-2 周，再按摩擦补“紧凑索引（CC 选路）→ 可视化自动拉起 → 记忆索引 → 可视化安装器”。不要同时铺开；硬红线不变。详见 `docs/EVOLUTION.md` §4.1。
4. ✅ 紧凑索引第一步（2026-12-03）：`playbook list` 输出 description/stage_ids/roles（排除 conductor）；`role list` 输出 purpose/stages/read_only。aiflow 只提供索引，不选路线。
5. **下一轮真实使用测试**：按 `docs/REAL_USE_TEST.md` 三层协议（总 CC → 子 CC 用户模拟 → 孙 CC 角色），用 `/home/embedsky/aiflow-lab/d8007` + `/home/embedsky/aiflow-real-8007` 先跑 A/B/E 最小闭环；改代码/skills 后先 Reload Window 再开子 CC。
6. ✅ `brief` 合并 vault 项目记忆（2026-12-03）：新增 `## Vault memory`，read_first 先 vault 后 workspace；Linux 1854+1。
7. ✅ 记忆 ID 唯一（2026-12-03）：`memory.py` 同秒追加 `-2/-3`；d8007 现有 3 条已改唯一；Linux 1855+1。
8. ✅ 候选 details 截断（2026-12-03）：按行截断 + 标注来源；d8007 ADR 条目补全 N1/N2；Linux 1856+1。
9. ✅ done task 不再复用（2026-12-03）：`conductor start` 检测所有 stage 完成则新建 task；同秒 task id 追加 `-2`；Linux 1857+1。
10. ✅ 候选丢弃（2026-12-03）：`project candidates discard` 标记 pending 为 discarded（保留文件/时间/原因）；默认 dry-run；Linux 1859+1。
11. ✅ guard_bypass 检测（2026-12-03）：10 分钟窗口内同 session+agent 被拒绝后，同路径重试直接拒绝；后续写能力工具/写命令日志标 `bypass: true`；Linux 1861+1。
12. ✅ 体验层第一步（2026-12-03）：`ui ensure --open --project <p>` + `/session/<p>` 会话页（阶段/角色/时间线/事件/handoff）；Linux 1863+1。
13. ✅ conductor 自动 ensure（2026-12-03）：`ui.autostart=true` 时 `conductor start` 自动 ensure/open `/session/<p>`；UI 失败只 warning；Linux 1865+1。
14. ✅ 会话页编辑入口（2026-12-03）：`/session/<p>` 加项目状态/角色/剧本入口；stage 锁新鲜时提示只读/pending；Linux 1866+1。
15. ✅ 会话页实时刷新（2026-12-03）：每 2s 刷新，显示 stage 耗时与工具调用数；dashboard 文本/JSON 也带 `stage_elapsed_seconds`/`stage_tool_calls`；Linux 1868+1。
16. ✅ 同页内嵌编辑（2026-12-03）：会话页用同源 iframe 嵌入项目状态/角色/剧本编辑页（`frame-src 'self'`）；stage 锁提示保留；Linux 1868+1。
17. ✅ 项目记忆索引第一步（2026-12-03）：`project index build/show` 生成 `knowledge/index.json`（tasks/roles/artifacts/evidence/files→tasks/references）；brief read_first 置顶；Linux 1871+1。
18. ✅ recall 接入索引（2026-12-03）：`recall` 可检索 `index-task` / `index-file`，支持“哪个任务分析过某文件”；Linux 1871+1。
19. ✅ 可视化安装器 MVP（2026-12-03）：`aiflow installer --open` 本地 token 向导，支持 MCP/skills/seed/UI autostart 注册与卸载；Linux 1874+1。
20. ✅ 安装器 Phase 1（2026-12-03）：双启动器（`aiflow-installer` / `.cmd`）+ 完整性检查门禁（git/zip）+ CC 默认 harness + 安装前检查；Linux 1880+1。
21. ✅ 引导式安装向导（2026-12-03）：主页三入口（检查/安装/卸载）；安装三步（目标→可选配件→确认），可回退；卸载完成提示删除本体；Linux 1880+1。
22. ✅ 安装器在线 git 修复（2026-12-03）：检查失败且为 git 包时，`git fetch --all --prune` 后只补缺失跟踪文件；不改用户已有改动；Linux 1882+1。
23. ✅ 安装器离线 RAG 包（2026-12-03）：安装第 2 步可填 addon/模型路径，校验后在第 3 步调用 `runtime add-rag`；需绿色纯净版；Linux 1884+1。
24. ✅ RAG 勾选 + 系统文件选择器（2026-12-03）：未勾选默认跳过；勾选后显示“浏览…”（PowerShell/zenity/kdialog/osascript），路径仍可手填；Linux 1886+1。
25. ✅ 卸载清单/勾选移除（2026-12-04）：列出 MCP/skills/UI/本体/vault/data；至少勾一项；vault/data 默认保留；完成提示删本体；Linux 1888+1。
26. ✅ 绿色纯净版重建验证（2026-12-04）：`--from-runtime --skip-deps` 重建 Linux 包；`aiflow-installer --help` 正常；包内向导 `/check` 通过（app/ 布局修复）；Linux 1889+1。
27. ✅ 在线 RAG 下载（2026-12-04）：安装第 2 步可填 addon/模型 URL 与 sha256，后台下载+字节进度；完成后进入第 3 步安装；Linux 1890+1。
28. ✅ GitHub release **`v0.1.0`** 已收敛为绿色纯净版（2026-12-04）：tag `v0.1.0`，11 个资产（Linux/Windows 本体 + 双平台 addon + 模型 + `.sha256` + `SHA256SUMS`）；公网抽检 200，`SHA256SUMS` 五项全部校验通过。✅ 安装器默认 URL 已接入（`resolve_rag_urls`：env > `defaults.yaml rag.*` > release；addon 按平台选择，模型跨平台）。✅ 镜像测速/失败切换已接入（候选 Range 1KB、按延迟排序、`.part` 失败即删并切下一个）。**下一步**：多 harness / 真实项目日更。
29. ✅ **Codex harness MVP（2026-12-05）**：安装器第 1 步可勾选 Codex；写 `~/.codex/config.toml` managed block（command/args/env，保留用户配置）；最小指令 `docs/harness/codex/AGENTS.md`；卸载可移除。Cursor/Workbuddy/Codebuddy/DeepSeek 仍待做。
30. ✅ **Windows 绿色纯净版构建/测试/验收/发布（2026-12-04，HEAD `68ea267`；已被第 43 条取代）**：`bundle_runtime.py --os windows --dev --unpack-to runtime` 构建成功；`scripts\test.ps1 full` → 1812 passed + 50 skipped, 0 failed；发布包 `dist\aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip`（79,795,871 B，sha256 `28ee4690…`，含 pytest）；`accept_windows.ps1 -RuntimeZip ... -SkipTests` → `RESULT: PASS`。已上传 release `v0.1.0`（zip + `.sha256` + 合并后的 `SHA256SUMS`），公网下载哈希校验通过。
31. ✅ 在线修复补 remote HEAD（2026-12-04）：`refs/remotes/origin/HEAD` 指向不存在的 `origin/master` 时，`_repair_remote_head` 改指 `origin/main`（或首个远端分支/删除）；`/check` 回显修复动作与结果；Linux 1904+1。
32. ✅ 收敛为绿色纯净版（2026-12-04）：对外只保留“下载→解压→aiflow-installer”；开发/测试改用含 pytest 的绿色纯净版 runtime（`--dev`），`scripts/test.sh|ps1` 不再使用 `.venv`；release 旧 core/runtime/wheels 资产已删除，引导重写；仓库内 install.sh/install.ps1、core/wheels 打包脚本与对应测试已删除。
33. ✅ Windows 绿色纯净版测试/验收修复（2026-12-04，HEAD `cdf2746`）：`test.ps1` 补 pywin32 的 `win32`/`win32\lib`/`pywin32_system32` 路径；测试隔离 `USERPROFILE`，防止误写真实 `~/.claude.json`；8 条 POSIX `uninstall.sh` 测试在 Windows 显式 skip；`accept_windows.ps1` uninstaller 路径改为 `runtime\app\scripts`。
34. ✅ **git clone 即用 + 开发同体（2026-12-04）**：仓库根 `aiflow-installer` / `.cmd` 首次自动从 release 下载对应平台 runtime、校验 SHA-256、解压到 `./runtime`，再进向导（`--runtime-zip` 支持离线包，`--print-plan` 只打印计划）；runtime 启动器自动识别 `<repo>/runtime` 并运行仓库源码（`AIFLOW_DEV_REPO` 显式覆盖优先）；runtime 默认包含 pytest，同一个目录既能使用也能跑测试；`vault/`、`data/` 在仓库根且 gitignore。Windows 1810+51，新增 8 条测试。
35. ✅ Linux 资产重发（2026-12-05，后被第 42 条最新重建取代）：按当时 `main` 重建 Linux green-pure（52 MB，sha256 `3118abdf…`，含 pytest），合并 5 行 `SHA256SUMS` 并上传。
36. ✅ **Windows RAG addon 发布（2026-12-04，HEAD `68ea267`）**：`aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz`（436,460,269 B，sha256 `c8adfe34…`）；安装器默认 addon URL 按平台选择；`accept_windows.ps1 -WithRag ...` → `RESULT: PASS`（torch 2.14.1+cpu、embedding 1024）；已上传 release `v0.1.0`。

37. ✅ Stage token 上报/展示（2026-12-05）：`conductor stage finish --tokens <n>` 写入 `stage_end.tokens`；dashboard/JSON/HTML/session 页显示 `stage_tokens` 与 `task_tokens`；负数拒绝；Linux 1870+2。

38. ✅ 跨项目记忆索引（2026-12-05）：`project index build/show --all` 汇总到 `vault/projects/index.json`；`recall --all-projects` 支持跨项目查文件/任务/项目，结果带 `project`；缺索引时提示先 build；Linux 1873+2。

39. ✅ 任务图谱（2026-12-05）：`project index graph --project <p> --format json|mermaid` 输出 task↔file↔role↔stage nodes/edges；Mermaid 可直接贴文档；只读；Linux 1875+2。

40. ✅ recall 与 RAG 融合（2026-12-05）：`recall --rag` 在词法索引上合并代码 RAG；同文件合并并标 `sources`；RAG 失败只 warning；`--all-projects` 暂不融合；Linux 1877+2。

41. ✅ 按模式预算（2026-12-05）：`vault/personal/budgets.yaml` + 内置 mode 默认；`stage finish` 的 tool_calls/tokens 按 min(role, mode, industry) 硬门禁；`--allow-budget` 放行；未上报 tokens 不强制；Linux 1881+2。

42. ✅ Linux 发布包重建（2026-12-05）：`main` 最新代码重建 green-pure（54,326,130 B，sha256 `5cfe9de6…`），含 Codex/token/跨项目索引/任务图谱/RAG 融合/模式预算；已上传并按 5 行 `SHA256SUMS` 更新；Windows 包已重建并上传（见第 43 条）。
43. ✅ **Windows 发布包重建（2026-12-05，HEAD `ae168bc`）**：按最新 `main` 重建 green-pure（79,836,168 B，sha256 `8edc2d5c…`，含 Codex harness/预算/跨项目索引/任务图谱/RAG 融合）；`scripts\test.ps1 full` → 1833 passed + 50 skipped, 0 failed；`accept_windows.ps1 -WithRag ...` → `RESULT: PASS`（torch 2.14.1+cpu、embedding 1024）；已上传 release `v0.1.0` 并更新 5 行 `SHA256SUMS`（Linux `5cfe9de6…`、Windows `8edc2d5c…`、双平台 addon、models）。


---

_最后更新：2026-12-09｜v0.1.0 已发布绿色纯净版（Linux/Windows 本体、双平台 RAG addon、模型与校验）；Codex MCP harness MVP、stage token 上报/展示、跨项目记忆索引、任务图谱、recall+RAG 融合、按模式预算已接入；Windows 绿色纯净版已按 `8ad7d7c` 复跑（1905 passed + 51 skipped, 0 failed；accept PASS）；2026-12-08 Windows 复跑到 `9fa838f`+CRLF/写守卫修复（1950 passed + 52 skipped, 0 failed），Linux `507c285` 复跑（2017 + 2, 0 failed）；2026-12-07 复测修 6 条摩擦 + 日更修 2 个 bug + conductor 写权限 + 快速路径 + 部署/恢复体验 + 记忆体检 + 冲突建议 + lexical 扩展 + RAG workspace 解析 + code RAG 护栏 + datasheet RAG 接入 + 记忆优先恢复 + Phase 0 正确性 + Phase 3 零写入，新增 28 条测试，Windows 已复跑 `9fa838f`（1950+52）；开发/测试也走绿色纯净版 runtime，不再使用 .venv；真实使用 A/B 完成并修复 dogfooding 摩擦；基线 Linux 2017 passed + 2 skipped（含 RAG addon；无 addon 1941 + 3，未单独复跑）；2026-12-07 记忆收口（lead_summary/task+summary 去重/hash 只看 active/known_code 分组）后新增 4 条测试；2026-12-08 角色 skill 管线 P0 + 12 个角色内容 + profile/overlay + handoff 摘要 + resume quick notes + conductor profile precedence + quick task 状态 + known_code 截断 + `.diff` frontmatter + 多轮需求复用 + known_code 摘要/条数再收口 + budget show 已实现（新增 15 条测试）；公平对照 Round 4 完成（A --quick 61.2k/113s vs B 冷启动 47.2k/137s，host md5 相同）；真实日更 Day 1–4 完成（commits 4db0514/d7b80f5，0 重问、零写入，Day 4 target md5 58353abd 不变）；换形态任务（防御性加固 round 1–4）完成 46 个判断点，commits 2e7e74c/e752967/2273ae8/05650cc，host build+启动通过；并修复 developer 预算、`.diff` frontmatter、只读角色 `agent_type` 三个摩擦；预算调整为 standard 120/400k、developer 120；加固已暂停（round 5 候选在 handoff），转向 aiflow 优化：新增 `conductor start --reuse-requirement-from`（多轮需求复用，新增 2 条测试）；`known_code` 摘要 240→160 字、条数 12→8（真实 resume 61→45 行）；新增 `aiflow budget show`（预算 min/来源，新增 3 条测试）；d8007-real active 66/superseded 66；Linux 本体已重建并上传（55,278,910 B，sha `d0d37d54…`），Windows 本体已重建并上传（80,423,385 B，sha `e53be433…`，accept PASS，公网校验一致），SHA256SUMS 两行已更新；记忆改写评测 6→20 题（词法 13/20、混合 15/20），检索改为策略化（`--strategy`）与词法权威融合，混合零回退、MRR 0.545；可选 rerank 已接本地 bge-reranker-base（只重排融合 top-k，MRR 0.677/P@1 0.65，不进发布包）；`--expand` 同义/序数扩展使混合 18/20、MRR 0.735；Linux 全量 2041+2，Windows 复跑 1965+52（0 failed，163.62s；索引治理/合并/健康行/导入/onboard 9 条待复跑）；真实 A/B Tool-v5.1 完成（A 476.7s/114/125,803，B 380.8s/70/110,516；A 8.0/B 9.5）；`aiflow onboard` 已加；记忆索引已加 meta.json 过期检测；`memory merge` 已实现；resume/brief 已显示 memory_health；`memory import-docs` 使 Check_Rk 6→8/10；安装器已加 reranker 可选（离线/URL，装到 app/data/models）；可选 reranker 模型已上传 release `v0.1.0`（`9b616a03…`，Linux/Windows 通用）；Linux 主包已按 `4461cb8` 重建（`d0d37d54…`，含 `--strategy`/rerank/`--expand`/安装器选项）；Windows 主包已按 `86d8711` 重建并上传 release（`80,423,385 B`，sha `e53be433…`，包内新代码 CRLF 归一后一致，accept PASS，公网下载 sha256 一致）；第二项目 Check_Rk holdout：原始词法 6/10 → `import-docs` 后 8/10 → 混合 MRR 0.750/P@1 0.70 → rerank 0.800/0.80（expand 同分）；跨项目仍低于 d8007，真实使用仍是 gate；历史见 `docs/analysis/STATUS_HISTORY_2026-12-02.md`。_
