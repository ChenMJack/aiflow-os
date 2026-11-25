# aiflow 产品模型（Stage C 设计基线）

> 层级：L1 产品｜状态：🚧 设计基线｜必读：是｜最后更新：2026-11-24
> 上位文件：`docs/WHAT_IT_IS.md`（为什么存在）、`ARCHITECTURE.md`（红线）、`docs/archive/VISION.md`（终局）。
> 本文回答：**用户从一台新电脑到日常开发、再到离开公司，aiflow 应该长成什么样；为此还缺什么。**
> 相关：`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/FUTURE_BACKLOG.md`。

---

## 0. 我的独立判断（先给结论）

1. **aiflow 是“感知-执行层”，不是 agent 框架、不是 RAG 系统、不是 workflow DSL。** 这个定位不能因为“想要更聪明”而漂移。
2. **角色、分析视角、意图路由属于 CC 的 skill 层，不属于 aiflow 核心。** aiflow 提供证据、工具、profile、知识库；CC 带着角色去思考和调用。
3. **不把角色做成 aiflow 内部 LLM 节点，也不引入多 Agent。** 单 CC + 多角色视角，比多 Agent 更可控、更省 token；与 ADR-001 一致。
4. **便携分发先做“离线 wheels + 本地 venv”，不先承诺“完全不 pip”。** 内嵌 Python 运行时是后续变体；在未验证前不吹“零安装”。
5. **aiflow 默认不配 API，且默认硬关闭。** CC 负责推理；aiflow 只有在 `AIFLOW_ENABLE_LLM=1` + `DEEPSEEK_API_KEY` 都显式设置时才可能调用内部 LLM；不读 CC/CCswitch 配置。
6. **项目知识、外部资料、会话记录都放工具侧 workspace；公司数据不离开公司。** 知识沉淀必须可脱敏、可 purge。

---

## 1. 现状盘点（事实，不是愿景）

| 维度 | 现状 |
|---|---|
| MCP 工具面 | 10 个：`brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow` |
| CLI | build/run/deploy/serial/debug/logs/collect/case/company/diff/ledger/policy/rag/... |
| 已验证闭环 | D8013 Qt/Linux 全链路；HC32 Keil/JLink 真机；D86 IAR build；TestTool Qt/C++；upper_pc_sim3 Python host |
| 工作流 | `mcu_debug_crash`、`qt_debug_crash`、`git_merge`；确定性链路 + gate |
| LLM 节点 | `classify_symptom`、`analyze_crash`、`propose_fix` 等，可选；**默认硬关闭**；需 `AIFLOW_ENABLE_LLM=1` + `DEEPSEEK_API_KEY` |
| 数据 | 工具侧 `data/workspaces/<name>_<hash>/`：profile/db/artifacts/cases/index/ledger |
| 知识 | ✅ C4：knowledge（architecture/decisions/glossary/sessions）+ references/index + brief read_first；case 已有 |
| 角色 | 基础三角色（architect/developer/qa）+ router 已落（C1）；manager/product 待 C5 |
| 打包 | ✅ C3：`make_bundle` 一键（core+wheels+RAG CPU）/ `bundle_core`/`bundle_wheels` + `install.sh --offline` / `install.ps1 -Offline` + `uninstall.sh/.ps1`；Linux/Windows core+wheels+RAG 实测 10 tools |
| 测试 | Linux 1294 passed + 2 skipped；Windows 1261 passed + 19 skipped（2026-11-25 真机验收） |

---

## 2. 你的理想拆解：哪些对，哪些要调整

### 对的部分
- 第一个对话在 aiflow 仓库做环境；第二个对话在公司项目直接用 MCP。
- CC 给选项、CC 执行，用户不敲命令。
- 项目全程不知道 aiflow 存在（无痕）。
- 工具问题回工具仓库修，测试后 push。
- 不同项目有各自的工具侧工作子路径与知识积累。
- 角色不是多 Agent，而是 CC 的不同视角。

