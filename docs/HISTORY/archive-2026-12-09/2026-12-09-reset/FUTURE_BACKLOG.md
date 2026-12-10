# FUTURE_BACKLOG：后置/待评估（v4）

> 层级：L2 状态｜状态：🚧 待评估｜最后更新：2026-12-03
> **当前进化优先级见 [`docs/EVOLUTION.md`](EVOLUTION.md)；本文只记后置/待评估项。**
> 规则：不在对话里凭感觉开工；到触发条件时先读本文，再结合真实项目证据问用户。

---

## 1. 触发条件

满足任一条件时，主动读本文并问用户：

1. 真实项目按天验证（Phase A）有结论；
2. 完成 2-3 个真实项目/任务；
3. 用户提出“测试/UI/多 Agent/自动进化”等新需求；
4. 某条 backlog 被真实项目反复触发（≥2 次）。

**问法**：给真实证据 + 2-3 方案与代价 + 建议做/不做；不直接实现。

---

## 2. 后置项

> **状态说明（2026-12-02）**：Phase 1-4 已完成，下表多数条目已落地；保留原始计划文本作历史，状态列以实际代码为准。

| 项 | 状态 | 备注 |
|---|---|---|
| **Linux pack（driver/BSP、kernel-debug、userspace/Qt）** | ✅ 已建（持续补充） | `packs/linux/`（P1-7） |
| **MCU pack** | ✅ 已建（持续补充） | `packs/mcu/`（P2-6） |
| **Career 层（competency-map/learning-plan/reflections）** | ✅ 已实现 | P2-4 + P5-1（due/mentor/review） |
| **architect / tech_lead / mentor** | ✅ 已实现 | P2-2 / P2-3 |
| **文档生成/适配（PDF/Word/Excel/Wiki/原理图/BOM/DOORS）** | 部分 | 模板 + `aiflow docs new/lint` 已实现（P2-5/P3-9）；PDF/Word/Excel/Wiki/BOM/DOORS adapter 未做 |
| **测试角色（UI/数据/通信）** | ✅ 已实现 | P3-1；脚本执行仍需确认 |
| **图表/可视化生成（Mermaid/HTML，架构图/逻辑图）** | 待评估 | 仍先文字/ASCII |
| **UI 工作台/会话时间线** | 📝 计划（草案） | 见 [UI_WORKBENCH.md](UI_WORKBENCH.md)；现状 `edit serve` 只编辑资产，不展示当前角色/产物；`dashboard --serve` 只读 |
| **公司规则/记忆分层 + rules stage** | 📝 计划（草案） | 见 [COMPANY_CONTEXT_MODEL.md](COMPANY_CONTEXT_MODEL.md)；个人默认/公司/项目/任务优先级、`vault/companies/`、docs-first 规则提取、角色 skill 组合、UI 规则检查器 |
| **角色库/流程图数据模型** | 部分 | `stages` 可枚举；显式 `edges`/版本/dry-run 未定 |
| **VS Code 集成** | ✅ 使用方式确定 | 不做独立插件；VS Code + Claude Code 扩展，aiflow 通过 MCP 提供服务；示例见 README §2.2 |
| **内嵌 Python 运行时** | ✅ 已实现 | P4-4 绿色纯净版（python-build-standalone） |
| **多 Agent 并行（只读/有界）** | 部分 | P4-5 `fanout plan` 只做规划，不自动起 agent |
| **全自动 UI 测试** | 待评估 | 半自动脚本稳定后再考虑 |
| **OCR** | 待评估 | 扫描版手册成为常态时 |
| **动态剧本/运行时改角色** | 待评估 | 先固定 7 条剧本 |
| **角色评估自动化** | ✅ 已实现 | P2-10 / P3-11（`role eval`） |
| **模型路由优化** | 待评估 | 先 strong/default/fast |
| **角色子 agent 写权限 hooks** | ✅ 已实现 | P4-6 write guard（已安装） |
| **thinking-profile 维护/评估** | 待评估 | 先手工确认回写 |
| **project attach / vault 迁移 / export / scaffold CLI** | ✅ 已实现 | P1-1 / P1-5 / P2-8 / P3-5 |
| **公司 Git 模板库** | ✅ 已实现（基础） | P3-2；真实公司流程继续补 |
| **跨项目 personal 知识自动提升** | 待评估 | 默认手动 |
| **RAG 默认包含** | 已否决 | 保持可选；P4-10 外挂包 |
| **qmake `CONFIG -= qt` 类型/工作流细分** | ✅ 已做 | ADR-083：`c-qmake` + `c_qmake_debug_crash` |
| **onboarding → requirement/architect 路由桥接** | ✅ 已做 | ADR-084：playbook `next` 路由 + conductor 1.1 |
| **中文语义检索/RAG 代码索引** | 待评估 | retrieve 仍是词法；中文问法难命中英文注释 |
| **完全不 pip/零安装** | ✅ 已实现 | P4-4 绿色纯净版 |
| **Python 3.14 tarfile.extract filter** | 待评估 | 仅 7 条 DeprecationWarning；warning 变 error 时处理 |

