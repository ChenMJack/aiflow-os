# Learning plan（mentor 角色 live 评估提案，未生效）

> 来源：mentor 角色 live 评估 MT4；依据 `competency-map.md:7-15`、`learning-plan.md:6-14`、`career.yaml:16-24`。今天 2026-11-28，Q4 只剩约 5 周，计划按 4 周排，全部 review_at ≤ 2027-01-15。**建议稿，未写入正式 learning-plan.md。**

| 周次 | 主题（对应 competency-map 行） | 可执行动作 | 验证方式 | review_at | 与 learning-plan 衔接 |
|---|---|---|---|---|---|
| W1 11-30–12-06 | Kernel debug（`:10`，1→3；缺口“真实 oops/lockdep 案例”） | 在自有 VM/板卡复现一次真实 oops（可用故意越界的实验模块），完整读一次 lockdep 报告并给假设 | 案例复盘：oops 原文 + 假设 + 根因 + 5 行结论；能口述 `Oops` 各字段 | 2026-12-06 | 对应 Q4 行“能读 oops/lockdep 并给假设”（`learning-plan.md:10`）；同时处理 `career.yaml:21-24` 的 Q-2（review_at 12-04） |
| W2 12-07–12-13 | Linux 驱动/BSP probe/PM（`:9`，1→3） | 选一个平台驱动，追 probe 与 runtime PM 路径，定位一次 `EPROBE_DEFER` 或 suspend/resume 失败 | 一页证据化分析：内核源码 file:line + dmesg 片段 + 结论 | 2026-12-13 | 对应 Q4 行“能独立分析一个 probe/PM 问题”（`:9`） |
| W3 12-14–12-20 | 架构评审（`:12`，1→3） | 先以评审者身份审 T-003 这份约 50 行 diff（范围、接口契约、失败模式、可测试性），再对自有项目做一次真实 system architecture_review | 产出 `architecture.md` + `adr.md`：含 ≥1 个被否决选项与后果；review 至少 1 个阻塞项 | 2026-12-20 | 对应 Q4 行“完成 1 次真实系统 architecture_review”（`:11`） |
| W4 12-21–12-27 | Tech Lead + 管理（`:13-14`，1→3 / 0→2） | 用 tech_lead 角色对 T-003 做一次评审并落决策记录；读 1 本需求/干系人书并输出笔记 | `tech-lead-notes` + `decisions` 各 1 条；读书笔记含 3 条可迁移结论 + 跨行业对比 | 2026-12-27 | 对应 Q4 行“用 tech_lead 角色做 1 次评审”与“读 1 本书并输出笔记”（`:13-14`） |
| 季度收口 12-28–2027-01-05 | 复评（`:22-24` 的季度更新纪律） | 对照 `competency-map.md` 逐行写证据化分数变化；统计 Q4 五项完成率（<70% 则减负） | 更新后的 competency-map + 完成率表；每项分数变化附 1 条证据 | 2027-01-05 | 直接执行 `learning-plan.md:22-24` 的复评规则 |
| 日常（全周期） | 每周小训练（`learning-plan.md:18`） | 每周用 1 道 mentor 题（本周即 quiz.md 的 Q1-Q3）+ 1-3 个任务复盘 | 复盘落 `reflections/`；未解问题进 `questions/` 并按 review_at 复看 | 每周日，最后一轮 2027-01-10 | 对应“每周 1 次架构/管理小训练 + 1-3 复盘”（`:18-20`） |

**说明**：`thinking-profile.md` 仍是初始化模板（`:5`，待你逐项确认），建议在 W1 结束前确认“证据标准/输出结构”两节，否则后续 feedback 的“已验证”口径会漂移；`career.yaml:3-4` 的 `competency`/`learning` 为空数组，季度收口时应与 competency-map 对齐填入。本计划为建议稿，未写入任何文件。