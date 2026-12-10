# Phase 2 执行计划（角色扩展 + 硬化 + 第二次验收）

> 层级：L2 计划｜状态：✅ 完成（P2-1~P2-12）｜日期：2026-11-27
> 上位：`docs/BLUEPRINT.md` §6、`docs/STATUS.md` §7、`docs/PHASE1_REPORT.md`、`docs/REAL_PROJECT_ACCEPTANCE.md`
> 目标：从“4 角色 + 2 主闭环”扩到架构/Tech Lead/导师与完整 Career；硬化 Phase 1 暴露的流程问题；跑第二个真实项目。
> 规则：每个 P2-x 一个原子单元；完成 → 测试 → 文档 → 停下报告；不 commit/push 未确认。

---

## 0. Phase 2 验收（整体）

1. `architect` 正式角色可用；`architecture_review` 使用该角色并通过契约测试。
2. `tech_lead` / `mentor` 角色可用（最小契约 + 5 场景评估）。
3. Career 完整：`competency-map.md` / `learning-plan.md` / `architecture/` / `management/` + `career.schema.yaml` + V-13。
4. 文档生成/补全：需求/设计/接口/测试/决策模板与流程可走（不新增重型角色）。
5. `packs/mcu` 第一批知识 + V-12 完整加载/requires 测试。
6. gate→state 原子转移：门失败时 state 不动（修复 Phase 1 两次暴露的问题）。
7. 记忆候选/写入流程可追溯（decisions/requirements/code-map/session）。
8. `aiflow export` 可导出 vault 项目 + profile 引用，按 confidentiality 脱敏（V-9）。
9. 只读看板：`aiflow dashboard` 读 state/events/handoffs，不控制 CC。
10. 角色评估：每个角色 5 场景打分并记录。
11. 第二个真实项目（授权副本）跑通 2 条主闭环；Phase 2 报告。
12. 可选需求/用户评审节点（ADR-063）纸面可用，默认关闭。

**硬约束**：公司项目零写入（除非授权副本）；子 agent 默认只读；patch 由主 CC 应用；权威 diff 由项目 git 生成；所有契约有测试。

---

## 1. 原子单元序列

### P2-1 gate → state 原子转移（第一优先，硬化）✅ 已完成（2026-11-27）

**问题**：Phase 1 两次出现 gate 失败但 `state set` 仍前进（shell 管道/分号掩盖 rc）。
**目标**：一次命令完成“校验 gate + 改 state”，失败不写 state。

- 新模块：`aiflow/tools/stage.py`（或扩展 `state.py`）
- CLI：`aiflow stage advance --project <p> --task <id> --next-stage <development|review|git> [--role] [--vault-root]`
  - 先 `handoff_gate.check_gate`；失败 → rc 1，不写 `state.yaml`。
  - 通过 → 在内存中更新 phase/role，原子写；写 `state.yaml.bak`。
  - 记录 `events.jsonl`（可选 `--event`）。
- 测试：`tests/contract/test_stage_advance.py`
  - gate 失败 → state 字节不变、无 backup；
  - gate 通过 → phase/role 更新；
  - 非法转移 → 拒绝；
  - CLI smoke。
- 依赖：无（P1-3 已完成）。

### P2-2 `architect` 正式角色 ✅ 已完成（2026-11-27）

**目标**：现有系统架构评审有正式角色，不只帽子。

- `vault/roles/architect/{role.yaml,SKILL.md,CHANGELOG.md,evals/scenarios.md}`
  - stages: `architecture`, `review`；输出 architecture/interfaces/adr/risks。
  - question protocol/budgets 同 4 角色；5 个 eval 场景。
- 更新 `vault/playbooks/architecture_review.yaml`：`scope/architecture` 用 `architect`（风险仍 reviewer）。
- CLI `role validate` 自动覆盖；V-1/V-2 测试实校。
- 评估：5 场景打分记录（`evals/scores.md`）。
- 依赖：P2-1（用原子 stage 跑评审）。

