# DECISIONS：活跃 ADR（v4）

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
  2. aiflow 只提供 state/handoff/role/playbook 的读写/校验/渲染；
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
  1. `aiflow/vault/{roles,playbooks,projects,personal,exports}`；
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
  1. 第一批 5 条：project_onboarding_docs / existing_code_onboarding / feature_development / debug_crash / new_project_architecture；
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
  1. 3-5 天，VS Code 扩展 + `test_camera_qt` 副本 + 临时小项目 + 可选真实小任务；
  2. 验证 8 项；至少 6/8 通过；“零写入/state 恢复/patch+diff”必须通过；
  3. 不改 aiflow 核心；不改公司项目；
  4. 产出 `FEASIBILITY.md` + STATUS 记录。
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

_最后更新：2026-11-27｜v4 活跃 ADR；旧 ADR 见 `docs/archive/DECISIONS_PRE_V4.md`。_