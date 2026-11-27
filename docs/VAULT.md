# Vault：资产、状态、交接、记忆

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-11-27
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（谁写）、`ROLES.md`（谁读/写）、`PLAYBOOKS.md`（何时写）

---

## 1. Vault 结构

```
aiflow/
├── aiflow/                     # 代码
├── vault/                      # 你的资产（本体包的一部分）
│   ├── roles/                  # 角色（全局，跨公司复用）
│   ├── playbooks/              # 剧本（全局）
│   ├── projects/               # 项目记忆（每个项目一个目录）
│   │   └── <project>/
│   │       ├── state.yaml
│   │       ├── knowledge/
│   │       ├── requirements/
│   │       ├── standards/
│   │       ├── handoffs/
│   │       ├── cases/
│   │       ├── references/
│   │       └── events.jsonl
│   ├── personal/               # 跨项目个人知识
│   └── exports/                # 导出包
├── data/                       # 运行时缓存/DB/RAG（可大，可外置）
└── ...
```

### 1.1 全局 vs 项目

- `vault/roles/`、`vault/playbooks/`：跨公司复用的个人资产。
- `vault/projects/<project>/`：公司/项目记忆，含公司规范与决策。
- `vault/personal/`：跨公司可复用经验（调试套路/架构模式/角色心得），显式提升，不含公司机密。
- **多项目**：每个项目独立 `state.yaml`/`handoffs/`；可同时开多个主 CC，互不干扰。

### 1.2 存储与备份

- `vault/` **git-ignored**，与代码分离；`git pull` 不覆盖资产。
- 单独私有仓库/U 盘备份 `vault/`；代码仓库保持干净。
- `data/` 是缓存，可删；`vault/` 是资产，不可丢。
- 大包（RAG 模型/wheels）放云/U 盘，按需挂载。

---

## 2. State：`state.yaml`

```yaml
version: 1
project:
  name: test_camera_qt
  company: X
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
  roles_used: [project-analyst]
  playbook: feature_development
  route_overrides: []
  git_profile: company-default
  model_policy: default
  updated_at: 2026-11-27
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

`state` → `decisions` → `my-understanding` → `requirements` → `standards` → `handoffs` → `cases` → `references` → 代码/RAG → 网络。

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

### 4.5 Teach-back

- 项目分析后：5 个问题，你用自己的话回答，写 `my-understanding.md`。
- 需求确认后：复述需求，写 `REQ-xxx-confirmation.md`。
- 架构评审后：解释架构，写 `architecture-understanding.md`。
- 差异进 `open_questions.md`。

### 4.6 跨项目个人知识

- `vault/personal/` 存可复用经验（调试套路、架构模式、工具坑、角色心得）。
- 只有你显式“提升”才写入；默认不自动跨项目复制。
- 不含公司机密；导出时脱敏。

### 4.7 公司数据合规

- 默认只存**派生规则 + 路径引用**，不复制公司原文。
- 需要复制时显式 `--copy`。
- 每条记忆带 `company` / `confidentiality`。
- `aiflow company purge` 可清；默认不云同步。
- 导出按 `confidentiality` 脱敏。

### 4.8 导出/导入

- 按项目导出，不导出整个工具。
- 导入校验版本/角色依赖。
- 导出包含角色/剧本版本，保证可复现。

---

## 5. 迁移（从旧 data/workspaces）

Phase 1 迁移：

1. `data/workspaces/<project>_<hash>/knowledge` → `vault/projects/<project>/knowledge`。
2. `references`、`cases` 同理。
3. `profile.yaml` 保留在原 workspace，或复制到 vault project（执行层仍可读）。
4. `state.yaml` 新建；旧 RESUME/PROGRESS 不迁。
5. `rag_db` 保留在 `data/rag_db`（可外置）。

**原则**：vault 是资产；data 是缓存。迁移只迁可复用记忆，不迁聊天/临时日志。

---

## 6. 备份与换公司

- 离开公司：`aiflow export <project>` → 脱敏；`aiflow company purge --company <X> --yes`；检查项目 `git status`。
- 新公司：复制 aiflow 本体 + `vault/`；`aiflow setup`；大包按需挂载。
- `vault/` 单独私有仓库/U 盘备份；代码仓库保持干净。

---

_最后更新：2026-11-27｜v4 文档地基重构。_