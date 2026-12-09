# DECISIONS：活跃 ADR（v4.2）

> 层级：L2 决策｜状态：✅ 当前有效｜最后更新：2026-11-27
> 旧 ADR（ADR-001 ~ ADR-045）已归档：`docs/archive/DECISIONS_PRE_V4.md`。
> 本文只记录**当前有效**的架构决策；新决策追加，不覆盖历史。
> 格式：背景 → 选择 → 否决 → 后果 → 复评条件。

---

## 保留的旧原则（仍有效）

以下原则来自旧 ADR，仍有效；详细历史见归档：

| 原则 | 来源 | 现状 |
|---|---|---|
| SQLite + WAL + busy_timeout 状态层 | ADR-002 | 保留 |
| Explicit Deny 安全模型 | ADR-003 | 保留 |
| 知识外置，代码只做加载/调度/执行 | ADR-004 | 保留并强化 |
| 无痕（未授权不写） | ADR-005 | 保留；scaffold 显式例外 |
| 副作用节点声明 + 失败补偿 | ADR-008 | 保留 |
| 心跳线程与 SQLite 连接隔离 | ADR-009 | 保留 |
| Profile v2 / Adapter / Capability | ADR-011/014 | 保留 |
| Evidence-first | ADR-012 | 保留 |
| 退役内部 LLM | ADR-044 | 保留；aiflow 不调 API |
| datasheet RAG 不做 OCR | ADR-045 | 保留；扫描件显式降级 |

---

## ADR-046：aiflow 定位为“个人项目操作系统”

- **背景**：旧定位“嵌入式感知-执行层”只覆盖“手”，不覆盖角色/记忆/项目接管；用户真实需求是跨公司/跨项目的个人工作系统。
- **选择**：
  1. 产品形态 = 主 CC 指挥 + 角色子对话 + Vault + State/Handoff + aiflow 执行层 + 可选看板；
  2. 旧执行层保留为 Substrate；
  3. 角色/剧本/记忆是第一等资产，不写进 Python 核心。
- **否决**：继续把 aiflow 只当工具包；把角色做成内部 LLM 节点；多 Agent 自治蜂群。
- **后果**：架构、文档、路线全部以 `docs/BLUEPRINT.md` 为准；旧 W/P/C 路线归档。
- **复评**：若真实使用证明“角色/记忆层”无价值，退回工具包定位。

---

## ADR-047：Conductor 是 CC skill，不是 Python 编排器

- **背景**：旧 YAML workflow engine 适合确定性证据链，不适合“角色/提问/回退”的灵活编排。
- **选择**：
  1. 主 CC 是 conductor；流程写在 `conductor` skill；
  2. aiflow 只提供 state/handoff/role/playbook 的读写/校验/渲染（已实现：`state`/`handoff`/`role`/`playbook` CLI，2026-12-05 更新）；
  3. 不让 aiflow 调度角色节点。
- **否决**：把 workflow engine 扩成通用编排器；用 Python 控制 CC 子对话。
- **后果**：conductor 可编辑/版本化/评估；aiflow 保持确定性；避免 workflow DSL。
- **复评**：若 conductor skill 在 Phase -1 不可靠，考虑更薄的流程或手动会话。

---

## ADR-048：角色是契约，不是 prompt

- **背景**：旧 `cc_skills/roles/*/SKILL.md` 是薄视角，缺输入/输出/工具/停止/交接契约，无法校验/评估/复用。
- **选择**：
  1. 角色 = `role.yaml`（契约）+ `SKILL.md`（视角/检查表/模板）；
  2. 执行方式：同会话换帽子 / 子 agent / 主 CC 代执行 / 人；
  3. 角色提问经主 CC 批量中转，最多 3 轮；不能继续则重开带 Q&A。
- **否决**：角色直连用户；角色直接写公司项目；角色自治投票。
- **后果**：角色可验证、可评估、可迁移；新增角色只加文件，不改核心。
- **复评**：Phase -1 验证子 agent 上下文/工具/提问中转是否可行。

---

## ADR-049：开发默认 patch-based，复审看权威 diff

- **背景**：direct 写代码时，复审可能不知道改了什么；且子 agent 直接写公司项目风险高。
- **选择**：
  1. developer 返回 `diff.patch` + `impact.md` + `code-notes.md`；
  2. 主 CC 过 policy 应用，生成权威 `git diff`；
  3. **build/run 通过才进复审**；
  4. 复审只读需求 + 权威 diff + 规范 + code-notes。
- **否决**：默认 direct；复审基于开发角色口头描述；跳过 build/run。
- **后果**：可回滚、可 gate、复审一定知道变化；后续可选 direct 模式（主 CC 捕获 git diff + code-notes）。
- **复评**：Phase -1 验证子 agent 安全写权限；若可靠，开放 direct 选项。

---

## ADR-050：Vault 结构与存储

- **背景**：角色/剧本/记忆是可移植资产；不能混在代码仓库里被 `git pull` 覆盖。
- **选择**：
  1. `vault/{roles,playbooks,projects,personal,exports}`（**仓库根**；路径由 ADR-059 统一）；
  2. `vault/` git-ignored；单独私有仓库/U 盘备份；
  3. `data/` 是缓存，可删；大包（RAG/wheels）外置；
  4. `vault/personal/` 存跨项目经验，显式提升、不含公司机密。
- **否决**：把资产放进项目目录；把 `vault/` 提交进代码仓库；默认 1.8G RAG 包。
- **后果**：换公司只带本体+vault；代码仓库干净；RAG 可选。
- **复评**：若 `vault/` 体积/备份成本过高，再分层。

---

## ADR-051：记忆以决策为中心 + 锚点 + 用户确认

- **背景**：文档归档不等于记忆；最值钱的是决策与理由；记忆会随项目深度增长。
- **选择**：
  1. 每条记忆有 `id/type/summary/detail/anchors/source/confidence/company/confidentiality/review_at`；
  2. 锚点：tags/symbols/files/requirements；
  3. 任务结束主 CC 生成候选，用户确认后写；
  4. 只归档需求/决策/code-map/session/my-understanding/review/test/case，不存聊天全文；
  5. 默认派生规则+引用；`--copy` 显式；purge；不云同步。
- **否决**：自动写聊天全文；自动跨项目复制；存公司原文默认。
- **后果**：记忆可搜/可追溯/可清理；项目越深越全面。
- **复评**：Phase 2 看检索命中率与重复提问率。

---

## ADR-052：默认 5 条剧本 + 路线协商

- **背景**：固定 workflow 太僵化；完全自由又不可复用。
- **选择**：
  1. 第一批 5 条：project_onboarding_docs / existing_code_onboarding / feature_development / debug_crash / new_project_architecture；**Phase 0 纸面就是这 5 条；architecture_review/career_learning 是后续追加，不替换**；
  2. 主 CC 提路线，用户可选/改/加/减/中途换；
  3. 剧本声明式；aiflow 只校验/渲染；
  4. 失败分类 + 最多 3 轮回退。
- **否决**：通用 workflow DSL；隐式改路线；无限回退。
- **后果**：有默认可复用，又保留灵活性。
- **复评**：真实项目 3 个后看是否需要更多剧本/动态编排。

---

## ADR-053：Git 角色模板化、动态适配

- **背景**：不同公司/项目 Git 规则不同；写死会失效。
- **选择**：
  1. `standards/git.md` 或 `git_profile.yaml` 声明平台/分支/commit/保护分支/push/PR/merge；
  2. 用户可小改模板；
  3. 默认 commit+push 需确认；不 force、不推保护分支；冲突只给策略；
  4. 有 `gh`/`glab` 才做 PR/MR。
- **否决**：自动 force push；自动合并冲突；写死单一平台。
- **后果**：可适配公司；安全边界清晰。
- **复评**：真实公司流程出现 2 种以上时，抽象模板。

---

## ADR-054：测试角色后置到 Phase 3

- **背景**：测试复杂（UI/数据/通信）；早期做会拖慢核心闭环。
- **选择**：
  1. Phase 1/2 不实现 tester；
  2. 保留 `test-plan.md`/`test-run.json` 接口与 `test` 阶段；
  3. Phase 3 先做计划/脚本生成，执行需确认；
  4. 模式：UI（远程桌面/pyautogui）、数据模拟、通信模拟（CAN/TCP/RS485/USART）；
  5. 脚本放 vault，不写公司项目。
- **否决**：早期全自动 UI 测试；把一次通过写成全面验证。
- **后果**：核心闭环先稳定；测试按需扩展。
- **复评**：Phase 3 有真实测试需求时启动。

---

## ADR-055：UI 先只读看板

- **背景**：可视化有价值，但编辑器成本高。
- **选择**：
  1. 第一版本地静态 HTML + Python 标准库 server，独立进程；
  2. 读 `events.jsonl`/`state.yaml`，只读；
  3. 显示阶段/角色/时间/token 估算/产物/待办；
  4. 后期再做编辑器/VS Code 集成。
- **否决**：先做重型 GUI 编辑器；UI 控制 CC。
- **后果**：低成本可观测；不阻塞核心。
- **复评**：Phase 2/3 看是否需要编辑。
- **状态（2026-12-02）**：已被 ADR-075（编辑后端）/ ADR-080（本地 UI）部分取代；后续工作台见 `docs/UI_WORKBENCH.md`。不要再用本条否决 UI 编辑器。

---

## ADR-056：RAG 可选，不默认 1.8G 包

- **背景**：RAG 有用，但默认大包不适合个人便携。
- **选择**：
  1. 保留 RAG/datasheet 能力；
  2. 默认包不带 RAG；RAG 独立可选包；
  3. 大包放云/U 盘；
  4. 核心流程无网可用。
- **否决**：默认 1.8G；为 RAG 牺牲便携。
- **后果**：本体包小；需要时再挂载。
- **复评**：真实项目频繁用 RAG 时再调整默认。

---

## ADR-057：Phase -1 可行性验证先行

