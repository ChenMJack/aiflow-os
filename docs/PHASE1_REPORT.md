# Phase 1 验收报告（lab 端到端）

> 层级：L2 报告｜状态：✅ 完成（lab；真实副本见 `REAL_PROJECT_ACCEPTANCE.md`）｜日期：2026-11-27
> 上位：`docs/PHASE1_PLAN.md`、`docs/STATUS.md` §7
> 证据：`/tmp/aiflow-p1-vault/projects/p1lab/`（本地资产，不提交）；`/tmp/aiflow-p1-lab/`（自建，无公司代码）
> 边界：**这是 /tmp 自建 lab 的端到端，不是真实公司项目验收**；真实项目验收待做。

---

## 1. 结论

- Phase 1 的 10 个原子单元 P1-1~P1-10 已按计划完成。
- 用 `/tmp/aiflow-p1-lab`（C++17 `logscan`）跑通：
  `existing_code_onboarding` → `requirement` → `development` → `verify` → `review` → `test` → `done`。
- 新 CLI 全部实际参与：`project attach`、`state show/set`、`handoff init/check/list`、`role validate`、`playbook validate`。
- 契约门、权威 diff、build/run、独立复审均通过；全量测试 **1406 passed + 1 skipped**。
- 另在真实项目 `test-crash-app` 的**授权副本**上完成同样流程，见 `REAL_PROJECT_ACCEPTANCE.md`；原公司目录未修改。

---

## 2. 端到端任务

- 任务：`T-20261127-002` — 给 `logscan` 增加 `--json` 输出。
- 场地：`/tmp/aiflow-p1-lab`（git 初始化；基线 text 输出；`make test` 通过）。
- vault：`/tmp/aiflow-p1-vault`（复制 4 roles + 6 playbooks；项目 `p1lab`）。
- 流程：
  1. `project attach` 建 `PROJECT.md`/`state.yaml`/`index.yaml`（代码只存指针）。
  2. `role validate` → 4 roles；`playbook validate` → 6 playbooks。
  3. `state set --phase requirement --playbook existing_code_onboarding`；`handoff init`。
  4. project-analyst 只读分析 → `project-analysis.md`（8 个问题交 requirement 解决）。
  5. requirement 子 agent → `requirement.md` approved（D1-D8 / AC1-AC10，0 问题）。
  6. `handoff check --next-stage development` 通过；`state set --phase development`。
  7. developer 只回 unified diff；主 CC `git apply` → 权威 diff 74 行。
  8. `make clean && make` rc 0 无告警；`make test` rc 0；AC1-AC10 脚本 **0 failed**。
  9. `handoff check --next-stage review` 通过；reviewer 只读权威 diff → approved，0 blocking。
  10. `handoff check --next-stage git` 通过；state `review → test → done`（git 阶段未提交）。
  11. 记忆：`knowledge/sessions/2026-11-27-json.md`；复盘：`personal/career/reflections/2026-11-27-p1lab-json.md`。

---

## 3. P1-1~P1-10 结果

| 单元 | 结果 |
|---|---|
| P1-1 project attach | ✅ V-11 9 tests |
| P1-2 state CLI | ✅ V-3 扩展 12 tests（含 core/schema 漂移） |
| P1-3 handoff CLI | ✅ V-4 扩展 15 tests（含 core/契约门漂移） |
| P1-4 role/playbook CLI | ✅ 10 tests（真实 vault 实校） |
| P1-5 记忆迁移 | ✅ V-7 7 tests（dry-run/manifest/rollback/冲突） |
| P1-6 clean/purge | ✅ V-8 8 tests（vault 不删/company purge） |
| P1-7 Linux pack 第一批 | ✅ 9 个知识文件 + docs 存在/generic 测试 |
| P1-8 architect 帽子 | ✅ architecture_review + conductor §8 |
| P1-9 Career 模板 | ✅ thinking-profile + reflections/questions |
| P1-10 端到端 | ✅ 本报告 |

---

## 4. 运行中发现的问题

### 已修复

1. **handoff frontmatter 时间类型**：人工写的 `created_at` 未加引号时，YAML 解析成 `datetime`，gate 误判“非 ISO8601”。
   - 修复：`aiflow/core/handoff_gate.py` 接受带时区的 `datetime`；拒绝 naive datetime。
   - 测试：+2（`test_handoff_schema.py`）。
   - 建议：`handoff init` 生成的 task.md 已用 `yaml.safe_dump`（自动加引号），人工模板也应加引号。

### 未修复（记录）

2. **gate 与 state 独立推进**：一次 shell 管道掩盖了 `handoff check` 的 rc=1，`state set` 仍前进了。
   - 影响：state 可能领先于 handoff 质量门。
   - 建议：Phase 1 硬化——`state set --next-stage` 一体化，或 conductor 强制检查 rc（skill 已写，但无强制）。
3. **N1（reviewer）**：AC6 依赖 diff 之外的 `scan_file` 错误路径；`evidence/acceptance.log` 不在 reviewer allowlist。
   - 建议：reviewer 输入允许证据日志，或 verify.md 内联关键输出。
4. **N2**：`./logscan --json ""` 归为文件错误而非用法错误（仍 rc 2/stderr/empty stdout）。
5. **vault root 分裂**：lab 为隔离把 roles/playbooks 复制到 `/tmp/aiflow-p1-vault`；真实使用时 roles/playbooks/projects 应在同一 vault root。这是测试布置，不是产品缺陷，但需在 Phase 2 文档中说明。
6. **审查者与证据**：reviewer 只能读权威 diff；构建/验收日志需主 CC 转述或授权读取。

---

## 5. 成本与证据

- 子 agent：project-analyst 1、requirement 1、developer 1、reviewer 1；均只读、报告返回。
- 复审循环：1 次，0 blocking。
- 证据（不提交）：
  - `/tmp/aiflow-p1-vault/projects/p1lab/handoffs/T-20261127-002/`（9 个交接物 + diff）
  - `evidence/{build.log,acceptance.log,verify_logscan.py}`
  - `events.jsonl`（onboarding→done）
  - `/tmp/aiflow-p1-lab/`（patch 已应用未提交）

---

## 6. 下一步

1. ~~真实 Linux 项目验收~~：已在 `test-crash-app` 授权副本完成（`REAL_PROJECT_ACCEPTANCE.md`）；原目录未修改。若要落地原项目，需你另行授权 patch/分支。
2. **Phase 2 计划**：architect 正式角色、tech_lead/mentor、Career 层完整、文档生成、MCU pack、复审回退/记忆/看板、角色评估。
3. 硬化项：gate→state 原子转移、reviewer 证据读取、`--json ""` 分类。

---

_最后更新：2026-11-27｜Phase 1 lab + 真实项目授权副本完成；下一步 Phase 2。_