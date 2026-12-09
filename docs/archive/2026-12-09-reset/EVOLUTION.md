# aiflow 进化方向：理想与现实（2026-12-04）

> 层级：L1 路线｜状态：✅ 当前有效｜必读：战略复盘/路线变更时读｜最后更新：2026-12-04
> 上位：`docs/BLUEPRINT.md`（为什么、要什么）、`docs/STATUS.md`（现在做到哪）
> 本文回答：**aiflow 应该往哪走、为什么、先做什么、不做什么、怎么判断走对了。**
> 本文不是分析稿，也不替代 ADR；重大决定仍写 `docs/DECISIONS.md`。

---

## 0. 一句话

**aiflow 的护城河不是“单次分析更聪明”，而是“第二次进入同一项目时更省力”。**

当前阶段的目标不是增加功能面，而是**证明连续性价值**：记忆、交接、零写入、可移植、个人思维，是否真的让跨公司/跨项目的第二次进入明显更快、更少重复解释。

---

## 1. 理想（压缩版）

- 个人跨公司、跨项目的项目操作系统；不污染公司项目；工具/角色/记忆能带走。
- 主 CC 指挥 + 角色子对话；角色读记忆、批量提问、复述确认、写 handoff、退出。
- 项目记忆随使用增长；文档驱动；证据优先；不依赖聊天上下文。
- 覆盖文档分析、代码接管、需求、开发、调试、架构、评审、测试。
- 角色/剧本/工具模块化；默认模板；可可视化；可持续迭代。
- 核心不是“AI 替你想”，而是**让你按自己的方式想**；teach-back、thinking-profile 服务这个目标。

---

## 2. 现实（2026-12-02）

> **历史快照**：当前状态见 `docs/STATUS.md`，当前路线见本文 §4.4；不要把本节当现状。

**已经有的（功能面）**
- 12 个角色、8 条剧本、5 个行业包；`role.yaml` + `SKILL.md` + `evals`。
- 10 个 MCP 工具 + 大量顶层 CLI 子命令；build/run/deploy/serial/debug/logs/collect/RAG/adapter。
- `vault/projects` 记忆、`handoffs/`、`state.yaml`、`events.jsonl`；write guard；export/import。
- Linux + Windows 绿色纯净版；离线/可移植；当前测试基线见 `docs/STATUS.md` §3。

**已经验证的**
- lab 项目接入、build、部署；`architecture_review` 端到端；三轮 A/B。
- 零写入 lab 验收；write guard 安装；handoff/state 恢复机制。

**还没验证的（关键）**
- 跨天恢复：第 3 天新会话能否靠 state/handoff/vault 接上，而不是靠聊天上下文。
- 重复解释是否真的减少；handoff 是否被复用；真实公司项目零写入。
- `tester` 角色在 Qt/MCU 测试里的实际价值。
- 角色是否“越用越好”（真实任务 → 角色更新闭环）。

**A/B 的结论**
- 冷启动单次评审：4/4、6/3、7/9；无稳定质量优势；A 成本高 40–60%。
- 这测的是“第一次进入时分析得多好”，**不是** aiflow 主张的“第二次进入时多省力”。

---

## 3. 五条理性判断

### J1. 价值主张收窄：从“更聪明的 AI”转为“更连续的个人工作系统”

单次分析质量打不过/打平纯 CC，且成本更高；继续在“冷评审质量”上加码，边际收益低。aiflow 应该把资源放在**记忆、交接、恢复、零写入、个人思维**这些“第二次进入”才体现的价值上。

### J2. 功能面已经过宽，先补闭环与度量

12 角色、8 剧本与过宽的顶层 CLI 已经超过“被验证”的范围。继续加角色/剧本/pack 容易变成角色剧场。当前应优先：**自动建议 + 硬状态 + 记忆候选 + 可验证指标**。

### J3. 编排要“薄而硬”：不做重引擎，但关键状态要硬约束

conductor 作为 CC skill 是对的（保住灵活性，ADR-047）；但不能只靠主 CC 纪律。至少要有：
- stage 失败写 `blocked_stage`，未 finish 不允许进入下一 stage；
- handoff/state/events 一致性检查；
- 预算硬门禁（已做，继续补齐任务级）。
这比“加一个 workflow engine”便宜，也更符合你的运行模型。