### 需要调整的部分
1. **第一个对话不能使用 MCP**：MCP 注册后必须重启/重连 CC。第一个对话只能用 CLI 安装/注册；结束时明确提示重启。
2. **项目初始化应“懒执行”**：第二个对话收到需求后，先检查 profile；没有就由 CC 调 `aiflow init`（CLI）生成工具侧 profile，再 `brief/doctor`。不需要把“项目初始化”单独拆成一个 Phase。
3. **第二个对话不会自动知道 aiflow 的规则**：需要（a）MCP 工具按 cwd 自动解析 profile；（b）全局 usage skill 教 CC 规则。否则它只会看到一个工具列表，不会遵守 tool-first/无痕/角色。
4. **API 不能自动共享**：CC 的 key 在 CCswitch；aiflow 只读 `DEEPSEEK_API_KEY`。默认不配且硬关闭 aiflow LLM（`AIFLOW_ENABLE_LLM=1` 才开），CC 推理即可。
5. **不要承诺“完全不 pip/零安装”直到验证**：venv 不可直接跨机搬；Windows/Linux 原生依赖不同。先用离线 wheels + 本地 venv，把“零 pip”作为后续变体。
6. **知识沉淀默认不要自动写**：会话摘要/日志可能含公司数据；必须显式触发、脱敏、可 purge。
7. **“用户心理/行业分析”不能凭空**：工具能提供文档/配置/issue/README 证据；没有资料就明确 unknown，不能假装懂行业。

---

## 3. 目标模型：四层，不是多 Agent

```
┌────────────────────────────────────────────┐
│ L1  CC 大脑（CC + DS）                      │
│     理解需求、做决策、承担角色视角            │
├────────────────────────────────────────────┤
│ L2  CC Skills（角色 / 路由 / onboarding / usage）│
│     只写“怎么想、先看什么、调哪些工具”         │
│     不执行副作用；不绕过 policy                 │
├────────────────────────────────────────────┤
│ L3  aiflow MCP/CLI（确定性执行 + 证据）      │
│     build/run/deploy/serial/debug/logs/collect│
│     profile / adapter / policy / gate          │
├────────────────────────────────────────────┤
│ L4  工具侧数据与知识                          │
│     data/workspaces/<project>/                 │
│     profile/db/artifacts/cases/index/          │
│     knowledge/references/sessions              │
└────────────────────────────────────────────┘
```

**边界规则**：
- L2 是知识/指令层，可以改 prompt、加角色、加路由；不需要改 aiflow 核心。
- L3 只做加载/调度/执行；领域知识放 profile/workflows/skills，不进 Python 硬编码。
- L4 只在工具侧；公司项目目录零写入（除用户批准的 `apply_patch`）。
- 任何角色/路由都不能绕过 policy、gate、无痕、不可逆确认。

---

## 4. 生命周期（目标流程）

### Phase 0：工具准备（第一个对话，在 aiflow 仓库）
1. 检查 OS/Python/git/磁盘；
2. 选安装：core / core+dev / +RAG；在线 / 离线 bundle；
3. 安装到工具目录本地 venv；不碰系统 pip/配置；
4. `aiflow setup` 注册 MCP（可选装全局 usage skill）；
5. 问 aiflow 是否启用内部 LLM：默认否；只有用户明确要 autonomous LLM 时才设 `AIFLOW_ENABLE_LLM=1`；默认不读/不设 key；
6. `aiflow serve --check` + 测试子集；
7. 提示：重启 CC。

### Phase 1：项目接入（第二个对话的第一条需求，懒执行）
1. 用户在公司项目打开 CC，说“初始化这个项目 / 用 aiflow 看这个项目”；
2. CC 调 `brief`/`doctor`；MCP 按 cwd 自动找 profile；
3. 没有 profile：CC 执行 `aiflow init`（CLI，工具侧写 profile），再 `doctor`；
4. CC 只问工具查不到的字段（工具链 exe、project、target、board、deploy host/service、串口）；
5. 可选 host build 冒烟；**不自动 flash/deploy**；
6. 写一条 case/handoff；进入需求。

