# 阅读地图（唯一入口）

> 层级：L1 入口｜状态：✅ 当前有效｜最后更新：2026-12-09
> 规则：默认只读 5 份；参考按任务查 1 份；analysis/archive 默认不读。
> 目的：降低阅读压力，不让文档比干活多。

---

## 0. 默认只读 5 份

1. `CLAUDE.md`：身份/会话纪律/硬规则/命令。
2. `docs/THESIS.md`：为什么/是什么/成功失败判据/场景。
3. `docs/FOCUS.md`：当前唯一目标/三条工作线/下一步。
4. `docs/STATUS.md`：当前证据/缺口/下一步。
5. `ARCHITECTURE.md`：六层/边界/红线。

读完写 5 行：`serves / goal / hypothesis / pass-fail / not doing`；写不出先问，不开工。

---

## 1. 参考（按任务查 1 份，不默认读）

| 任务 | 查 |
|---|---|
| 工具链/build/run/deploy/debug/profile | `docs/PROFILES.md` |
| onboard/brief/doctor/build/deploy 操作 | `docs/OPERATIONS.md` |
| 角色契约/12 角色/评估 | `docs/ROLES.md` |
| conductor/stage/role/playbook/预算 | `docs/CONDUCTOR.md` |
| 安装/换机器/绿色纯净版 | `docs/ONBOARDING.md` |

其余顶层文档（`PLAYBOOKS`、`VAULT`、`UI_WORKBENCH`、`COMPANY_CONTEXT_MODEL`、
`EVIDENCE_AND_RAG`、`PORTABLE_DISTRIBUTION`、`WINDOWS`、`TESTING`、`extending`、
`environment`、`HARNESS_CODEX`、`REAL_USE_TEST`、`SCENARIOS`、`SESSION_CONTRACT`）
视为 **legacy/reference**：只有任务明确需要时才读，不在默认路径。

---

## 2. 不读什么

- `docs/analysis/**`：分析/测试记录，非基线；默认不读。
- `docs/archive/**`：历史；只在查“当时为什么”时读。
- 旧 `WHAT_IT_IS/BLUEPRINT/EVOLUTION/PERSONAL_USE_SPEC/CONVERSATION_RULES/FUTURE_BACKLOG`
  在 `docs/archive/2026-12-09-reset/`；原路径只保留短重定向。

---

## 3. 单一事实源

| 内容 | 唯一位置 |
|---|---|
| 为什么/是什么/判据 | `docs/THESIS.md` |
| 当前唯一目标 | `docs/FOCUS.md` |
| 会话纪律/硬规则 | `CLAUDE.md` |
| 当前证据/缺口 | `docs/STATUS.md` |
| 决策/撤回 | `docs/DECISIONS.md` |
| 想法/触发 | `docs/BACKLOG.md` |
| 分层/红线 | `ARCHITECTURE.md` |

新增文档必须登记到本页；否则视为草稿，不进接手路径。**默认不新增分析文档。**