### J4. 测试角色是最大差异化缺口，但先做 v1 一个方向

你的测试设想（Qt UI + pyautogui、CAN/TCP/RS485/USART、100/200 次记录、测试门）目前只有 tester 契约和 runner。相比再加角色，这块更能体现 aiflow 在嵌入式/Qt 场景的独特价值。**先选一个方向做通，不要一次做通用测试平台。**

### J5. 角色与记忆必须能“累积”，否则“越用越好”是口号

- 每次任务后：memory candidate（摘要/锚点/source）+ 角色 CHANGELOG/评估记录。
- thinking-profile 从 teach-back 差异中更新（你确认后）。
- 没有这个闭环，角色只是静态 prompt，记忆也不会复利。

### J6. 文档要“少而准”，下一份是日常闭环手册

2026-12-02 已完成 Current/Target 收口；文档现在基本准确，但仍偏设计说明书。下一份文档应是**“一个需求从进入到提交的完整日常步骤”**，而不是更多设计稿。

---

## 4. 进化路线（Phase A–D，带 gate）

### Phase A（现在，1–2 周）：验证连续性价值

**做什么**
- 选一个真实项目（或 lab 副本），按“第 1 天接管 → 第 3 天新会话继续”使用。
- 记录 4 个指标：隔天恢复耗时、重复解释次数、handoff 复用次数、零写入（git status / 文件 hash）。
- 可做一次 warm-resume 对照：第 1 天评审 → 第 3 天新会话问旧结论。
- 停止冷评审 A/B 扩样。

**Gate（满足才进入 Phase B）**
- 第 3 天恢复时间明显低于第 1 天；或重复解释次数明显下降；
- handoff 至少被复用 1 次；
- 真实项目零写入；
- 不需要靠聊天上下文恢复。

**Day 1 演练发现（2026-12-02）**
- 空 vault 缺 roles/playbooks → 已修：`vault_seed/` + `aiflow setup --seed-vault` + `conductor start/stage` 自动补齐。
- `architecture_review` 的 `state.phase` 仍记为 `requirement`（状态机无 architecture 相位）；待评估，不阻塞 Phase A。

