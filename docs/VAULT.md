# Vault：资产、状态、交接、记忆

> **Reference，非路线**：数据/字段以本文为准；价值判据见 `docs/THESIS.md` §6。

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-12-02
> **`vault/` 已建（roles/playbooks/projects/personal，gitignored）；项目记忆已迁到 `vault/projects/<p>/`；`data/workspaces/` 只留 profile/db/ledger/artifacts。**
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（谁写）、`ROLES.md`（谁读/写）、`PLAYBOOKS.md`（何时写）

---

## 1. Vault 结构

```
aiflow/                         # 仓库根
├── aiflow/                     # Python 代码
├── packs/                      # 行业包（核心知识，git 跟踪）
│   ├── linux/                  # driver/BSP、kernel-debug、userspace/Qt
│   └── mcu/                    # IAR/Keil/JLink/串口/RTOS（Phase 2）
├── vault/                      # 你的资产（单独携带；不是 Python 包）
│   ├── roles/                  # 角色（全局，跨公司复用）
│   ├── skills/                 # 跨角色 skill 包（怎么做；P3）
│   ├── playbooks/              # 剧本（全局）
│   ├── projects/               # 项目记忆（每个项目一个目录）
│   │   ├── index.yaml           # 项目注册表：代码路径 → 项目目录
│   │   └── <project>/
│   │       ├── PROJECT.md       # 人读项目指示（代码/文档路径/profile 指针）
│   │       ├── state.yaml       # 机器指针（workspace/phase/task）
│   │       ├── knowledge/
│   │       ├── requirements/
│   │       ├── standards/
│   │       ├── handoffs/
│   │       ├── cases/
│   │       ├── references/      # 默认只登记路径；--copy 才复制
│   │       ├── docs/            # 你手动放置的文档；aiflow 只读不自动复制
│   │       ├── .locks/          # stage 锁（UI P1；心跳过期可接管）
│   │       └── events.jsonl
│   ├── .history/               # 编辑版本/ pending 草稿 / applied
│   ├── companies/              # 公司级规则/知识（新，按需；见 COMPANY_CONTEXT_MODEL）
│   │   └── <company>/rules/
│   ├── personal/               # 跨项目个人知识（thinking-profile.md + defaults.yaml + career/）
│   └── exports/                # 导出包
├── data/                       # 运行时缓存/执行配置/DB/RAG（可大，可外置）
└── ...
```

**`packs/` 是核心知识/契约，git 跟踪；`vault/` 是个人资产/公司记忆，git-ignored。不要把公司数据放进 `packs/`。**

### 1.1 全局 vs 项目

- `vault/roles/`、`vault/playbooks/`：跨公司复用的个人资产。
- `vault/projects/<project>/`：公司/项目记忆，含公司规范与决策。
- **项目指示**：`vault/projects/index.yaml`（代码路径 → 项目目录）+ `<p>/PROJECT.md`（人读）+ `state.yaml`（机器）；**代码只存指针，不复制**。
- **文档**：默认读原路径（`references/index.json` 只记路径）；你也可以手动把文档放 `vault/projects/<p>/docs/`；aiflow **不自动复制**。
- `vault/personal/`：跨公司可复用经验（调试套路/架构模式/角色心得/思维画像）+ `defaults.yaml`（个人默认：交互/平台/确认阈值）+ `career/`（能力地图/学习计划/复盘/问题），显式提升，不含公司机密。
- `vault/companies/<company>/rules/`：公司级规则（standards/limits/permissions，按需；只存派生规则+路径引用，不复制公司原文）。
- **多项目**：每个项目独立 `state.yaml`/`handoffs/`；可同时开多个主 CC，互不干扰。

### 1.2 存储分工（v4.1 统一）