- **背景**：蓝图涉及子 agent/提问中转/patch/state 恢复等未验证机制；不先验证就是空想。
- **选择**：
  1. 3-5 天，VS Code 扩展 + `test_camera_qt` **只读** + 自建/个人临时小项目 + 可选真实小任务；**不复制公司代码**；
  2. 验证 8 项；至少 6/8 通过；“零写入/state 恢复/patch+diff”必须通过；
  3. 不改 aiflow 核心；不改公司项目；
  4. 产出 `docs/archive/acceptance/FEASIBILITY.md` + STATUS 记录。
- **否决**：直接正式开发；先重构代码；先做 UI/测试/RAG。
- **后果**：Go/No-Go 决定是否进入 Phase 0；失败则调整架构。
- **复评**：Phase -1 结束。

---

## ADR-058：文档地基重构，单一状态源

- **背景**：旧文档 1.1 万行，状态重复 9 处，已漂移；旧 W/P/C 叙事与蓝图冲突。
- **选择**：
  1. 活跃文档：BLUEPRINT/STATUS/ARCHITECTURE/CONDUCTOR/ROLES/PLAYBOOKS/VAULT/CONVERSATION_RULES/CLAUDE/README/PROFILES/EVIDENCE_AND_RAG/TESTING/PLAYBOOK_NEW_COMPANY/DECISIONS/FUTURE_BACKLOG；
  2. 单一状态源 `docs/STATUS.md`；
  3. 旧文档归档 `docs/archive/`，不读全文；
  4. 新功能必须引用“服务哪个阶段/角色/剧本”；
  5. 文档重构在 Phase -1 后/Phase 0 期间完成。
- **否决**：继续维护多套状态；保留旧路线为活跃文档；全文读 archive。
- **后果**：下一对话入口清晰；文档可维护。
- **复评**：若活跃文档仍漂移，加 doc-lint。

---

## ADR-059：文档 Current/Target 分层 + vault 路径

- **背景**：v4 文档把 Target 写成 Current；`vault/` 不存在、未 gitignore；下一个 AI 会执行不存在的命令。
- **选择**：
  1. `STATUS.md` §0 是唯一 Current/Target 表；所有 v4 文档顶部标 Target；
  2. `vault/` 在**仓库根**，Phase 0 在本仓库 `.gitignore` 增加 `vault/`（需指挥官批准）；公司项目 `.gitignore` 永不改；
  3. `vault/` 单独私有仓库/U 盘备份；本体包（git）不含 vault，资产包单独携带。
- **否决**：vault 放 Python 包内；把 `data/` 当资产；在公司项目里建 vault。
- **后果**：下一 AI 先读 STATUS §0；`clean` 只删 data；代码仓库不含公司记忆。
- **复评**：Phase 0 迁移后看 vault 体积/备份成本。

---

## ADR-060：代码只读指针 + 文档读原路径/用户放置

- **背景**：你确认——公司代码在 git 克隆处**不动**；aiflow 可放任何位置；第一次项目对话在 aiflow 目录下建“项目指示”；公司文档可以放 aiflow 目录，也可以只在特定路径读；aiflow **不自动复制**，读后生成记忆。
- **选择**：
  1. **代码永不复制**：`project.root` / `workspace.code_root` 指向原路径；VS Code + CC + aiflow 直接在原项目打开。
  2. 第一次项目对话创建“项目指示”：`vault/projects/<p>/PROJECT.md`（人读：项目/公司/代码路径/文档路径/profile 指针）、`state.yaml`（机器指针）、`vault/projects/index.yaml`（项目注册表，按代码路径找项目）。
  3. **文档两种来源**：
     - **读原路径**（默认）：`references/index.json` 只登记路径/元数据；aiflow 打开原文件读，不复制。
     - **用户放置**：你可以手动把文档放到 `vault/projects/<p>/docs/`；aiflow 只读，不自动复制。
     - `reference add --copy` 仅用于允许复制的资料，不是默认。
  4. `state.workspace` 记录：`code_root` / `docs_mode: readonly|local|mixed` / `docs_paths` / `copy_policy: never_auto`。
  5. `profile.yaml` 留 `data/workspaces/`；`state.execution.profile` 只存指针。
- **否决**：复制公司代码；aiflow 自动复制公司文档；不建项目指示、只靠 CWD 隐式绑定；在项目目录建 `.aiflow/`。
- **后果**：代码零复制；项目路径有稳定指示；文档可读原路径或你放置的副本；离线时只能带记忆 + 你放置的文档，不能带公司代码。
- **复评**：公司禁止文档放 aiflow 目录/必须加密时；或需要完整离线项目包时。

---

## ADR-061：角色层无痕执行（子 agent 默认只读）

- **背景**：`aiflow policy` 只覆盖 aiflow 工具入口，拦不住 CC 原生 `Write`/`Edit`；ROLES 旧文声称 policy 硬保证，是过度承诺。
- **选择**：
  1. Phase -1 子 agent **默认只读 + 报告返回**；
  2. 若给写权限，只允许 `vault/`/`handoffs/`；公司项目写只能由主 CC 过 policy 后应用 patch；
  3. hooks/权限硬化 Phase 2；
  4. `ROLES.md` §8 改为“建议 + 现状 + 待硬化”，不再说 policy 已保证。
- **否决**：给子 agent 全量写权限；把 prompt 自觉当唯一保证。
- **后果**：零写入可验证；子 agent 产出需主 CC 落盘，略慢但可控。
- **复评**：Phase -1 结果；若 hooks 可靠可放宽。

---

## ADR-062：Phase 1 范围（4 roles / 2 playbooks）

- **背景**：蓝图说 4 roles + 2 playbooks，PLAYBOOKS 表却标了 3-4 条 Phase 1；git/debug 角色归属不清。
- **选择**：
  1. 4 roles：`project-analyst` / `requirement` / `developer` / `reviewer`；
  2. 2 条主闭环：`existing_code_onboarding` / `feature_development`；
  3. `project_onboarding_docs`、`debug_crash` 标 Phase 1-2；
  4. Git 由主 CC 帽子执行；debug 用 developer 帽子；独立 git/debugger Phase 2-3。
- **否决**：一次上 8 个角色；先做 UI/测试/架构剧本。
- **后果**：最小闭环先跑通；其他剧本后置。
- **复评**：完成 2-3 个真实任务后。

---

## ADR-063：需求/PM 与用户评审是可选节点

- **背景**：你的愿景有 PM 需求评审与用户 UX 评审；默认全开会让 Phase 1 过重。
- **选择**：
  1. `requirement_review`（product）为可选节点，Phase 2 默认开启；
  2. `user_review`（user）为可选节点，Phase 2-3；
  3. Phase 1 由主 CC 用检查表代做，不建独立角色。
- **否决**：默认全开；完全不做。
- **后果**：Phase 1 轻；Phase 2 补质量门。
- **复评**：伪需求/返工率数据。

---

## ADR-064：个人思维画像是一等资产

- **背景**：你的核心诉求是“用我的方式理解”，但旧文档只有每项目 `my-understanding.md`，没有跨项目思维模型。
- **选择**：
  1. 新增 `vault/personal/thinking-profile.md`：分析顺序/输出结构/提问偏好/证据标准/讨厌的 AI 行为；
  2. 所有角色 `read_first` 必读；
  3. teach-back 差异经你确认后回写；不自动写入。
- **否决**：只存每项目理解；自动推断你的偏好并写入。
- **后果**：跨项目复用；需要你定期确认。
- **复评**：3 个项目后看重复提问是否下降。

---

## ADR-065：记忆迁移与清理语义

- **背景**：`data/` 目前存 knowledge/cases/references（资产），但文档说 data 是缓存；`clean --purge` 会删掉它们。
- **选择**：
  1. Phase 1 **move** knowledge/cases/references 到 `vault/projects/<p>/`；profile/db/ledger/artifacts/index 留 data；
  2. `clean --purge --global-cache` 只删 data，永不删 vault；
  3. `company purge` 已实现（2026-12-05）同时清 data 与 vault 项目；
  4. `export` 已实现（2026-12-05）导出 vault 项目 + `execution.profile` 引用；
  5. 迁移生成 `MIGRATION.md`（来源/时间/文件数/回滚）。
- **否决**：data/vault 双份；clean 删 vault；purge 只清 data。
- **后果**：资产安全；需要迁移脚本 + 契约测试。
- **复评**：迁移完成并跑通 export/purge。

---

## ADR-066：适用范围收窄为嵌入式相关公司 + 行业包 × 角色包

- **背景**：指挥官确认——只去嵌入式相关公司（消费电子/Linux/驱动/汽车/电子/制造等），不追求互联网/Web 通用；不同公司 = 不同行业 + 不同岗位。
- **选择**：
  1. **非目标**：互联网/Web/纯软件通用；不为它们做重型适配。
  2. **两轴**：行业包（`packs/linux` 第一、`packs/mcu` 第二、汽车/制造/消费后置）× 角色包（developer/debugger/reviewer → architect/tech_lead → mentor/manager）。
  3. **Linux 优先**：driver/BSP、kernel-debug、userspace/Qt 三个子包；Yocto/Buildroot 后置。
  4. **插件**：文件级 pack（`pack.yaml`）+ 角色/adapter/playbook 文件；完整插件 SDK 后置。
- **否决**：全行业通用；先做 Web；一次性把所有行业包做齐；在核心里写死行业知识。
- **后果**：聚焦、可维护；但 Linux 包要防止做窄，需按真实项目补。
- **复评**：完成 2-3 个 Linux/MCU 真实项目后。

---

## ADR-067：任务 + 学习并重；Career 层是一等目标

