# 阅读地图（唯一入口）

> 层级：L1 入口｜状态：✅ 当前有效｜最后更新：2026-12-02
> 作用：新对话只读这一页，就知道“先读什么、按任务读什么、不要读什么”。
> 其他文档不再维护各自的“文档地图”；发现地图不一致，以本文为准并修掉别处。

---

## 0. 新对话只做三件事

1. 读 `CLAUDE.md`（自动加载）的 6 条硬规则。
2. 读 `docs/STATUS.md` §0（Current/Target）、§3（基线）、§7（下一步）。
3. 按下面的“任务 → 文档”表，只读本次任务需要的 1-3 份。

> 用户只说一句“继续 aiflow”时，也走这三步；不要重问背景，不要先扫全仓库。

---

## 1. 任务 → 文档

| 你要做什么 | 先读 | 再按需读 |
|---|---|---|
| 改 aiflow 代码/契约 | `ARCHITECTURE.md`、`CONVERSATION_RULES.md` §0/§2/§3 | `TESTING.md`、对应模块的 `docs/*.md` |
| 改 conductor/角色/剧本 | `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md` | `docs/VAULT.md`、`docs/DECISIONS.md` |
| 改 state/handoff/记忆/vault | `docs/VAULT.md`、`docs/STATUS.md` §0 | `docs/schema/*.schema.yaml`、`docs/DECISIONS.md` |
| 新公司/新项目接入 | `docs/ONBOARDING.md`、`docs/COMPANY_CONTEXT_MODEL.md` | `docs/PROFILES.md`、`docs/environment.md` |
| 改 UI/看板/工作台 | `docs/UI_WORKBENCH.md` | `docs/archive/phases/PHASE4_P4-2_REPORT.md`（归档后按需） |
| 构建/部署/调试/RAG | `docs/PROFILES.md`、`docs/EVIDENCE_AND_RAG.md` | `docs/environment.md`、`docs/WINDOWS.md` |
| 路线/优先级/后置项 | `docs/EVOLUTION.md`、`docs/FUTURE_BACKLOG.md` | `docs/DECISIONS.md`、`docs/STATUS.md` §7 |
| 安装/绿色运行时/换机器 | `docs/ONBOARDING.md` | `docs/PORTABLE_DISTRIBUTION.md` |
| 查历史/证据 | `docs/archive/README.md` | 对应 phase/acceptance 报告 |

---

## 2. 唯一事实源

| 内容 | 唯一位置 | 其他文档只引用 |
|---|---|---|
| 当前状态/基线/下一步 | `docs/STATUS.md` §0/§3/§7 | 不再复制测试数字/阶段结论 |
| 开发/使用规则、执行边界、停止规则 | `CONVERSATION_RULES.md` | `CLAUDE.md` 只放摘要+链接 |
| 架构分层/五条红线 | `ARCHITECTURE.md` | 不再复制红线全文 |
| 产品形态/为什么/不做什么 | `docs/BLUEPRINT.md` + `docs/WHAT_IT_IS.md` | 冲突先问指挥官 |
| 路线/阶段/gate | `docs/EVOLUTION.md` | `STATUS` 只写当前和下一步 |
| ADR/决策 | `docs/DECISIONS.md` | 标 active/superseded |
| 角色/剧本/vault schema | `docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`、`docs/schema/` | 不重复定义 |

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
4. `ARCHITECTURE.md`（红线/原则）。
5. `CONVERSATION_RULES.md`。
6. 其他文档。

发现冲突 → 先报告，不擅自改；由指挥官决定后，只改“唯一事实源”，其他引用跟随。

---

## 5. 维护规则

- 新增文档必须登记到本表；否则视为草稿，不进接手路径。
- 任何“当前状态/测试数字/阶段结论”只写 `STATUS.md`；其他文档写链接。
- 历史报告只进 `docs/archive/`；`docs/archive/README.md` 维护索引。
- 改完文档跑链接检查（Phase 5 脚本）；断链视为 bug。

---

_最后更新：2026-12-02｜唯一文档地图；Phase 0 建立。_