| 位置 | 内容 | 性质 |
|---|---|---|
| `vault/projects/<p>/` | PROJECT/state/knowledge/requirements/standards/handoffs/cases/references/docs/events | **资产**，不可丢 |
| `vault/projects/<p>/docs/` | 你手动放置的文档 | **可读资产**；aiflow 不自动复制 |
| `data/workspaces/<p>_<hash>/` | profile/db/ledger/artifacts/collect/index/构建目录 | **执行配置/缓存**；可重建（profile 需重填物理事实） |
| `data/models/`、`data/rag_db/` | RAG 模型/索引 | **可重下载/重建** |
| `vault/personal/` | 跨项目经验 + `thinking-profile.md` | **资产** |

- **代码永不复制**：`workspace.code_root` 指向 git 克隆处；VS Code + CC + aiflow 在原项目打开。
- **文档读原路径或你放置的 `docs/`**：`references/index.json` 只登记路径；aiflow 不自动复制；`reference add --copy` 仅用于允许复制的资料。
- `profile.yaml` 属于执行层，默认留在 `data/workspaces/`；`state.yaml` 只记录 `execution.profile` 路径，**不在 vault 复制第二份 profile**。
- `clean --purge --global-cache` 只删 `data/`，**永不删 `vault/`**。
- `company purge` 同时清 `<data_root>/workspaces` 与 `vault/projects/<company>`（已实现）。

### 1.3 备份与换公司

- `vault/` **git-ignored**，与代码分离；`git pull` 不覆盖资产。
- 本仓库 `.gitignore` 已加入 `vault/`（改动仍需指挥官批准）；公司项目的 `.gitignore` 永不改。
- 单独私有仓库/U 盘备份 `vault/`；代码仓库保持干净。
- `data/` 是缓存，可删；`vault/` 是资产，不可丢。
- 大包（RAG 模型/wheels）放云/U 盘，按需挂载。

---

## 2. State：`state.yaml`

> **Schema 落点**：`docs/schema/{state,role,playbook,handoff,pack}.schema.yaml`（核心契约，版本化）；`vault/` 只放实例数据，不放 schema。

```yaml
version: 1
project:
  name: test_camera_qt
  company: X
  root: /opt/App/Face_app/0_testcam/test_camera_qt   # 公司代码原路径；不复制
  phase: code_init
  goals: []
  stack: [qt-qmake, cpp]
  constraints: [no-trace, company-standards]
  open_questions:
    - id: Q1
      text: 目标板 IP / 服务名是什么？
      owner: human
      status: open
  active_task: T-20261127-001
  active_stage: requirement      # playbook 当前 stage；phase 只表示生命周期
  roles_used: [project-analyst]
  playbook: feature_development
  route_overrides: []
  git_profile: company-default
  model_policy: default
  execution:
    profile: data/workspaces/test_camera_qt_<hash>/profile.yaml  # 执行层 profile 的唯一来源
  updated_at: 2026-11-27
workspace:
  code_root: /opt/App/Face_app/0_testcam/test_camera_qt    # 只读指针；永不复制
  docs_mode: readonly          # readonly | local | mixed
  docs_paths:
    - /opt/App/Face_app/0_testcam/docs                     # 读原路径
    - vault/projects/test_camera_qt/docs                   # 你手动放置的文档
  copy_policy: never_auto      # aiflow 不自动复制；--copy 仅显式
mode: standard                 # lite | standard | field | architecture | compliance | consulting | personal
industry: linux                # linux | mcu | automotive | manufacturing | consumer | industrial
# mode/industry 同时决定默认预算；覆盖：vault/personal/budgets.yaml 的 modes/industries.max_tool_calls/max_tokens（多个上限取最严格）。
role: developer                # 当前工作角色/帽子；roles_used 是历史。枚举：project-analyst | requirement | developer | debugger | reviewer | architect | tech_lead | mentor | manager | tester | product | user | git
```

### 2.1 阶段

```text
docs_only → code_init → requirement → development → review → test → done
任意状态 → blocked（缺信息/权限/硬件）
done/maintenance → requirement（新需求/回归）
```

### 2.2 事件

`events.jsonl`：

```json
{"ts":"2026-11-27T10:00:00+08:00","task_id":"T1","stage":"requirement","role":"requirement","event":"start"}
{"ts":"...","event":"question","questions":[...]}
{"ts":"...","event":"artifact","artifacts":["handoffs/T1/requirement.md"]}
{"ts":"...","event":"end","status":"done","tokens_estimate":1200}
```