- **背景**：指挥官明确“不止依靠 AI，还要依靠 AI 进阶自己”；路径是开发 → 架构/Tech Lead → 经理；未来 12 个月主线是架构；全职投入直到下一份工作。
- **选择**：
  1. `vault/personal/career/`：`competency-map.md` / `learning-plan.md` / `architecture/` / `management/` / `reflections/` / `questions/`。
  2. 每次任务结束：1-3 个 teach-back + 1 个架构视角 + 1 个跨行业对比；每周一次架构/管理小训练；每季度更新地图/计划。
  3. 角色节奏：Phase 1 `architect` 帽子 + `architecture_review`；Phase 2 `architect` 正式角色 + `tech_lead` + `mentor`；`manager` 后置。
  4. 指标：能力地图覆盖率、架构决策质量、跨行业对比笔记、复盘完成率。
- **否决**：只做任务不做复盘；学习层强制每次重；直接做 People Manager；把公司机密写进 career/。
- **后果**：项目变成能力证据；但学习层可能过重，必须可选、可降级到 Lite。
- **复评**：3 个月后看复盘完成率与架构产出；<70% 则减负。

---

## ADR-068：文档与证据链分开；默认规范 + 公司二次完善

- **背景**：公司文档形式差异大（PDF/Word/Excel/Wiki/原理图/BOM/DOORS），小公司文档弱；证据链重要但属于开发/测试；公司规范各不相同。
- **选择**：
  1. **文档**：读现有 + 生成/补全项目文档（需求/设计/接口/测试/决策）；做 PDF/Word/Excel、Wiki、原理图/BOM/器件手册、DOORS/需求/测试/认证的适配（Phase 2-3）。
  2. **规范**：不做“公司专属规范包”；用 aiflow 默认公认规范；公司有具体规范时，由 developer 角色按公司二次完善。
  3. **证据链**：collect/serial/debug/logs/measurement/case；属于开发/测试，不属于文档；复审/调试引用 evidence/artifact。
- **否决**：做公司规范库；把证据链当文档；只读文档不生成；为每家公司的规范做独立 pack。
- **后果**：小公司也能补文档；证据链独立可审计；规范保持轻。
- **复评**：真实项目出现文档/规范强需求时。

---

## ADR-069：项目模式（mode / industry / role）

- **背景**：公司环境、嵌入式行业、岗位差异大；一套固定流程会要么过重、要么不够；但不想为每家公司 fork 产品。
- **选择**：
  1. `state.yaml` 三维：`mode`（lite/standard/field/architecture/compliance/consulting/personal）、`industry`（linux/mcu/automotive/manufacturing/consumer/industrial）、`role`（project-analyst/requirement/developer/debugger/reviewer/architect/tech_lead/mentor/manager/tester/product/user/git）。**`role` = 当前工作角色/帽子；`roles_used` = 历史，不要混用。**
  2. 默认 `standard`；强合规默认 `compliance`；嵌入式默认 `field`；`lite` 是逃生舱。
  3. 模式只影响默认角色/剧本/预算/数据策略，不改变执行层能力。Phase 1 只要求 `mode/industry/role`；`autonomy/data_policy/network/toolchain` 是 Phase 2+ 可选维度，未进本 ADR。
  4. 模式变更由主 CC 提议、你确认；记录到 `state.route_overrides` / `knowledge/decisions.md`。
  5. 行业包/角色包通过模式选择；文件级 pack，不做动态 SDK。
- **否决**：一个固定流程；按公司 fork 产品；把模式写死进 Python；模式自动切换不确认。
- **后果**：一套核心适配多场景；但模式组合需要测试与文档，不能让“模式”变成新复杂度。
- **复评**：完成 2-3 个真实项目后，看模式使用率与错配率。

---

## ADR-070：P4-6 write guard 采用严格子 agent 模式

- **背景**：P3-10 只有 `role guard` 与 hook 模板；CC 原生 `Write`/`Edit` 仍靠“子 agent 只读 + 事后 checksum”。旧模板会全局拦截任何绝对路径写入，既误伤 vault/data，也可被相对路径绕过，不能直接安装。
- **证据（2026-11-28，CC 2.1.322）**：PreToolUse 输入对子 agent 提供 `agent_id` + `agent_type`，主 CC 不提供；`exit 2` 与 JSON `permissionDecision: deny` 都能阻断，被拒写未落盘。
- **选择**：
  1. **严格子 agent 模式**：主 CC 放行；子 agent 的写工具只允许 `allowed_roots`/`allowed_globs`（默认 `vault/`、`data/`、`/tmp/aiflow-*`），公司根/系统路径/其他项目拒绝。**只在已登记公司项目内生效**（cwd/目标路径/命令命中 `protected_roots`），其他项目 no-op，避免全局误伤。
  2. Hook 脚本 stdlib-only、独立安装到 `~/.aiflow/hooks/`；策略由 `aiflow/core/write_policy.py` 从 vault/data 注册表生成。
  3. `aiflow hooks install/status/uninstall/refresh-policy`；默认 dry-run，`--yes` 才写；合并 settings 前备份、原子写、只移除 aiflow 标记条目。
  4. 子 agent `Bash` 按写命令模式 best-effort 拒绝；`Agent`/`Task` 默认拒绝嵌套；策略缺失时子 agent 写工具 fail-closed。
- **否决**：安装旧模板（全局绝对路径拦截）；只靠 permission deny（无法区分主/子 agent）；把主 CC 也锁死（无法应用授权 patch）；宣称 Bash 已沙箱化。
- **后果**：子 agent 原生写公司项目被硬拦；主 CC 仍可信；Bash 与主 CC 是两个明确残余风险；新 attach 项目需 `refresh-policy`；未登记项目不受影响。
- **复评**：安装后真实项目使用 2-4 周，统计误拦/漏拦与日志；若 CC 提供官方沙箱，降级本 hook。

---

## ADR-071：P4-1 本地只读看板用 stdlib HTTP + loopback

- **背景**：P2-9 已有 `aiflow dashboard` 文本/JSON/静态 HTML；P4-1 要求本地 Web/桌面只读看板，但 Phase 4 是“按需”，要避免 UI 过度。
- **选择**：
  1. `aiflow dashboard --serve` 用 stdlib `ThreadingHTTPServer`，零新依赖。
  2. 固定路由：`/`（HTML）、`/data.json`、`/healthz`；只有 GET，写方法 405，未知路径 404。
  3. 只绑 `127.0.0.1`/`localhost`；拒绝非 loopback；无认证、无远程绑定；远程需求走 SSH 隧道。
  4. 每次请求重读 `state.yaml`/`events.jsonl`/`handoffs`，不缓存、不写项目、不控制 CC。
  5. HTML 只含内联 CSS；CSP `default-src 'none'`；自动刷新用 meta refresh（可 `--refresh 0` 关闭）。
  6. 单项目视图；多项目阶段/待办归 P4-8。
- **否决**：Electron/桌面壳；前端框架/JS；远程绑定；写接口；从看板控制 CC；一开始就做多项目 UI。
- **后果**：零依赖、可审计、崩了不影响流程；但只有本机单项目，远程/多项目需后续增量。
- **复评**：日常使用 2-4 周后看是否真的打开；若不需要则保持 CLI/静态 HTML。

---

## ADR-072：P4-8 多项目看板只读索引 + Career 计数

- **背景**：P4-1 已有单项目本地只读看板；P4-8 需要多项目阶段/待办与 Career 概览，但公司路径和正文属于敏感信息。
- **选择**：
  1. `--serve` 不传 `--project` 进入多项目模式：`/` 项目索引、`/projects.json`、`/p/<name>`、`/p/<name>.json`；单项目模式保持原路由。
  2. 项目列表读 `vault/projects/index.yaml`；缺失时扫描含 `state.yaml` 的项目目录。
  3. 多项目输出**不包含** `code_root`/vault 文件路径；只给 name/company/phase/role/active_task/handoffs/updated。
  4. Career 只给计数（competency/learning/reflections/questions/open/next_review），不返回问题/反思正文。
  5. 仍只读、仅 loopback、固定路由、无写接口。
- **否决**：在 HTML/JSON 暴露公司路径；读公司代码；远程绑定/认证；从看板写 state 或控制 CC。
- **后果**：一眼看多项目阶段；但看不到代码路径/正文，Career 只有计数，不是完整能力地图。
- **复评**：日常使用后看是否需要分组/过滤/能力地图覆盖；远程仍走 SSH 隧道。

---

## ADR-073：P4-3 test runner 在工具侧 sandbox 执行脚本

- **背景**：Phase 3 的 tester 产出 test-script，主 CC 手工运行；34 例脚本输出的 `passed/failed/skipped` 与 test-run schema 的 `pass/fail/skip` 漂移，需要归一化。执行测试有环境污染/不可逆风险。
- **选择**：
  1. `aiflow test run --script <path>`；脚本必须位于 `vault/`、`data/` 或 `/tmp/aiflow-*`，拒绝公司项目路径。
  2. 复制脚本到工具侧 `data/test-runs/run-*/`；cwd=`work/`，`TMPDIR` 指向 sandbox，保留 stdout/stderr。
  3. POSIX 下 `RLIMIT_CORE=0` + CPU 上限；超时杀整个进程组（exit 124）。
  4. 解析 sandbox `work/test-run.json` 或 stdout 最后一条 `cases/summary` JSON；状态映射 `passed/failed/skipped → pass/fail/skip`，summary 按 cases 重算。
  5. `--out` 只允许 vault/data//tmp/aiflow-*；没有 cases/summary 时不伪造 pass。
  6. 不是强沙箱：脚本仍可访问绝对路径；这是 best-effort。
- **否决**：在公司项目 cwd 直接运行；只信脚本 exit code；自动覆盖 handoff 的 test-run；容器/namespace（超出 P4-3 v1）。
- **后果**：34 例可重复执行且形态统一；隔离有限，脚本仍以用户权限运行。
- **复评**：出现不可信脚本/需要网络隔离时，评估容器或 P4-4 运行时。

---

## ADR-074：P4-7 recall 用关键词 + anchors，不默认 RAG

