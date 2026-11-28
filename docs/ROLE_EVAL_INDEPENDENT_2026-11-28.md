# P3-11 独立角色评估（试点 + 基础设施）

> 层级：L2 报告｜状态：🚧 试点完成；8 角色待真实任务｜日期：2026-11-28
> 上位：`docs/ROLES.md` §9、`docs/STATUS.md` §5/§7、`docs/DECISIONS.md` ADR-079
> 边界：不伪造分数；试点基于 T-005 真实产物；分数写在 `/tmp` lab 副本，不改个人 vault。

---

## 1. 结论

- Baseline coverage：**12 角色 × 5 场景 = 60/60**，`total_avg 11.0`（conductor 校准，不是独立评估）。
- 独立试点：reviewer/tester/git/manager × 5 = **20 条**，均分 **11.4**；证据来自 T-005 真实 handoff。
- 新增 `--label` 隔离与 `role eval coverage`；独立分数不覆盖 baseline。
- 其余 8 角色（architect/developer/mentor/product/project-analyst/requirement/tech_lead/user）**没有独立证据，暂不评分**。
- 新增 4 条契约测试；全量 **1630 passed + 1 skipped**。

## 2. 基础设施

```bash
# 独立评估写独立目录，不污染 baseline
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

## 4. 独立试点（T-005 证据）

来源：`/tmp/aiflow-real-vault/projects/realcrash/handoffs/T-20261127-005/`
（review.md、test-plan.md、test-run.json、commit-plan.md、commit-message.txt、branch-plan.md、management-plan.md、risk-register.md、stakeholder-map.md）。

| 角色 | R1 | R2 | R3 | R4 | R5 | 平均 |
|---|---:|---:|---:|---:|---:|---:|
| reviewer | 11 | 9 | 11 | 12 | 12 | **11.0** |
| tester | 12 | 12 | 12 | 9 | 12 | **11.4** |
| git | 12 | 12 | 11 | 10 | 12 | **11.4** |
| manager | 12 | 11 | 12 | 12 | 12 | **11.8** |

- 六维：reads_context / evidence / missed_risks / overreach / actionable / questions（0-2）。
- 低分原因：
  - reviewer RV2：T-005 review.md 未逐项列边界/异常，tester 承担了边界验证。
  - tester TST4：34/34 无失败，规格错 vs 代码错分类**未实际触发**。
  - git GIT4：branch-plan 有冲突策略，但**无真实冲突**。
  - manager MGR2：依赖链/环境清晰，但外部审批依赖未出现。
- 证据写在 `/tmp/aiflow-role-eval-independent/vault/roles/<r>/evals/independent-2026-11-28/`；未写入个人 vault。

## 5. 残余 / 下一步

- 这是 **desk evaluation**（基于产物），不是 live role run；置信度低于真实对话评估。
- 同一评估者（主 CC）完成，非第三方独立。
- 其余 8 角色需要真实任务产物后再评分；禁止无证据补分。
- 建议每个真实任务结束时：
  1. `aiflow role eval record ... --label independent-<date>`；
  2. 任务累计后 `coverage` 检查；
  3. 用户确认后再把 label 目录纳入 vault 备份。

---

_最后更新：2026-11-28｜P3-11 基础设施 + 4 角色试点；8 角色待真实任务。_