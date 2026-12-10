# Phase 1 执行计划（行走骨架）

> 层级：L2 计划｜状态：✅ 完成（P1-1~P1-10 + lab + 真实项目授权副本）｜日期：2026-11-27
> 上位：`docs/BLUEPRINT.md` §6、`docs/STATUS.md` §7、`ARCHITECTURE.md`
> 目标：把 Phase 0 的纸面契约变成可运行的行走骨架；不扩大角色数量，不做 UI/测试自动化/RAG 打包。
> 规则：每个 P1-x 是一个原子单元；完成 → 测试 → 文档 → 停下报告；不 commit/push 未确认。

---

## 0. Phase 1 验收（整体）

1. `aiflow project attach` 能在**不复制公司代码**的前提下建 `PROJECT.md`/`index.yaml`/`state.yaml`。
2. `state`/`handoff`/`role`/`playbook` CLI 可用，且 schema 校验实际执行（违约时失败）。
3. 记忆从 `data/workspaces` **move** 到 `vault/projects`，生成 `MIGRATION.md`，可回滚。
4. `clean --purge` 永不删 `vault/`；`company purge` 同时清 data 与 vault 项目。
5. `packs/linux` 有第一批知识文件；加载不靠改 Python 核心。
6. `architect` 帽子 + `architecture_review` 纸面可走。
7. 最小 Career 闭环（teach-back + thinking-profile + 一条复盘）可写。
8. 用一条真实 Linux 小功能跑通 `existing_code_onboarding` + `feature_development`。

**硬约束**：公司项目零写入；子 agent 默认只读；patch 由主 CC 应用；权威 diff 由项目 git 生成；所有契约有测试（V-6~V-8/V-11/V-12）。

---

## 1. 原子单元序列

### P1-1 `project attach`（第一优先）✅ 已完成（2026-11-27，V-11 9 tests）

**目标**：第一次项目对话建项目指示；代码只存指针。

- 新模块：`aiflow/tools/project.py`
  - `attach_project(code_root, name=None, company=None, docs_paths=None, dry_run=False)`
  - 复用 `init` 的项目类型/工具链探测，但**不写公司项目**；只写 `vault/` 与 `data/workspaces/`。
  - 产出：`vault/projects/index.yaml`、`vault/projects/<p>/PROJECT.md`、`vault/projects/<p>/state.yaml`。
  - `state.yaml` 必须通过 `docs/schema/state.schema.yaml`；`workspace.code_root` 只存指针。
  - 原子写（临时文件 + `os.replace`）；重复 attach 幂等（更新而非重复条目）。
- CLI：`aiflow project attach <code_root> [--name] [--company] [--docs-path] [--dry-run]`
- 测试：`tests/contract/test_project_attach.py`（V-11）
  - tmp `vault/` + tmp code dir；断言三文件生成、state 通过 schema、code_root 指针、二次 attach 幂等。
  - 断言 code dir `sha256+mtime` 前后一致（零写入）。
- 完成标准：V-11 测试通过；全量不回归。

### P1-2 `state` CLI ✅ 已完成（2026-11-27）

**目标**：主 CC 能读/改项目状态，阶段机被校验。

- 新模块：`aiflow/tools/state.py`
- CLI：`aiflow state show --project <p>`、`aiflow state set --project <p> --phase ... --role ... --mode ... --playbook ...`
- 校验：`state.schema.yaml` + 阶段转移表（与 `tests/contract/test_state_schema.py` 同源；把转移表抽到 `aiflow/core/state_machine.py`，测试导入它）。
- 原子写；写前备份（`state.yaml.bak`）；非法转移拒绝并给出允许集合。
- 测试：`tests/contract/test_state_cli.py`（V-3 扩展）。
- 依赖：P1-1。

### P1-3 `handoff` CLI ✅ 已完成（2026-11-27）

**目标**：交接物有 frontmatter、质量门、可检查。