**Day 3 模拟（2026-12-02，模拟 12-05）**
- 新上下文子对话仅凭 state/handoff/events 恢复：active task、scope 结论、下一 stage、unknown 均正确；0 次重复背景提问。连续性假设**有条件通过**。
- 发现 4 个状态/视图不一致：`state.phase=requirement`、`PROJECT.md` 旧快照、resume packet 仍指向已完成的 scope、`task.md` 仍 draft。
- **已修（2026-12-02）**：`active_stage` 与 `phase` 分离；resume packet 自动跳过已完成 stage（✅/← next）；`PROJECT.md` 随 conductor 同步；`task.md` 随 stage finish 同步，resume 修复旧 draft。
- **重跑（2026-12-02）**：原 4 项已收口（PROJECT.md、resume packet、task.md 正文、phase 生命周期提示）；新发现 5 个一致性问题（重复 conductor_start 事件、roles_used 含未开始角色、entry 确认缺失、handoff check 阶段限制、docs_paths 不同步），**已修**。
- 结论：Phase B 第一块“阶段推进 + 派生视图一致性”完成（含第二批 5 项）。自动建议角色/路线、记忆候选、项目工作台均已实现（`conductor suggest`、`project candidates`、`dashboard --project`，2026-12-02）。下一步：真实项目验证，或进入 Phase C 测试/调试。
- **architecture_review 闭环实跑（2026-12-02）**：lab 上 scope→architecture→risks→adr 全部完成；4 个 stage ✅、task done、active_stage 清空；说明修复后的流程在非修复场景下可用。
- **真实项目 Day 1（2026-12-02）**：从 `/opt/D8007/D8007/V023b` 复制到 lab；init 0.11s、conductor start 2.51s、brief_doctor + code_structure 完成（project-analysis/architecture/glossary）、候选 pending=2；零写入 manifest 前后一致；真实副本仍存在 ODR/`--allow-multiple-definition`。下一步：profile（需物理事实）或 Day 3 恢复。
- **真实项目 profile（2026-12-02）**：stage `ready_for_review`；用户确认板卡 `192.168.31.78`、部署目录 `/userdata/D8007/Firmware`、gdbserver+串口；host Qt5.14.2/target OLD_ARM Qt5.15.4；`doctor fully_ready=true`；ODR 暂时保留。下一 stage teach_back。
- **真实项目 teach_back（2026-12-02）**：`my-understanding.md` 模板已生成，`needs_user_answers`；等待用户回答产品/启动链/边界/风险/改动流程 5 个问题。
- **真实项目 onboarding 闭环（2026-12-02）**：5 个 stage 全部 ✅、task done、active_stage 清空；用户确认产品/用户/风险优先级/构建部署/ODR 保留；doctor fully_ready=true；5 个候选已确认（pending=0）；零写入 PASS。下一步：真实修复任务（指针/健壮性）或专项 ODR。
- **真实项目指针/健壮性只读审计（2026-12-02）**：扫描 180 strcpy/145 strcat/207 sprintf（动态 104）；6 处高置信 malloc 未判空（InstallFont/winBakToPlc/winImportFile）；6 处 pthread_create 未检查；open 10 处待确认；报告在 knowledge/audits。未改源码。
- **真实项目 build/deploy 链（2026-12-02）**：host build PASS（19.5s，4,371,176 B x86-64）；target build PASS（22.2s，4,053,064 B aarch64，md5 `954155…`）；SSH key 修复后 `deploy --no-rebuild` PASS（19.4s，restart+active，远端 md5 一致，ldd 无缺失，collect 成功）；零写入 PASS。`error.log` 有既有 tty 路径问题（非致命，未修）。
- **真实项目 Day 3 模拟（2026-12-02）**：新上下文子对话 53.7k tokens/30 calls/155s；恢复正确、0 次重问背景 → 连续性通过；发现 packet.md 过期、profile 名称不一致、InstallFont 证据行号已更正（337→255）。packet 刷新已修（stage start/finish 同步，resume 不重复事件）；下一步：继续 profile 或确认候选。
- **真实项目 Day 3 重跑（2026-12-02）**：42.1k tokens/23 calls/82s；packet 已一致（active_stage=profile、已完成 stage ✅、下一动作 profile）；派生视图已修（task.md draft/done、PROJECT.md 加进度字段、packet 说明 conductor）；open_questions/profile name 仍待评估。

**不做（Phase A 期间）**：新角色、新剧本、新 pack、UI 增强。UI/安装器/记忆索引属于体验层 §4.1，Phase A 有真实摩擦数据后再做。

### Phase B（验证通过后，2–4 周）：闭环自动化

**做什么**
- conductor 根据 brief/phase/playbook **自动建议**角色与路线；你确认后执行。
- stage 失败硬阻断 + handoff/state/events 一致性检查。
- 每个 stage finish 生成 memory candidates（你确认后写入）。
- 项目工作台：一眼看到代码根、文档路径、profile、state、handoff、记忆（不复制代码）。

**Gate**
- 新任务不再需要手工拼 `conductor` 命令；
- state/handoff 不再出现不一致；
- 记忆候选有实际复用。

### Phase C（差异化）：测试与调试

**做什么**
- 测试角色 v1：先选 Qt UI（远程桌面 + pyautogui）或通信（TCP/串口/CAN）之一；生成 test-plan + 脚本；每 N 次操作记录；失败回 developer。
- 调试角色评估：拆独立 `debugger`，或给 developer 的 debug 模式独立 SKILL/停止规则/证据清单。
- 工具注册表：能力描述 + 角色 `tools` 引用 + 新增工具的最小路径。
- 图表生成：Mermaid/HTML 架构图/依赖图。

**Gate**
- 一个真实 Qt 或 MCU 测试用例端到端通过；
- 调试 case 可复用；
- 新工具不靠改核心即可注册。

### Phase D（复利与规模化）：角色进化、可视化、看门狗

**做什么**
- 角色进化闭环：真实任务 → eval → CHANGELOG → thinking-profile；季度复盘接 Career。
- 可视化：显式 `edges`、角色库拖入节点、流程模板。
- 全局看门狗：任务级 token/时间/循环检测。
- 多项目复用：三个项目/一个季度后看迁移成本。

**Gate**
- 换项目时主要成本是“读新项目”，不是“重新配置工具”；
- 角色/记忆在新项目中可直接复用。