### 2.3 Checkpoint / 恢复

- 每个 stage 结束写 checkpoint。
- 新主 CC 读 `state` + `handoffs/` 继续。
- 恢复时先说明：任务/当前 stage/已完成/待办。

### 2.4 项目指示（第一次项目对话创建）

> 对应你的“aiflow 目录下有个指示”：代码不动，aiflow 只建指针。

- `vault/projects/index.yaml`：项目注册表。按代码路径/项目名找到项目目录；类似现有 `data/workspaces/index.json`。
- `vault/projects/<p>/PROJECT.md`：人读指示——项目名/公司/代码根/文档路径/profile 路径/最后更新。
- `vault/projects/<p>/state.yaml`：机器指针——`project.root`、`workspace.code_root`、`workspace.docs_paths`、`execution.profile`。
- **创建方式**：`aiflow project attach <code-root>` 已实现；`aiflow init` 写 `data/workspaces` profile，`project attach` 建 vault 指示。
- **代码不复制**；文档默认读原路径，或你手动放 `docs/`。

`vault/projects/index.yaml` 示例：

```yaml
version: 1
projects:
  - name: D500
    company: X
    code_root: E:/Temp_MJ/D500/main/V218
    vault_dir: vault/projects/D500
    profile: data/workspaces/D500_<hash>/profile.yaml
    docs_mode: readonly
```

`PROJECT.md` 示例（人读）：

```markdown
# PROJECT: D500
- company: X
- code_root: E:/Temp_MJ/D500/main/V218   （只读指针，不复制）
- docs:
  - E:/Temp_MJ/D500/docs                  （读原路径）
  - vault/projects/D500/docs              （你手动放置）
- profile: data/workspaces/D500_<hash>/profile.yaml
- mode: standard
- industry: mcu
- role: developer
- playbook: feature_development
- phase: code_init
- active_task: T-20261127-001
- active_stage: requirement
- last_updated: 2026-11-27
```

---

## 3. Handoff：任务交接

你之前说的“角色之间用 tmp 共享”，落地为 `handoffs/<task_id>/`：**持久、可追溯、可校验**；不用 `/tmp`（会丢、不可追溯）。需求角色写 `requirement.md`，开发角色写 `impact.md`/`diff.patch`/`code-notes.md`，复审读这些并写 `review.md`。

### 3.1 目录

```
handoffs/<task_id>/
├── requirement.md
├── impact.md
├── diff.patch
├── code-notes.md
├── review.md
├── test-plan.md
├── test-run.json
└── summary.md
```

`summary.md` 是**恢复入口**：新会话先读它，需要细节再读其他产物；`aiflow handoff list` 的 `entry` 字段会标出。Ad-hoc 跟进（playbook 没有对应 stage）用 `aiflow handoff add --project <p> --task <t> --file <report.md> --role <role>`，自动补/保留 frontmatter。

### 3.2 Frontmatter

```yaml
---
task_id: T-20261127-001
author_role: developer
created_at: 2026-11-27T10:00:00+08:00
status: ready_for_review
evidence_refs: [collect_..., build_...]
confidence: verified
---
```

没有 frontmatter 不算交接；下一角色可以拒绝读取。

`task.md` 的任务级 status：playbook 进行中保持 `draft`；所有 stage 完成才 `done`。单个 stage 的完成状态写在对应产物（如 `architecture.md`）的 frontmatter。

### 3.3 质量门

- 需求完成：`requirement.md` + `summary.md`。
- 开发完成：`impact.md` + `diff.patch` + `code-notes.md` + build/run 结果。
- 复审完成：`review.md` + status。
- 测试完成：`test-plan.md` + `test-run.json`（Phase 3 后）。
- 提交前：复审通过 + 测试结果（或明确豁免）。

### 3.4 变更记录（patch / direct）

**默认 patch-based：**

