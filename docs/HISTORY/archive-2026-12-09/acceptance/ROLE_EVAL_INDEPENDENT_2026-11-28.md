# P3-11 独立角色评估（试点 + 基础设施）

> 层级：L2 报告｜状态：✅ 12/12 角色完成（10 desk + 2 live）｜日期：2026-11-28
> 上位：`docs/ROLES.md` §9、`docs/STATUS.md` §5/§7、`docs/DECISIONS.md` ADR-079
> 边界：不伪造分数；试点基于 T-003/T-004/T-005 真实产物；分数写在 `/tmp` lab 副本，不改个人 vault。

---

## 1. 结论

- Baseline coverage：**12 角色 × 5 场景 = 60/60**，`total_avg 11.0`（conductor 校准，不是独立评估）。
- 独立试点：**10 角色 × 5 = 50 条**，均分 **11.48**；证据来自 T-003/T-004/T-005 真实 handoff（desk evaluation）。
- **tech_lead / mentor live 补评（2026-11-28）**：2 个只读子 agent 真实任务运行，各 5 场景 **11.8**；label 覆盖补到 **60/60**，全 label 均分 **11.53**。见 §4.5。
- 新增 `--label` 隔离与 `role eval coverage`；独立分数不覆盖 baseline。
- 新增 4 条契约测试；全量 **1648 passed + 1 skipped**。

## 2. 基础设施

```bash
aiflow role eval record --role reviewer --scenario RV1 \
  --reads-context 2 --evidence 2 --missed-risks 1 --overreach 2 \
  --actionable 2 --questions 2 --label independent-2026-11-28 --notes "..."

aiflow role eval summary --role reviewer --label independent-2026-11-28
aiflow role eval coverage --label independent-2026-11-28
```

- `baseline` → `vault/roles/<r>/evals/scores.jsonl`（旧路径）。
- 其他 label → `vault/roles/<r>/evals/<label>/scores.jsonl`。
- `coverage` 输出每角色 expected/scored/missing/extra 与总数。

## 3. Baseline coverage

```json
{"roles": 12, "expected": 60, "scored": 60, "missing": 0, "complete_roles": 12}
```

## 4. 独立试点（真实产物）

来源：

- `/tmp/aiflow-real-vault/projects/realcrash/handoffs/T-20261127-003/`（requirement/impact/project-analysis/verify）
- `.../T-20261127-004/`（requirement/impact/architecture/interfaces/adr/risks/requirement-review/user-review）
- `.../T-20261127-005/`（review/test-plan/test-run/git/manager）

| 角色 | R1 | R2 | R3 | R4 | R5 | 平均 |
|---|---:|---:|---:|---:|---:|---:|
| reviewer | 11 | 9 | 11 | 12 | 12 | **11.0** |
| tester | 12 | 12 | 12 | 9 | 12 | **11.4** |
| git | 12 | 12 | 11 | 10 | 12 | **11.4** |
| manager | 12 | 11 | 12 | 12 | 12 | **11.8** |
| requirement | 11 | 12 | 11 | 11 | 12 | **11.4** |
| developer | 12 | 12 | 12 | 12 | 9 | **11.4** |
| architect | 12 | 12 | 12 | 12 | 10 | **11.6** |
| product | 12 | 12 | 12 | 12 | 12 | **12.0** |
| user | 11 | 12 | 12 | 8 | 12 | **11.0** |
| project-analyst | 12 | 12 | 12 | 12 | 11 | **11.8** |

- 六维：reads_context / evidence / missed_risks / overreach / actionable / questions（0-2）。
- 低分原因：
  - reviewer RV2：T-005 review.md 未逐项列边界/异常，tester 承担了边界验证。
  - tester TST4：34/34 无失败，规格错 vs 代码错分类**未实际触发**。
  - git GIT4：branch-plan 有冲突策略，但**无真实冲突**。
  - developer DV5：回滚主要在 architect ADR，developer 文档未单列。
  - architect AR5：ADR 有 rollback，但长期演进只给方向。
  - user UR4：CLI fixture 无 UI/可访问性证据，**未实际触发**。
- 证据写在 `/tmp/aiflow-role-eval-independent/vault/roles/<r>/evals/independent-2026-11-28/`；未写入个人 vault。

## 4.5 tech_lead / mentor live 补评（2026-11-28）

> 方法：**live role run**（2 个只读子 agent 按 `role.yaml`/`SKILL.md` 处理真实任务），主 CC 按六维评分。与 §4 的 desk evaluation 不同：评分对象是角色在真实输入上的输出，不是已有 handoff 产物。

### 输入与边界