### 4.1 体验层（2026-12-03 用户澄清，Target）

> **历史/交接记录**：当前路线只看本文 §4.4；个人验收只看 `docs/PERSONAL_USE_SPEC.md`。

> 定位：用户**说目标**，不背命令。**主 CC 负责理解原话、读索引、选剧本/角色**；aiflow 只提供索引数据、状态、工具、存储和展示，不做语义分析/意图分类/路线决策。
> 这一层不改变“主 CC 指挥、角色只读、无痕”的硬边界；只是把已有能力做得更顺手。

**四块目标**

1. **CC 选路 + aiflow 紧凑索引**：用户说“帮我分析这个项目/设计架构/遇到这个 bug”，主 CC 读 aiflow 提供的紧凑索引（名称、何时用、stage 链、角色、产物、不适用），结合原话和项目状态自己选剧本，再加载选中的 `playbook.yaml` / `role.yaml`；不要每次读全部 YAML。**aiflow 只陈述目录，不给“你应该选哪个”的结论**。
2. **可视化工作台**：正式会话可自动拉起后台 daemon 和前台页面；实时显示当前 playbook/stage/角色、角色中间产物、事件、工具调用、耗时；stage 运行中只读，结束后可切换编辑角色/剧本。Web 优先；PyQt/Tauri 作为后续可选壳。
3. **记忆索引**：记录“哪个需求/任务分析过哪些文件/文档/代码行、得出什么结论”，供下次按需召回；RAG 是其中一层，不是全部。目标是减少新会话重复扫描，而不是自动捕获 CC 的所有读取。
4. **分发体验**：绿色纯净版 + 可视化安装/卸载；RAG 作为 mod 式可选包（在线/离线、镜像、进度）；同一套 aiflow 可通过 MCP/CLI 服务 CC 之外的 harness（Codex/Workbuddy/DeepSeek harness 等），skills 层需按 harness 适配。

**实现原则**

- **职责边界**：CC 决策；aiflow 只提供数据/工具/存储/校验。**不在 aiflow 里加意图分类、剧本推荐、角色选择或内容分析**；`conductor suggest` 只能做状态/brief 的机械提示，不读用户原话。
- **索引优先、按需加载、缓存复用**：新增文档/索引不能增加每轮 token；否则宁可不做。
- **Web 优先**：跨平台、无额外运行时；桌面壳后置。
- **能力边界要诚实**：aiflow 能记录工具调用/耗时/产物/事件；模型 token 数不在 aiflow 侧，需 CC 上报或只展示 CC 侧统计。
- **多 harness 不是零成本**：MCP + CLI 是公共面；CC skills/conductor 是 CC 专属，迁到其他 harness 需要等价指令包，不承诺“完全一样”。
- **热更新规则**：改 `vault/` 的剧本/角色不需要重启 MCP（每次调用重新读取）；改 skills 需重装并开新会话；改 aiflow Python 代码需 Reload Window/重启 MCP。

**建议顺序**：先用真实项目日更 1-2 周（Phase A 延续）→ 补紧凑索引（CC 选路）→ 再做可视化自动拉起与安装器。不要在没有真实摩擦数据前同时铺开四块。

### 4.2 体验层进度与交接（2026-12-04）

> **历史/交接记录**：当前路线只看本文 §4.4；不要按本节“剩余路线”直接排期。

**已完成（当前 main 可用）**

- **CC 选路/索引**：`playbook list`/`role list` 输出 description/stages/roles；aiflow 不选路线。
- **可视化**：`/session/<p>` 实时页（阶段/角色/时间线/事件/handoff；2s 刷新、stage 耗时/工具调用）；`ui ensure --open --project`；`ui.autostart=true` 时 `conductor start` 自动拉起；会话页 iframe 嵌入状态/角色/剧本编辑。
- **记忆索引**：`project index build/show` 生成 `knowledge/index.json`；`recall` 可查 `index-task`/`index-file`；`brief` read_first 置顶。
- **安装器**：双启动器（`aiflow-installer`/`.cmd`）+ 引导式向导（检查/安装/卸载）；完整性门禁；git 在线修复；RAG 勾选+系统文件选择器/在线 URL 下载+字节进度+sha256；卸载清单/勾选移除；Linux 绿色纯净版重建并验证启动器/检查通过；release v0.1.0 默认 URL 预填；在线下载候选 Range 1KB 测速 + 失败切换（env/defaults 可加备用源）。
- **单一运行方式**：对外只保留绿色纯净版；开发/测试使用含 pytest 的绿色纯净版 runtime（`--dev`），不再使用 `.venv`；release 只发布 green-pure + RAG addon + 模型。
- **体验层收口（2026-12-05）**：Codex MCP harness（安装器勾选 + config.toml managed block + AGENTS.md）、stage token 上报/展示、跨项目全局索引、任务图谱（json/mermaid）、recall+RAG 融合、按 mode/industry 预算硬门禁。Linux 1881+2；Linux 与 Windows 包均已按最新 main 重建并重传。
- **镜像实测**：华为云 PyPI 快（~1MB/s）；hf-mirror 可达（1MB ~377KB/s）；ModelScope/PyTorch CPU/codeload/API 可达；raw host 超时。

