# 阅读地图（唯一入口）

> 层级：L1 入口｜状态：✅ 当前有效｜最后更新：2026-12-04
> 作用：新对话只读这一页，就知道“先读什么、按任务读什么、不要读什么”。
> 其他文档不再维护各自的“文档地图”；发现地图不一致，以本文为准并修掉别处。

---

## 0. 新对话只做三件事

1. 读 `CLAUDE.md`（自动加载）的 6 条硬规则。
2. 读 `docs/STATUS.md` §1.0（最新断点）、§0（Current/Target）、§3（基线）、§7（下一步）。
3. 按下面的“任务 → 文档”表，只读本次任务需要的 1-3 份。

> 用户只说一句“继续 aiflow”时，也走这三步；不要重问背景，不要先扫全仓库。

---

## 1. 任务 → 文档

| 你要做什么 | 先读 | 再按需读 |
|---|---|---|
| 改 aiflow 代码/契约 | `../ARCHITECTURE.md`、`../CONVERSATION_RULES.md` §0/§2/§3 | `../TESTING.md`、对应模块的 `docs/*.md` |
| 改 conductor/角色/剧本 | `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md` | `docs/VAULT.md`、`docs/DECISIONS.md`、`docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md`（角色/workflow 设计分析） |
| 改 state/handoff/记忆/vault | `docs/VAULT.md`、`docs/STATUS.md` §0 | `docs/schema/*.schema.yaml`、`docs/DECISIONS.md` |
| 新公司/新项目接入 | `docs/ONBOARDING.md`、`docs/COMPANY_CONTEXT_MODEL.md` | `docs/PROFILES.md`、`docs/environment.md` |
| 改 UI/看板/工作台 | `docs/UI_WORKBENCH.md` | `docs/archive/phases/PHASE4_P4-2_REPORT.md`（归档后按需） |
| 构建/部署/调试/RAG | `docs/PROFILES.md`、`docs/EVIDENCE_AND_RAG.md` | `docs/environment.md`、`docs/WINDOWS.md` |
| 部署前预检/policy/半部署 | `docs/OPERATIONS.md` | `docs/PROFILES.md`、`docs/DECISIONS.md` ADR-092 |
| 路线/优先级/后置项 | `docs/EVOLUTION.md`、`docs/FUTURE_BACKLOG.md` | `docs/DECISIONS.md`、`docs/STATUS.md` §7 |
| 个人目标/场景/验收/测试纪律 | `docs/PERSONAL_USE_SPEC.md` | `docs/STATUS.md` §7、`docs/EVOLUTION.md` §4.4 |
| 安装/绿色纯净版/换机器 | `docs/ONBOARDING.md` | `docs/PORTABLE_DISTRIBUTION.md` |
| 查 MCP/setup/conductor start/qmake | `docs/OPERATIONS.md` | `docs/PROFILES.md`、`docs/STATUS.md` §3 |
| 改扩展/行业包/adapter | `docs/extending.md` | `packs/`、`../ARCHITECTURE.md` §4 |
| 查规则来源/优先级 | `docs/COMPANY_CONTEXT_MODEL.md`、`docs/VAULT.md` | `aiflow rules show --project <p>` |
| 查/加角色 skill | `docs/ROLES.md` §1.1、`docs/COMPANY_CONTEXT_MODEL.md` | `aiflow skills list/resolve` |
| 测试/真实使用/子 CC/孙 CC/重载握手 | `docs/REAL_USE_TEST.md` | `docs/STATUS.md` §3、`docs/EVOLUTION.md` 附录、`docs/analysis/REAL_USE_DAILY_2026-12-08.md`（真实日更 Day 1） |
| 查历史/证据 | `docs/archive/README.md` | 对应 phase/acceptance 报告；`docs/analysis/NEUTRAL_REVIEW_2026-12-05.md`（2026-12-05 中立复盘）、`docs/analysis/AB_TEST_2026-12-05.md`（2026-12-05 A/B 实测）、`docs/analysis/ROLE_SIM_2026-12-08.md`（2026-12-08 角色/工作流 A/B 模拟）、`docs/analysis/REAL_USE_TEST_RESULT_2026-12-09_TOOL.md`（2026-12-09 Tool-v5.1 A/B） |