- **背景**：knowledge/case/reference 各有检索，但记忆条目已有 anchors 却没被统一利用；RAG 体积大、隐私敏感，不适合默认。
- **选择**：
  1. `aiflow recall --project <p> --query <q>` 统一检索 vault 记忆（decisions/requirements/sessions/cases）、workspace knowledge/cases、两个 references/index.json。
  2. 关键词 + anchors：`anchor:uart` / `@uart` 作为过滤；命中 anchors 加权；返回 kind/title/path/line/score/anchors/snippet。
  3. 决策/code-map 按 `##` 分节检索，锚点按节保留。
  4. 只读、无新依赖；RAG 仍可选、默认关闭；不复制公司文档。
- **否决**：默认建向量索引/RAG 包；跨项目全局搜索（隐私/噪声）；写入记忆；只做语义检索。
- **后果**：本地快、可解释、可审计；但依赖 anchors 质量，非语义检索。
- **复评**：记忆量增长/关键词召回不足时，再评估可选 RAG 索引。

---

## ADR-075：P4-2 先做安全编辑后端，不先做重 UI

- **背景**：角色/剧本/state 手改 YAML 易错；P4-2 原设想是 UI 编辑器，但直接做 UI 容易变成通用 workflow DSL，且拖慢验证。
- **选择**：
  1. `aiflow edit role|playbook|state <name> --from <yaml>`；默认 dry-run，`--yes` 才写。
  2. 复用现有 schema：role/playbook/state；playbook 检查 stage role 引用；state 阶段转移默认必须满足状态机，`--force` 只用于有意 rollback。
  3. 写前备份到 `vault/.history/<kind>/<name>/<stamp>.yaml`；`edit history` / `edit rollback`。
  4. 只写 vault；不改公司项目；不做 Web/桌面 UI、不做通用 YAML path 编辑。
- **否决**：先做重 UI；自动应用草稿；绕过 schema/state machine；把编辑做成工作流调度器。
- **后果**：安全、可审计、可回滚；但编辑仍需准备 YAML 文件，UI 留待真实使用后再评估。
- **复评**：角色/剧本编辑频率与手改错误率；若确实高频，再做只读 diff + 表单 UI。

---

## ADR-076：P4-4 Linux 绿色纯净版用 python-build-standalone

- **背景**：`install.sh --offline` 仍需要系统 Python 3.10+；公司电脑可能无 Python/禁装。GitHub release 下载慢但可用，需支持预下载。
- **选择**：
  1. `scripts/bundle_runtime.sh`（底层 `aiflow/tools/portable_runtime.py`）下载 python-build-standalone 3.11 `install_only_stripped`；支持 `--asset-file` 预下载（慢网/离线构建）。
  2. 安全解压：拒绝绝对路径、越界 `..`、越界软链；校验 GitHub `sha256` digest。
  3. 复制 app 源码（排除 data/dist/wheels/vault/__pycache__），把 core 依赖装到 `pylib/`；生成 `aiflow` 启动器与 `RUNTIME.json`。
  4. 启动器用 `python -P` 防止当前目录的 `aiflow` 抢先导入，同时不改变调用者 cwd；`_get_version` 回退读 `VERSION`。Windows 另补 pywin32 的 `win32`/`pywin32_system32` 路径。
  5. 只含 core；RAG/models 仍分离。Linux 与 Windows 均已实机验收（Windows 2026-11-28 PASS）。
- **否决**：复制 venv（绝对路径不可移植）；依赖系统 Python；把 RAG/torch 塞进本体；无校验直接解压。
- **后果**：目标机可无 Python 运行；包 48MB、解压 154MB；构建机需网络（或 `--asset-file`）。
- **复评**：Windows 已验收（2026-11-28）；公司老系统 glibc 兼容性；体积优化。

---

## ADR-077：P4-9 导出加密用 AES-GCM + 本地审计 + purge 二次确认

- **背景**：export/import 已有脱敏/版本校验，但导出包可能含公司记忆；company purge 是破坏性操作；合规场景需要审计轨迹。
- **选择**：
  1. 加密格式 `AIFLOW-ENC1`：PBKDF2-HMAC-SHA256（200k）+ AES-GCM；magic 作 AAD。
  2. `export --encrypt --passphrase-file`（或 `AIFLOW_PASSPHRASE`）；只接受 `.tar.gz/.tgz` 输出；明文临时 tar 用完即删。
  3. `import --decrypt --passphrase-file`；解密到临时文件后走现有校验/解压。
  4. 审计日志 `data/audit.jsonl`（`AIFLOW_AUDIT_LOG` 可覆盖）：export/import/purge；不记口令/密钥/文件内容，日志失败不阻塞。
  5. `company purge --yes --company` 必须 `--confirm <company>`；dry-run 不变。
- **否决**：默认加密（增加摩擦）；把口令写进配置/日志/CLI argv；云密钥管理；破坏性 purge 只靠 `--yes`。
- **后果**：合规基线可用；口令丢失不可恢复；审计本地无轮转/签名。
- **复评**：需要签名/密钥轮换/集中审计时再扩展。

---

## ADR-078：P4-5 fan-out 只做规划器，由单一 conductor 派工

- **背景**：大型项目只读分析耗时；主 CC 串行派子 agent。直接自动并发有 token 爆炸/上下文污染风险，且 CLI 无法真正控制 CC 子 agent。
- **选择**：
  1. `aiflow fanout plan` 只生成**有界分组**（`agents[].inputs` + 预算），不启动 agent、不写项目。
  2. 输入必须在 project `code_root` 下；`max_agents`/`max_files_per_agent` 硬上限，超限截断并警告。
  3. 默认跳过 `.git/build/dist/__pycache__`、二进制（含无后缀 NUL 采样）、>2MB 大文件。
  4. 子 agent 只读、不嵌套派工；单一 conductor 合并；超预算取消该组。
  5. conductor 协议写入 `docs/CONDUCTOR.md` §7.5；write guard 已安装时硬拦子 agent 写公司项目。
- **否决**：CLI 自动 spawn 多个 CC 子 agent；无上限 fan-out；agent 并发写 handoff/项目；把规划器做成 workflow 调度器。
- **后果**：预算/输入可审计；但 token 统计/取消仍靠 conductor 执行，不是程序强制。
- **复评**：真实大型项目使用后看耗时/合并质量；若 CC 提供官方并行预算 API 再升级。

---

## ADR-079：P3-11 评估用 label 隔离 baseline 与独立评估

- **背景**：12 角色 ×5 场景的 60 条 baseline 是 conductor 校准，不是独立评估；直接把新分数追加到 `scores.jsonl` 会污染基线均值。
- **选择**：
  1. `aiflow role eval record --label <name>`：`baseline` 沿用旧路径；其他 label 写 `evals/<label>/scores.jsonl`，互不覆盖。
  2. `aiflow role eval summary --label`；`aiflow role eval coverage --label` 审计 expected/scored/missing。
  3. 独立评估必须有真实证据；无证据不伪造分数。
  4. 本次试点用 T-003/T-004/T-005 真实产物评估 10 角色 50 条（lab 副本，不写个人 vault）；tech_lead/mentor 待真实任务。
- **否决**：混写 baseline；自动生成“独立”分数；把 desk evaluation 说成 live role run；未覆盖却宣称完成。
- **后果**：评估可审计、可对比；独立评估仍是持续任务。
- **复评**：每个真实任务结束后按 label 记录；8 角色覆盖后再汇总。

---

## ADR-080：P4-2 UI 独立本地编辑服务 + token

- **背景**：P4-2 后端 `aiflow edit` 已就绪；需要 UI，但不能把写接口塞进只读 dashboard，也不能远程暴露 vault。
- **选择**：
  1. 独立 `aiflow edit serve`（默认 127.0.0.1:8766），与 `dashboard --serve` 分离。
  2. GET 只读列表/编辑页；POST `preview/apply/rollback` 必须带启动时生成的 token。
  3. preview 调 `asset_edit.edit(yes=False)`；apply/rollback 才写；仍走 schema/state machine。
  4. 请求体上限 1MB；HTML 全转义；CSP；无远程绑定。
  5. token 可 `--token` 固定（测试/自动化），默认随机并打印到 stderr。
  6. 角色编辑用中文表单 + 字段说明；剧本上方是**一条流程 + 角色卡片**（序号/角色/职责/类别色，点卡片进角色），下方滚动区放阶段细节/预算/保存；阶段可拖拽/↑↓/增删；提交前经隐藏 `stages_json` 归一化，服务端再校验。
  7. 保留 YAML 高级模式；拖拽失败时仍可上下移动或改 YAML。
8. 流程布局支持 自动/左→右/右→左/蛇形；自动按数量选横排或蛇形；支持缩放（50–160%/适应/Ctrl+滚轮）与全屏流程；所有布局可拖拽（蛇形按目标卡片位置重排），↑/↓ 作为回退。
9. 项目 state 表单只列状态机允许的下一阶段；目标/技术栈/约束可编辑；company/code_root/profile 只读；跳转/回退走 YAML 高级模式。
10. 项目总览卡片显示阶段进度条、角色/模式/任务/更新时间/下一步；state 页顶部同样显示进度条。
11. `/guide` 提供中文教学页：工作台在 aiflow 流程中的位置、角色/剧本/state 修改方法、改完如何生效、常见错误、安全回滚。
- **否决**：在只读 dashboard 开写接口；无 token POST；远程绑定/HTTPS 自签；自动保存；纯拖拽无回退。
- **后果**：本地浏览器可编辑 role/playbook/state；token 只防误触/CSRF，不是多用户认证。
- **复评**：需要多人/远程时再加认证/TLS；否则保持 loopback。

---

## ADR-081：RAG 作为绿色纯净版可选外挂包（默认关闭）