**未完成/下一轮（2026-12-05 校正）**

1. ✅ GitHub release `v0.1.0` 已发布绿色纯净版（2026-12-04/05）：11 资产（Linux/Windows 本体、双平台 RAG addon、模型、`.sha256`、`SHA256SUMS`），旧 core/runtime/wheels 已删除。
2. ✅ 安装器 RAG 默认源已切到 release 固定 URL（env/defaults 可覆盖；addon 按平台自动选择；默认 URL 自动校验 SHA-256）。
3. ✅ 安装器镜像测速/失败切换已接入（2026-12-04）：主 URL + env/defaults 备用源 + release 兜底；Range 1KB 探测、按延迟排序、失败切下一个、不留半成品。
4. 多 harness：CC 已有；Codex MCP MVP 已做（2026-12-05）；Cursor/Workbuddy/Codebuddy/DeepSeek 待做。
5. ✅ Windows 绿色纯净版构建/全量/验收/发布（2026-12-05，HEAD `ae168bc`）：1833 passed + 50 skipped, 0 failed；`accept_windows.ps1 -WithRag` PASS（torch CPU、embedding 1024）；Windows 本体 + RAG addon 已上传 release。

**当前剩余路线（按优先级）**

1. ✅ **Windows 发布包重建**：已完成（2026-12-05，STATUS §7.2 #43）；Linux/Windows 本体均已重传 release。
2. **真实项目日更 1-2 周**（用户侧）：用绿色纯净版在真实项目里按天使用，记录摩擦；这是继续加功能的门槛。
3. **其它 harness**：Cursor/Workbuddy/Codebuddy/DeepSeek（Codex MCP MVP 已做）。
4. **按需 backlog**：PDF/Word/Excel/Wiki/BOM 文档 adapter、纯 Makefile build adapter、中文语义检索、图表生成、角色包按阶段。

**2026-12-05 中立复盘校正**：全面只读分析见 `docs/analysis/NEUTRAL_REVIEW_2026-12-05.md`。结论：功能面继续扩张的收益低于风险；当前顺序调整为“修 3 个安全缺口 + 环境对齐 → 真实日更 1–2 周 → 再按摩擦决定是否继续 harness/backlog”。Windows 包重建已完成；状态与下一步以 `docs/STATUS.md` §7.1 为准。

**2026-12-05 A/B 两阶段校正**：D8007 V023b 同任务实测（aiflow conductor vs 纯 CC）。首次分析质量打平（A 57k tokens/45 calls/223s，B 90k/51/208s）；隔天续接纯 CC 更省（A 66k/34/174s，B 52k/18/180s），两臂都 0 重复提问且无需重扫。结论：aiflow 无稳定质量优势，价值在零写入/角色分离/审计/恢复入口，未证明“第二次进入更快”。详见 `docs/analysis/AB_TEST_2026-12-05.md`。下一步仍是真实日更；暂缓新增功能。

> 新对话接手：先读 `docs/STATUS.md` §1/§3/§5/§7、本文 §4.2、`docs/PORTABLE_DISTRIBUTION.md` §11/§12；不要重做已完成的 UI/安装器功能。

---

## 4.3 生态痛点与 aiflow 的边界（2026-12-05）

> 结论先行：**aiflow 不在"单次分析质量"上竞争**（A/B 已证明无稳定优势）；它必须在
> **记忆、状态、证据、零写入、可移植**上竞争。下一阶段的主线是"记忆闭环"，不是再加角色/harness。

