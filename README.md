# aiflow：个人项目操作系统

> 版本：v4.2 蓝图｜最后更新：2026-12-02
> **aiflow 是一个个人跨公司、跨项目的“项目操作系统”**：主 CC 指挥 + 角色子对话 + 项目资产库 + 交接协议 + aiflow 执行层 + 可选看板。
> **Current vs Target**：执行层、`vault/`、角色/剧本、state/handoff、conductor skill 均已实现；残留 Target 见 `docs/STATUS.md` §0。
> **范围**：只做嵌入式相关公司（Linux 优先、MCU 第二、汽车/制造/消费后置）；任务 + 学习并重；不做互联网/Web 通用。
> 产品见 `docs/BLUEPRINT.md`；架构见 `ARCHITECTURE.md`；当前状态见 `docs/STATUS.md`。

---

## 1. 它是什么

- **主 CC**：指挥官。读状态/剧本，提路线，派角色子对话，收交接，处理回退。
- **角色子对话**：project-analyst / requirement / developer / reviewer 等；`git` 在 Phase 1 由主 CC 帽子执行，Phase 3 才是独立角色。各自读记忆、提问、产出、退出。
- **Vault**：你的资产库：角色、剧本、项目记忆、个人知识、导出包。
- **aiflow 执行层**：build/run/deploy/serial/debug/logs/collect/RAG；只做执行/证据/存储/校验。
- **可选看板**：本地只读，显示阶段/角色/时间/token 估算/产物。

**不是**：通用 agent 框架、workflow DSL、RAG 系统、自治多 Agent 蜂群。

---

## 2. 快速上手

### 2.1 安装

```bash
git clone <aiflow 仓库> ~/aiflow
cd ~/aiflow
./install.sh                 # Linux/macOS：core+dev
# 可选 RAG：./install.sh --with-rag --cpu-torch
```

```powershell
cd aiflow
.\install.ps1                # Windows：core+dev
# 可选 RAG：.\install.ps1 -WithRag -CpuTorch
```

aiflow **不调用任何 LLM/API**；不需要 API key。RAG 可选，不默认装。

> 绿色运行时（无系统 Python）与“普通 CC 自举”流程：`docs/BOOTSTRAP_GREEN.md`。

### 2.2 注册到 CC

```bash
aiflow setup                 # 写 ~/.claude.json 的 MCP 条目
aiflow setup --seed-vault    # 空 vault 时补齐 roles/playbooks（conductor start 也会自动补）
aiflow serve --check         # 10 tools + stale
```

重启 CC / 重载窗口后，`/mcp` 可见 aiflow。

### 2.3 第一次进项目

```bash
cd <your-project>
aiflow brief                 # 只读侦察
aiflow init .                # 工具侧生成 profile 草稿
aiflow doctor                # can_run/missing/unknown
```

- 项目目录零写入；profile/DB/记忆在工具侧。
- 只补工具查不到的字段（板子 IP/串口/探针/服务/工具链路径）。
- `doctor` 到 Missing 明确后，再提需求。

### 2.4 v4 使用方式（已可用）

- 不确定路线时先跑 `aiflow conductor suggest --profile <p>`；它只给建议，确认后再 `conductor start`。
- 每次 `stage finish` 生成 memory candidates；用 `aiflow project candidates list/confirm` 查看/确认（默认 dry-run）。
- 项目工作台：`aiflow dashboard --project <p>` 一次查看代码根/文档/profile/state/active_stage/handoff/候选/记忆（只读，不复制代码）。
- 主 CC 加载 conductor skill；读 `vault/projects/<p>/state.yaml` + `vault/playbooks/<name>.yaml`。
- 提路线（如“需求→开发→编译运行→复审→git”）；你确认/改。
- 主 CC 开角色子对话；角色读记忆、批量问你、复述确认、产出 handoff。
- 开发默认 patch：主 CC 应用、生成权威 diff、build/run 通过后复审。
- 结束：主 CC 汇总，提议记忆归档，你确认。

