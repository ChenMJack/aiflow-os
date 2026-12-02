# 当前状态（唯一状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-12-02
> 本文只写**当前真实状态**；历史快照在 `docs/archive/`。其他文档不重复测试数/平台状态。

---

## 0. 当前态 vs 目标态（先读）

> vault/角色/剧本/state/handoff 层已随 Phase 0-4 陆续落地；本表只保留**仍未实现**的残余项。
> **先看这张表，避免把已实现项误当 Target，或把 Target 当 Current。**

| 层 | Current（已实现） | Target（v4，未实现） |
|---|---|---|
| 执行层 | MCP 10 工具 + CLI（build/run/deploy/debug/serial/logs/collect/RAG/profile/adapter/policy/ledger；`project attach`、`state`、`handoff`、`role`、`playbook`、`edit`/`edit serve`、`test run`、`recall`、`audit`、`fanout`、`dashboard --serve`、`export`/`scaffold`/`import`）；P4-4 Windows 绿色运行时已 PASS（2026-11-28）；P4-10 RAG 运行时外挂包 Linux 真实构建/验收 PASS（2026-11-30）；P4-10 Windows 实机验收 PASS（2026-11-30；修复 F1/F2 后文档路径 + 功能链路均通过） | Windows RAG 其它实机场景（按需） |
| 记忆 | `vault/projects/<p>/` 存 `PROJECT.md`/`state.yaml`/记忆/docs；`vault/projects/index.yaml` 做项目注册表；`data/workspaces/<p>_<hash>/` 只留 profile/db/ledger/artifacts；`project attach/migrate/rollback` 已上线 | 长期使用后的索引/清理收敛（按需） |
| 角色/剧本 | `vault/roles/*` 12 角色 + `vault/playbooks/*` 7 剧本；`cc_skills/roles/*` 旧薄视角 | 角色包按阶段（按需） |
| 行业包/角色包 | `packs/{linux,mcu,automotive,manufacturing,consumer}` + `pack` 加载器；12 角色 + 7 剧本在 vault | 按需扩展 |
| 状态/交接 | `vault/projects/<p>/state.yaml` + `handoffs/<task>/` + `events.jsonl`；`state`/`handoff`/`stage` CLI | 任务级预算统计（角色预算硬门禁已实现） |
| 学习层 | Career 完整：career.yaml/schema + 地图/计划/案例/管理（P2-4）+ P5-1 due/mentor 会话/季度复评（2026-11-30） | 长期季度使用后的提醒/看板（按需） |
| 模式 | `state.yaml` mode/industry/role 枚举 + state CLI | 模式自动建议/按模式预算（未做） |
| 看板/编辑器 | `aiflow dashboard` 文本/JSON/HTML/单多项目只读 serve（P2-9/P4-1/P4-8）；`aiflow edit serve` 中文工作台（P4-2） | 看板/编辑增强按需 |

**规则**：本表是 Current/Target 的唯一判定处；出现在 Current 列即按已实现使用，只有仍在 Target 列且未标注“已实现”的才算未落地。`vault/`、`role.yaml`、`playbook.yaml`、`state.yaml`、`handoffs/`、`events.jsonl`、`aiflow export/scaffold/import`、conductor skill 均已在 Current 列。

**单一事实源**：阶段、交付物、测试范围、FEASIBILITY 提交时机以本文 §2/§7 为准；其他文档只引用，不重复细节；发现冲突先改本文，再改引用。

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

## 1. 当前断点