1. developer 读代码，写 `impact.md`；
2. 返回 `diff.patch` + `code-notes.md` + 验证建议；
3. 主 CC 过 policy/gate，应用 patch；
4. 主 CC 用 `git diff` 生成**权威 diff**；
5. 主 CC 执行 build/run/debug；写 `verify.md`；
6. 通过后才进复审；
7. 复审读权威 diff，不看开发角色的口头描述。

**后续可选 direct 模式：**

- developer 直接改代码；
- 主 CC 改前/改后捕获 `git diff`；
- developer 必须写 `code-notes.md`；
- 复审仍读权威 diff；
- 适用于：子 agent 有安全写权限、项目有 git、你允许直接改。

**硬要求**：没有权威 diff，不进复审。

### 3.5 代码中转记忆

developer 写 `code-notes.md`：

- 改了哪些文件/函数；
- 依赖关系；
- 关键假设；
- 构建/运行/调试命令；
- 未覆盖/风险。

复审读它；后续任务可检索；可复用的提升为 `knowledge/code-map.md`。

---

## 4. Memory：记忆

**记忆随项目深度增长**：先写摘要/锚点，详情按需补；该精简的精简，该详细的详细。项目越深，记忆越全面，但检索始终先走锚点/摘要。

### 4.1 以决策为中心

| 类型 | 内容 | 例子 |
|---|---|---|
| **facts** | 项目事实 | 技术栈、入口、构建命令、板子 IP |
| **decisions** | 决策与理由 | 为什么 qmake、排除什么、何时复评 |
| **requirements** | 需求与验收 | REQ-001、状态、验收标准 |
| **standards** | 规范 | 命名、错误码、提交格式、评审清单 |
| **handoffs** | 任务交接 | 需求/影响/diff/评审/测试 |
| **cases** | 案例 | 症状、证据、根因、修复、验证 |
| **references** | 资料 | PDF/日志/图片路径 + 元数据 |
| **personal** | 跨项目经验 | 调试套路、架构模式、角色心得 |

### 4.2 每条记忆的结构

```yaml
---
id: DEC-003
type: decision
title: 目标构建使用交叉 qmake，不传 -sysroot
summary: sysroot 由 kit 的 mkspec/QT_SYSROOT 注入；不要向 qmake 传 -sysroot。
anchors:
  tags: [build, qmake, cross-compile, sysroot]
  symbols: [QT_SYSROOT, qmake]
  files: [profile.yaml, build_qmake.py]
  requirements: []
source: 文档 §3.2 + build 实测
confidence: verified
author_role: project-analyst
company: X
confidentiality: internal
created_at: 2026-11-26
review_at: 2027-02-26
---
（详情：背景、选项、代价、复评条件）
```

**原则**：

- **摘要短**（1-3 行，给检索/快速读）；
- **详情长**（背景/证据/选项/代价，给深读）；
- **锚点全**（tags/symbols/files/requirements），方便搜索和关联；
- **来源清**（谁写的、什么时候、什么证据）；
- **可复评**（review_at）。

### 4.3 检索顺序

`state` → `resume` 恢复包（最近 `memory.jsonl` + `summary.md`）→ `decisions` → `my-understanding` → `requirements` → `standards` → `handoffs` → `cases` → `references` → 代码/RAG → 网络。

**先读人做的决定，再读机器索引的片段。**

### 4.4 写入策略

- 任务结束时，主 CC 生成**记忆候选**（带 source/anchor/摘要），你确认后写。
- 不自动写聊天全文。
- 只归档本次需求相关、做过/查过/理解过的内容：
  - `requirements/REQ-xxx.md`（最终需求）
  - `knowledge/decisions.md`（决策+理由）
  - `knowledge/code-map.md`（开发角色的代码笔记，可复用部分）
  - `knowledge/sessions/<date>-<task>.md`（本次摘要）
  - `knowledge/my-understanding.md`（teach-back，若有）
  - `handoffs/<task>/review.md`、`test-run.json`（保留在 handoff，不升格）
  - `cases/`（如果是 bug）