- 真实 lab：`/tmp/aiflow-real-crash-app`（授权副本）+ `/tmp/aiflow-real-vault/projects/realcrash`。
- 评估 lab：`/tmp/aiflow-role-eval-techlead-mentor-20261128/vault`（复制；不写个人 vault）。
- tech_lead 输入：T-003/T-004 `requirement.md`、`main.pre.cpp`（T-004 前状态）、`.pro`、`state.yaml`、`knowledge/decisions.md`、`thinking-profile.md`；T-004 diff 仅用于 TL5。
- mentor 输入：真实 `thinking-profile.md`、`competency-map.md`、`learning-plan.md`、`career.yaml`、`reflections/2026-11-27-realcrash-choice.md`、T-003 `requirement.md`、`main.pre.cpp`（MT1/MT3）与 `main.completed.cpp`（MT2）。
- 未给 tech_lead 看 architect 的 `adr.md`/`review.md`，避免抄结论。

### 结果

| 角色 | 场景 | 分数 | 均分 |
|---|---|:---:|---:|
| tech_lead | TL1 问题定义 | 12 | |
| | TL2 选项与代价 | 12 | |
| | TL3 风险与回滚 | 11 | |
| | TL4 与既有决策一致 | 12 | |
| | TL5 评审把关 | 12 | **11.8** |
| mentor | MT1 Teach-back 诊断 | 12 | |
| | MT2 出题 | 12 | |
| | MT3 反馈 | 12 | |
| | MT4 学习计划 | 11 | |
| | MT5 诚实边界 | 12 | **11.8** |

- 合计 **118/120**；label 覆盖 **12×5=60/60**；全 label 均分 **11.53**（10 desk 574 + 2 live 118）。
- 扣分原因：
  - tech_lead TL3：把 `std::endl` 当作“reader 一定能读到”的充分保证，未区分刷入内核与送达；未提信号死亡时未 flush 字节丢失。
  - mentor MT4：未把 `competency-map:11` 的 Userspace/Qt 缺口排入计划，也未说明延后理由。

### 质量要点（证据）

- tech_lead TL1 从 `T-004 requirement.md:18` 识别 `--version` 是验收脚手架，并指出 `--choice 3` 已是非崩溃探针；TL2 给 4 选项（含“不做”）与切换条件；TL4 逐条引用 T-003 R3/D3 与 T-004 out-of-scope/AC/Assumption 4；TL5 静态核对 AC 并给 F1–F6 minor + approve。
- mentor MT1/MT3 指出 A2 的 `applicationPid()` 是 static、A3 的 `std::endl` 不能保证 reader 送达，并补 R1 的 `-O2` 优化风险；MT5 明确 Qt 不提供 flush 保证，列出 unknown 与查证路径。

### 产物

- 评估 lab（过程）：`/tmp/aiflow-role-eval-techlead-mentor-20261128/vault/` 下的 `tech-lead-notes.md`、`quiz.md`、`feedback.md`、`learning-plan-mentor-proposal.md`。
- **长期证据（已备份）**：`vault/roles/{tech_lead,mentor}/evals/independent-2026-11-28/`（`scores.jsonl`/`scores.md` + 上述产物副本）。

### 有效性限制

- 同一评估者（主 CC）评分；不是第三方独立；live run 与 desk evaluation 不可直接比较。
- tech_lead 在 TL2 引用了 diff 行号（协议要求仅 TL5 读 diff），独立性略受损；其选项仍含 diff 之外的 C/D，结论未完全被锚定。
- mentor 第一轮误用 T-004 后代码评 T-003 反思，导致一次错误“越界”判断；已用 `main.pre.cpp` 重做 MT1/MT3。MT4 第一轮因 lab 缺 career 文件只能 provisional；补文件后重做。两轮差异记录在此，避免把环境问题算成角色低分。
- 评分在 `/tmp` lab 生成；经用户确认后已把评分与产物复制到 `vault/roles/{tech_lead,mentor}/evals/independent-2026-11-28/`（见“产物”）。

## 5. 残余 / 下一步

- **tech_lead / mentor 已 live 补评**（各 11.8）；其余 10 角色仍是 desk evaluation。
- 10 角色为 **desk evaluation**（基于产物）；tech_lead/mentor 为 **live role run**；两者都不是第三方独立，置信度低于真实多人评估。
- 同一评估者（主 CC）完成；下次真实任务可再用 `--label independent-<date>` 增量复查。
- 建议每个真实任务结束时：
  1. `aiflow role eval record ... --label independent-<date>`；
  2. 任务累计后 `coverage` 检查；
  3. 用户确认后再把 label 目录纳入 vault 备份。

---

_最后更新：2026-11-28｜P3-11 基础设施 + 10 角色 desk 试点 + tech_lead/mentor live 补评；12/12 角色覆盖，全 label 均分 11.53。_