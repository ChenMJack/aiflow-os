# 阅读地图（唯一入口）

> 层级：L1 入口｜状态：✅ 当前有效｜最后更新：2026-12-09
> 规则：新对话只读锚点；reference 按任务查；archive/analysis 不当基线。

---

## 0. 新对话只读 5 份

1. `docs/THESIS.md`：为什么存在、何时不该用、kill criteria。
2. `docs/SCENARIOS.md`：真实入口场景 + 最小路径。
3. `docs/FOCUS.md`：当前唯一目标/假设/成功失败。
4. `docs/SESSION_CONTRACT.md`：开工 5 行、stance、停止规则、收工。
5. `ARCHITECTURE.md`：六层、边界、红线。

读完写一句“本次服务哪个场景/目标”，再动手。写不出来 → 先问，不开工。

---

## 1. 任务 → reference

| 你要做什么 | 查 |
|---|---|
| 当前验证/pilot | `docs/SIDECAR_PILOT.md`（D8007 A/B 三会话） |
| 安装/换机器/绿色纯净版 | `docs/ONBOARDING.md`、`docs/PORTABLE_DISTRIBUTION.md` |
| 新项目接手 | `docs/ONBOARDING.md`、`SCENARIOS.md` §2 |
| 构建/运行/部署/调试/RAG | `docs/PROFILES.md`、`docs/OPERATIONS.md`、`docs/EVIDENCE_AND_RAG.md` |
| 角色/剧本/skill/工具白名单 | `docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/COMPANY_CONTEXT_MODEL.md` |
| vault/state/handoff/memory | `docs/VAULT.md`、`docs/schema/` |
| UI/看板/工作台 | `docs/UI_WORKBENCH.md` |
| Windows | `docs/WINDOWS.md` |
| 测试/真实使用 | `TESTING.md`、`docs/REAL_USE_TEST.md` |
| 扩展/adapter/pack | `docs/extending.md`、`packs/` |
| 决策/历史 | `docs/DECISIONS.md`、`docs/archive/2026-12-09-reset/` |

---

## 2. 不读什么

- `docs/archive/**`：历史；只在查“当时为什么”时读。
- `docs/analysis/**`：分析稿/测试记录，不是基线。
- 旧 `WHAT_IT_IS/BLUEPRINT/EVOLUTION/PERSONAL_USE_SPEC/CONVERSATION_RULES/FUTURE_BACKLOG`
  已在 `docs/archive/2026-12-09-reset/`；原路径只保留短重定向。

---

## 3. 单一事实源

| 内容 | 唯一位置 |
|---|---|
| 为什么/何时不用/kill criteria | `docs/THESIS.md` |
| 场景/最小路径 | `docs/SCENARIOS.md` |
| 当前唯一目标 | `docs/FOCUS.md` |
| 会话纪律 | `docs/SESSION_CONTRACT.md` |
| 分层/红线 | `ARCHITECTURE.md` |
| 决策/撤回 | `docs/DECISIONS.md` |
| 当前证据/状态 | `docs/STATUS.md` |
| 想法/触发 | `docs/BACKLOG.md` |

新增文档必须登记到本页；否则视为草稿，不进接手路径。