- **蓝图 v4 已定**：`docs/BLUEPRINT.md`。
- **文档地基重构（第一轮）已完成**：活跃文档已新建/改写；旧文档归档/合并；见 §4。
- **文档第二轮（v4.1 一致性）已完成**：Current/Target 分层、存储模型、Phase 1 范围、角色/剧本缺口已写入文档；见 `docs/DECISIONS.md` ADR-059~065。
- **文档第三轮（v4.2 范围收窄）已完成**：只做嵌入式相关公司；Linux 优先、MCU 第二；行业包×角色包；任务+学习并重；架构 12 个月主线；见 ADR-066~068 与 `docs/analysis/AIFLOW_STRATEGY_2026-11-27.md`。
- **代码未改**：Phase -1 只验证机制；aiflow 现有代码保持可用。
- **Phase -1 可行性验证已完成（2026-11-27）**：Go（8/8）；报告见 `docs/FEASIBILITY.md`，草稿在 `/tmp` 不提交。
- **Phase 0 已完成（2026-11-27）**：`vault/` + 4 roles + 5 paper playbooks + conductor skill + V-1~V-4 + pack schema/packs/linux 纸面。
- **Phase 1 验收完成（2026-11-27）**：P1-1~P1-10 + `/tmp` lab 端到端（`docs/PHASE1_REPORT.md`）+ 真实项目授权副本（`docs/REAL_PROJECT_ACCEPTANCE.md`）；原公司目录未修改。
- **Phase 2 已完成（2026-11-27）**：P2-1~P2-12 全部完成，见 `docs/PHASE2_REPORT.md`。
- **Phase 3 完成（2026-11-27，含残余）**：P3-1~P3-12 完成；P3-10 hooks 模板（后由 P4-6 取代）、P3-11 为基线；见 `docs/PHASE3_REPORT.md`。
- **Phase 4 backlog 已写（2026-11-27）**：`docs/PHASE4_BACKLOG.md`（按需，不启动实现）。
- **P4-6 write guard 已实现并安装（2026-11-28）**：严格子 agent 模式（仅注册项目内生效）+ 策略/安装/卸载 + 34 条契约测试 + `/tmp` 端到端；已安装到用户 `~/.claude/settings.json`（备份在 `~/.aiflow/backups/`）。见 `docs/PHASE4_REPORT.md`。
- **P4-1 本地只读看板已实现（2026-11-28）**：`aiflow dashboard --serve`（stdlib、仅 loopback、固定路由、无写接口）+ 10 条契约测试。见 `docs/PHASE4_P4-1_REPORT.md`。
- **P4-8 多项目看板已实现（2026-11-28）**：不带 `--project` 的 `--serve` → 项目索引 + Career 计数；`/projects.json`、`/p/<name>`；不暴露 code_root/路径/正文 + 9 条契约测试。见 `docs/PHASE4_P4-8_REPORT.md`。
- **P4-3 测试自动化 runner 已实现（2026-11-28）**：`aiflow test run --script`，工具侧 sandbox、RLIMIT_CORE=0、超时杀进程组、test-run 归一化；Windows 支持 `.cmd`/`.bat`/`.exe`（`.sh` 拒绝）+ 13 条契约测试；真实 34/34 冒烟。见 `docs/PHASE4_P4-3_REPORT.md`。
- **P4-7 记忆检索 recall 已实现（2026-11-28）**：`aiflow recall` 跨 vault/workspace 记忆 + references，关键词 + anchors，只读、无 RAG；6 条契约测试。见 `docs/PHASE4_P4-7_REPORT.md`。
- **P4-2 后端 + UI 已实现（2026-11-28）**：`aiflow edit role|playbook|state` + `edit serve` 中文工作台（角色表单、剧本流程拖拽/蛇形/缩放/全屏、项目 state、项目总览、使用指南）；18 条 UI 契约测试。见 `docs/PHASE4_P4-2_REPORT.md`。
- **P4-4 绿色运行时（Linux + Windows）已通过验收（2026-11-28）**：Linux 48MB runtime；Windows 重建包 HEAD `3f432f7`，archive sha256 `d9e8a80d…`，11.3 #1~#7 全过（`serve --check` 10 tools；中文/空格路径通过）。**最终重建 HEAD `35e41de`**：70,084,271 B，sha256 `88153315…`，`--version` + `serve --check` 10 tools 快速验证通过。Windows 全量测试基线见 §3。见 `docs/PHASE4_P4-4_REPORT.md`、`docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`。
- **P4-9 加密/审计已实现（2026-11-28）**：`export --encrypt` / `import --decrypt`（AES-GCM）+ `audit` JSONL + `company purge --confirm`；6 条契约测试。见 `docs/PHASE4_P4-9_REPORT.md`。
- **P4-5 只读 fan-out 规划器已实现（2026-11-28）**：`aiflow fanout plan` 有界分组 + 预算 + conductor 协议；8 条契约测试；不自动起 agent。见 `docs/PHASE4_P4-5_REPORT.md`。
- **P3-11 独立评估完成（2026-11-28）**：`--label` 隔离 + `coverage` 审计；baseline 60/60；10 角色 desk 50 条均分 11.48 + tech_lead/mentor live 补评各 11.8；label 覆盖 60/60，全 label 均分 11.53。见 `docs/ROLE_EVAL_INDEPENDENT_2026-11-28.md` §4.5。
- **P4-10 RAG 运行时外挂包 Linux 真实验收 PASS（2026-11-30）**：runtime 48MB；addon 524MB/74 wheels；模型包 1.3GB（解压 2.2GB）；`doctor` ok；HC32/SI24R1 索引 106 页/164 块/1024 维，检索命中 C6 基线；`--remove` 后 pylib 2.0GB→49MB、10 工具正常。期间修复：runtime 嵌套 `rag/` 误排除、embedder 模型路径、doctor 提示、cp311 下载参数。见 `docs/PHASE4_P4-10_REPORT.md`。
- **P4-10 Windows 实机验收 PASS（2026-11-30）**：runtime 70MB PASS（`--version`、10 工具、`setup --dry-run`）；RAG 功能链路（文档原命令安装→索引→检索→卸载）PASS（106 页/164 块/1024 维，6/6 检索命中）。首跑发现并修复 2 个 Windows 缺陷：**F1** 绿色启动器 `runtime add-rag` 因 `_build_parser()` 模块级 yaml 导入锁住 `pylib\yaml\_yaml.cp311-win_amd64.pyd`（PermissionError）→ ping/project/memory/handoff_gate 改惰性 yaml；**F2** Windows 本机构建 addon 漏 marker 依赖 `overrides`（72 wheels）→ 构建器按目标 Python 3.11 做 marker 闭包补齐，最终 73 wheels。复验：文档原命令安装成功、`doctor` OK、检索 p54/p53；全量测试在空闲主机 **1623 passed + 51 skipped, 0 failed**（235.77s；测试清理前基线）。见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
- **P5-1 Career mentor 闭环与季度复评已实现（2026-11-30）**：`aiflow career due` 只读队列；`mentor open|close` 会话包/反馈关闭；`review` 季度复评；`question`/`learning` 更新；`career import` 从 Markdown 表格同步；schema 增加可选 `reviews`/`mentor_sessions`；10 条契约测试；默认 dry-run、不调用 LLM。见 `docs/CAREER_MENTOR_PLAN.md`、ADR-082。
- **真实项目 lab 演练完成（2026-11-30）**：RK3568 C/SDL/qmake 项目 33MB 源码（原目录只读）接入、attach、brief/doctor/analyze/retrieve、host build 成功（4.2MB，16.6s）；OLD_ARM 交叉构建成功（3.9MB ELF aarch64，19.5s）；修了 init nested pro/X86、retrieve 中文/数字、brief docs、doctor can_run/target 4 项。见 `docs/REAL_PROJECT_LAB_D8007.md`。
- **绿色运行时自举文档已补（2026-11-30）**：`docs/BOOTSTRAP_GREEN.md`（普通 CC 提示词、解压/注册/RAG/排错）；`cc_skills/onboarding/SKILL.md` 改为绿色运行时/`.venv` 双路线。
- **F5 已修：C/SDL qmake 类型细分（2026-11-30）**：`CONFIG -= qt` 的 qmake 项目识别为 `c-qmake`，路由 `c_qmake_debug_crash`（复用同一证据/摘要节点），不再误报 `qt_debug_crash`；init 仍生成 v2 `build.host`，doctor 按 host/target 侧检查，崩溃证据走 Linux core_dump 链。lab 只读验证 `brief` 输出 `c-qmake` + `c_qmake_debug_crash`；7 条新增测试。见 `docs/REAL_PROJECT_LAB_D8007.md` §3 F5、ADR-083。
- **F6 已修：onboarding → 改造路由（2026-11-30）**：playbook schema 增加可选 `next`（default + routes），`existing_code_onboarding` 声明 `change→feature_development`、`architecture→architecture_review`、`bug→debug_crash`，默认留在 `code_init` 不编需求；`playbook validate` 校验目标剧本存在与 phase 合法；conductor skill 增加 1.1 节。12 条新增测试。并已在真实 lab 用 `architecture` 路由跑通架构评审（architect+reviewer，只读，产物在 lab vault），完成入口/触摸/Gutta/链接重复符号/PLC 并发 5 项本地查证（链接实验发现 `wifi.h` 142 处 ODR 冲突，风险升 high）；见 `docs/REAL_PROJECT_LAB_D8007.md` §6。ADR-084。
- **lab ODR 修复验证（2026-11-30）**：`Font.h` 82 个 `GUI_FONT` 改 `extern` + `InstallFont.c` 单定义；`wifi.h` 3 全局改 `extern` + `wifi.c` 单定义；去掉 `-Wl,--allow-multiple-definition` 后 host 4,371,176 B / target 4,053,064 B（ELF aarch64）均 rc=0；并已在 `192.168.31.189` 完成部署回归（service active、界面 800×480、WiFi 正常）。仅 lab；公司源码未改。见 `docs/REAL_PROJECT_LAB_D8007.md` §6。
- **A/B 验收第一轮（2026-12-01）**：绿色 runtime 重建后，aiflow+CC vs 纯 CC 跑同一架构评审。A：42.6k tokens/24 calls/103s；B：59.3k/33/149s；评分（ODR 项因副本已修复无效）**4/10 vs 4/10 打平**。A 只用了 `brief/doctor`，未用 `analyze/retrieve/playbook/roles/handoff`；**H1（质量明显更好）未成立，H2（耗时/干预不增加）成立**（A 约快 31%）。按计划转 **P0 可用性**，不继续加功能。见 `docs/analysis/AB_ACCEPTANCE_2026-12-01.md`。
- **P0 `conductor start` / `conductor context` 已实现（2026-12-01）**：`aiflow conductor start --intent onboard|architecture|change|bug` 一次完成 profile→brief/doctor/analyze→playbook→task/handoff/state/events→packet；`conductor context "<query>"` 一次返回模块+符号/文件行+snippet；`--dry-run/--no-analyze/--no-attach`；同 playbook 复用 `active_task`，切换自动建新 task。19 条契约测试；绿色 runtime 重建（含 start/context/stage）；conductor skill 默认入口已改；并在全新目录完成 `start→stage start→stage finish` 验收（源码零写入）。见 `docs/CONDUCTOR_START.md`。
- **qmake preflight 已修（2026-12-01）**：`init` 从 README/docs 提取 qmake（D8007 选中 `/opt/Qt5.14.2/.../qmake`；多候选给 gap）；`doctor` 报 `qmake -query QT_VERSION`，profile 与 docs 候选不一致时 warn。3 条契约测试。见 `docs/QMAKE_PREFLIGHT.md`。
- **`aiflow setup --status` 已实现（2026-12-01）**：只读报告运行时/Python、MCP 注册/命令匹配/stale、skills 缺失/过期、RAG 依赖，并给下一步动作；`--strict` 有 issue 时退出 1。3 条契约测试。见 `docs/SETUP_STATUS.md`。
- **onboarding/检索收口（2026-12-01）**：支持 `AIFLOW_VAULT_ROOT`（空 vault 给出明确动作）；ASCII token 改为标识符/camel 边界匹配（`serial` 不再命中 `Serialize`，`winMain` 仍命中 `main`）。4 条检索 + 2 条 vault 测试。
- **角色预算硬约束（2026-12-01）**：`conductor stage finish --tool-calls` 超过 `role.yaml` 的 `stop_rules.max_tool_calls` 默认**拒绝**（不写文件/event），确认合理时加 `--allow-budget`，放行后仍写 warning；`stage start` 已显示预算。3 条契约测试（拒绝/放行/未超支）。
- **doctor Ready 退出码（2026-12-01）**：新增 `DoctorReport.ready_ok`（items 全 ok/info 且 `ready.missing` 为空）；CLI `doctor` 退出码与 `--json` 信封按它判定，`NEEDS ATTENTION` 时返回 1 并列出 missing；非嵌入式类型的 `deploy.host` 提示移入 `ready.optional`，不阻塞 Ready/退出码，也不再与“可 deploy”矛盾。5 条测试。
- **MCP stale 检测增强（2026-12-01）**：`aiflow serve --check` 在运行中 server 代码指纹过期时输出 `STALE` 并**退出 1**，新增 `--json`（tools/running/next_actions）；MCP 工具 stale 警告与 `next_actions` 增加“用 `aiflow` CLI 立即跑新代码”的替代路径。**不自动重启 MCP/CC**（[docs/SETUP_STATUS.md](SETUP_STATUS.md#L49) 边界保持不变）；3 条测试。注：拾取时若刚改过 aiflow 代码，`serve --check` 返回 1 属预期，重载窗口后恢复 0。
- **handoff 报告自动落盘（2026-12-02）**：`conductor stage finish --report <file|->` 把角色报告正文写入该 stage 第一个 Markdown 产物（保留 frontmatter、替换占位正文、照常改 status/合并 evidence）；报告为空/读不到则拒绝且零写入；`stage_end` event 增加 `artifacts`。不再需要主 CC 手抄报告。4 条契约测试 + 真实 CLI 冒烟（`--report -` 走 stdin）。
- **绿色 runtime 离线重建（2026-12-02）**：`bundle_runtime.py --from-runtime /tmp/p410-accept/runtime --skip-deps` 复用已有 pylib、不访问 index；新包 48MB，sha256 `8b557f55…`，解压后 `--version`/`serve --check` 10 工具通过，包内含预算门禁/doctor `ready_ok`/`stage --report` 新代码。新增 `--skip-deps` + 1 条契约测试。
- **A/B 第二轮（2026-12-02）**：pre-fix 快照 `cfe0a5b`，两组同任务、同预算、只读。A 实测 88,522 tokens / 31 calls / 202.4s；B 67,992 / 30 / 127.6s。按预定评分表 **6/10 vs 3/10**：H1 成立（A 找到第一轮两队都漏的 `COMMON→FIRMWARE` 反向依赖 + `msg_queue` 忙等），H2 未成立（202.4/127.6 = **1.58×**，略超 1.5）。摩擦点：A 总调用超 25 但预算只按单 stage 上报；`interfaces.md` 用 `--allow-placeholder` 通过。见 `docs/analysis/AB_ACCEPTANCE_ROUND2_2026-12-02.md`。
- **A/B 摩擦点修复（2026-12-02）**：`stage finish --tool-calls` 改为按**同一 task+role 累计**校验角色预算；未传 `--tool-calls` 时写 `not enforced` warning/event；`--allow-placeholder` 通过时写 `placeholder_accepted: true` warning/event；packet 建议命令显式带 `--tool-calls <n>`。2 条契约测试。
- **A/B 第三轮（2026-12-02）**：累计预算/placeholder 修复后重跑（pre-fix `cfe0a5b`，runtime sha `45e86462…`）。A 92,988 tokens / 25 calls / 193.6s；B 66,515 / 22 / 123.7s。评分 **7/10 vs 9/10**：H1 本轮未成立（B 精确命中 `COMMON→app` 反向依赖与 `PrgProcess()` GUI 主循环），H2 仍不成立（1.56×）。新摩擦：多产物 stage 覆盖 `interfaces.md` 丢 frontmatter，`architecture` stage 未 finish、handoff 不一致。见 `docs/analysis/AB_ACCEPTANCE_ROUND3_2026-12-02.md`。
- **多产物 frontmatter 修复（2026-12-02）**：`stage finish --repair-frontmatter` 在 Markdown 产物丢失 frontmatter 时补默认元数据并继续，写 warning/event（`frontmatter_repaired: true`）；packet 明确“`--report` 只写第一个产物，其余须保留 frontmatter”。1 条契约测试。
- **下一步**：P4-10 已收口；F5/F6 已修；lab ODR/板子回归完成；A/B 第一轮 → P0 已做 conductor 默认路径 + 一次定位 + 角色预算硬约束 + doctor Ready 退出码 + MCP stale 检测 + handoff 报告落盘；P0 可用性尾项已清；已清理 4 个 runtime 运行副本（`/tmp/aiflow-runtime-test`、`/tmp/aiflow-runtime-dist`、`~/aiflow-ab/green-final2`、`~/aiflow-ab/dist-final`，约 405MB），`/tmp/aiflow-*` 历史 scratch 与 repo `dist/`、`data/workspaces/` 保留；新 attach 项目后 `aiflow hooks refresh-policy --yes`。
  - **路线已定（2026-12-02）**：冷启动单次评审无稳定质量优势（4/4、6/3、7/9，A 成本高 40–60%），但跨会话恢复/多角色覆盖/换项目复用尚未验证。决定：停止冷评审扩样，先做 **Phase A 真实项目按天验证**（隔天恢复时间/重复解释/handoff 复用/零写入）；warm-resume 作为对照。路线、gate、不做清单见 [docs/EVOLUTION.md](EVOLUTION.md)。
- **Phase A Day 1 演练（2026-12-02）**：D8007 lab 隔离 vault/data；`init` 0.12s、`conductor start` 0.66s、新进程恢复 0.65s；恢复出同一 task/playbook/state，项目零写入。发现 2 个可用性问题：① 空 vault 根不会自动 seed roles/playbooks（报 `playbook not found`）；② `architecture_review` 的 `state.phase` 记为 `requirement`（状态机无 architecture 相位）。证据在 `/tmp/aiflow-phase-a/`（临时 lab）。
- **空 vault seed 已修（2026-12-02）**：新增受版本控制的 `vault_seed/`（12 角色 + 7 剧本）；`conductor start/stage` 在目标 vault 缺 roles/playbooks 时自动补齐并写 warning；新增 `aiflow setup --seed-vault [--vault-root] [--dry-run] [--force]`。7 条契约测试；全量 **1765 passed + 1 skipped**。Phase A 发现 ① 已消除；② architecture phase 语义仍待评估。
- **Phase A Day 3 模拟（2026-12-02，模拟 12-05）**：新上下文只读子对话仅凭 state/handoff/events 恢复出 active task、playbook、已完成 scope、下一 stage 和 5 个 unknown；**0 次重复背景提问**；19.1k tokens / 16 calls / 53.3s。连续性假设**有条件通过**；发现 4 个状态/视图一致性问题：① `state.phase=requirement` 与 `architecture_review` 不符；② `PROJECT.md` 仍是 attach 旧快照（role=project-analyst、playbook 空）；③ resume packet 仍把已完成的 `scope` 列为“第一个动作”；④ `task.md` 的 draft 未随 scope finish 更新。归入 Phase B（stage 硬约束 + 派生视图一致性）。证据在 `/tmp/aiflow-phase-a2/.../knowledge/sessions/2026-12-05-day3-simulated.md`（临时 lab）。
- **Phase B 一致性首块已修（2026-12-02）**：`state.project.active_stage` 与生命周期 `phase` 分离（architecture intent 不再把 phase 写成 requirement）；resume packet 按 handoff 完成度自动跳过已完成 stage 并标 ✅/← next；`conductor start/stage start` 同步 `PROJECT.md` 的 role/playbook；`stage finish` 同步 `task.md` 状态，resume 时修复旧 draft。5 条新增契约测试；全量 **1770 passed + 1 skipped**。
- **Phase A Day 3 重跑（2026-12-02，修复后）**：新上下文只读子对话 25.5k tokens / 21 calls / 88.2s；正确恢复 active task、playbook、`active_stage=architecture`、scope 结论、下一 stage 和 5 个 unknown；0 次重问背景。原 4 项已收口：② PROJECT.md、③ resume packet 完全修复；① 旧项目 `phase=requirement` 保留但 packet 明确标注“生命周期/active_stage”，新项目为 `code_init`；④ `task.md` frontmatter 与正文都已同步，旧要求模板改为通用 playbook 提示。新发现（已修）：重复 `conductor_start` 事件、`roles_used` 含未开始的 reviewer、packet 未标 scope 确认缺失、`handoff check --next-stage` 不支持 architecture/risks/adr、PROJECT.md docs 路径与 `workspace.docs_paths` 不同步。
- **Phase B 一致性第二批已修（2026-12-02）**：resume 不再重复写 `conductor_start`/`route`；`roles_used` 只记实际出现过的角色；packet 对需用户确认的 entry 加 ⚠️；`handoff check` 支持任意 playbook stage（architecture/risks/adr 按前序产物完整性判定）；`PROJECT.md` 与 `state.workspace.docs_paths` 同步 vault docs 目录。4 条新增测试；全量 **1774 passed + 1 skipped**。
- **Phase A architecture_review 闭环实跑（2026-12-02）**：lab 上 `scope → architecture → risks → adr` 全部完成；产出 `architecture.md`/`interfaces.md`/`risks.md`/`adr.md`/`summary.md`，均 ready_for_review/approved；`task.md=done`，`state.active_stage` 清空；resume packet 4 个 stage 全部 ✅ 并提示“所有 stage 已完成”；工具调用 scope 3 + architecture 12 + risks 4 + adr 2。结论：修复后的 playbook 闭环在非修复场景下可用。
- **Phase A 真实项目 Day 1（2026-12-02）**：从 `/opt/D8007/D8007/V023b` 重新复制到 `/home/embedsky/aiflow-lab/d8007`（33M/1895 files，排除 build/o/bin/d），旧 lab 移到 `/tmp/aiflow-lab-d8007-old-20261202`；`init` 0.11s、`suggest` 推荐 `existing_code_onboarding/project-analyst`、`conductor start` 2.51s；`brief_doctor` stage 完成，`active_stage=code_structure`，候选 pending=1；零写入 manifest 前后一致（`10ad2fcc…a54`）。
- **Phase A 真实项目 code_structure（2026-12-02）**：`brief_doctor` + `code_structure` 完成；产出 `project-analysis.md`/`architecture.md`/`glossary.md`；`active_stage=profile`，候选 pending=2；真实 V023b 仍带 `--allow-multiple-definition`（`D8007.pro:1609`）+ `Font.h` 82 个定义 + `wifi.h` 3 个全局定义；零写入 manifest 仍一致。
- **Phase A 真实项目 Day 3 模拟（2026-12-02）**：新上下文只读子对话 53.7k tokens / 30 calls / 155s；正确恢复 active task/playbook/`active_stage=profile`/已完成 stages/风险/未知项，**0 次重问背景** → 连续性通过。发现：`packet.md` 仍停在 `brief_doctor`（需 stage 后刷新）；`profile.yaml name=d8007` 与 state/index `d8007-real` 不一致；`architecture.md` 的 `InstallFont.c:337` 已更正为 `:255`；`task.md` 通用正文/`confidence: unknown`/`open_questions` 仍有派生视图不一致。
- **真实项目 Day 3 重跑（2026-12-02）**：packet.md 已刷新为 `active_stage=profile`，`brief_doctor`/`code_structure` ✅，下一动作为 `profile`；新子对话确认 packet 与 state 一致。剩余派生视图问题：`state.role` 仍是 `project-analyst` 而下一 stage role=`conductor`；`task.md` 在 playbook 中途标 `ready_for_review`；`PROJECT.md` 缺 active_task/active_stage；`open_questions` 为空。
- **派生视图收口（2026-12-02）**：`task.md` 任务级状态改为 `draft`（进行中）/`done`（全部 stage 完成），不再中途 `ready_for_review`；`PROJECT.md` 增加 `phase`/`active_task`/`active_stage`；packet 对 `role=conductor` 加说明（state.role 保留上一个 worker 角色）。1 条新增测试；全量 **1783 passed + 1 skipped**。
- **Phase A 真实项目 profile（2026-12-02）**：`profile` stage 已为 `ready_for_review`；用户确认板卡 `192.168.31.78`、部署目录 `/userdata/D8007/Firmware`、调试 gdbserver+串口（Windows COM8，Linux VM 映射未知，优先 SSH）；host Qt5.14.2、target OLD_ARM Qt5.15.4；`doctor` `fully_ready=true`（host/target build + deploy）；ODR 暂时保留只记录。候选 pending=3；零写入 PASS。下一 stage `teach_back`。
- **Phase A 真实项目 teach_back（2026-12-02）**：`teach_back` 模板 `my-understanding.md` 已生成，状态 `needs_user_answers`；候选 pending=4；等待用户用自己的话回答 5 个问题。
- **Phase A 真实项目 onboarding 闭环（2026-12-02）**：`existing_code_onboarding` 5 个 stage（brief_doctor/code_structure/profile/teach_back/memory）全部 ✅；`task.md=done`，`active_stage` 清空；用户确认产品=染色机控制电脑/用户=染厂操作工、优先指针/健壮性、host+target、IP `192.168.31.78`、部署 `/userdata/D8007/Firmware`、gdbserver+串口、ODR 暂保留；`doctor fully_ready=true`；候选 pending=5；零写入 PASS。
- **记忆候选确认（2026-12-02）**：真实项目 5 个 onboarding 候选全部 confirm（brief_doctor/code_structure/profile/teach_back/memory），生成 5 个 session 文件；修复 session 文件名冲突（新增 `session_name`，候选 id 区分）；候选 pending=0；全量 **1784 passed + 1 skipped**。
- **真实项目指针/健壮性只读审计（2026-12-02）**：启发式扫描 `FIRMWARE`/`COMMON`；`strcpy/strcat/sprintf` 180/145/207（动态 `strcpy/strcat` 104）；malloc 未判空候选 71，人工确认 6 处高置信（`InstallFont.c:273`、`winBakToPlc.c:889/975/1313`、`winImportFile.c:217/263`）；`pthread_create` 未检查 6 处；`open` 10 处待确认。报告：`vault/projects/d8007-real/knowledge/audits/2026-12-02-pointer-robustness.md`。未改源码。
- **真实项目 build 链（2026-12-02）**：host build PASS（19.5s，4,371,176 B，x86-64 ELF）；target build PASS（22.2s，4,053,064 B，ARM aarch64，md5 `954155398565a540be2d502989f2ec89`）；项目副本零写入 PASS。远程部署被 SSH 阻塞：板端 OpenSSH 8.2p1 拒绝本机 `id_ed25519`（SHA256:p9MK…）；待用户确认 authorized_keys/权限或改用其他访问方式。
- **真实项目远程部署/运行（2026-12-02）**：修复板端 `/root` 权限（775/uid1001 → 700/root）后 SSH key 通过；`aiflow deploy --no-rebuild` 成功（19.4s，`restart_ran=true`、`service_active=true`）；远端 md5 `954155…` 一致；MainPID 8634、`ExecMainStatus=0`、`active`；`ldd` 无缺失；旧二进制备份 `D8007.bin.bak-20261202-152432`；`aiflow collect` 成功（evidence `collect_20261202T072618869465Z`）。`error.log` 有既有 `/sys/class/tty//dev/ttyS9/...` 路径问题（非致命，未修）。
- **deploy policy 观察（2026-12-02）**：`policy approve ssh_run/restart_service --scope global` 报 `rule not found — set it first`；`ssh-run` 仍按 project `allowed once` 执行，deploy 未阻塞。待评估 `policy set` 前置/CLI 提示。
- **真实使用评估与持久化（2026-12-02）**：真实项目工作集快照到 `/home/embedsky/aiflow-real-8007/`（vault+data+build；profile/state 路径已改为持久路径；knowledge=7、candidates pending=0）。可用性评估见 `docs/EVOLUTION.md` 附录：执行层 80-85%、记忆/交接 70%、conductor/角色自动化 40-50%、onboarding/UX 60%、总体“真实自用”60-65%；主要缺口是一键推进、角色自动派发、deploy preflight、profile 向导、运行后自检、持久 vault。
- **下一轮真实使用测试（2026-12-02 起）**：按 [docs/REAL_USE_TEST.md](REAL_USE_TEST.md) 执行：总 CC 开子 CC 模拟用户，按场景 A-E 评估；目标不是功能验收，而是“真实用起来是否顺手”；结果写 `docs/analysis/REAL_USE_TEST_RESULT_<date>.md`。
- **真实使用测试结果（2026-12-02）**：场景 A-E 全 PASS；A 冷启动 109s/25 calls/0 重问，B 路线 0 干预，C target build→备份→deploy→重启→sha256/ldd/journal 全通过（MainPID 14998，备份 `D8007.bin.bak-20261202-155139`），D dry-run 后经确认写 2 条记忆，E architect scope 9 次调用并落 handoff；源码零写入。可用性 4/5，总体“真实自用”60-65%→70%。主要摩擦=持久 vault/data 非默认、PROJECT.md/profile.name/brief.txt 派生视图不一致。结果见 [docs/analysis/REAL_USE_TEST_RESULT_2026-12-02.md](analysis/REAL_USE_TEST_RESULT_2026-12-02.md)；下一步：持久 workspace 默认化、派生视图收口、角色派发半自动化。
- **持久 workspace 默认化（2026-12-02）**：新增 `~/.aiflow/defaults.yaml`（`AIFLOW_HOME` 可覆盖）；解析优先级 env > defaults > 工具目录；`aiflow setup --default-workspace <ws>`（要求 `<ws>/vault`+`<ws>/data`，支持 `--dry-run`/`--show-defaults`，ADR-085）。CLI 与 MCP 共用；已为 d8007-real 写入 defaults，`dashboard/state/conductor start` 不带 `--vault-root/--data-root` 均命中持久工作集；`default_workspace_dir(cwd)` 仍为 `<name>_<hash>` 但已落在持久 data 根下。5 条契约测试；全量 **1789 passed + 1 skipped**。已有 MCP 需重启后生效。
- **派生视图一致性收口（2026-12-02）**：`conductor stage finish` 与 `aiflow state set` 后刷新 `PROJECT.md`；新增 `aiflow project sync-profile`（默认 dry-run，`--yes` 写入，保留注释）把 `profile.project.name` 对齐到 vault 项目名；`project attach` 与 `conductor start/suggest` 的 warning 给出该命令；解析器只替换顶层 `project.name`。已对 d8007-real 执行：profile.name=`d8007-real`、PROJECT.md `active_stage=architecture`、`brief.txt` 用持久 profile 重建。新增 4 条测试；全量 **1793 passed + 1 skipped**。
- **Phase B 第二块：conductor suggest 已实现（2026-12-02）**：只读读取 profile/brief/state，输出 recommended playbook/role/route + change/architecture/bug 备选 + 命令；`needs_user_confirmation=true`，不写 state、不自动切换。3 条契约测试；全量 **1777 passed + 1 skipped**。
- **Phase B 第三块：记忆候选已实现（2026-12-02）**：`stage finish` 自动生成 `knowledge/candidates/<task>-<stage>.yaml`（pending，含 type/title/summary/anchors/source/confidence）；新增 `aiflow project candidates list/confirm`（默认 dry-run，`--yes` 才写入 sessions/decisions）。3 条契约测试；全量 **1780 passed + 1 skipped**。
- **Phase B 第四块：项目工作台已实现（2026-12-02）**：`aiflow dashboard --project <p>` 增加 code_root / docs_paths / profile / active_stage / 记忆计数 / 候选列表 / pending 计数；文本/JSON/HTML 同步；只读、不复制代码。1 条新增测试；全量 **1781 passed + 1 skipped**。
- **packet 刷新与 profile 名称告警（2026-12-02）**：`stage start/finish` 后同步 `packet.md` 的 state/notes/✅/next/下一动作，保留项目快照；resume 仍不重复写 `conductor_start`；project name 与 `profile.name` 不一致时给 warning。1 条新增测试；全量 **1782 passed + 1 skipped**。

---

## 2. Phase -1 状态

> **Phase -1 用一次性草稿**：临时 conductor SKILL / state / handoff 放 `/tmp`（或 `docs/analysis/feasibility-drafts/`，需 gitignore 批准），**草稿不提交**；不建 `vault/`、不写正式 Phase 0 文件。Phase -1 结束把结论写 `docs/FEASIBILITY.md` 并回写本文 §2，**立即提交**（作为 Go/No-Go 记录）；草稿不提交。这样 Phase -1 不会和 Phase 0 顺序冲突。

| # | 核心 8 项 | 状态 | 说明 |
|---|---|---|---|
| 0 | 环境/场地（准备项） | ✅ | VS Code 扩展；`test_camera_qt` 只读 + 自建 lab `/tmp/aiflow-phase1-lab`（不复制公司代码） |
| 1 | conductor skill | ✅ | 同会话加载并按流程执行；无需重启（F-6 另验冷启动恢复） |
| 2 | 子 agent 独立上下文 | ✅ | 仅 role.yaml + 有界文件；控制项答 `unknown` 并指出持有者 |
| 3 | 子 agent 工具访问 | ✅ | CLI（`aiflow --version/brief`、`rg`）rc 0；**MCP 未由子 agent 实测**，见 FEASIBILITY §4 |
| 4 | 提问中转 | ✅ | 8 问 1 轮批量中转；重开同一子 agent，0 新问题 |
| 5 | patch + 权威 diff | ✅ | 主 CC 应用；权威 diff 123 行 `70854cce…`；复审 approved，0 blocking |
| 6 | state/handoff 恢复 | ✅ | 会话 B 冷读 state + 10 handoff + events 即恢复；一致性 8/8 |
| 7 | `events.jsonl` | ✅ | 24 行合法 JSON；阶段/角色/时间/产物可写可读 |
| 8 | 零写入 | ✅ | 公司项目 6 文件 size+sha256 前后一致；无 `.aiflow`/`.mcp.json`/`CLAUDE.md`/`.gitignore` |
| + | 附加：子 agent 工具权限 | ✅ | 默认只读+报告；Bash 非硬沙箱（残余风险） |

**计数口径**：只计 #1~#8；“环境/场地”是准备项，“子 agent 工具权限”是附加项，**不计入 8 项 Go/No-Go**。

**Go/No-Go**：至少 6/8 通过；“零写入”“state 恢复”“patch+diff”必须通过。详见 `CONDUCTOR.md`。

**Phase -1 结果（2026-11-27）：Go（8/8）**；三项强制项全部通过。证据与残余风险见 `docs/FEASIBILITY.md`。草稿在 `/tmp/aiflow-phase1-drafts/`，不提交。

---

## 3. 当前代码/测试基线

- **测试基线（Linux）**：`pytest -q` → **1793 passed + 1 skipped**（2026-12-02；快速套件 **1589 passed + 170 deselected，约 23s**；含 Phase 0 新增 103 + P1 新增 69 + P2 新增 63 + P3-1~P3-10 新增 55 + P4-6 新增 34 + P4-1 新增 10 + P4-8 新增 9 + P4-3 新增 13 + P4-7 新增 6 + P4-2 新增 10 + P4-2 UI 新增 18 + P4-4 新增 8 + P4-9 新增 6 + P4-5 新增 8 + P3-11 新增 4 + P4-10 新增 19 个契约测试 + runtime setup 1 + embedder 2 + doctor 1 + P5-1 10 + 真实项目 lab 修复 7 + F5 c-qmake 7 + F6 next 路由 12 + P0 conductor 32 + qmake 3 + context 4 + setup 3 + init output 1 + vault env 2 + CLI 信封 5 + doctor ready 5 + serve stale 3 + runtime skip-deps 1 + vault seed 7 + Phase B 一致性 5 + 第二批 4 + suggest 3 + memory candidates 3 + workbench 1 + packet refresh 1 + derived views 1 + session name 1 + defaults 5 + sync-profile 4；vault 角色/剧本与 packs 已由契约测试实校；当前文档 HEAD 见 `git log -1`，两者不是同一概念）。
- **测试基线（Windows）**：`pytest -q` → **1610 passed + 51 skipped, 0 failed**（2026-11-30 HEAD `c5e5c48`，VM 暂停/空闲主机；**98.12s**；快速套件 **1458 passed + 34 skipped + 169 deselected，60.44s**；51 skip 为平台相关，7 warning 为 Python 3.14 tarfile DeprecationWarning）。对比清理前 1623 passed + 51 skipped / 235.77s：−13 条死测试、**2.40× 提速**；`test_offline_assets` 由 120s 超时降到 4.99s。详见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md` §4.1。P5-1 10 + lab 修复 7 + F5 c-qmake 7 + F6 next 路由 12 + P0 conductor 32 + qmake 3 + context 4 + setup 3 + init output 1 + vault env 2 + CLI 信封 5 + doctor ready 5 + serve stale 3 + runtime skip-deps 1（Windows skip）条后未在 Windows 复跑（预计 1707 passed + 52 skipped）。
- **跨平台门**：测试改动必须 Linux + Windows 双平台跑；Linux 全绿不等于完成。Windows 必须 0 failed（平台相关 skip 允许），详见 `docs/environment.md` §5.5。
- MCP：**10 个执行工具**（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
- 适配器：build 6（cmake/iar/keil/ninja/platformio/qmake）；deploy 6（jlink/keil/openocd/platformio/ssh/stlink）。
- RAG：可选；datasheet 已用 HC32L110/SI24R1 真实 PDF 验证（106 页/164 块/1024 维）。
- **文档基线**：本轮 v4.2 文档提交后 `git status` 应为干净；当前 HEAD 以 `git log -1` 为准；不要用文档 HEAD 反推测试基线。

---

## 4. 活跃文档 / 归档

### 活跃文档地图（按需查阅；接手必读顺序见 CLAUDE.md「接手第一步」）

> 本列表是索引，不要求全读；新对话的必读顺序由 `CLAUDE.md` 决定。

0. `CLAUDE.md` / `README.md`（入口）
1. `docs/BLUEPRINT.md`（L0）
2. `docs/STATUS.md`（本文）
3. `ARCHITECTURE.md`（L1）
4. `docs/CONDUCTOR.md`
5. `docs/ROLES.md`
6. `docs/PLAYBOOKS.md`
7. `docs/VAULT.md`
8. `../CONVERSATION_RULES.md`
9. `PROFILES.md` / `EVIDENCE_AND_RAG.md` / `../TESTING.md`（按任务）
10. `docs/PLAYBOOK_NEW_COMPANY.md`（实际使用）
11. `docs/DECISIONS.md`（改架构时）
12. `docs/PHASE1_PLAN.md`（Phase 1 执行计划）
13. `docs/PHASE1_REPORT.md`（Phase 1 lab 验收报告）
14. `docs/REAL_PROJECT_ACCEPTANCE.md`（Phase 1 真实项目授权副本验收）
15. `docs/PHASE2_PLAN.md`（Phase 2 执行计划）
16. `docs/PHASE2_REPORT.md`（Phase 2 验收报告）
17. `docs/PHASE3_PLAN.md`（Phase 3 执行计划）
18. `docs/OFFLINE_AUDIT.md`（offline/air-gapped 审计）
19. `docs/PHASE3_REPORT.md`（Phase 3 验收报告）
20. `docs/PHASE4_REPORT.md`（P4-6 write guard 实现 + lab 验收）
21. `docs/PHASE4_P4-1_REPORT.md`（P4-1 单项目只读看板）
22. `docs/PHASE4_P4-8_REPORT.md`（P4-8 多项目只读看板）
23. `docs/PHASE4_P4-3_REPORT.md`（P4-3 测试自动化 runner）
24. `docs/PHASE4_P4-7_REPORT.md`（P4-7 记忆检索 recall）
25. `docs/PHASE4_P4-2_REPORT.md`（P4-2 安全编辑后端 + UI）
26. `docs/PHASE4_P4-4_REPORT.md`（P4-4 绿色运行时 Linux/Windows；Windows 实跑记录见 `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`）
27. `docs/PHASE4_P4-9_REPORT.md`（P4-9 加密/审计）
28. `docs/PHASE4_P4-5_REPORT.md`（P4-5 只读 fan-out 规划器）
29. `docs/ROLE_EVAL_INDEPENDENT_2026-11-28.md`（P3-11 独立评估试点）
30. `docs/PHASE4_BACKLOG.md`（Phase 4 按需 backlog）
31. `docs/PHASE4_P4-10_REPORT.md`（P4-10 RAG 外挂包实现 + Linux 验收；计划见 `docs/PHASE4_RAG_ADDON_PLAN.md`）
32. `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`（P4-10 Windows 实机记录：F1/F2、修正步骤、索引/检索证据）
33. `docs/BOOTSTRAP_GREEN.md`（普通 CC 自举绿色运行时：解压/提示词/注册/RAG/排错）
34. `docs/CAREER_MENTOR_PLAN.md`（P5-1 Career mentor/季度复评计划与测试）
35. `docs/REAL_PROJECT_LAB_D8007.md`（真实 RK3568 项目 lab 接入/构建/发现）
36. `docs/CONDUCTOR_START.md`（P0 `aiflow conductor start`：一键 brief/doctor/analyze + playbook/task/state/packet）
37. `docs/QMAKE_PREFLIGHT.md`（init/doctor 的 qmake 预检：README 优先、版本/候选提示）
38. `docs/SETUP_STATUS.md`（`aiflow setup --status`：MCP/skills/RAG/stale 只读诊断）
39. `docs/FUTURE_BACKLOG.md` / `docs/extending.md` / `docs/PORTABLE_DISTRIBUTION.md` / `docs/WINDOWS_ACCEPTANCE.md` / `docs/environment.md`（按任务）

**分析稿（非基线，不进入接手顺序）**：
- `docs/analysis/VISION_AND_GAP_2026-11-27.md`（愿景 vs 文档 vs 代码差距；含本轮完善记录）。
- `docs/analysis/AIFLOW_STRATEGY_2026-11-27.md`（跨公司适用性、行业包、Career、长期路线）。
- `docs/analysis/AB_ACCEPTANCE_2026-12-01.md`（A/B 第一轮：aiflow+CC vs 纯 CC）。
- `docs/analysis/AB_ACCEPTANCE_ROUND2_2026-12-02.md`（A/B 第二轮：结构化流程显式启用；6/10 vs 3/10，耗时 1.58×）。
- `docs/analysis/AB_ACCEPTANCE_ROUND3_2026-12-02.md`（A/B 第三轮：预算/占位修复后；7/10 vs 9/10，耗时 1.56×；frontmatter 新摩擦）。

### 已归档（历史，不读全文）

- `docs/archive/PERSONAL_VISION_AND_GAP_v4.md`（v4 详细蓝图，已拆解）
- `docs/archive/DECISIONS_PRE_V4.md`（旧 ADR）
- `docs/archive/ROUTE.md`（W0-W6）
- `docs/archive/PROGRESS.md` / `docs/archive/RESUME_PRE_V4.md`（旧状态）
- `docs/archive/PRODUCT_MODEL.md`（旧产品模型；第一/第二对话、懒初始化已并入 `docs/PLAYBOOK_NEW_COMPANY.md`）
- `docs/archive/WORKFLOWS.md`（旧工作流）
- `docs/archive/DEEPSEEK_API_NOTES.md`（LLM 历史）
- 其他 `docs/archive/*` 保持原样。

---

## 5. 已知缺口 / 遗留

| 项 | 状态 | 处理 |
|---|---|---|
| `cc_skills/` 旧角色（architect/developer/qa） | 遗留 | **不直接迁移**：developer 对应新 developer；architect 对应 `architect` 帽子（Phase 2 角色）；qa 对应 `tester`（Phase 3）；旧文件归档，Phase 1 只建 4 个新角色 |
| YAML workflow engine | 保留为确定性证据链库 | 不再用于角色编排；停止扩展 |
| `gate.create_gate/submit_gate` 存根 | ✅ 已清理（2026-11-30） | 删除存根与 2 条死测试 |
| `core/skill.py` prompt 加载器 | ✅ 已清理（2026-11-30） | 删除模块与 11 条死测试 |
| 旧 autonomous 节点（build_x86/build_cross/deploy/review_diff/verify） | 不在新主路径 | 归档；底层 build/deploy 保留 |
| RAG 1.8G 默认包 | ✅ 已拆为可选 | core 不含 RAG；venv 用 `install.sh --with-rag`；绿色运行时用 P4-10 外挂包（Linux PASS；Windows PASS，F1/F2 已修） |
| 文档重复状态 | 已收敛到本文 | 其他文档引用本文 |
| `vault/` 目录与 `.gitignore` | ✅ Phase 0 已建 | `vault/` 已建并加入本仓库 `.gitignore`；vault 是个人资产，需单独备份 |
| `state`/`handoff`/`role`/`playbook` CLI | ✅ P1-2~P1-4 已完成 | 四个 CLI 均可用；V-3/V-4/V-1/V-2 扩展测试 |
| `aiflow project attach` + `PROJECT.md`/`index.yaml` | ✅ P1-1 已完成 | CLI `project attach`；代码只存指针；V-11 契约测试 9 条 |
| conductor skill | 🚧 Phase 0 已写 | `cc_skills/conductor/SKILL.md` + manifest 已登记（`setup --install-cc-skills` opt-in 安装）；Phase 1 正式验证/使用 |
| `aiflow export` / `scaffold` / `import` | ✅ export P2-8 / scaffold P3-5 / import P3-6 | export：vault+profile+脱敏；scaffold：新项目+rollback；import：版本/依赖校验、防穿越 |
| 记忆迁移 `data/workspaces` → `vault/projects` | ✅ P1-5 已完成 | `aiflow project migrate/rollback`；知识/案例/引用 move，profile/db 留 data；MIGRATION.md + manifest |
| vault clean/purge 语义 | ✅ P1-6 已完成 | `clean` 不删 vault（DATA_DIR 重叠拒绝）；`company purge --company` 清 data + 匹配 vault 项目 |
| 角色层零写入强制 | ✅ P4-6 已实现并安装 | 子 agent 写 `vault/`/`data/`/`/tmp/aiflow-*` 之外被 PreToolUse 硬拦（仅注册项目内生效）；主 CC 放行；Bash best-effort |
| 需求/PM/用户评审节点 | ✅ P2-11 可选已建 | product/user 角色 + `feature_development_reviewed` 剧本；默认关（ADR-063） |
| 个人思维画像 | 🚧 P1-9 模板已建 | `vault/personal/thinking-profile.md`（待用户逐项确认/改写） |
| v4 角色/剧本/vault 契约测试 | ✅ Phase 3 部分 | V-1~V-4/V-7~V-9/V-11~V-13 + V-10（role guard）+ V-14（P4-6 write guard）已落地；V-14 代码/测试/安装完成；见 `../TESTING.md` §10 |
| `packs/linux`（driver/BSP、kernel-debug、userspace/Qt） | ✅ P1-7 第一批知识已建 | `areas/*` checklist/glossary/build/debug；按真实项目继续补 |
| Phase 1 端到端 | ✅ 已完成（lab + 真实副本） | `/tmp` lab + `docs/REAL_PROJECT_ACCEPTANCE.md`；原公司目录未修改 |
| Phase 2 端到端 | ✅ P2-12 已完成 | architecture_review + reviewed flow；product/reviewer/user；role eval；dashboard；原目录未修改 |
| gate→state 原子转移 | ✅ P2-1 已完成 | `aiflow stage advance`：gate 失败 state 不动；backup + 事件 |
| `packs/mcu` | ✅ P2-6 已完成 | IAR/Keil/JLink/serial/RTOS 第一批知识 + `pack` 加载器/requires |
| `architect` 正式角色 + `architecture_review` | ✅ P2-2 已完成 | `vault/roles/architect`（5 场景）+ architecture_review 使用该角色 |
| `tech_lead` / `mentor` | ✅ P2-3 已完成 | vault/roles/{tech_lead,mentor} + 5 场景；role validate 实校 |
| Career 层 | ✅ P2-4 已完成 | `career.yaml` + schema + competency-map/learning-plan/architecture/management + V-13 |
| 记忆候选/写入 | ✅ P2-7 已完成 | `aiflow project remember`（dry-run/--yes）+ `memory list`；decisions/requirements/session/code-map |
| 记忆检索 | ✅ P4-7 已完成 | `aiflow recall`：vault/workspace 记忆 + references；关键词 + anchors；只读、无 RAG |
| 资产编辑 | ✅ P4-2 后端 + UI | `aiflow edit role|playbook|state`：dry-run、schema、state 转移、`.history`、rollback；`edit serve` 中文工作台 + 角色表单 + 剧本流程（自动/横排/蛇形、缩放、全屏、拖拽/↑↓）+ 项目 state 表单 |
| 绿色运行时 | ✅ P4-4 Linux + Windows | `scripts/bundle_runtime.sh`：python-build-standalone 3.11 + app + core 依赖 + 启动器；Linux 48MB 包；Windows 重建包 11.3 #1~#7 全过、10 工具；Windows launcher 含 pywin32 路径 + `-P`、不 `cd` |
| 加密/审计 | ✅ P4-9 | `export --encrypt` / `import --decrypt`（AES-GCM）+ `audit` JSONL + `company purge --confirm`；cryptography 可选 |
| Fan-out | ✅ P4-5 规划器 | `aiflow fanout plan`：有界只读分组 + max_agents/files + conductor 合并协议；不自动起 agent |
| 只读看板 | ✅ P2-9 + P4-1 + P4-8 | `aiflow dashboard` 读 state/events/handoffs；文本/JSON/HTML；`--serve` 单/多项目本地只读 HTTP（loopback、固定路由、无写接口）；不控制 CC；多项目不暴露路径/正文 |
| 角色评估 harness | ✅ P2-10 已完成 | `aiflow role eval list/record/summary`；10 角色各 5 场景；scores.md/jsonl |
| tester 角色 + test 门 | ✅ P3-1 已完成 | test-plan/test-run schema；git 门要求 test-run `failed==0` |
| git 角色 + 模板 | ✅ P3-2 已完成 | commit/branch/conflict 模板；不自动 commit/push |
| manager（轻量） | ✅ P3-3 已完成 | plan/risk/stakeholder/decision；不做绩效/人事 |
| Career 闭环 | ✅ P3-4 + P5-1 | `career status/reflect/due`、`mentor open/close`、`review`、`question`、`learning`、`import`；默认 dry-run |
| 行业包 automotive/manufacturing/consumer | ✅ P3-7 已完成 | 通用 CAN/诊断/安全、PLC/工业网/HMI、BLE/电源/传感器 |
| offline / air-gapped | ✅ P3-8 审计 | core bundle 含 packs、不含 vault/data；core 无 requests/httpx；vault 单独 export |
| 权限硬化 | ✅ P3-10 + P4-6（已安装） | `aiflow role guard`（forbidden/tools）+ `aiflow hooks install/status/uninstall`；write guard 已测试/lab 验收/安装 |
| 完整角色评估 | ✅ P3-11 完成 | baseline 12×5=60/60；10 角色 desk 均分 11.48 + tech_lead/mentor live 各 11.8；label 60/60，均分 11.53 |
| Phase 3 端到端（T-005） | ✅ P3-12 已完成 | tester 34/34 + git plan + manager plan；原目录未修改 |
| 测试自动化 runner | ✅ P4-3 已完成 | `aiflow test run --script`：工具侧 sandbox、RLIMIT_CORE=0、超时、test-run 归一化；Windows 支持 `.cmd`/`.bat`/`.exe`（`.sh` 拒绝）；真实 34/34 冒烟 |
| 文档生成/补全 + lint | ✅ P2-5/P3-9 已完成 | 模板 + `aiflow docs new/lint`；不自动复制公司文档 |
| `manager`（People Manager） | Target | Phase 2-3；先轻做 |

---

## 6. 环境（简表）

- Linux：Ubuntu 22.04；`/opt/App` 真实项目；RK3568 `192.168.31.172`。
- Windows：`192.168.31.56`；IAR 7.3/9.2、Keil UV4、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。
- 真实 profile/项目记忆：工具侧 `data/workspaces/`（后续迁 `vault/projects/`）。
- 磁盘：约 34G 可用（2026-11-24 清理后）。

---

## 7. 下一轮操作

1. 读本文 §0 + `docs/FEASIBILITY.md` + `BLUEPRINT.md` + `ARCHITECTURE.md`。
2. Phase -1 已完成（Go 8/8）；`docs/FEASIBILITY.md` + §2 已提交（`4650cc1`）。
3. Phase 0 已完成：vault/.gitignore、conductor skill、4 roles、5 纸面 playbooks、V-1~V-4、`pack.schema.yaml` + `packs/linux` 纸面。
4. Phase 1 已完成（P1-1~P1-10 + lab + 真实项目授权副本，见 `docs/PHASE1_REPORT.md`、`docs/REAL_PROJECT_ACCEPTANCE.md`）。
5. Phase 2 已完成（P2-1~P2-12，见 `docs/PHASE2_REPORT.md`）。
6. Phase 3 已完成（P3-1~P3-12；P3-10 后由 P4-6 取代、P3-11 已做 10/12 角色试点，见 `docs/PHASE3_REPORT.md`）。
7. P4-6 write guard 已实现并安装（2026-11-28）：严格子 agent 模式、策略/安装/卸载、34 条契约测试、`/tmp` 端到端。见 `docs/PHASE4_REPORT.md`。
8. P4-1 本地只读看板已实现（2026-11-28）：`aiflow dashboard --serve` + 10 条契约测试。见 `docs/PHASE4_P4-1_REPORT.md`。
9. P4-8 多项目看板已实现（2026-11-28）：多项目索引 + Career 计数 + 9 条契约测试。见 `docs/PHASE4_P4-8_REPORT.md`。
10. P4-3 测试自动化 runner 已实现（2026-11-28）：sandbox + test-run 归一化 + 13 条契约测试；Windows 支持 `.cmd`/`.bat`/`.exe`（`.sh` 拒绝）；真实 34/34 冒烟。见 `docs/PHASE4_P4-3_REPORT.md`。
11. P4-7 记忆检索 recall 已实现（2026-11-28）：关键词 + anchors、只读、无 RAG；6 条契约测试。见 `docs/PHASE4_P4-7_REPORT.md`。
12. P4-2 后端 + UI 已实现（2026-11-28）：`edit` dry-run/schema/.history/rollback + `edit serve` 中文工作台；18 条 UI 契约测试。见 `docs/PHASE4_P4-2_REPORT.md`。
13. P4-4 绿色运行时（Linux + Windows）已通过验收（2026-11-28）：python-build-standalone 3.11 + app + core 依赖；Linux 48MB 包；Windows HEAD `3f432f7` 重建包 #1~#7 全过、10 工具；最终 HEAD `35e41de` 重建包 70,084,271 B、sha256 `88153315…`，快速验证 10 工具；Windows 全量基线见 §3。见 `docs/PHASE4_P4-4_REPORT.md`、`docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`。
14. P4-9 加密/审计已实现（2026-11-28）：AES-GCM 导出/导入、audit JSONL、purge 二次确认；6 条契约测试。见 `docs/PHASE4_P4-9_REPORT.md`。
15. P4-5 只读 fan-out 规划器已实现（2026-11-28）：有界分组 + 预算 + conductor 协议；8 条契约测试；不自动起 agent。见 `docs/PHASE4_P4-5_REPORT.md`。
16. P3-11 独立评估完成（2026-11-28）：10 角色 desk + tech_lead/mentor live 补评各 11.8；label 覆盖 60/60，均分 11.53。见 `docs/ROLE_EVAL_INDEPENDENT_2026-11-28.md` §4.5。
17. 新 attach 项目后 `aiflow hooks refresh-policy --yes`；P4-4 Linux/Windows 均已 PASS。
18. P4-10 RAG 运行时外挂包 Linux 真实验收 PASS（2026-11-30）：runtime 48MB、addon 524MB/74 wheels、模型 1.3GB；106 页/164 块/1024 维；卸载后 10 工具正常。Windows 实机验收 **PASS**（2026-11-30）：首跑发现 F1（绿色启动器 yaml 文件锁）与 F2（addon 漏 `overrides`），已修复——惰性 yaml（ping/project/memory/handoff_gate）+ 构建器目标 marker 闭包；最终 runtime 70,128,128 B sha `5a874463…`、addon 436,460,278 B/73 wheels sha `81109382…`；文档原命令安装成功、`doctor` OK、索引 106 页/164 块/1024 维、6 条检索命中；卸载后 10 工具。F3（既有测试 120s 超时）已在空闲主机复跑消除：**1623 passed + 51 skipped, 0 failed**（235.77s）。见 `docs/PHASE4_P4-10_REPORT.md`、`docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
19. Phase -1 残余风险（FEASIBILITY §4 第 1/2/4 项）继续收敛；P4-3 是 best-effort，硬沙箱仍属容器/后续，不宣称已解决。
20. P5-1 Career mentor/季度复评/import 已实现（2026-11-30）：`career due/mentor/review/question/learning/import` + schema；下一步在真实季度节奏中使用并观察是否需提醒/看板。
21. 真实项目 lab 第一轮完成（2026-11-30）：接入 + build + 4 项修复；F5（c-qmake 细分）与 F6（onboarding next 路由）已修；737 目标宏/验收/部署问题仍需用户提供。见 `docs/REAL_PROJECT_LAB_D8007.md`。
22. A/B 第一轮 + P0 conductor（2026-12-01）：A/B 4/10 vs 4/10（ODR 项无效），H1 未成立、H2 成立；P0 实现 `aiflow conductor start`、`conductor context`、`conductor stage start|finish`（17 测试），并改进 context 召回（IDF/路径/第三方过滤/多样性，2 测试）。见 `docs/analysis/AB_ACCEPTANCE_2026-12-01.md`、`docs/CONDUCTOR_START.md`。
23. qmake preflight（2026-12-01）：init 从 README/docs 选 Qt qmake（D8007 → `/opt/Qt5.14.2/.../qmake`）；doctor 报 `QT_VERSION` 并在 profile/docs 候选不一致时 warn；3 测试。见 `docs/QMAKE_PREFLIGHT.md`。

---

_最后更新：2026-12-02｜v4.2 文档地基；Phase -1 Go 8/8；Phase 0-3 完成；P4-6 write guard 实现/安装；P4-1/P4-8 看板、P4-3 test runner、P4-7 recall、P4-2 后端+UI、P4-4 Linux + Windows runtime（PASS）、P4-9 加密/审计、P4-5 fan-out、P4-10 RAG 外挂包（Linux + Windows PASS；F1/F2/F3 已消除）、P3-11 12/12 角色评估；绿色自举文档与 onboarding 双路线；F5 c-qmake 与 F6 next 路由已修；A/B 第一轮完成；第二轮 6/10 vs 3/10（H1 成立、H2 1.58×）；第三轮 7/10 vs 9/10（H1 未成立、H2 1.56×），两轮均值接近、无稳定优势；P0 `conductor start/context/stage`、qmake preflight、`setup --status` 已实现；测试基线 Linux 1793 passed + 1 skipped（fast 1589/170 deselected）、Windows 1610 passed + 51 skipped（P5-1/lab/F5/F6/P0/qmake/CLI 信封后待复跑，预计 1707+52）。角色预算已由 warning 改为 stage finish 硬门禁（按 task+role 累计，`--allow-budget` 可放行）；doctor 以 `ready_ok` 判定退出码/JSON 信封；`serve --check` stale 时退出 1 并给 `--json`；`stage finish --report` 可直接落盘角色报告，`--repair-frontmatter` 可补丢掉的元数据；绿色 runtime 已用 `--skip-deps` 离线重建（sha256 `8b557f55…`）。第三/四轮新 CC 自主测试暴露的 doctor JSON 信封、task id 示例、confidence mixed、stage 模板门禁、packet vault-root、--data-root 自动解析、显式 industry/mode 覆盖、符号 snippet 函数体、init --json、--project 语义、自定义 init 目录、packet retrieve 签名、doctor 自动解析 profile、小写 token 命中大写缩写、doctor 传目录报错、子目录 .pro 指纹已修复。第六轮新 CC 13 次调用完成接管，无阻断。_