### P2-3 `tech_lead` + `mentor` 角色 ✅ 已完成（2026-11-27）

**目标**：架构决策/评审 + 学习教练的最小契约。

- `vault/roles/tech_lead/`：stages `architecture`, `review`；输出 `tech-lead-notes.md` / decisions / review。
- `vault/roles/mentor/`：stages `learning`；输出 quiz/feedback/learning-plan；读 competency/learning-plan。
- 5 场景评估各一份；`role validate` 通过。
- 依赖：P2-2（复用架构视角）。

### P2-4 Career 完整 + schema ✅ 已完成（2026-11-27）

**目标**：能力地图/学习计划/复盘/问题可积累、可校验。

- `vault/personal/career/`：`competency-map.md`、`learning-plan.md`、`architecture/`、`management/`（轻）。
- `docs/schema/career.schema.yaml` + `tests/contract/test_career_schema.py`（V-13）。
- mentor/architect `read_first` 加 competency/learning-plan。
- 边界：不含公司机密；导出时脱敏。
- 依赖：P2-3。

### P2-5 文档生成/补全 ✅ 已完成（2026-11-27）

**目标**：需求/设计/接口/测试/决策文档可生成/补全；不新增重型角色。

- 模板：`vault/templates/{requirement,design,interface,test-plan,decision}.md`（或 `packs/linux/templates/`）。
- 流程：project-analyst/architect/requirement 产出草稿 → 用户确认 → 写入 `vault/projects/<p>/docs/`。
- 测试：模板布局/必需章节；不自动复制公司文档。
- 依赖：P2-4（Career/文档边界）。

### P2-6 `packs/mcu` 第一批 ✅ 已完成（2026-11-27）

**目标**：MCU 行业包（第二优先）；只加文件不改核心。

- `packs/mcu/pack.yaml`：areas `iar`、`keil`、`jlink`、`serial`、`rtos`。
- `areas/*/checklist.md`、`build-notes.md`、`debug-notes.md`（通用，不含公司/芯片专有）。
- V-12 完整：加载 pack、`requires` 校验、引用存在；`packs/mcu` 只加文件。
- 依赖：无（可与 P2-2 并行）。

### P2-7 记忆候选/写入流程 ✅ 已完成（2026-11-27）

**目标**：任务结束的记忆可追溯、用户确认后落盘。

- 流程（conductor skill + `aiflow project remember` 可选）：
  - 候选：decisions/requirements/code-map/session，带 anchors/source/confidence；
  - 用户确认 → 写 `vault/projects/<p>/knowledge/`；
  - 不存聊天全文。
- 测试：候选结构、确认后写入、拒绝时不写。
- 依赖：P2-1。

### P2-8 `aiflow export` ✅ 已完成（2026-11-27）

**目标**：按项目导出 vault + profile 引用；脱敏；不导出代码。

- 新模块：`aiflow/tools/export.py`
- CLI：`aiflow export --project <p> [--out <tar.gz>] [--vault-root]`
- 导出：`PROJECT.md`/`state.yaml`/knowledge/requirements/standards/handoffs/cases/references 路径 + `execution.profile` 引用 + 角色/剧本版本；`docs/` 只含用户放置的；**不含公司代码**。
- 脱敏：按 `confidentiality`/内置规则。
- 测试：V-9（导出内容/脱敏/版本）。
- 依赖：P2-4（career 可选）。

### P2-9 只读看板 ✅ 已完成（2026-11-27）

**目标**：阶段/角色/时间/产物/待办可观测；不控制 CC。

- CLI：`aiflow dashboard --project <p> [--vault-root] [--html <path>]`
  - 读 `state.yaml` + `events.jsonl` + `handoffs/`；输出文本或静态 HTML。
  - 只读；不写项目、不控制 CC。
- 测试：事件/状态渲染、缺文件降级、无副作用。
- 依赖：P2-1（events 更完整）。