详见 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`。

---

## 3. 默认剧本

| 剧本 | 用途 |
|---|---|
| `project_onboarding_docs` | 只有文档：产品/架构/术语/teach-back/记忆 |
| `existing_code_onboarding` | 有代码无需求：brief/doctor→代码分析→profile→记忆 |
| `feature_development` | 需求→开发→build/run→复审→git→记忆 |
| `feature_development_reviewed` | 开发 + 可选需求/用户评审 |
| `debug_crash` | 澄清→证据→假设→修复→验证→复审→case |
| `new_project_architecture` | 产品→架构→选型→scaffold→文档/git |
| `architecture_review` | 现有系统架构评审：边界/接口/数据流/风险/选项 |

`career_learning` 由 Career CLI 承载，暂无独立剧本文件。

---

## 4. Vault 布局

```
vault/                     # 仓库根；单独携带
├── roles/                 # 角色（全局）
├── playbooks/             # 剧本（全局）
├── projects/              # 项目记忆
│   ├── index.yaml         # 代码路径 → 项目目录
│   └── <project>/
│       ├── PROJECT.md     # 项目指示（代码/文档/profile 指针）
│       ├── state.yaml     # workspace/phase/task
│       ├── knowledge/
│       ├── requirements/
│       ├── standards/
│       ├── handoffs/
│       ├── cases/
│       ├── references/    # 默认只登记路径
│       ├── docs/          # 你手动放置的文档（aiflow 不自动复制）
│       └── events.jsonl
├── personal/              # 跨项目经验 + thinking-profile.md
└── exports/               # 导出包
```

- `packs/` 是 **git 跟踪**的行业包（`linux/`、`mcu/`），不是 `vault/`；公司数据不要放 `packs/`。
- `vault/` **git-ignored**，单独私有仓库/U 盘备份（已加入本仓库 `.gitignore`；改动仍需指挥官批准）。
- **代码不复制**：`PROJECT.md`/`state.yaml`/`index.yaml` 只存指针；VS Code + CC + aiflow 在原项目打开。
- **文档读原路径或你放的 `docs/`**：`references/index.json` 只登记路径；aiflow 不自动复制。
- 项目记忆在 `vault/projects/<p>/`；profile/db/ledger/artifacts 留在 `data/workspaces/`（迁移已完成）。
- 大包（RAG 模型/wheels）放云/U 盘，按需挂载。
- 本体包 = 代码 + 文档；资产包 = `vault/`（单独携带，避免公司数据进代码仓库）。

---

## 5. MCP 工具面（10 个）

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown） |
| `doctor` | 环境/能力检查 |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包 |
| `workflow` | 工作流多路复用 |

低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve）走 CLI；`state/handoff/role/playbook` 等管理命令也已实现（见 `aiflow --help`）。

---

## 6. 无痕

- 已有项目：分析/开发阶段未授权零写入。
- 新建项目：`scaffold` 显式授权 + dry-run + manifest + rollback。
- 不建 `.aiflow/`、`.mcp.json`、项目 `CLAUDE.md`；不改公司项目 `.gitignore`（本仓库 `.gitignore` 改动走确认档）。
- 不改全局 `pip.conf`/终端环境；全局写入仅限三类，均 opt-in、可卸载：`~/.claude.json` 的 MCP 条目、可选的 `~/.claude/skills/`、可选的 `~/.aiflow/policy.global.yaml`。
- 公司数据：默认只存派生规则 + 引用；`--copy` 显式；`company purge` 同时清 data 与 vault 项目记忆；不默认云同步。

---

## 7. 卸载

```bash
./scripts/uninstall.sh            # dry-run
./scripts/uninstall.sh --yes      # 移除 MCP 注册 + aiflow skills
aiflow clean --purge --global-cache --yes
```

卸载后项目目录保持原样；aiflow 不生成项目文件。

---

## 8. 文档地图

| 文档 | 回答什么 |
|---|---|
| `docs/BLUEPRINT.md` | 为什么、要什么、不做什么 |
| `docs/STATUS.md` | 现在做到哪、下一步 |
| `docs/EVOLUTION.md` | 理想与现实、进化路线、Phase A–D 与 gate |
| `docs/REAL_USE_TEST.md` | 真实使用测试协议（总 CC 开子 CC 模拟用户） |
| `ARCHITECTURE.md` | 分层、边界、红线 |
| `docs/CONDUCTOR.md` | 主 CC 怎么指挥 |
| `docs/ROLES.md` | 角色契约/清单/评估 |
| `docs/PLAYBOOKS.md` | 剧本/阶段/回退 |
| `docs/VAULT.md` | 状态/交接/记忆 |
| `CONVERSATION_RULES.md` | CC 工作规则 |
| `docs/PROFILES.md` | Profile v2 |
| `docs/EVIDENCE_AND_RAG.md` | 证据/知识/RAG |
| `TESTING.md` | 测试/Phase -1/角色评估 |
| `docs/PLAYBOOK_NEW_COMPANY.md` | 新公司流程 |
| `docs/DECISIONS.md` | 活跃 ADR |
| `docs/FUTURE_BACKLOG.md` | 后置/待评估 |
| `docs/extending.md` | 加角色/剧本/工具/adapter |
| `docs/environment.md` | 环境/多系统 |
| `docs/PORTABLE_DISTRIBUTION.md` | 便携/离线包 |
| `docs/WINDOWS_ACCEPTANCE.md` | Windows 验收 |
| `docs/analysis/VISION_AND_GAP_2026-11-27.md` | 分析稿（非基线） |
| `docs/analysis/AIFLOW_STRATEGY_2026-11-27.md` | 战略稿（非基线） |
| `docs/schema/` | 核心 schema（Phase 0 建） |

旧 P/W/C 路线已归档到 `docs/archive/`。

---

## 9. 当前阶段

Phase -1 ~ Phase 4、P4-10、P5-1 均已完成；当前处于真实项目验证阶段。三轮 A/B 结论与下一步见 `docs/STATUS.md` §1 与 `docs/EVOLUTION.md`。

详见 `docs/STATUS.md`。

---

_最后更新：2026-12-02｜v4.2；嵌入式范围 + Linux 优先 + Career 层；Current/Target 见 `docs/STATUS.md` §0。_