### 1.1 关键词 → 文档

| 关键词 | 文档 |
|---|---|
| 编译/build/qmake/交叉编译/工具链 | `docs/PROFILES.md`、`docs/environment.md` |
| 部署/烧写/SSH/重启服务/preflight | `docs/PROFILES.md`、`docs/OPERATIONS.md`、`docs/WINDOWS.md` |
| RAG/检索/embedding/模型 | `docs/EVIDENCE_AND_RAG.md`、`docs/PORTABLE_DISTRIBUTION.md` | `docs/environment.md` §10（内存护栏/线程/现场采样） |
| 内存护栏/模型内存/sysmon/卡死现场 | `docs/environment.md` §10、`docs/STATUS.md` §5 | `scripts/sysmon.sh` |
| Windows/.cmd/PowerShell/真机 | `docs/WINDOWS.md` |
| git clone/根安装器/自动获取 runtime/开发即用 | `docs/ONBOARDING.md` §1.2、`docs/WINDOWS.md` §3.1、`docs/PORTABLE_DISTRIBUTION.md` §2C |
| 本体包/配置包/跨平台发布/为什么两边都要测 | `docs/PORTABLE_DISTRIBUTION.md` §2C、`docs/STATUS.md` §3 |
| CC + VS Code/使用示例/第一次对话 | `README.md` §2.2、`docs/ONBOARDING.md` §1.6 |
| Codex/多 harness/MCP 配置/AGENTS.md | `docs/HARNESS_CODEX.md`、`docs/harness/codex/AGENTS.md` |
| 安装/绿色纯净版/换机器/卸载 | `docs/ONBOARDING.md`、`docs/PORTABLE_DISTRIBUTION.md` |
| 角色/role.yaml/SKILL/工具白名单/skill 组合 | `docs/ROLES.md`、`docs/CONDUCTOR.md` |
| role_start/role_end/角色时间线/dashboard | `docs/CONDUCTOR.md` §11、`docs/UI_WORKBENCH.md` |
| stage 锁/pending/ui daemon/ui.autostart | `docs/UI_WORKBENCH.md`、`docs/CONDUCTOR.md` |
| 新建/删除角色/剧本/asset create/delete | `docs/UI_WORKBENCH.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md` |
| 开始会话/bridge/ui request/accept | `docs/UI_WORKBENCH.md` §11、`docs/DECISIONS.md` ADR-090 |
| 会话回顾/session review/suggestions | `docs/UI_WORKBENCH.md` P4、`docs/DECISIONS.md` ADR-091 |
| 剧本/playbook/stage/回退/预算 | `docs/PLAYBOOKS.md`、`docs/CONDUCTOR.md` |
| vault/state/handoff/memory/候选 | `docs/VAULT.md`、`docs/STATUS.md` §0 |
| 记忆索引/project index/index.json/跨项目/backfill | `docs/VAULT.md` §4.4.1、`docs/STATUS.md` §5 | `docs/VAULT.md` §4.4.2（记忆闭环/resume/backfill） |
| 记忆闭环/resume/记忆库/检索评测/向量记忆/memory index/生命周期/supersede/due/生态痛点/agent-memory 边界 | `docs/VAULT.md` §4.4.2、`docs/EVOLUTION.md` §4.3 | `docs/analysis/MEMORY_EVAL_2026-12-05.md`、`docs/analysis/memory_eval_questions_paraphrase.yaml`、`docs/analysis/memory_eval_questions_holdout.yaml`、`docs/analysis/memory_eval_questions_checkrk.yaml`、`docs/analysis/AB_TEST_2026-12-05.md`、`docs/analysis/NEUTRAL_REVIEW_2026-12-05.md` |
| UI/看板/工作台/edit serve/可视化 | `docs/UI_WORKBENCH.md` |
| 公司规则/公司记忆/rules stage/个人默认/rules show/company init/规则检查器 | `docs/COMPANY_CONTEXT_MODEL.md`、`docs/VAULT.md` |
| MCP/10 tools/setup/conductor start | `docs/STATUS.md` §3、`docs/OPERATIONS.md` |
| 测试/pytest/基线/跨平台门 | `docs/STATUS.md` §3、`../TESTING.md` |
| 路线/Phase/gate/下一步 | `docs/EVOLUTION.md`、`docs/STATUS.md` §7 |
| 使用体验/CC 选路/紧凑索引/可视化/安装器/记忆索引/多 harness | `docs/EVOLUTION.md` §4.1/§4.2、`docs/UI_WORKBENCH.md` §9.1、`docs/PORTABLE_DISTRIBUTION.md` §11 | `docs/PLAYBOOKS.md` §2.1、`docs/ROLES.md` §1.2、`docs/FUTURE_BACKLOG.md` §2.1、`docs/DECISIONS.md` ADR-094 |
| GitHub release/安装器默认 RAG 源/镜像测速 | `docs/PORTABLE_DISTRIBUTION.md` §12、`docs/STATUS.md` §7 | `docs/EVOLUTION.md` §4.2 |
| ADR/决策/被取代 | `docs/DECISIONS.md` |
| 新公司/接管/文档分析 | `docs/ONBOARDING.md`、`docs/COMPANY_CONTEXT_MODEL.md` |
| 扩展/adapter/行业包/pack | `docs/extending.md`、`packs/` |
| 安全/无痕/policy/不可逆 | `../ARCHITECTURE.md`、`../CONVERSATION_RULES.md` |