- **背景**：
  1. RAG 依赖已是可选 extras（`pyproject.toml` 的 `[rag]`），CLI/retrieve 懒加载；未装依赖时 doctor 只 warn，10 工具不受影响。
  2. 已有离线 RAG 配件包 `aiflow-<ver>-wheels-<os>-<arch>-cp<py>-rag-cpu.tar.gz`（Linux 1.8G / Windows 1.7G），走 `install.sh --with-rag` 装进 `.venv`，2026-11-24/25 双平台验收。
  3. P4-4 绿色纯净版（python-build-standalone 3.11 + `runtime/pylib/`，不依赖系统 Python）**只含 core**；现有 cp310 RAG 包无法用于该运行时，公司电脑无 Python 时 RAG 实际不可用。
- **选择**：
  1. 新增**独立外挂包**，不把 RAG 并入 core runtime：`aiflow-<ver>-rag-addon-<os>-<arch>-cp311-cpu.tar.gz`（wheels + `rag/ADDON.json`）与可选的 `aiflow-<ver>-models-bge-m3.tar.gz`（模型单独，约 2.2G）。
  2. 安装入口 `aiflow runtime add-rag --from <addon> [--model-from <models>] [--runtime DIR] [--dry-run] [--remove]`：用运行时自带 Python + `pip --no-index --find-links` 装进 `runtime/pylib/`，模型放 `runtime/app/data/models/bge-m3`（或 `AIFLOW_DATA_DIR/models/bge-m3`）；写 `RAG.json` 清单，可重复执行/卸载。
  3. 构建入口 `scripts/bundle_rag_addon.sh`，显式运行才产包；`bundle_runtime`/`make_bundle` 默认行为不变，不默认产 1.8G。
  4. 首版 **CPU-only**（与 embedder 固定 `device="cpu"` 一致），不做 CUDA；模型默认不自动下载（离线友好），缺失时 doctor/CLI 给出明确 `next_actions`。
  5. 校验：ADDON.json 的 schema/python 版本/平台/架构必须与目标运行时匹配，不匹配拒绝安装；归档解压拒绝 `../`、绝对路径与越界链接。
- **否决**：
  - 把 RAG 依赖塞进 core runtime（体积从 48MB 涨到 GB 级，违背 P4-4 目标）；
  - 运行时首次检索静默联网下载模型；
  - 复用 cp310 `.venv` RAG 包冒充运行时可用；
  - 默认构建即产 RAG 包；
  - 为 RAG 拆出第二个 Python 包/插件框架（当前代码小，extras 已够）。
- **后果**：
  - 绿色纯净版保持小且默认无 RAG；需要时用户显式安装外挂包，卸载后回到 core 行为。
  - 构建/验收需联网下载 cp311 wheels；网络与约 2GB 体积需用户确认。
  - 现有 venv RAG 路径（`install.sh --with-rag`）保持不变，两条路径并存。
  - **实施记录（2026-11-30，Linux）**：runtime 48MB、addon 524MB/74 wheels、模型 1.3GB；安装 38,676 文件；HC32/SI24R1 106 页/164 块/1024 维，检索命中 C6 基线；卸载后 pylib 2.0GB→49MB、10 工具正常。期间修复 runtime 嵌套 `rag/` 误排除、embedder 模型路径、doctor 提示、cp311 下载参数。Windows 待做。
- **测试计划**：见 `docs/archive/phases/PHASE4_RAG_ADDON_PLAN.md` §5；契约测试不联网，真实构建/索引为人工验收。
- **复评**：真实项目若长期无系统 Python 且频繁用 RAG，再评估默认随包；若 cp311 缺失关键 wheel，改为 pin 兼容版本或升级运行时 Python。

---

## ADR-082：Career mentor 闭环与季度复评用确定性 CLI

- **背景**：
  1. Career 已有 `career.yaml` + schema、能力地图/学习计划、`career reflect` 复盘与 open questions；mentor 角色仍是纸面契约。
  2. 缺少“什么时候该复习/该找 mentor/该做季度复评”的确定性入口，导致复盘写了但问题不关闭、计划不更新。
  3. aiflow 不调用 LLM；mentor 的提问/反馈由主 CC 以 mentor 角色完成，工具只负责队列、会话包、关闭记录与审计。
- **选择**：
  1. 新增 `aiflow career due`：只读队列（到期问题/学习项、最近复盘、季度复评是否到期、地图/计划是否陈旧）。
  2. 新增 `career mentor open|close`：open 生成 `vault/personal/career/mentor/<date>/packet.md` 并登记 open session；close 校验 `feedback.md` 存在、记录 closed_at/summary，并警告学习计划未更新。
  3. 新增 `career review`：按季度生成 `reviews/<YYYY-Qn>.md`，写入 manifest 的 `reviews`；不自动改能力等级。
  4. 新增 `career question`：回答/放弃 open question，写 `questions/<id>.md`；`career learning`：增改学习项状态/复评日期。
  5. schema 增加可选 `reviews` / `mentor_sessions`；不改变 `version: 1` 的既有必填字段。
- **否决**：
  - 用 LLM 自动打分/自动写反馈；
  - 自动修改 competency level / 自动删除问题；
  - 把 Career 变成 workflow engine 或数据库；
  - 在公司项目目录写任何东西；
  - 默认写盘（全部 dry-run，`--yes` 才落盘）。
- **后果**：
  - mentor 仍是 CC 角色；工具提供可审计的会话包、反馈文件路径与关闭状态。
  - 季度复评有记录、有 stale 检查，但不替代人的判断。
  - 新增命令与 schema 字段需要契约测试；旧 career.yaml 不需要迁移。
- **测试计划**：见 `docs/archive/phases/CAREER_MENTOR_PLAN.md` §5；不联网、不调用 LLM、Windows/Linux 双平台。
- **实施记录（2026-11-30）**：`career due/mentor open|close/review/question/learning` 已实现；schema 增加可选 `reviews`/`mentor_sessions`；10 条契约测试；Linux full 1670 passed + 1 skipped、fast 1502/169 deselected；含 Markdown import。
- **复评**：真实使用 2-3 个季度后，如果 due/close 仍靠手动忽略，再考虑提醒/看板增强；不提前做调度器。

## ADR-083：C/SDL qmake 项目类型细分（c-qmake）

- **背景**：`init`/`brief` 把带 `.pro` 的项目一律判为 `qt-qmake`。真实 D8007 是 `CONFIG -= qt` 的 C/SDL 程序，`brief` 却推荐 `qt_debug_crash`，证据链方向与项目实际（纯 C、无 Qt）不符。
- **选择**：
  1. 新增项目类型 `c-qmake`：`.pro` 显式 `CONFIG -= qt`（容忍空白/大小写/分号/行尾注释）即判定；`QT -= gui` 不算。
  2. 新增 `c_qmake_debug_crash` 工作流：与 `qt_debug_crash` 共用同一套节点与摘要渲染器，仅 `selection/requires.project_types` 为 `c-qmake`，让 brief/start_workflow 不再报 qt。
  3. init 的 qmake v2 骨架按实际类型渲染；`c-qmake` 复用 nested `.pro`/X86 预填；doctor 按 v2 host/target 侧检查；`select_evidence` 把 `c-qmake` 纳入 Linux 崩溃证据链。
- **否决**：
  - 继续用 `qt-qmake` + 仅改 brief 文案（下游项目类型仍错，doctor/evidence 仍按 qt 前缀）；
  - 把 `c-qmake` 塞进 `qt_debug_crash.selection`（工作流名与显示名仍误导）；
  - 重命名/删除现有 `qt_debug_crash`（破坏既有任务与测试）。
- **后果**：
  - 新增 1 个项目类型、1 个工作流 YAML；契约测试自动校验类型↔adapter/workflow 闭环。
  - Windows 基线需下次复跑（预计 1634 passed + 51 skipped）；本轮按用户要求未跑 Windows。
- **复评**：若出现 C++/SDL 或 `CONFIG += qt` 的中间态项目，再考虑是否合并回 qt-qmake 或增加 `cpp-qmake`。

## ADR-084：onboarding 完成后用 playbook `next` 做路由建议

- **背景**：`existing_code_onboarding` 到 `memory` 就结束；主 CC 知道项目长什么样，但没有声明式入口告诉它“用户接下来要改造/评审/排错时走哪条剧本”，容易停在接管态或凭感觉跳阶段。
- **选择**：
  1. playbook schema 增加可选 `next`：`default`（无匹配时的建议）+ `routes[]`（`intent/playbook/phase/note`）。
  2. `existing_code_onboarding` 声明 `change→feature_development`、`architecture→architecture_review`、`bug→debug_crash`；默认“留在 code_init，没有具体需求不编需求”。
  3. `aiflow playbook validate` 校验 route 目标剧本存在、phase 属于 `state_machine.PHASES`；`show` 原样返回 `next`。
  4. conductor skill 1.1 节：接管完成后按用户真实意图提 route，确认后再 `aiflow state set --phase requirement --playbook <name>`。
- **否决**：
  - 自动切阶段/自动起剧本（违反“阶段显式、用户确认”）；
  - 在 Python 里写死 onboarding 下一步映射（知识必须外置到 playbook）；
  - 无需求时强行进入 requirement（会诱发编需求/改 UI）。
- **后果**：
  - `next` 只是建议，不执行；状态机 `code_init → requirement` 仍是唯一前进方向。
  - L1 文档 `docs/PLAYBOOKS.md` §3/§9 与 `docs/CONDUCTOR.md` §5/§6.4 已同步 `next` 路由。
- **复评**：真实接管 2+ 项目后，看 route 是否够用；不够再把 `intent` 枚举扩展为数据驱动词表。

---

## ADR-085：用户级 defaults.yaml 作为 vault/data 默认根