- 该精简的精简（摘要/锚点），该详细的详细（决策/证据/复评条件）。
- `conductor stage finish` 自动生成 `knowledge/candidates/<task>-<stage>.yaml`（pending）；用 `aiflow project candidates list/confirm` 查看/确认；默认 dry-run，`--yes` 才写入 sessions/decisions；不用的候选可用 `aiflow project candidates discard --file <f> --yes` 标记丢弃（保留文件与丢弃时间，pending 归零）。

### 4.4.1 项目记忆索引（2026-12-03）

- `aiflow project index build --project <p>`：扫描 `handoffs/`、`events.jsonl`、`references/index.json`，写 `knowledge/index.json`（只写 vault，不读/写源码）。
- 索引内容：每个 task 的 stages/roles/artifacts/statuses/evidence_refs，以及 `files → tasks`、references。
- `aiflow project index show --project <p>`：只读查看。
- `aiflow recall --project <p> --query "<file|task|keyword>"` 会同时检索索引里的 `index-task`（任务/阶段/角色/证据）和 `index-file`（文件→任务），可直接问“哪个任务分析过 xTreeView.c”。
- **跨项目全局索引（2026-12-05）**：`aiflow project index build --all` 汇总所有项目到 `vault/projects/index.json`（projects/tasks/files，缺索引的项目会先补建）；`show --all` 查看。
- `aiflow recall --all-projects --query "<file|task|project>"` 检索全局索引，结果带 `project`，可直接问“哪个项目/任务看过 uart.c”。未 build 时明确提示先 `project index build --all`。
- **RAG 融合（2026-12-05）**：`aiflow recall --project <p> --rag --query "<q>"` 在词法索引结果上合并代码 RAG 命中；同一文件会合并成一条并标 `sources: ["index","rag"]`；RAG 未建/失败只记 warning，不影响词法结果。
- **任务图谱（2026-12-05）**：`aiflow project index graph --project <p> [--format json|mermaid]` 从单项目索引生成 task↔file↔role↔stage 的 nodes/edges；Mermaid 可直接贴到文档。只读，不判断语义。
- `brief` 的 vault `read_first` 若发现 `knowledge/index.json`，会把它置顶；CC 先看索引，再按需读具体 handoff。
- 边界：索引只做机械汇总，不做语义判断；不自动写 decisions/sessions。

### 4.4.2 记忆闭环与 resume（2026-12-05 设计）

> 目标：**每次新对话都在同一项目记忆上继续；记忆随使用变厚，检索变快；不依赖聊天上下文。**
> 这是 aiflow 的核心价值，不是"单次分析更聪明"（A/B 已证明后者无稳定优势）。

**闭环**：对话/角色产出 → handoff（详情）→ **自动记忆记录（摘要+锚点+证据）** → 索引/可选 RAG → **`aiflow resume` 一屏恢复** → 下一次对话继续加深。

- **✅ 自动捕获（P0，已实现 2026-12-05）**：`conductor stage finish` 与 `handoff add` 成功写入后，追加一条紧凑记录到
  `knowledge/memory.jsonl`：`id/type(summary|decision|risk|evidence|followup)/summary/anchors/task/stage/role/evidence_refs/created_at/confidence/hash`。
  按 `hash` 去重；决策类仍走 `knowledge/candidates` 由用户确认，风险/证据/会话摘要可自动落盘。
  2026-12-07 收口：`summary` 改为标题+首行（`lead_summary`），不再把整篇报告写进 memory；同一 task 下按
  normalized summary 再去重一次，避免 auto/backfill 重复。
- **✅ resume（P0，已实现 2026-12-05）**：`aiflow resume --project <p>` 返回一屏恢复包：当前 `state`/阶段、`handoffs/<active_task>/summary.md`、
  最近 N 条记忆、未闭合问题、下一步建议、指针；默认文本，`--json` 机器可读。
  人类入口仍是 `summary.md`；`handoff list` 的 `entry` 字段标出它。
