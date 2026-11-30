# Career mentor 闭环与季度复评（计划）

> 层级：L2 计划｜状态：✅ 已实现（10 条契约测试，2026-11-30）｜最后更新：2026-11-30
> 上位：`docs/DECISIONS.md` ADR-082、`docs/ROLES.md` §5/§12、`docs/PLAYBOOKS.md` §11.6
> 边界：确定性 CLI；不调用 LLM；默认 dry-run；只写 `vault/personal/career/`。

---

## 1. 要解决的问题

Career 已有：`career.yaml` + schema、competency-map、learning-plan、`career reflect`、open questions、mentor 角色契约。
缺的是**闭环**：

- 哪些问题/学习项到期了？
- 什么时候该开一次 mentor 会话？会话结束后反馈和计划是否真的更新？
- 季度复评是否做过？地图/计划是否陈旧？

---

## 2. 范围

### 做

1. `aiflow career due [--as-of YYYY-MM-DD]`
   - 只读：到期 open questions、到期 todo/in_progress learning、最近复盘、季度复评是否到期、地图/计划 mtime 是否超过 90 天。
2. `aiflow career mentor open [--date YYYY-MM-DD] [--force] [--yes]`
   - 生成 `mentor/<date>/packet.md`；登记 open session。
3. `aiflow career mentor close --date ... --feedback PATH [--summary ...] [--yes]`
   - 校验 feedback 在 `mentor/<date>/` 下；记录 closed_at/summary；学习计划未更新时 warning。
4. `aiflow career review [--quarter YYYY-Qn] [--summary ...] [--force] [--yes]`
   - 生成 `reviews/<quarter>.md`；登记 `reviews`；地图/计划陈旧时 warning；不自动改等级。
5. `aiflow career question --id ... --status answered|dropped [--note ...] [--yes]`
   - 关闭问题；写 `questions/<id>.md`。
6. `aiflow career learning --id ... --status ... [--topic ...] [--review-at ...] [--yes]`
   - 增/改学习项；写 manifest。
7. `aiflow career import [--competency PATH] [--learning PATH] [--review-at ...] [--yes]`
   - 从 `competency-map.md` / `learning-plan.md` 的 Markdown 表格确定性同步；只增/改，不删除；默认 dry-run。

### 不做

- 不调用 LLM、不自动打分、不自动改 competency level。
- 不做调度器/后台提醒；`due` 由主 CC 或用户主动调用。
- 不写公司项目；不存公司机密。
- 不把 Career 变成数据库或 workflow engine。

---

## 3. Schema 变更（可选字段，不破坏旧文件）

`docs/schema/career.schema.yaml` 增加：

```yaml
reviews:
  type: array
  items:
    required: [id, quarter, date, path, summary, status]
    properties:
      id: string
      quarter: ^\d{4}-Q[1-4]$
      date: YYYY-MM-DD
      path: string
      summary: string
      status: enum [done, partial]
mentor_sessions:
  type: array
  items:
    required: [id, date, status, packet]
    properties:
      id: string
      date: YYYY-MM-DD
      status: enum [open, closed]
      packet: string
      feedback: string|null
      closed_at: string|null
      summary: string|null
```

- 顶层 `required` 不变；旧 `career.yaml` 由 loader `setdefault` 补空数组。
- `version` 仍为 1；不需要迁移。

---

## 4. 文件布局

```text
vault/personal/career/
├── career.yaml
├── mentor/<date>/packet.md
├── mentor/<date>/feedback.md      # mentor/CC 写；close 只校验
├── reviews/<YYYY-Qn>.md
└── questions/<id>.md              # question 关闭时写
```

`packet.md` 内容（确定性，不含 LLM 生成）：
- 日期/as_of、到期问题、到期学习项、最近 5 条复盘摘要；
- 建议的 mentor 流程（先问、再给证据、最后更新计划）；
- 空白 `feedback.md` 路径提示。

---

## 5. 测试计划（先写测试）

`tests/contract/test_career_mentor.py`：

1. `due`：固定 as_of，正确区分到期/未到期问题与学习项；只读不写。
2. `mentor open`：dry-run 不写；`--yes` 写 packet + `mentor_sessions` open；重复日期拒绝，`--force` 覆盖。
3. `mentor close`：缺 session/feedback 拒绝；路径穿越拒绝；feedback 存在时 closed；`learning-plan.md` 未更新时 warning。
4. `review`：默认当前季度；写 `reviews/<quarter>.md` + manifest；重复季度拒绝，`--force` 更新；地图/计划陈旧 warning。
5. `question`：answered/dropped；写 `questions/<id>.md`；未知 id/非法 status 拒绝。
6. `learning`：新增/更新；非法 status/日期拒绝；schema 通过。
7. `status`：包含 due 计数、最近 review/mentor。
8. CLI 路由：`career due` / `mentor open|close` / `review` / `question` / `learning` / `import`。
9. 无痕：只写 vault，不写项目/CWD。
10. schema：旧 manifest 无新字段仍通过；新字段校验。

现有 `tests/contract/test_career_cli.py`、`test_career_schema.py` 回归。

---

## 6. 实施顺序

1. **[完成]** ADR-082 + 本计划。
2. **[完成]** schema + loader/defaults + `due` + tests。
3. **[完成]** `mentor open|close` + tests。
4. **[完成]** `review` + tests。
5. **[完成]** `question` / `learning` + tests。
6. **[完成]** CLI 路由 + `import` + 文档/STATUS 回写；全量 **1670 passed + 1 skipped**、fast **1502 passed / 169 deselected**。

证据：`tests/contract/test_career_mentor.py`、`aiflow/tools/career.py`、`aiflow/cli.py`。

---

_最后更新：2026-11-30｜P5-1 已实现；10 条契约测试。_