| 层 | 生态常见痛点 | aiflow 现在做的 | aiflow 仍没解决的 |
|---|---|---|---|
| LLM/上下文 | 窗口有限、注意力漂移、压缩丢信息、重复输入 | 状态/交接/记忆外置到 vault | 恢复仍多文件；无自动压缩质量保证 |
| Agent | 工具误用、状态丢失、无步骤级归因 | 10 MCP 工具、policy/ledger/events、角色只读 | 角色价值未证明；无 step-level 评测 |
| Skill | prompt 不是程序、版本漂移、不可回归 | skills manifest/版本/安装 | 仍是 prompt；无 eval/回归门禁 |
| MCP | 协议层、无状态、生命周期/安全 | 10 tools、stale 检测、write guard | 无自动重载；不管记忆语义 |
| Memory | 抽取/巩固/检索/新鲜度/去重/冲突/权限/评估 | vault + handoff + candidates + index | 手动、碎片化；无统一 memory layer；无评测 |
| RAG | chunk/embedding/hybrid/rerank/新鲜度/召回评估 | 可选 addon；代码/datasheet | 不是"记忆 RAG"；真实项目无索引；召回未评测 |
| Token | 长上下文成本、压缩损失、预算归属 | stage token 上报/展示、模式预算 | 手工上报；任务级归因不完整 |
| Prompt | 脆弱、模型版本敏感、不可测 | conductor skill/角色契约 | 无版本化 eval/回归 |

**aiflow 自己的痛点**（不粉饰）：

1. 记忆捕获靠手动/候选确认，使用中容易漏；handoff 在长，但没有沉淀成统一记忆层。
2. handoff/knowledge/index/events/RAG 各管一摊；`recall` 以词法为主，RAG 只覆盖代码/datasheet。
3. 恢复是"读多个文件"，不是"拿一个紧凑包"；`summary.md` 入口刚补，`resume` 还没有。
4. 用户面太大（大量 CLI/12 角色/8 剧本），与"好用、简单用"冲突。
5. 没有记忆生命周期（去重/合并/supersede/新鲜度/冲突）与检索评测。
6. 不调 LLM 是正确边界，但需要把"CC 写记忆"变成低摩擦默认动作。

**记忆闭环（P0/P1，✅ 已实现 2026-12-05）**：`stage finish`/`handoff add` 自动落一条紧凑记忆（摘要+锚点+证据，hash 去重）；
`aiflow resume --project <p>` 一屏恢复；`recall`/`brief` 接入 `memory.jsonl` + CJK 2-gram；
`project memory backfill` 导入老项目；`project memory index` 建 bge-m3/LanceDB 向量索引，`recall --rag` 混合检索。
评测：固定 10 题 10/10；同义改写 6 题词法 3/6 → 混合 4/6（`docs/analysis/MEMORY_EVAL_2026-12-05.md`）。
生命周期（review_at/supersede/due）✅；下一步：rerank/查询扩展、扩题集与证据正确性。
设计细节见 `docs/VAULT.md` §4.4.2；A/B 证据见 `docs/analysis/AB_TEST_2026-12-05.md`。

**明确定位**：aiflow 是"手 + 记忆 + 审计"，不是"大脑"；它不解决幻觉/推理，只让证据、状态、记忆可追溯。
下一阶段只证明一件事：**记忆越用越厚、新对话接手越来越快、而且简单。**

---

## 4.4 个人路线收敛（2026-12-07）

> 目的：停止“按菜单加功能”，回到个人使用价值。

- **单一规格**：`docs/PERSONAL_USE_SPEC.md`（场景/验收/非目标/开发测试纪律）。
- **Now**：验证 memory-first（新对话靠 `resume`/`known_code`/thinking-profile 接上）；只跑便宜测试，不加功能。
- **Next**：`d8007-real` 真实日更 1–2 周，记录四指标（隔天恢复/重复解释/handoff 复用/零写入）；这是继续加功能的 gate。
- **Later**：datasheet RAG 用真实 PDF 验收；Linux 发布包重建；多 harness/UI 按真实摩擦决定。
- **Not now**：code RAG（CPU 太慢）、更多角色/剧本、harness 扩张、自动记忆捕获、重 UI。
- **纪律**：新想法先写 `docs/FUTURE_BACKLOG.md`，再判断现在做/以后做；真实项目/子子孙孙对话只在 milestone 做，先写假设与指标。