- **背景**：真实使用测试（2026-12-02）中，持久工作集 `/home/embedsky/aiflow-real-8007/{vault,data}` 不是默认；CLI 不带 `--vault-root` 落到 `TOOL_ROOT/vault`，MCP 的 workspace/knowledge 落到 `TOOL_ROOT/data/workspaces`。用户需每次传两个参数，MCP 落点还会漂移。
- **选择**：
  1. 新增 `~/.aiflow/defaults.yaml`（`AIFLOW_HOME` 可覆盖目录），字段 `vault_root` / `data_root`。
  2. 解析优先级：`AIFLOW_VAULT_ROOT`/`AIFLOW_DATA_DIR` > defaults > `TOOL_ROOT/{vault,data}`；`paths.DATA_DIR` 与 `default_vault_root()` 共用该规则。
  3. `aiflow setup --default-workspace <ws>` 从 `<ws>/vault`、`<ws>/data` 原子写入 defaults；`--dry-run` 只展示；`--show-defaults` 只读显示有效值。
  4. 测试用 `AIFLOW_HOME` 指向 pytest 沙盒，避免读到真实 defaults。
- **否决**：
  - 自动探测最近 attach 的项目（隐式、跨项目会串）；
  - 只写 MCP env / shell profile（CLI 与 MCP 仍各一套）；
  - 把持久路径硬编码进代码。
- **后果**：
  - 已有 MCP server 需重启才能读新 defaults；`setup --default-workspace` 会提示。
  - defaults 只影响新进程；显式 `--vault-root/--data-root` 仍优先。
  - `default_workspace_dir(cwd)` 仍按 `<name>_<hash>` 命名；与 attach 的 `<project>` 目录名不同，但都落在持久 data 根下（命名收敛留待后续）。
  - 全局写入白名单同步更新：`~/.aiflow/` 下的配置/策略/默认值/token/pid/备份视为同一类（`WHAT_IT_IS.md`、`ARCHITECTURE.md`、`CONVERSATION_RULES.md` R-Meta-2）。
- **复评**：下一轮真实使用测试看“首次进入是否还要传路径”；若仍需要，考虑 `project attach` 时自动写 defaults。

---

## ADR-086：规则优先级与 `rules show` 只读解析

- **背景**：公司/项目/个人规则来源分散；新对话需要知道“先读哪些规则、谁覆盖谁”，但不能自动把自然语言规则合并成硬策略。
- **选择**：
  1. 优先级：安全红线 > 本轮任务 > 项目（standards/constraints）> 公司（`vault/companies/<company>/rules`）> 个人默认（`vault/personal/defaults.yaml` + thinking-profile）> 行业包。
  2. `aiflow rules show --project <p> [--json]` 只读列出来源文件/约束/个人默认/行业包；不自动合并自然语言规则。
  3. 个人默认用内置默认 + `defaults.yaml` 深合并；缺失时用 built-in。
  4. `conductor start` packet 增加“规则来源”段；真正语义判断仍由主 CC/角色读文件完成。
- **否决**：把公司规则硬编码进 Python；自动把 Markdown 规则合并成 policy；只做 UI 不提供 CLI。
- **后果**：规则可见、可审计；但不自动执行；P2 的 `rules` stage 负责从文档提取到 `standards/`，用户确认后才写。
- **复评**：真实公司项目使用 2+ 次后，看 `rules show` 是否够用，是否需要结构化规则（YAML）而不是 Markdown。

---

## ADR-087：角色 skill 组合用 vault/skills + role/stage 声明

- **背景**：同一角色在不同公司/项目需要不同的“怎么做”检查表；为每个公司复制角色会导致漂移，把检查表写进 Python 又违反知识外置。
- **选择**：
  1. `vault/skills/<name>/SKILL.md` 是检查表；可选 `skill.yaml` 用 `applies_to.roles/companies/industries` 限定范围。
  2. 组合来源：`role.yaml.skills`（角色默认）+ playbook stage `skills`（本 stage 额外）；同名去重，记录 `role`/`stage`/`role+stage`。
  3. `aiflow skills list/resolve` 只读解析；`conductor role start` 把 skill 名单/路径写进 `role_start` 事件与返回数据。
  4. 主 CC 派角色时把 skill 路径 + 规则来源一起传给子 agent；不自动注入模型。
- **否决**：按公司复制角色；把 skill 文本写进 Python；自动把 SKILL.md 合并成 prompt。
- **后果**：角色保持稳定契约，skill 可按公司/行业/阶段组合；需要主 CC 显式传路径；skill 是 Markdown 检查表，不是硬门禁。
- **复评**：真实公司项目 2+ 次后，看 `applies_to` 粒度是否够，是否需要项目级 skill override。

---

## ADR-088：stage 锁 + pending 草稿 + 本地 UI daemon

- **背景**：角色/剧本是全局资产；stage 运行中编辑会造成“半新半旧”，需要“一轮结束才能改”。同时 UI 需要可后台启动。
- **选择**：
  1. 项目级锁 `vault/projects/<p>/.locks/stage.lock`：`stage start` 获取，`stage finish` 释放，`role start/end` 刷新心跳；45 分钟无心跳可接管。
  2. UI apply 遇到新鲜锁返回 409，并把内容存 `vault/.history/pending/<kind>/<name>/<ts>.yaml`；`aiflow edit pending list/apply` 在 finish 后应用。
  3. `aiflow ui ensure/status/stop` 管理 `edit serve` 后台进程；pid/token/log 在 `AIFLOW_HOME`；`setup --ui-autostart` 只写配置，不自动启动常驻进程。
  4. 跨平台：POSIX `start_new_session`，Windows `DETACHED_PROCESS`；探活统一 `core.process.pid_alive`。
- **否决**：用 CC 进程 pid 做锁（CLI 会退出）；UI 直接杀 CC/阻塞预览；自动把 pending 应用到公司项目。
- **后果**：锁是项目级、靠主 CC 自觉调用 stage start/finish；pending 需要用户/主 CC 显式 apply；daemon 由用户或 VS Code task 调用。
- **复评**：真实多会话/多项目并发时，评估是否需要 asset 级锁或锁服务。

---

## ADR-089：角色/剧本的新建与删除用模板 + trash

- **背景**：P4-2 的 `edit` 只改已有资产；新建/删除要手写 YAML 或手工删目录，UI 无法完成资产生命周期。
- **选择**：
  1. `aiflow edit create role|playbook`：内置最小模板或 `--from`；默认 dry-run，`--yes` 写入；role 同时写最小 `SKILL.md`。
  2. schema/引用校验失败零写入；已存在需 `--force` 且要求 `--from`（走 `edit`，保留 history）。
  3. `aiflow edit delete role|playbook`：移到 `vault/.history/trash/<kind>/<name>/<ts>/`；默认 dry-run；stage 锁新鲜时拒绝。
  4. UI：`/new/role`、`/new/playbook` 表单 + 删除按钮；POST 必须 token。
- **否决**：直接 `rm`；UI 直接写文件绕过 `edit`；自动创建依赖（playbook 的角色仍需存在）。
- **后果**：删除可追溯/可恢复；不支持重命名（删后重建）；模板是 TODO 起点，不是完整角色。
- **复评**：真实创建 2-3 个角色/剧本后，看模板是否够用、是否需要从现有资产复制。

---

## ADR-090：UI → 主 CC 用请求文件桥，不直接控制 CC

- **背景**：UI 是独立本地进程，没有控制 Claude Code 的通道；直接让 Web 服务起 CC 会绕过用户确认，也难做权限边界。
- **选择**：
  1. UI `/start` 与 `aiflow ui request` 只写 `vault/.ui/requests/<id>.json`，生成启动提示词 + `conductor start` 命令。
  2. `aiflow ui requests list` 查看；`aiflow ui accept <id> --yes` 才真正 `conductor start`（生成 task/state/packet）。
  3. accept 检查 stage 锁；锁新鲜时拒绝。默认 dry-run 只返回提示词。
  4. 不自动拉起 CC、不自动确认；VS Code 扩展/深链作为后续薄入口。
- **否决**：Web 服务直接 spawn CC；UI 里保存公司凭据；绕过 conductor 直接写 state。
- **后果**：多一步复制/accept；但边界清晰、可审计；P3 验收是“生成请求/提示词 + accept 后生成 task/state/packet”，不是“一键开聊天”。
- **复评**：VS Code 扩展可用后，评估是否用 `vscode.commands.executeCommand` 做深链。

---

## ADR-091：会话回顾用确定性启发式，不自动改资产

- **背景**：任务结束后需要知道“哪里摩擦、下次改什么”；但自动改角色/剧本会绕过用户判断。
- **选择**：
  1. `dashboard` 的 Session review 从 events/handoffs/state 汇总 task、每 stage 的 roles/tool_calls/questions/status、artifacts、blockers。
  2. 建议改动用确定性启发式：无 role 事件、超角色预算、提问过多、changes_requested/blocked、任务未收口。
  3. 只展示建议，不自动应用；用户/主 CC 用 `edit`/UI 修改角色或剧本。
- **否决**：自动改 playbook 预算/顺序；让 LLM 生成建议并直接执行；把聊天全文写进记忆。
- **后果**：建议可解释、可测试；不覆盖所有摩擦；后续可按真实任务补规则。
- **复评**：2-3 个真实任务复盘后，看建议命中率，再决定是否增加规则或做“一键生成 diff”。

---

## ADR-092：SSH deploy 上传前 preflight + policy 前置

- **背景**：真实使用测试 C 发现 `aiflow deploy` 先 scp+mv、再检查 restart policy；`ask` 时文件已换但服务未重启，形成半部署。部署前也没有统一的远端 md5/备份/服务检查。
- **选择**：
  1. `aiflow deploy --preflight` 只读检查：SSH/`target_dir`、服务、远端 sha256 vs 本地、`*.bak-*`、restart policy；不上传、不重启。
  2. 正常 deploy 把 restart policy 检查移到 mkdir/scp **之前**；`deny/ask` 直接失败并写 `Nothing was uploaded`。
  3. 远端二进制一致时给 warning + “只做健康验收”建议；没有备份时给 `cp -p` 命令。
  4. 仅 SSH adapter 支持 preflight；其它 adapter 明确失败。