- **✅ 记忆优先恢复（2026-12-07）**：`brief`/`resume` 汇总 `known_code`（看过的文件/函数 + 作用），
  `vault/personal/thinking-profile.md` 进入 `read_first`；`CLAUDE.md` B1 要求先 `resume`/`recall` 再扫代码。
  2026-12-07 收口：`known_code` 按记录分组（`anchors` 内联），并跳过重复摘要，避免一个记录按 anchor 重复展开。
- **✅ 检索（P1，已实现 2026-12-05）**：`recall`/`brief` 合并 `memory.jsonl` + `knowledge/index.json` + 可选 RAG；
  排序按"新鲜度 + 重要性 + 锚点命中"；中文查询加无依赖 CJK 2-gram 扩展；结果带来源（task/stage/role/evidence）。
- **✅ 向量记忆索引（P1，已实现 2026-12-05；融合修正 2026-12-08）**：`aiflow project memory index --project <p>`
  用 bge-m3 + LanceDB 给 `memory.jsonl` 建索引；`recall --rag` 合并词法 + 向量。
  2026-12-08 起融合规则改为**词法序权威**：已有词法命中只附加 `vector_score`（同分时作 tie-break），
  向量-only 记录排在所有词法命中之后、只补空位；不再用 `vector_score*20` 直接加分。
  这样 `--rag` 可以在词法稀疏时补充语义候选，但不会把余弦噪声（0.45–0.57）压过词法证据。
  2026-12-07 10GB 实测：50 条记忆索引耗时 2m43s、峰值 3.2GB；`--rag` 单次约 26.6s、峰值 2.1GB，保持 opt-in；
  低内存时护栏拒绝。见 `docs/analysis/MEMORY_RAG_10G_2026-12-07.md`。
- **✅ 文档导入（2026-12-09）**：`aiflow project memory import-docs --project <p> --path <file-or-dir>`
  按标题/编号标题切 section，summary 保留正文≤600 字，anchors=文件名+标题+代码/文件/标识符；
  `resume`/`brief` 的 recent memory 排除 `docs-import`。Check_Rk：只留首行会 6→3，
  保留正文后 6→8/10；保持显式命令，不自动导入。
- **✅ resume/brief 记忆健康（2026-12-09）**：`resume`/`brief` 输出 `memory_health`
  （索引 stale/缺元数据、due、重复摘要、RAG/rerank 可用性），不加载模型；真实 d8007 会显示
  `metadata missing + 1 duplicate`。顺带修复 doctor 的 due 字段读取错误（此前恒为 0）。
- **✅ 索引元数据/过期检测（2026-12-09）**：`data/rag_db/<p>_memory/meta.json` 记录
  `model/dim/record_count/source_hash/built_at`；`memory doctor` 的
  `rag.index_stale/index_reasons` 与 `recall --rag` warning 会提示“记忆已变 / 条数变了 /
  元数据缺失”；缺元数据视为 unknown，不阻塞检索。重建索引即可刷新元数据。
- **✅ 检索策略与可选 rerank（2026-12-08）**：`recall --strategy auto|lexical|hybrid|rerank`。
  `auto` 在未带 `--rag` 时只走词法（不触发模型），带 `--rag` 时走 hybrid；anchor 查询强制词法。
  `rerank` 用本地 cross-encoder（`bge-reranker-base`，路径 `AIFLOW_RERANK_MODEL` 或
  `data/models/bge-reranker-base`）**只重排融合后的 top-k，不改变候选集**；未安装/内存不足时
  回退 hybrid 并 warning。模型不进基础包；护栏 `AIFLOW_RERANK_MIN_FREE_MB` 默认 2000。
  **可选安装（Linux/Windows 通用，MIT）**：安装器第 2 步勾选 RAG 后可再选“语义重排模型”
  （离线包或 URL）；也可从 release `v0.1.0` 下载 `aiflow-0.1.0-models-bge-reranker-base.tar.gz`
  解压到 `data/models/`，或设 `AIFLOW_RERANK_MODEL=/path/to/bge-reranker-base`。
  依赖 RAG addon 的 sentence-transformers/torch；需要包含 `0ecc3d4` 之后代码的版本
  （git `main` 或重建后的主包）。
  本机 20 题：只重排融合 top-5 时 MRR 0.520→0.677、P@1 0.40→0.65，recall 保持 15/20。
  输出新增 `strategy`/`rerank` 和每条结果的 `lexical_score/vector_score/rerank_score/sources`，
  便于主 CC 解释排序。近重复记忆（摘要完全相同）在合并后去重，保留证据更强的一条。