### 2.1 体验层/分发（2026-12-03 用户提出，待评估）

| 项 | 状态 | 触发/说明 |
|---|---|---|
| 剧本/角色紧凑索引（description/stages/purpose） | ✅ 已实现（2026-12-03） | `playbook list` 输出 description/stage_ids/roles（排除 conductor）；`role list` 输出 purpose/stages/read_only；`conductor suggest` 带 description |
| 自然语言意图 → 剧本选择 | ❌ 不属于 aiflow | 由主 CC 读索引 + 原话推理完成；aiflow 只提供紧凑索引。不在 aiflow 里做关键词表/分类器（2026-12-03 边界确认） |
| 可视化自动拉起 + 实时页面 | ✅ 已实现（2026-12-03/04） | `ui ensure --open`、conductor 自动 ensure、`/session/<p>` 每 2s 刷新、stage 耗时/工具调用；原生表单/模型 token 仍后置 |
| 记忆索引（需求→文件/文档/结论） | ✅ P0/P1/生命周期（2026-12-05）；策略+稳健融合（2026-12-08） | `project index build/show` + `recall`；`knowledge/memory.jsonl` + `aiflow resume` + `project memory backfill/index/supersede/due`；CJK 2-gram + bge-m3/LanceDB；`--strategy auto\|lexical\|hybrid\|rerank`，词法权威、向量补位/同分；可选 rerank 接本地 bge-reranker-base（只重排融合 top-k，模型不进发布包）；`--expand` 同义/序数扩展使混合 18/20、MRR 0.735；剩余 rerank addon 打包/Windows、第二项目/holdout、跨项目向量；冲突合并已实现（`memory merge`） |
| 可视化安装/卸载器 | ✅ 已实现（2026-12-04） | 绿色纯净版 + 引导式检查/安装/卸载、RAG 在线/离线、自动 SHA-256、镜像测速/失败切换 |
| 多 harness | Codex MCP MVP ✅（2026-12-05）；Cursor/Workbuddy/Codebuddy/DeepSeek 待做 | Codex 走安装器勾选 + `~/.codex/config.toml` + `AGENTS.md` 模板；其它 harness 按同一模式 |
| GitHub 开源项目语料测试 | 待评估 | 先 MCU/Linux 代表项目；隔离 lab、零写入、记录摩擦 |
| 纯 Makefile build adapter | 待评估 | 当前 generic-make 只识别不构建；真实项目重复触发时补 |

> 原则：这些项目不得让 CC 每轮多读文档/多跑分析；索引、缓存、懒加载优先。没有真实摩擦证据时不批量实现。

---

## 3. 未定义/需补设计

| 项 | 缺什么 | 触发 |
|---|---|---|
| 测试角色契约 | 骨架见 `PLAYBOOKS.md` §11.3；实现在 Phase 3 | Phase 3 |
| UI 事件 schema 细节 | 事件字段/聚合/页面 | Phase 2 |
| 角色评估集 | 每角色 5 场景/评分 | Phase 0-1 |
| 角色工具契约 | `tools` 白名单/能力描述/权限入口 | Phase 1 |
| 流程图/角色库 schema | 节点/边/角色引用/版本/dry-run | Phase 2 |
| Linux pack 契约 | driver/BSP、kernel-debug、userspace/Qt 子包；adapter/检查表 | Phase 1 |
| Career schema | 能力等级/学习计划/复盘/季度评审 | Phase 1 |
| 文档 adapter schema | PDF/Word/Excel/Wiki/原理图/BOM/DOORS | Phase 2 |
| thinking-profile 模板 | 分析顺序/输出/提问/证据/反模式 | Phase 0-1 |
| vault 迁移脚本 | move 规则/回滚/校验/MIGRATION.md | Phase 1 |
| 记忆检索 | 关键词/锚点/向量边界 | Phase 2 |
| 公司 Git 模板 | 平台/分支/PR/冲突 | Phase 3 |
| 多项目并发 | 两个主 CC 同时跑 | 真实需要 |
| 数据保留期 | 记忆/日志/导出保留多久 | 公司合规要求 |