---

## 5. 每条路线服务谁（R-Meta-1）

| 路线 | 服务阶段 | 主要角色/剧本 |
|---|---|---|
| Phase A | 全部 | 主 CC + project-analyst / architect / reviewer；真实项目 |
| Phase B | 接管/需求/开发 | conductor、project-analyst、requirement、developer；onboarding/feature |
| Phase C | 调试/测试/架构 | developer(debug)、tester、architect；debug_crash/architecture_review |
| Phase D | 长期/学习 | mentor、tech_lead、manager；career_learning / 季度复盘 |
| 体验层 4.1 | 全部（横向） | 主 CC + conductor/UI/记忆/安装器；不新增角色 |
| 体验层 4.2 | 分发/可视化/记忆（已推进） | 安装器/UI/索引；下一步 Codex MVP + 真实日更/其它 harness |

---

## 6. 不做清单（防跑偏）

> **分层**：硬红线（永远不做）以 `docs/WHAT_IT_IS.md`/`ARCHITECTURE.md` 为准；本节其余是**阶段性不做**，有真实证据和复评条件后可以解禁。不要拿阶段性清单当永久禁令。

**硬红线（不因体验层改变）**
- 未授权写公司项目；未经确认部署/烧写/重启/推送。
- 复制公司代码/机密进 vault 或 packs；绕过 policy/无痕。
- 把角色做成内部 LLM 节点、自治多 Agent 投票/协商。
- 无证据宣称成功。

**阶段性不做（当前）**
- 在 Phase A 验证前继续加角色/剧本/行业包。
- 把 conductor 改成重 workflow 引擎。
- 全自动写代码、全自动测试、全自动提交（关键决定仍要你确认）。
- RAG 默认安装（改为 mod 式可选包；体验层见 §4.1）。
- 继续冷启动 A/B 扩样。
- 为了功能完整把测试角色做成通用测试平台。
- 在真实日更摩擦数据出来前，同时铺开可视化/安装器/记忆图谱四块。

---

## 7. 需要拍板的问题（建议默认值）

| # | 问题 | 建议默认 |
|---|---|---|
| 1 | 项目工作区模型 | 保持零复制 + 增加“项目工作台”视图；不复制代码 |
| 2 | 角色选择 | 自动建议 + 你确认；不全自动 |
| 3 | 调试角色 | 先给 developer 独立 debug SKILL/停止规则；再评估拆角色 |
| 4 | 测试优先级 | 先 Qt UI（最贴近日常）或通信（最贴近 MCU），二选一 |
| 5 | 记忆写入 | 每 stage 自动生成候选 + 你确认 |
| 6 | 测试门 | 默认“提交前必须”；项目可豁免并记录理由 |
| 7 | 价值指标 | 隔天恢复时间 + 重复解释次数优先 |

---

## 8. 怎么判断走对了

- 第 3 天恢复时间 < 第 1 天。
- 重复解释次数下降。
- handoff 被复用 > 0。
- 真实项目 `git status` 零写入。
- stage/handoff/state 无不一致。
- 一个真实 Qt/MCU 测试用例端到端通过。
- 换项目时，主要时间花在“理解新项目”，不是“重新配置 aiflow”。

**如果 Phase A 的 gate 不成立：不要加功能；回到“为什么没省力”的证据，调整角色/记忆/流程。**

---

## 9. 与现有文档的关系

| 文档 | 回答什么 |
|---|---|
| `docs/BLUEPRINT.md` | Target：为什么、要什么、不做什么 |
| `docs/STATUS.md` | Current：现在做到哪、测试基线、下一步 |
| `docs/EVOLUTION.md`（本文） | 从 Current 到 Target 的路线、优先级、gate、不做清单 |
| `docs/DECISIONS.md` | 重大决定的理由与撤回条件 |
| `docs/FUTURE_BACKLOG.md` | 后置/待评估项 |

**规则**：路线变更先改本文；涉及架构/契约的决定仍写 ADR；不在对话里凭感觉开工。

---

## 附录：真实使用可用性评估（2026-12-02）