---

## 2. 唯一事实源

| 内容 | 唯一位置 | 其他文档只引用 |
|---|---|---|
| 当前状态/基线/下一步 | `docs/STATUS.md` §0/§3/§7 | 不再复制测试数字/阶段结论 |
| 开发/使用规则、执行边界、停止规则 | `../CONVERSATION_RULES.md` | `CLAUDE.md` 只放摘要+链接 |
| 架构分层/五条红线 | `../ARCHITECTURE.md` | 不再复制红线全文 |
| 产品形态/为什么/不做什么 | `docs/BLUEPRINT.md` + `docs/WHAT_IT_IS.md` | 冲突先问指挥官 |
| 路线/阶段/gate | `docs/EVOLUTION.md` | `STATUS` 只写当前和下一步 |
| ADR/决策 | `docs/DECISIONS.md` | 标 active/superseded |
| 角色/剧本/vault schema | `docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`、`docs/schema/` | 不重复定义 |
| 个人使用场景/验收/开发测试纪律 | `docs/PERSONAL_USE_SPEC.md` | 其他文档只引用 |

---

## 3. 默认不要读

- `docs/archive/**`：历史证据，只在需要查“当时为什么”时读。
- `docs/analysis/**`：分析稿/评估，不是基线；不要当规则或当前状态。
- `docs/archive/phases/**`：历史报告；需要证据时按归档索引查。
- `docs/archive/windows-legacy/*`：已归档；当前看 `docs/WINDOWS.md`。

---

## 4. 冲突仲裁（保留一处）

1. 指挥官本轮明确指令。
2. `docs/WHAT_IT_IS.md`（宪法）。
3. `docs/BLUEPRINT.md`（产品）。
4. `../ARCHITECTURE.md`（红线/原则）。
5. `../CONVERSATION_RULES.md`。
6. 其他文档。

发现冲突 → 先报告，不擅自改；由指挥官决定后，只改“唯一事实源”，其他引用跟随。

---

## 5. 维护规则

- 新增文档必须登记到本表；否则视为草稿，不进接手路径。
- 任何“当前状态/测试数字/阶段结论”只写 `STATUS.md`；其他文档写链接。
- 历史报告只进 `docs/archive/`；`docs/archive/README.md` 维护索引。
- 改完文档跑 `python3 scripts/check_docs_links.py`；断链视为 bug。

---

_最后更新：2026-12-07｜唯一文档地图；Phase 0 建立；2026-12-07 文档收敛：操作手册合并为 OPERATIONS、IDEAS 并入 FUTURE_BACKLOG、根文档路径修正。_