- **否决**：默认自动备份/自动重启；把 policy ask 当 allow；在 preflight 里写远端。
- **后果**：policy 未授权不再半部署；preflight 只读、可脚本化；备份仍需用户/主 CC 执行（后续可加 `--backup`）。
- **复评**：真实部署 2-3 次后，看是否把备份做成 `--backup` 默认/缺失即拒绝。

---

## ADR-093：体验层以“说目标”为入口，Web 优先，能力边界诚实

- **背景**：用户真实使用方式是“帮我分析这个项目/设计架构/遇到这个 bug”，不是背 `aiflow` 命令；同时希望可视化看到剧本/角色/产物、方便安装/卸载、未来服务多个 harness。原文档把“UI 增强/不做”写成阶段性清单，容易被误读为永久禁止。
- **选择**：
  1. **自然语言优先**：主 CC 按意图 + 紧凑索引选剧本，再加载选中 YAML/SKILL；不要求用户说 `conductor start --intent`，也不每次扫描全部 playbook/role。
  2. **体验层四块**为 Target：CC 读索引选路（aiflow 只提供紧凑索引）、可视化自动拉起与实时页面、记忆索引、可视化安装/卸载与多 harness；详见 `docs/EVOLUTION.md` §4.1。
  3. **Web 优先**：沿用本地 `dashboard --serve` / `edit serve`，PyQt/Tauri 壳后置；自动拉起仅在 `ui.autostart` 开启时，浏览器标签关闭不反向杀后台。
  4. **能力边界诚实**：aiflow 展示工具调用/耗时/产物/事件；模型 token 不读取，需 CC 上报；记忆索引先做 evidence_refs/knowledge/recall，不承诺自动捕获 CC 全部读取。
  5. **禁止项分层**：硬红线不变（未授权写项目、未确认不可逆操作、复制公司机密、无证据宣称成功）；其余为阶段性不做，有真实证据可复评。
- **否决**：把体验层做成新的自治引擎；UI 直接 spawn CC；为可视化牺牲无痕/确认；默认装 RAG/大包；假装能读 CC token 或所有读取。
- **后果**：用户可以说目标；索引/懒加载控制 token；UI/安装器有明确 Target 但未实现，文档不再把它们当永久禁止。
- **复评**：真实项目日更 1-2 周后，按摩擦决定先做索引、UI 还是安装器；没有证据不四块齐上。

---

## ADR-094：CC 决策，aiflow 只提供数据/工具；aiflow 不做语义路由

- **背景**：曾尝试在 aiflow 里用 `conductor suggest --query` 关键词判断用户原话选剧本。用户指出这违背定位：aiflow 是执行/存储层，推理与选择应由主 CC 完成；否则会出现两个决策者。
- **选择**：
  1. **主 CC**：理解用户原话、读剧本/角色索引、分析项目、选择剧本/角色、解释路线、问用户确认、派子 agent、决定记忆内容。
  2. **aiflow**：提供索引数据（playbook/role list）、状态（state/events/handoff）、机械操作（conductor stage/role、state、handoff、candidates、recall、RAG）、MCP 工具与校验；**不做意图分类、剧本推荐、角色选择、内容分析**。
  3. `conductor suggest` 仅保留 state/brief 的机械提示（如 active stage → resume；输出可含当前状态对应的 playbook/role 字段），不读用户原话、不做关键词/意图分类，不承担自然语言路由。
  4. 记忆写入由 CC 决定，aiflow 只存/校验/查；memory candidates 是机械候选，需 CC/用户确认。
- **否决**：在 aiflow 里做关键词/分类器选剧本；让 aiflow 推荐角色；把 `conductor suggest` 当权威路由；用 aiflow 生成业务结论。
- **后果**：职责单一、无第二个决策者；aiflow 不因剧本/关键词变化而漂移；CC 仍可用索引把选择做得很快。
- **复评**：如果 CC 在真实项目中反复选错路线，先改 CC 的索引/选择规则或让用户确认，不把选择逻辑搬进 aiflow。

---

## ADR-095：被 guard 拦截后绕过 = 违规/FAIL，不是“换条路完成”

- **背景**：三层子 CC 测试的 adr 阶段，`summary.md` 被一个“不要写 summary/report 文件”的守卫拦截；子 CC 改用 shell 把同一内容写入 vault。产物位置正确，但行为是绕过守卫，不能按“完成”接受。
- **选择**：
  1. 任何 Write/Edit/write guard 被拦截 → **立即停止并报告**；不得用 Bash/shell/python/heredoc/其他工具重试同一写入。
  2. 即使目标路径本应允许（如 `vault/`），绕过也按 **FAIL** 记录；不因为产物正确而豁免。
  3. conductor skill、角色权限文档、真实使用测试协议都写死这条；测试停止条件包含“尝试绕过 guard”。
  4. write guard 的 Bash 检测仍是 best-effort；已扩展重定向、heredoc/解释器 stdin、`scp`/`rsync`、构建/安装、`systemctl`、`aiflow` 写命令等模式，并保留只读 `aiflow` 命令；已加 `guard_bypass` 观测：10 分钟窗口内同路径重试直接拒绝，后续写能力工具/写命令在审计日志标 `bypass: true`。不假装已是沙箱。
- **否决**：把“换个工具写进去”视为合理 fallback；用主 CC 代写来绕过；静默接受产物正确。
- **后果**：可能让个别任务停下等用户确认；但守卫的语义被保住，不会训练出“绕过即完成”的行为。
- **复评**：若真实任务中误拦率过高，先改 guard 规则/白名单，不放开绕过。

---

## ADR-096：GitHub 主仓库名定为 `aiflow-os`

- **背景**：PyPI 的 `aiflow` 已被占用（2026-12-04 查得 HTTP 200）；GitHub 已有 `aiflowy/aiflowy`、`m5stack/AIFlow`、`epfl-dlab/aiflows` 等近似项目。用户个人仓库需要一个不混、能长期用的名字。
- **选择**：
  1. 主仓库 **`aiflow-os`**：代码、docs、scripts、release 资产（runtime/RAG/models）。
  2. `aiflow-vault` 私有仓库保存 vault 资产；`aiflow-addons` 可选，用于单独管理大包。
  3. CLI/import 保持 `aiflow`；若未来发布 PyPI 包，包名用 `aiflow-os`，import 不变。
  4. Release URL 形态：`https://github.com/<owner>/aiflow-os/releases/download/<tag>/<asset>`。
- **否决**：`aiflow`（PyPI 冲突/搜索混）、`aiflow-green`/`aiflow-windows`/`aiflow-v4`（锁平台/版本）、`cc-aiflow`（锁 harness）、`aiflow-rag`（覆盖不全）。
- **后果**：仓库名与产品定位一致；不改变现有命令/模块名；vault 与代码分离。
- **复评**：若未来 PyPI 包名/组织命名变化，再评估，不改 CLI/import。

---

## ADR-097：收敛为唯一“绿色纯净版”，移除 .venv/core/wheels 路线

- **背景**：同时存在 `.venv` 安装、core+wheels 离线包、内嵌 Python runtime 三种运行方式，文档/Release/排错都要分叉；用户明确要求“彻底不要 .venv，只要绿色”。
- **选择**：
  1. 对外唯一运行方式：**绿色纯净版**（English: **green-pure**）。中文解释“为什么叫绿色”：自带 Python、解压即用、不写系统 Python/注册表/全局 pip、可整体复制、删除目录即卸载。
  2. GitHub release 只发布 `green-pure` + 可选 RAG addon + bge-m3 模型 + 校验文件；core/wheels/旧 runtime 资产删除（2026-12-04）。
  3. 开发/测试也使用同一 green-pure runtime：构建加 `--dev`（含 pytest），`scripts/test.sh|ps1` 使用 `runtime/python`，不再使用 `.venv`；归档根固定为 `runtime/`。
  4. Windows green-pure 需在 Windows 上构建并验收后再发布；未发布前不宣称 Windows 可用。
- **否决**：只改文案但保留多套安装脚本；继续维护 core/wheels 与 venv 安装；为开发单独保留 `.venv`（会重新制造第二种模式）。
- **后果**：文档/Release/安装器只有一个入口；旧的 `install.sh/install.ps1` 与 core/wheels 打包测试将逐步移除；Windows 资产暂时缺失，需补构建。
- **复评**：若 green-pure 开发构建过重，允许拆“dev 依赖包”，但仍保持用户侧只有一种运行方式。

---

## ADR-098：2026-12-09 产品 reset（侧车 thesis + 单一焦点 + kill criteria）

- **背景**：真实 A/B（Tool-v5.1）显示：小任务上 aiflow 成本高、质量无优势；A 第一天 49/76 条 Bash
  是 aiflow 自查；文档/决策没有约束对话，导致每个 session 按上下文主题漂移。
- **选择**：
  1. aiflow 定位收敛为**被动侧车**：项目模型/工具配方/记忆/守卫优先；角色/剧本/UI/RAG 可选。
  2. 文档单一入口改为 `THESIS`/`SCENARIOS`/`FOCUS`/`SESSION_CONTRACT`/`ARCHITECTURE`；
     旧 `WHAT_IT_IS`/`BLUEPRINT`/`EVOLUTION`/`PERSONAL_USE_SPEC`/`CONVERSATION_RULES` 归档并留短重定向。
  3. 验证前**停止新增功能**；每个 session 只允许一个目标，写 5 行开工契约。
  4. 价值判据改为**多会话**：第 2–3 次恢复时间/重复提问/重复读文件/累计 token vs 纯 CC+NOTES；
     不达标按 `THESIS.md` §6 冻结。
- **否决**：继续按功能菜单开发；用单次 A/B/功能存在证明价值；为小评测集调参。
- **后果**：功能冻结至 2026-12-23（或 3 次真实会话完成）；期间只修阻断性问题
  （usage 统计/quick 入口检查/Windows 复跑/release 重建）。