- 新模块：`aiflow/tools/handoff.py`
- CLI：`aiflow handoff init --project <p> --task <id>`、`aiflow handoff check --project <p> --task <id> --next-stage <stage>`、`aiflow handoff list`
- 校验：`handoff.schema.yaml` + 质量门（与 `tests/contract/test_handoff_schema.py` 同源；把 gate 抽到 `aiflow/core/handoff_gate.py`）。
- 原子写；缺文件/状态不对 → 非零退出 + 明确缺项。
- 测试：`tests/contract/test_handoff_cli.py`（V-4 扩展）。
- 依赖：P1-1。

### P1-4 `role` / `playbook` CLI ✅ 已完成（2026-11-27）

**目标**：角色/剧本可列出、可校验、引用完整性被检查。

- 新模块：`aiflow/tools/roles.py`、`aiflow/tools/playbooks.py`
- CLI：`aiflow role list|show|validate`、`aiflow playbook list|show|validate`
- 校验：`role.schema.yaml`、`playbook.schema.yaml`；角色存在性；playbook 的 stage.role ∈ vault/roles ∪ {conductor}。
- 测试：`tests/contract/test_role_playbook_cli.py`（V-1/V-2 扩展）。
- 依赖：P1-1（vault 布局）。

### P1-5 记忆迁移 `data/workspaces` → `vault/projects` ✅ 已完成（2026-11-27）

**目标**：资产与缓存分离（ADR-065）。

- 新模块：`aiflow/tools/migrate.py`
- CLI：`aiflow project migrate --project <p> [--dry-run] [--rollback <manifest>]`
- 迁移：`knowledge/`、`cases/`、`references/` **move**；`profile.yaml`/`db`/`ledger`/`artifacts`/`collect`/`index` 留 data。
- 生成 `vault/projects/<p>/MIGRATION.md`：来源/时间/文件数/未迁项/回滚命令。
- 硬约束：迁移前要求 `--dry-run` 输出清单；真实公司数据必须用户确认；不复制公司代码/文档。
- 测试：`tests/contract/test_vault_migration.py`（V-7）。
- 依赖：P1-1。

### P1-6 clean / company purge 语义 ✅ 已完成（2026-11-27）

**目标**：`clean --purge` 只删 data；`company purge` 清 data + vault 项目。

- 修改：`aiflow/tools/company.py`、`aiflow/cli.py clean`
- 测试：`tests/contract/test_vault_clean_purge.py`（V-8）
  - 建 tmp `vault/projects/<p>` + data；`clean --purge` 后 vault 仍在；`company purge` 后两者都清。
- 依赖：P1-1。

### P1-7 Linux pack 第一批知识 ✅ 已完成（2026-11-27）

**目标**：`packs/linux` 从纸面变可用知识；只加文件不改核心。

- 目录：`packs/linux/areas/{driver_bsp,kernel_debug,userspace_qt}/`
  - `checklist.md`、`glossary.md`、`build-notes.md`、`debug-notes.md`（按真实 Linux 项目补，不写公司/芯片专有信息）。
- `pack.yaml` 的 `docs` 指向这些文件；`playbooks`/`roles` 引用不变。
- 测试：扩 `tests/contract/test_pack_schema.py`（引用路径存在、不越界）。
- 依赖：无（可与 P1-1 并行）。

### P1-8 `architect` 帽子 + `architecture_review` ✅ 已完成（2026-11-27）

**目标**：现有系统架构评审可走；不建正式 architect 角色（Phase 2）。

- 新纸面：`vault/playbooks/architecture_review.yaml`
  - stages：读代码/文档（project-analyst）→ 架构图/边界/接口/权衡（project-analyst）→ 风险/选项（reviewer）→ ADR/建议（conductor）。
- 帽子说明写入 conductor skill（`cc_skills/conductor/SKILL.md` 增加一节，或 `vault/roles/` 暂不建 architect）。
- 测试：现有 V-2 校验 playbook；新增一条 stage 角色引用检查（已覆盖）。
- 依赖：P1-4。

### P1-9 最小 Career 闭环 ✅ 已完成（2026-11-27）

**目标**：任务 + 学习并重的最小闭环。