- **✅ 历史导入（P1，已实现 2026-12-05）**：`aiflow project memory backfill --project <p>` 把已有
  handoffs/requirements/knowledge 导入 `memory.jsonl`（按 hash + task/summary 去重，可重复执行；
  2026-12-07 起摘要取标题+首行，不再写入原始 YAML/整篇正文）。
- **✅ 生命周期（P1，已实现 2026-12-05）**：`review_at` 默认（decision/risk +90 天，其余 +180 天）；
  `aiflow project memory supersede --id <id> [--by <id>] [--reason ...] [--yes]` 标记 superseded（默认 dry-run）；
  `aiflow project memory due --project <p>` 列出到期；`recall`/`resume`/`brief`/向量索引默认跳过 superseded。
  hash 去重只看 active 记录；superseded 不阻塞重建或重新确认（2026-12-07）。
  冲突检测/合并：`memory conflicts` 只读建议；`memory merge --from <旧> --into <新> [--reason] [--yes]`
默认 dry-run，写入时旧记录 superseded + 新记录 `merged_from`（2026-12-09）。导出/清理沿用 §4.8。
- **✅ 体检（2026-12-07）**：`aiflow project memory doctor --project <p>` 只读输出数量/类型/到期/重复摘要/共享锚点，
  以及 RAG 模型/索引/MemAvailable 护栏状态；不加载模型，可作为“是否该跑 `memory index`/`recall --rag`”的前置判断。
- **✅ 冲突/合并建议（2026-12-07）**：`aiflow project memory conflicts --project <p>` 只读列出重复摘要和
  “共享具体锚点但结论不同”的新旧记录，并给出 `memory supersede --id <older> --by <newer>` 建议；不自动写。
- **✅ 可选 lexical 扩展（2026-12-08 改版）**：`recall --expand` 默认关闭，做**确定性同义/序数扩展**
  （提交号→commit、统一写法→宏/helper、网络地址→ip、第四轮→round 4；ASCII 词按整词边界，固定 +6），
  不加载模型。20 题实测：词法 13→16、混合 15→18，MRR 0.735，零回退。
  旧的“从命中记忆锚点补 token”改为独立开关 `--expand-anchors`（实验性；20 题实测会掉到 9/20，默认不开）。
  历史 6 题结论见 `docs/analysis/MEMORY_EXPAND_2026-12-07.md`，新结果见 `docs/analysis/MEMORY_EVAL_2026-12-05.md` §6.8。
- **✅ 评测（P1，首轮 2026-12-05；扩题 2026-12-08）**：10 个真实问题固定集，测 `recall@5` 与 memory 命中；
  d8007-real backfill 后 + CJK 2-gram 达到 10/10；改写题集 2026-12-08 扩到 20 题：
  词法 13/20（MRR 0.52、precision@1 0.45），混合 15/20（MRR 0.545、precision@1 0.45），
  且混合不再回退词法命中（见 `docs/analysis/MEMORY_EVAL_2026-12-05.md` §6）。
  第二项目 Check_Rk（RK3568 Qt）10 题：词法 6/10、`--expand` 6/10（无回退），
  混合受内存护栏未跑；跨项目泛化尚未成立（§6.10）。
  仍需可选 cross-encoder rerank、查询扩展、真实项目使用与证据正确性判定。
- **边界**：aiflow 不调 LLM；记忆由 CC 提议、用户确认；只存摘要+锚点+证据，不存聊天全文。
- **简化面**：用户只需 `start / resume / remember / status` 四个动词；其余由 CC skill/MCP 调用。

### 4.5 Teach-back