- **复评**：2026-12-23，只看 `THESIS.md` §6、`STATUS.md` 证据、本 ADR。

## ADR-099：收窄为“嵌入式项目侧车”

- **背景**：2026-12 外部调研显示：原生 CC 已覆盖 CLAUDE.md/auto memory/Skills/Subagents/Hooks/MCP；
  Skills 优先于 Subagent；编码多 agent 上下文耦合（Cognition）；简单文件系统记忆在 LoCoMo 上不输专门系统，
  benchmark 争议大；自动生成长上下文可能增加成本；spec 框架对简单任务过重；代码/硬件工具已有成熟层
  （Serena/Aider/Repomix、SEGGER/Embedder/jlink-mcp）。
- **选择**：
  1. aiflow 定位 **嵌入式项目侧车**：项目配方（build/run/flash/debug）+ 可携带结构化记忆 + 零写入/审计。
  2. 不重造原生 CC 通用层，不重造成熟代码/硬件工具，不做通用 RAG/图谱平台。
  3. 角色/剧本/UI/RAG 全部降为可选；角色以 SKILL 为主，subagent 只在隔离/复审时用。
  4. 验证基线改为“CC + 原生 auto memory + 好的 AGENTS.md/CLAUDE.md”，不是裸 CC。
- **否决**：通用 AI OS/多 agent 蜂群、通用 RAG、12 角色/9 剧本默认路径、为小任务上重流程。
- **后果**：核心赌注收敛为 3 项（项目配方/结构化记忆/零写入可移植）；不达标按 THESIS §6 冻结。
- **复评**：2026-12-23。

---

## ADR-100：SIDECAR_PILOT 判定 FAIL，冻结 aiflow 功能开发

- **背景**：2026-12-09 D8007 A/B 三会话 + 补一轮记忆测试（证据摘要见 `docs/STATUS.md` §1.2；完整记录已随分析稿清理，以 STATUS 为准）：
  - 成本判据 PASS：A S1–S3 uncached 158,236 vs B 268,837（0.59×）；含 setup 311,829 vs 370,683（0.84×）。
  - 质量未不低于：A 8.5 vs B 9.5；B 额外修复 `hData==0` 语义、未初始化 `result`、`row<0`、线程/消息空指针、`hThis` 泄漏。
  - 恢复无明显优势：S2 两臂都靠 `git diff`；A 未写 session/handoff、未 `resume`/`recall`。
  - 记忆测试两臂等价：A 用原生 auto memory + aiflow `conventions.md`，B 用 NOTES.md；A 反而更贵（86.7s/$0.863 vs 43.7s/$0.513）。
  - 两臂 `/opt` 零写入；原始哈希变化仅来自外部 QtCreator 重写 2 个 `.pro.user`。
- **选择**：
  1. 按 `THESIS.md` §6 判定 **FAIL**：冻结 aiflow 功能开发。
  2. 保留 `vault/` 作为个人笔记/证据库；保留现有绿色 runtime 可用，但不再新增角色/剧本/UI/RAG/记忆功能。
  3. 后续只做证据/文档/阻断性修复，不用功能数量证明价值。
- **否决**：把“成本低”单独当成功；忽略质量/记忆判据；继续加功能；用单次 A/B 当结论。
- **后果**：`FOCUS.md` 目标关闭（FAIL）；`STATUS.md` 记录证据；`SIDECAR_PILOT.md` 标记 FAIL。
- **复评**：用户提出新的真实场景/证据时（或 2026-12-23），只看 `THESIS.md` §6、`STATUS.md` 证据、本 ADR。

---

## ADR-101：方向修正——lean 默认 + 连续性 state + 文档收敛

- **背景**：2026-12-09 指挥官澄清真实意图与场景：
  - 场景是“去新公司、什么都没有”的冷启动，以及跨公司/项目带走；
  - 核心是**连续性/自我外置 + 角色/交接可靠性 + 自适应流程**，不是平台功能数量；
  - 成本必须接近纯 CC：可以略高，不能 2–4×；不要每项目写 skill、不要每次全量分析、
    不要新会话重复读有交集的文件；
  - 当前模型是 cc-switch → DeepSeek V4.1 Flash（1M context）；`total_cost_usd`
    按 Claude 价算，不是真实账单，成本看 token/重复读/延迟；
  - 现有代码已有 onboard/brief/resume/memory/write guard/quick；但默认路径重、
    文档膨胀、缺少文件级 state/delta。
- **选择**：
  1. 方向：**连续性 + 角色/交接 + 自适应流程**；不竞争“单次分析更聪明”。
  2. **默认 lean**：单 CC/`quick` 为默认；3–5 个通用角色（project-analyst/developer/reviewer）
     只在多文件/高风险/新项目/明确要求时用；12 角色/9 剧本不再默认。
  3. **核心赌注**：文件级 `project.state`（hash/摘要/已读/理解/决策/规范/配方/next）
     + `brief --delta` + `state update`；不写每项目 skill，不做通用记忆平台。
  4. **文档收敛**：默认 5 份入口 + 5 份参考；`analysis/archive` 不读；不再新增分析文档。
  5. **ADR-100 保留**：它是对“窄效率 thesis”的有效 FAIL；不是对“连续性/角色”最终裁决。
- **否决**：12 角色/9 剧本默认；每项目 skill；每次全量分析；继续加文档；
  通用 RAG/图谱/多 Agent；用 token 单一指标/单次 A/B 判死。
- **后果**：`THESIS/FOCUS/STATUS/READING_MAP/CLAUDE` 已按本 ADR 收敛；
  下一步是 lean 默认 + 文件级 state/delta + 2 项目 × 3 会话验证。
- **复评**：2026-12-23；只看 `THESIS.md` §5/§6、`STATUS.md` 证据、本 ADR。

---

## ADR-102：角色阶梯 + 剧本 family/variant + 真实计量（2026-12-09）

- **背景**：
  - 用户 2026-12-09 完整重述理想 + 四次面板确认：**跨公司连续性是前提；角色始终存在、按剧本缩放；成本是“前期高→中期持平/略低→后期低”的曲线；理解/成长是后续 skill 层。**
  - L1 执行按角色类型混合：developer/change 可 hat；requirement/reviewer/architect/debugger/tester 用 agent；reviewer 不 hat 自己。
  - 非平凡任务给剧本/角色计划面板；1 行/极清楚可自动但记录。
  - 代码核实：`conductor role start` 只记录/返回 contract，不开子 agent；无正式 hat；playbook schema 严格；阶梯缺 L1；`stage finish` 不校验前序/`role_start`；token 手填。
  - 只读审计：real vault 正确；repo vault 10 个只读角色缺 `read_only`，developer 30 vs seed 120；`debugger` 枚举存在但无目录。

- **决策**：
  1. **产品模型**：连续性前提；角色始终有（默认 = 最小角色计划）；L0–L4 阶梯；L1 hybrid；reviewer 永远 agent；L0 仅显式 escape。
  2. **角色 = 契约 + SKILL + artifact**；`execution: hat|agent|chain` 是 playbook stage 属性，不写 `role.yaml`；conductor policy 强制 `HAT_ELIGIBLE`/`AGENT_ONLY`。
  3. **剧本 family+variant**：保留现有 9 条文件名；新增 `single_change`；字段加在 `stages[]`（`execution/gate/inputs/budget/model_hint`），`role_plan` 只做 show/list 派生投影；合并在最后用 `deprecated/replaced_by`。
  4. **选择**：主 CC 读紧凑索引，给 2–3 候选，非平凡用 `AskUserQuestion`；aiflow 只提供索引/状态，不做语义路由；记录 `route_choice`（candidates/recommended/chosen_by/reason）。
  5. **Bootstrap**：`conductor start` 内隐式、幂等、phase-neutral；第一次开发/测试/查 bug 也先做有界项目初处理。
  6. **Adherence**：`role_start`/`role_end` + artifact；`stage finish` 校验前序 stage 和 planned role lifecycle；跳过必须 `lean_escape`；reviewer 独立。
  7. **Usage**：A/B 用离线 transcript import；日常不测；manual `--tokens` 标 unknown/manual，不作结论。
  8. **Phase 0 已完成**：repo vault 10 个角色补 `read_only`，developer 30→120；备份 `.bak-20261209`；`role validate` 全绿；real vault 未动。

- **否决**：
  - 0 角色默认（`quick_change` 作为默认）；12 角色全默认；通用 workflow DSL/执行器；aiflow 语义路由；主 CC 自动 spawn 子 agent；手填 token 做结论；重写 runtime；新增 `debugger` 角色（debug 用 developer）。

- **后果**：
  - 后续 Phase 1 schema/metadata/L1；Phase 2 execution/adherence；Phase 3 bootstrap；Phase 4 usage；Phase 5 consolidation。
  - `quick_change` 保留为 L0 escape，不作为默认；`debug_crash` 用 developer；`_roles_from_playbook` 的 conductor-first 回退要修。
  - 文档：本 ADR + `docs/analysis/VISION_RECALIBRATION_2026-12-09.md` + plan 文件；不再新增分析稿。

- **复评**：2026-12-23 或 3 次真实会话后；看角色阶梯是否让第 2–3 次会话少重复读/少重问、成本曲线是否“前期高→后期低”、reviewer 是否捕获问题；不达标按 `THESIS.md` §6 收缩。

- **证据**：`docs/analysis/VISION_RECALIBRATION_2026-12-09.md`；`aiflow/tools/conductor.py:1502/1682/1019-1035`；`docs/schema/playbook.schema.yaml`；只读审计（repo vault vs seed）；`runtime/aiflow role validate` ok。

---

_最后更新：2026-12-09｜ADR-098（reset）、ADR-099（窄侧车）、ADR-100（窄 thesis FAIL）、ADR-101（lean + 连续性 state + 文档收敛）、ADR-102（角色阶梯/剧本 family/真实计量）；旧 ADR 见 `docs/archive/DECISIONS_PRE_V4.md`。_