> 背景：在 D8007 V023b 副本上跑完 onboarding + host/target build + deploy/run。
> **测试者同时是工具开发者**，知道内部命令和修复点，因此比真实用户顺；这不是一次“纯用户”测试。

### 结论

**能用，但还不是“你只提需求、CC 自动跑完”的状态。** 现在更像“有经验的 CC/操作者带着一套工具和流程走”：执行层已经可用，编排、角色自动化、上手体验仍是主要缺口。

### 成熟度（主观估计）

| 层 | 估计 | 说明 |
|---|---:|---|
| 执行层 build/deploy/run/collect | **80-85%** | 真实板端已验证：host/target build、deploy、md5、ldd、journal、collect 都通过 |
| 记忆/交接/状态 | **70%** | vault/handoff/state/candidates 可用；但 stage start/finish、报告、候选确认仍需人工触发 |
| conductor/角色自动化 | **40-50%** | conductor skill 是手册不是执行器；本轮 role subagent 只用于计划和恢复测试，主 CC 做了大量工作 |
| onboarding/UX | **60%** | profile 物理事实、SSH、policy、命令序列仍是门槛 |
| **总体“真实自用”** | **60-65%** | 能完成真实任务，但需要你/CC 知道流程并参与 |

### 这次真实发生的额外参与

1. 初始化/seed、packet/task/PROJECT 一致性等 bug 需要测试者发现并修。
2. profile 的物理事实（板卡 IP、部署目录、串口/调试）需要你提供。
3. SSH key、板端 `/root` 权限、policy 需要人工诊断/处理；aiflow 没有 deploy preflight。
4. 每个 stage 的 `start/finish`、报告写入、候选确认仍要手动执行。
5. 角色子对话没有自动派发：多数分析/阶段由主 CC 直接完成，而不是“主 CC 派角色”。
6. 运行后的问题（tty 路径、SIGTERM 超时）需要人工看日志发现。

### 已经证明好用的

- profile 驱动的 host/target build（真实 RK3568 交叉编译）。
- `deploy --no-rebuild` + 原子替换 + 重启 + md5/ldd/journal 验证。
- `collect` 证据包。
- vault/state/handoff/候选/工作台；packet 刷新；resume 恢复；零写入。
- `conductor suggest` 能给出合理的路线/角色建议。

### 最该补的 6 件事

1. **一键 onboarding/推进**：`aiflow onboard` 或 `conductor run` 按剧本自动 start/finish/report/candidate，主 CC 只确认关键点。
2. **角色子对话自动派发/校验**：每个 stage 读 `role.yaml` 派角色，主 CC 只汇总/应用 patch；不要主 CC 代做。
3. **deploy preflight**：SSH key、板端可达、服务/路径、policy、库依赖一次检查，给出可执行修复提示。
4. **profile 向导**：批量问物理事实并写 profile，不要求手改 YAML。
5. **运行后自检**：md5/ldd/journal/error.log 常见问题（tty 路径、SIGTERM、缺库）自动报告。
6. **持久 vault 默认**：默认放持久目录；resume 时总是刷新 packet，不让 `/tmp` 丢记忆。

### 建议的下一次“真实使用”测试

- 让你自己按提示操作，或让一个新 CC 只读状态、按 conductor skill 自主推进；我只看/救场，记录卡点。
- 这比再跑 A/B 分数更有价值：衡量“第二次进入是否更省力”。
- **执行协议**：`docs/REAL_USE_TEST.md`（总 CC 开子 CC 模拟用户；场景 A-E、指标、停止条件、结果模板）。

### 持久化位置（2026-12-02）

- 真实项目工作集快照：`/home/embedsky/aiflow-real-8007/`（vault + data + build；profile/state 路径已改为持久路径）。
- 项目副本：`/home/embedsky/aiflow-lab/d8007`（V023b；只读源 `/opt/D8007/D8007/V023b`）。
- 板端旧二进制备份：`/userdata/D8007/Firmware/D8007.bin.bak-20261202-152432`。
- 审计报告：`/home/embedsky/aiflow-real-8007/vault/projects/d8007-real/knowledge/audits/2026-12-02-pointer-robustness.md`。

---

_最后更新：2026-12-02｜基于指挥官最新完整愿景与三轮 A/B 证据；当前优先级：Phase A 真实项目按天验证。_