### Phase 2：日常开发（公司项目）
- 用户直接说需求；CC 按角色/工具路由；
- `brief` → 知识库 → case → 代码/RAG → 工具 → 结论；
- 不可逆动作先给选项/确认；
- 会话结束按需沉淀知识（opt-in）。

### Phase 3：工具完善（回 aiflow 仓库）
- 记 IDEAS/case → 判断改 profile / adapter / workflow / skill / core；
- TDD → 测试 → 文档 → push；
- 公司机器 pull → 重启 CC（G2 提示 stale）。

### Phase 4：离开公司
- 停服务/进程；检查公司仓库 `git status`；
- `company purge` / `clean`（dry-run 先看）；
- 只带走 aiflow 源码/模板/脱敏知识；不带公司数据。

---

## 5. 能力差距与优先级

| 理想能力 | 现状 | 差距 | 优先级 |
|---|---|---|---|
| 第一个对话向导 | ✅ C1：onboarding/usage/router skills + playbook | 安装器 C2 已可用 | ✅ |
| 第二个对话自动找 profile | ✅ C2：MCP 按 cwd 向上解析（嵌套取最深） | — | ✅ |
| 公司项目里知道 aiflow 规则 | ✅ C2：`setup --install-cc-skills`（opt-in） | — | ✅ |
| 便携分发（U 盘/云盘） | ✅ C3：core/wheels bundle + metadata/SHA256 + uninstall；Linux/Windows 实测 | RAG 包 | P0（收尾） |
| 离线 RAG | ✅ Linux CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证 | RAG bundle（含 bge-m3）/ 在线回退 | ✅（2026-11-25） |
| 项目知识库 | ✅ C4：knowledge/references/sessions + 命令 + brief read_first | 自动知识沉淀仍默认关闭 | ✅ |
| 角色/路由 | ✅ C1：基础三角色 + router | manager/product + 评估集 | C5 |
| 多维项目分析 | brief 基础 | project dossier（结构化证据） | P1 |
| 自动选择镜像 | 固定华为云 | 显式镜像列表 + 失败回退（不偷偷测速） | P2 |
| 完全不 pip | 无 | 内嵌 Python 运行时（后续） | P2 |

---

## 6. 打包策略（先务实，后极致）

**三包模型**：
1. **本体包**：aiflow 源码 + 文档 + 模板 + 脚本（小，GitHub/Gitee/U 盘）。
2. **Windows 配件包**：Windows wheels + 可选内嵌 Python + RAG 模型；离线安装。
3. **Linux 配件包**：Linux wheels + 可选内嵌 Python + RAG 模型；离线安装。

**两层实现**：
- **A. 离线 wheels + 本地 venv（✅ C3 已实现）**：仍会 pip，但只装进工具目录、无网络、无系统污染；可验证、可维护。Linux/Windows core+wheels+RAG 实测 10 tools。
- **B. 内嵌 Python（后做）**：真正零 pip；用 python-build-standalone/Windows embeddable；原生库/torch 需逐项验证。

**原则**：
- Windows/Linux 分包，不能混用；
- RAG 单独大包，可与本体分离；
- 安装脚本设置本地 `PIP_CACHE_DIR`/`PIP_NO_CACHE_DIR`，不碰全局；
- `aiflow setup` 只写 `~/.claude.json` 的 MCP 条目；uninstall 可移除；
- 不自动探测镜像/测速；用显式镜像列表/环境变量，失败给选项。

详见 `docs/PORTABLE_DISTRIBUTION.md`。

---

## 7. 项目知识模型

在现有 `data/workspaces/<project>/` 下增加：