- 模板：`vault/personal/thinking-profile.md`、`vault/personal/career/{reflections/,questions/}`
- 流程：主 CC 在任务结束提议 1-3 个 teach-back + 1 个架构视角 + 1 个跨行业对比；用户确认后写 `reflections/<date>-<task>.md`。
- 不做：完整 competency-map/learning-plan（Phase 2 补）。
- 测试：布局/模板存在性（轻量）。
- 依赖：无（文档/template 单元）。

### P1-10 跑通 2 条主闭环（Phase 1 验收）✅ 已完成（2026-11-27，lab + 真实项目授权副本）

**目标**：真实 Linux 小功能端到端。

- 场地：用户授权的真实 Linux 项目（或 `/tmp` 实验仓；不复制公司代码）。
- 路线：`existing_code_onboarding` → `feature_development`。
- 证据：`state.yaml`、`handoffs/`、`events.jsonl`、权威 diff、build/run、review、记忆候选。
- 产出：`docs/PHASE1_REPORT.md`（结果/成本/问题/回退）。
- 依赖：P1-1~P1-4 + P1-7。

---

## 2. 顺序与并行

```text
P1-1 ──> P1-2 ──> P1-4 ──> P1-8
  │        │
  ├──> P1-3
  ├──> P1-5 ──> P1-6
  └──> P1-10（需 P1-1~4 + P1-7）
P1-7（可并行）
P1-9（可并行，纯模板）
```

**先做**：P1-1（project attach）——它是所有 CLI 的落点；没有 vault 项目指示，state/handoff 无家。
**后做**：P1-10（验收）；P1-5 迁移涉及真实数据，放在 CLI 稳定后、用户备份后。

---

## 3. 测试与文档纪律

- 每个 P1-x 先写/确认契约测试（红），再实现（绿）；测试用 `tmp_path`，**不写真实 vault/data**。
- 新增 CLI 必须同时有：成功路径、非法输入、零写入/原子性至少各 1 条。
- 契约测试与 schema 单一来源：把 V-3 转移表、V-4 质量门抽到 `aiflow/core/`，测试与 CLI 共用。
- 每完成一个 P1-x：更新 `docs/STATUS.md` §1/§3/§5；必要时更新 `TESTING.md` §10。
- 不新增角色（Phase 1 只用 4 个 + conductor 帽子）；不建 UI/看板；不打包 RAG。

---

## 4. 风险与回退

| 风险 | 缓解 |
|---|---|
| `vault/` 是 gitignored 个人资产，CI 看不到实例 | 契约测试用 tmp 夹具；真实 vault 只做本地集成验证 |
| `project attach` 误写公司目录 | 只写 vault/data；测试断言 code_root checksum 不变；CLI 明确 `--dry-run` |
| 迁移丢数据 | 先 `--dry-run` 清单；生成 `MIGRATION.md` + 校验和；支持 rollback |
| CLI 与 schema 漂移 | 转移表/质量门抽到 core，二者共用；契约测试违约即失败 |
| 真实项目不可用/涉密 | 先用 `/tmp` lab；真实项目只在用户明确授权时读，零写入 |
| 范围膨胀 | 每个 P1-x 一个原子单元；FUTURE_BACKLOG 记录非 Phase 1 想法 |

**No-Go 条件**：V-11 attach 无法做到零写入；或 state/handoff CLI 无法在校验失败时拒绝；或迁移无法回滚。出现任一 → 停下问指挥官，不硬推。

---

## 5. 本轮不做的（明确）

- 不做正式 `architect`/`tech_lead`/`mentor` 角色（Phase 2）。
- 不做 UI/看板、测试自动化、RAG 打包。
- 不做公司规范库；不做公司文档自动复制。
- 不做多 Agent 自治/投票。
- 不合并 `cc_skills/roles/*` legacy（Phase 1 只建 4 新角色，旧文件归档）。

---

_最后更新：2026-11-27｜P1-1~P1-10 + lab + 真实项目授权副本完成；下一步 Phase 2。_