- 项目分析后：5 个问题，你用自己的话回答，写 `my-understanding.md`。
- 需求确认后：复述需求，写 `REQ-xxx-confirmation.md`。
- 架构评审后：解释架构，写 `architecture-understanding.md`。
- 差异进 `open_questions.md`。

### 4.6 跨项目个人知识

- `vault/personal/` 存可复用经验（调试套路、架构模式、工具坑、角色心得）。
- `vault/personal/defaults.yaml`：个人默认（交互/平台/确认阈值）；`aiflow rules show` 读取并与内置默认深合并；缺失时用 built-in。
- `vault/personal/thinking-profile.md` 是一等资产：记录你的分析顺序、输出结构、提问偏好、证据标准、讨厌的 AI 行为；角色 `read_first` 必读；teach-back 差异经你确认后回写。
- `vault/personal/career/`：`competency-map.md` / `learning-plan.md` / `architecture/` / `management/` / `reflections/` / `questions/` / `mentor/<date>/` / `reviews/<quarter>.md`；任务+学习并重；每次任务 1-3 个复盘，每季度更新地图/计划。Schema：`docs/schema/career.schema.yaml`；CLI：`aiflow career due/mentor/review/question/learning/import`。
- 只有你显式“提升”才写入；默认不自动跨项目复制。
- 不含公司机密；导出时脱敏。

### 4.7 公司数据合规

- 默认只存**派生规则 + 路径引用**，不复制公司原文。
- 需要复制时显式 `--copy`。
- 每条记忆带 `company` / `confidentiality`。
- `aiflow company init <name>` 创建 `vault/companies/<name>/{RULES.md,rules/,knowledge/}`（默认不覆盖已有文件；`--dry-run`）。
- `aiflow company purge` 同时清 `<data_root>/workspaces` 与 `vault/projects/<company>`（已实现）。默认不云同步。
- 导出按 `confidentiality` 脱敏。

### 4.8 导出/导入（已实现）

- 按项目导出，不导出整个工具。
- 导出内容：`vault/projects/<p>/`（含 `PROJECT.md`/`state.yaml`/记忆；`docs/` 只含你放置的文档）+ `execution.profile` 引用 + 角色/剧本版本；**不导出公司代码**；`references/` 默认只导出路径清单。
- 导入校验版本/角色依赖。
- 导出包含角色/剧本版本，保证可复现。

---

## 5. 迁移（从旧 data/workspaces）

> 已完成（2026-11-27，P1-5）；本节保留为迁移规则。

迁移步骤：

1. `data/workspaces/<project>_<hash>/knowledge` → `vault/projects/<project>/knowledge`（**move**，不保留双份）。
2. `references`、`cases` 同理 move；`references/index.json` 仍只登记路径。
2b. `docs/` **不自动迁移**；你手动放置；aiflow 不复制。
3. `profile.yaml` **留在原 workspace**；`state.yaml` 记录 `execution.profile` 路径，不复制到 vault。
4. `state.yaml` 新建；旧 RESUME/PROGRESS 不迁。
5. `aiflow.db`/`ledger.jsonl`/`artifacts/`/`collect/`/`index/`/构建目录留在 `data/workspaces`。
6. `rag_db` 保留在 `data/rag_db`（可外置）。
7. 迁移生成 `vault/projects/<p>/MIGRATION.md`：来源路径、时间、文件数、未迁项、回滚方式。

**原则**：vault 是资产；data 是执行配置/缓存。迁移只迁可复用记忆，不迁聊天/临时日志；迁移前先 `export` 或手工备份。

---

## 6. 备份与换公司

- 离开公司：`aiflow export <project>`（已实现）→ 脱敏；`aiflow company purge --company <X> --yes`（同时清 data+vault）；检查项目 `git status`。
- 新公司：复制 aiflow 本体 + `vault/`；`aiflow setup`；大包按需挂载。
- `vault/` 单独私有仓库/U 盘备份；代码仓库保持干净。

---

_最后更新：2026-12-02｜v4.2：vault/data 分工已落地；迁移/清理/导出、thinking-profile、career 已实现。_