```
knowledge/
  architecture.md      # 模块/依赖/入口/数据流
  decisions.md         # 项目级决策（为什么这样）
  glossary.md          # 行业/项目术语
  sessions/            # 每次对话摘要（opt-in）
references/            # 实际 PDF/日志/图片（按权限）+ index.json
```

- ✅ `brief` 已输出 knowledge/references/cases/sessions 摘要与 `read_first`。
- CC 检索顺序：brief → knowledge → cases → 代码/符号 → 外部资料 → 网络。
- 会话摘要、日志、case 必须脱敏；公司数据不得进个人云盘。
- ✅ C4 提供 `aiflow knowledge add/list/search`、`aiflow reference add/list/index`；reference 默认只记路径，`--copy` 才复制。
- datasheet RAG 可以索引 `references/`；扫描版 OCR 未做前明确标注。

详见 `docs/EVIDENCE_AND_RAG.md`。

---

## 8. 角色与路由（CC skill 层）

> 合并自 `docs/PRODUCT_MODEL.md`（2026-11-24 归档）。角色是**同一 CC 内的视角**，不是多 Agent。

### 8.1 目录布局

```
cc_skills/
├── onboarding/SKILL.md        # 第一对话：安装/注册/API/重启
├── usage/SKILL.md             # 公司项目：tool-first/无痕/证据/stale/知识顺序
├── router/SKILL.md            # 意图 → 角色 → 工具
└── roles/
    ├── architect/SKILL.md
    ├── developer/SKILL.md
    ├── manager/SKILL.md
    ├── qa/SKILL.md
    └── product/SKILL.md
```

- 与 `skills/`（aiflow 内部 LLM prompt）分开，避免混淆。
- `aiflow setup --install-cc-skills`（opt-in）安装到 `~/.claude/skills/`；公司项目不放 `CLAUDE.md`。
- 角色/路由是建议规则；硬边界仍是 policy/gate/无痕测试。

### 8.2 角色

| 角色 | 关注点 | 常用工具 | 输出 |
|---|---|---|---|
| architect | 模块边界、依赖、入口、数据流、可扩展性、风险 | brief、analyze、retrieve、logs | 架构图/风险清单/决策建议 |
| developer | 实现、构建、运行、调试、修复 | build/run/deploy/serial/debug/logs/collect | 复现步骤/补丁建议/验证结果 |
| manager | 范围、里程碑、风险、投入、依赖 | brief、collect、ledger | 计划/风险/阻塞/下一步 |
| qa | 可测性、边界、回归、证据 | build/run/logs/serial/collect | 测试计划/失败证据 |
| product | 用户场景、需求边界、术语、文档 | brief、knowledge、references | 需求澄清/术语表/待确认问题 |

> **先做 architect / developer / qa**；manager/product 等真实任务出现再做。角色可顺序组合，不并发投票。

### 8.3 路由

```
需求 → 意图分类（debug/build/deploy/analyze/review/requirements/onboarding）
     → 选 1-2 角色 → brief/knowledge/case → 选工具 → 执行/证据 → 输出/沉淀
无匹配 → 回退 CC 自由分析（仍可调基础工具）
```

- 路由规则放 `router/SKILL.md` 或 YAML；不进 Python 硬编码。
- 不扩成通用 workflow DSL；确定性调试/修复仍走 `workflows/*.yaml`。
- 角色名/关键词/工具映射可配置；角色是知识，不是核心代码。

### 8.4 安装、更新、评估

- 安装：`aiflow setup --install-cc-skills`；卸载：`aiflow setup --uninstall-cc-skills` / `--uninstall-mcp`，或统一入口 `scripts/uninstall.sh`（C3）。
- 更新：改 `cc_skills/roles/*/SKILL.md`，带版本/日期；重启 CC 生效。
- 评估：给定项目+问题，检查是否先 brief/knowledge、引用证据、漏关键风险、越权；不通过不合并。
- 新领域（kernel/driver/android/automotive/AV/RTOS）优先加 role/skill + profile/adapter，不改核心。