---

## 4. 已否决（不要重开）

- 自治多 Agent 投票/协商。
- 通用 workflow DSL/执行器。
- aiflow 内部 LLM。
- 默认 1.8G RAG 包。
- 已有项目未授权写入。
- 把角色做成 aiflow Python 节点。
- 全行业/互联网 Web 通用；aiflow 只做嵌入式相关。
- 公司专属规范库；默认规范 + developer 按公司二次完善。
- 一次性做所有行业包；Linux → MCU → 其他，按真实项目触发。

---

## 5. 记录规则

- 新想法先写这里，标“待评估”，不直接改核心。
- 被真实项目验证后，升级为 `docs/BLUEPRINT.md` 的 Phase 条目或 `docs/DECISIONS.md` 的 ADR。
- 被证明不成立，标“已否决 + 理由”，不删除历史。

---

## 附录：旧 IDEAS 内容（2026-11-27；已并入本文）

> 层级：L2 状态｜状态：🚧 待评估｜最后更新：2026-11-27
> 规则：看到不相关 bug/异味/改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-7）。
> 到触发条件时先读 `docs/FUTURE_BACKLOG.md`，再结合真实项目证据问用户。

---

## 待评估

### 1. Phase -1 观察

- 子 agent 能否保持存活并接收答案？若不能，重开成本多大？
- 子 agent 能否直接调 aiflow MCP？不能则 CLI/主 CC 代执行。
- 主 CC 的 token/时间是否可接受？
- state/handoff 恢复是否真的够用？
- 事件/看板是否值得第一版做？

### 2. 角色评估集

- 每个角色 5 个场景；评分维度见 `docs/ROLES.md` §9。
- 需要真实项目片段作为 fixture（脱敏）。

### 3. 记忆检索

- 锚点（tags/symbols/files/requirements）是否足够？
- 关键词 vs 向量：先关键词+结构；RAG 可选。
- 摘要/详情双层是否好用？

### 4. Git 模板

- `git_profile.yaml` 字段：平台/分支/commit/保护分支/push/PR/merge。
- 冲突策略：ours/theirs/manual；不自动合并。
- 有 `gh`/`glab` 才做 PR/MR。

### 5. 测试角色（Phase 3）

- 先做 test-plan + test-script 骨架 + test-run 模板。
- 模式：UI（远程桌面/pyautogui）、数据模拟、通信（CAN/TCP/RS485/USART）。
- 脚本放 vault；执行需确认。

### 6. UI

- 第一版本地只读看板（events/state）。
- 后期编辑器：剧本图/角色库/版本/dry-run。

### 7. 遗留清理

- 旧 autonomous 节点归档；gate 存根/skill prompt loader 删除。
- RAG 1.8G 默认包改可选。
- `cc_skills/` 旧角色迁移到 `vault/roles/`；conductor skill 加入 manifest。
- Phase 1：把 `data/workspaces/*/knowledge|cases|references` move 到 `vault/projects/`。

### 8. 文档 lint

- 禁止旧 W/P/C 术语回流活跃文档。
- 测试数/平台状态只写 `docs/STATUS.md`。
- 活跃文档链接不得指向 `docs/archive/` 作为主线。
- v4 文档必须标 Current/Target；未实现命令不得写成当前可用。
- 根文档链接必须带 `docs/` 前缀（`docs/PROFILES.md` 等）。
- 状态词统一：`draft/ready/ready_for_review/approved/changes_requested/blocked`。

---

_最后更新：2026-11-27｜v4；旧 IDEAS #1-#4 已处理/归档。_
### 9. 真实项目 lab 发现（D8007，2026-11-30）

- **qmake `CONFIG -= qt` 的类型/工作流**：✅ 已做（2026-11-30，ADR-083）：识别为 `c-qmake`，路由 `c_qmake_debug_crash`。
- **onboarding → 改造路由**：✅ 已做（2026-11-30，ADR-084）：playbook `next` 路由 + conductor skill 1.1；默认留在 code_init，不编需求。
- **中文语义检索**：retrieve 已支持中文/数字 token，但仍是词法；中文“布局”无法命中英文注释的 `LCD_SIZE`。先靠 brief docs + 定向读；RAG 可选，不默认。
- **项目事实**：默认 800×480（`_D8015_` 未定义）；737 只有注释，需用户提供源码/截图；适配主要是逐窗坐标/控件，不是分辨率。

_最后更新：2026-11-30｜增补真实项目 lab 发现。_

---

_最后更新：2026-12-05｜Codex MCP MVP 已做；其它 harness 按需。_