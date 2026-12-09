# 归档索引（历史证据，不是当前状态）

> 层级：归档｜状态：📦 历史｜最后更新：2026-12-02
> 这里的文档只用于查“当时为什么/当时怎么做”；不要当接手必读，也不要当当前基线。
> 当前文档地图：`docs/READING_MAP.md`；当前状态：`docs/STATUS.md` §0/§3/§7。
> 旧文件头部的“当前有效/当前路线”字样一律作废；以 `STATUS.md`/`EVOLUTION.md` 为准。

---

## phases/

Phase 计划/报告与 P4-* 功能报告：

- `PHASE1_PLAN.md` / `PHASE1_REPORT.md`：Phase 1 计划与验收（lab + 真实副本）。
- `PHASE2_PLAN.md` / `PHASE2_REPORT.md`：Phase 2 计划与验收（architect/Career/看板等）。
- `PHASE3_PLAN.md` / `PHASE3_REPORT.md`：Phase 3 计划与验收（tester/manager/packs 等）。
- `PHASE4_BACKLOG.md` / `PHASE4_REPORT.md`：Phase 4 backlog 与总结。
- `PHASE4_P4-*.md`：P4-1/2/3/4/5/7/8/9/10 单项报告。
- `PHASE4_RAG_ADDON_PLAN.md`：RAG 外挂包计划。
- `CAREER_MENTOR_PLAN.md`：Career mentor/季度复评计划。

## acceptance/

真实项目/评估/可行性证据：

- `FEASIBILITY.md`：Phase -1 Go/No-Go（8/8）。
- `REAL_PROJECT_ACCEPTANCE.md`：Phase 1 真实项目授权副本验收。
- `REAL_PROJECT_LAB_D8007.md`：D8007 lab 接入/构建/发现记录。
- `ROLE_EVAL_INDEPENDENT_2026-11-28.md`：P3-11 独立角色评估。
- `AB_ACCEPTANCE_PLAN.md`：A/B 验收计划（已由三轮结果取代）。

## onboarding-legacy/

已合并进 `docs/ONBOARDING.md` 的旧流程/命令：

- `PLAYBOOK_NEW_COMPANY.md`：旧“新公司使用手册”。
- `BOOTSTRAP_GREEN.md`：绿色运行时完整自举命令。

## operations-legacy/

已合并进 `docs/OPERATIONS.md` 的四份单一操作手册（原文保留供查）：

- `SETUP_STATUS.md`：`setup --status`
- `CONDUCTOR_START.md`：`conductor start`
- `QMAKE_PREFLIGHT.md`：qmake 预检
- `DEPLOY_PREFLIGHT.md`：deploy preflight

## windows-legacy/

已合并进 `docs/WINDOWS.md` 的旧验收日志：

- `WINDOWS_ACCEPTANCE.md`：早期 Windows 验收（C3/C6/P4-4 清单）。
- `PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`：P4-4 绿色运行时 Windows 验收。
- `PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`：P4-10 RAG 外挂包 Windows 验收（F1/F2/F3）。

## 其他归档（v4 前）

| 文件 | 说明 |
|---|---|
| `PERSONAL_VISION_AND_GAP_v4.md` | v4 详细蓝图（已拆解到活跃文档） |
| `DECISIONS_PRE_V4.md` | 旧 ADR-001~045（部分原则仍在 `docs/DECISIONS.md` 保留） |
| `ROUTE.md` | 旧 W0-W6 路线（已废止） |
| `PROGRESS.md` / `PROGRESS_2026-11-24.md` | 旧进度快照（状态见 `docs/STATUS.md`） |
| `RESUME_PRE_V4.md` | 旧中断恢复点（状态见 `docs/STATUS.md`） |
| `PRODUCT_MODEL.md` | 旧产品模型；第一/第二对话已并入 `docs/ONBOARDING.md` §1/§2，其余并入 BLUEPRINT/ROLES/CONDUCTOR |
| `WORKFLOWS.md` | 旧工作流（已并入 PLAYBOOKS） |
| `DEEPSEEK_API_NOTES.md` | 内部 LLM 历史（已退役） |
| `VISION.md` / `OPERATING_MODEL_2026-11-24.md` / `PROJECT_KNOWLEDGE_2026-11-24.md` / `CC_SKILLS_AND_ROLES_2026-11-24.md` | 旧设计快照 |
| `ROADMAP.md` | 旧长期愿景（非当前路线） |
| `AUDIT.md` | 九轮审计历史（按编号检索） |
| `HISTORY.md` | P0/P1/P2 批次历史 |
| `ROUNDS.md` | 旧轮次快照 |
| `OFFLINE_AUDIT.md` | venv/wheels 离线审计历史（2026-12-04 起已删除该路线） |
| `IDEAS_PRE_V4.md` | 旧想法缓冲区（已并入 `docs/FUTURE_BACKLOG.md` 附录） |
| `2026-12-09-reset/` | 产品 reset 前的 WHAT_IT_IS/BLUEPRINT/EVOLUTION/PERSONAL_USE_SPEC/CONVERSATION_RULES/FUTURE_BACKLOG/READING_MAP/STATUS/ARCHITECTURE 原文（只作历史） |

---

## 使用规则

- 需要引用历史证据时，用 `docs/archive/...` 路径。
- 当前结论写进活跃文档（STATUS/ONBOARDING/WINDOWS/设计文档），不要把历史日志复制回来。
- 归档文件不再更新；如需勘误，在活跃文档写“历史勘误”并链接归档。