---

## 9. 文档信息架构（2026-11-24 已执行减法）

**核心必读（7）**：`WHAT_IT_IS`（含终局摘要）、`ARCHITECTURE`（红线/原则）、`CONVERSATION_RULES`、`README`、`CLAUDE`、`ROUTE`、`PRODUCT_MODEL`。

**按任务读**：`PLAYBOOK_NEW_COMPANY`（操作）、`PROFILES`、`WORKFLOWS`、`EVIDENCE_AND_RAG`（含知识/外部资料）、`PORTABLE_DISTRIBUTION`、`extending`、`environment`、`DEEPSEEK_API_NOTES`。

**状态/记录**：`RESUME`（≤180 行）、`PROGRESS`（指标/能力）、`TESTING`、`DECISIONS`、`FUTURE_BACKLOG`。

**已合并/归档**：
- `VISION` → `WHAT_IT_IS` §十；详情 `docs/archive/VISION.md`。
- `OPERATING_MODEL` → `PLAYBOOK` §2.1；详情 `docs/archive/OPERATING_MODEL_2026-11-24.md`。
- `PROJECT_KNOWLEDGE` → `EVIDENCE_AND_RAG` §11；详情 `docs/archive/PROJECT_KNOWLEDGE_2026-11-24.md`。
- `CC_SKILLS_AND_ROLES` → `PRODUCT_MODEL` §8；详情 `docs/archive/CC_SKILLS_AND_ROLES_2026-11-24.md`。
- 旧 `RESUME`/`PROGRESS` 快照 → `docs/archive/ROUNDS.md` / `docs/archive/PROGRESS_2026-11-24.md`。
- 删除空 `aiflow/graphs/` 包。

**不再新增**：角色/知识/RAG 的独立设计文档；等 `FUTURE_BACKLOG` 触发条件后再评估。新设计先写 backlog，确认后进 ROUTE/ADR。

---

## 10. 路线（建议）

- **Stage C：产品化**
  - C1 onboarding skill + playbook
  - C2 MCP profile 自动解析 + 全局 usage skill
  - C3 便携 bundle（core/RAG，Win/Linux）+ uninstall——✅ 已实现（Linux/Windows core+wheels+RAG 实测；Windows RAG PASS @ 407000a）
  - C4 项目知识库（knowledge/references/sessions）——✅ 已实现
  - C5 CC 角色/路由 skill
  - C6 datasheet/RAG 离线与真实验证
- **Stage D：领域扩展**（按项目驱动，不预先大而全）
  - Linux kernel/driver/device tree、Android、automotive/AV、CAN/LIN、RTOS、异构/多核、算法/音视频
  - 每种只加 profile/薄 adapter/skill；不改核心
- **Stage E：进化**（观望）
  - case/知识复用、角色评估集、经验抽取；不自动改模型

---

## 11. 风险与诚实边界

- “完全不 pip/零安装”在 Windows/Linux + torch 下风险高；先 A 方案。
- RAG 包 2-4GB；公司网络/磁盘/合规都可能限制；必须可跳过。
- 全局 skill/`~/.claude.json` 是全局写入；必须 opt-in、可卸载。
- 知识沉淀可能含公司数据；默认关闭自动写入。
- 角色/分析是 CC 的推理，不是 aiflow 的“智能”；不要承诺“懂行业/懂用户心理”。
- MCP 更新必须重启；G2 只检测 stale，不热重载。
- 多 Agent 是已放弃方向；角色不是 Agent。

---

## 12. 下一步

C1/C2/C3/C4 已完成（CC skills + profile 自动解析 + setup 安装器 + 便携 bundle/uninstall + 项目知识库）。下一步：
1. C6：用真实 PDF（HC32L110/SI24R1）验证 datasheet RAG；再决定 OCR 边界；
2. C5：manager/product 角色与评估集，等真实管理/产品任务；
3. 用一次真实“新公司/新项目”演练整条流程。