### P2-10 角色评估 harness ✅ 已完成（2026-11-27）

**目标**：每个角色 5 场景可重复评分。

- `tests/eval/` 或 `scripts/role_eval.py`：加载 `evals/scenarios.md`，记录分数（0-2 × 6 维）。
- 输出 `vault/roles/<role>/evals/scores.md`（本地，不入 git）。
- 测试：评分表结构；不调用 LLM（人工/CC 评估）。
- 依赖：P2-2/P2-3。

### P2-11 可选需求/用户评审节点 ✅ 已完成（2026-11-27）

**目标**：`requirement_review`（product）/`user_review`（user）纸面可选，默认关闭（ADR-063）。

- 新增 playbook 可选 stage 注释/示例；角色契约最小。
- 测试：默认流程不强制；开启时 schema/引用通过。
- 依赖：P2-5。

### P2-12 第二个真实项目验收 ✅ 已完成（2026-11-27）

**目标**：Phase 2 机制在真实项目（授权副本）上复验。

- 场地：另一个真实项目副本（`/tmp`，git init）或同一项目新功能；不写原目录。
- 流程：`existing_code_onboarding` + `feature_development` + 可选 `architecture_review`。
- 产出：`docs/PHASE2_REPORT.md`（结果/成本/问题/角色评估）。
- 依赖：P2-1~P2-4 + P2-6。

---

## 2. 顺序与并行

```text
P2-1 ──> P2-2 ──> P2-3 ──> P2-4 ──> P2-5 ──> P2-11
  │        │        │
  │        └──> P2-10
  ├──> P2-7
  ├──> P2-8（需 P2-4）
  └──> P2-9
P2-6（可并行）
P2-12（收尾，需 P2-1~P2-4 + P2-6）
```

**先做**：P2-1（修复 Phase 1 两次暴露的 gate/state 分裂）。
**再做**：P2-2 architect（12 个月主线）→ P2-3/P2-4。
**收尾**：P2-10/P2-12。

---

## 3. 测试与文档纪律

- 每个 P2-x 先写/确认契约测试；测试用 `tmp_path`，不写真实 vault/data/公司目录。
- 新角色/剧本必须过 `role validate` / `playbook validate`；5 场景评估记录。
- 每完成一个 P2-x：更新 `docs/STATUS.md` §1/§3/§5；必要时 `TESTING.md` §10。
- 不新增公司规范库；不把公司/芯片知识写进 `packs/`。
- 角色/剧本在 `vault/`（gitignored），测试对存在时实校、缺失时 skip。

---

## 4. 风险与回退

| 风险 | 缓解 |
|---|---|
| gate→state 原子仍不能保证（外部脚本绕过） | CLI 单入口 + 测试；conductor skill 强制只用 `stage advance` |
| 角色膨胀/角色剧场 | 先 3 个（architect/tech_lead/mentor），5 场景评估不过不建 |
| Career 层过重 | 可选、可降级 Lite；每任务 1-3 复盘 |
| export 泄密 | 内置脱敏 + 测试；默认只导出路径引用；用户确认 |
| 看板范围膨胀 | 只读、无编辑器；Phase 4 才考虑 UI |
| MCU pack 写窄 | 按真实 MCU 项目补；公司数据只进 vault |
| 第二项目不可用 | 授权副本或 lab；不复制原目录之外的数据 |

**No-Go 条件**：P2-1 无法做到门失败 state 不动；export 无法脱敏；角色评估无法复现。出现任一 → 停下问指挥官。

---

## 5. 明确不做（Phase 3+）

- `manager` 完整实现、汽车/制造/消费 pack、`new_project_architecture`/scaffold。
- 测试计划/脚本自动化、Git 模板、offline/air-gapped、文档重构。
- UI 编辑器、全自动测试、内嵌运行时、多 Agent 自治。

---

_最后更新：2026-11-27｜P2-1~P2-12 完成（Phase 2 完成）；下一步 Phase 3。_