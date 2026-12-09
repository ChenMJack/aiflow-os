# aiflow：个人项目操作系统

> 版本：v4.3 绿色纯净版｜最后更新：2026-12-05
> **aiflow 是一个个人跨公司、跨项目的“项目操作系统”**：主 CC 指挥 + 角色子对话 + 项目资产库 + 交接协议 + aiflow 执行层 + 可选看板。
> **核心不是“单次分析更聪明”**，而是**新对话/第二次进入时更快接手**；项目记忆随使用变厚。
> **新对话接手**：先读 `docs/STATUS.md` §1.0 + `docs/READING_MAP.md`。
> **使用形态**：Claude Code（VS Code 扩展或终端）+ aiflow 绿色纯净版；解压即用、不依赖系统 Python、不创建 `.venv`。
> **Current vs Target**：执行层、`vault/`、角色/剧本、state/handoff、conductor skill、记忆闭环均已实现；残留 Target 见 `docs/STATUS.md` §0。
> **范围**：只做嵌入式相关公司（Linux 优先、MCU 第二、汽车/制造/消费后置）；任务 + 学习并重；不做互联网/Web 通用。
> 产品见 `docs/BLUEPRINT.md`；架构见 `ARCHITECTURE.md`；当前状态见 `docs/STATUS.md`。

---

## 1. 它是什么

- **你**：说目标（理解项目、设计架构、修 bug、开发需求），确认路线，审结果；不需要记 aiflow 的命令或工具。
- **主 CC（Claude Code 主对话）**：理解你的目标，读 aiflow 的剧本/角色索引，选择路线，调用 aiflow 工具，组织证据、交接和记忆。
- **角色子对话**：project-analyst / requirement / developer / reviewer 等；由主 CC 按剧本派出，读记忆、提问、产出、退出。
- **Vault**：你的资产库：角色、剧本、项目记忆、个人知识、导出包。
- **aiflow 执行层**：build/run/deploy/serial/debug/logs/collect/RAG 等；只做执行/证据/存储/校验，不选路线、不调 LLM。
- **可选看板**：本地只读，显示阶段/角色/时间/token 估算/产物。

**不是**：通用 agent 框架、workflow DSL、RAG 系统、自治多 Agent 蜂群，也不是“单次分析更聪明”的替代品。

### 1.1 当前重点（2026-12）

- **记忆闭环**：`stage finish` / `handoff add` 自动写 `knowledge/memory.jsonl`；`aiflow resume` 一屏恢复（state + summary + 最近记忆 + 下一步）；`project memory backfill/index`、`recall`/`brief` 接入 + CJK 2-gram + 可选 bge-m3/LanceDB 混合检索；`review_at/supersede/due` 生命周期。
- **价值定位**：A/B 实测表明 aiflow **没有稳定“分析质量”优势**；它的价值在**零写入、角色分离、审计链、记忆/恢复**，不是替代纯 CC 的推理。
- **下一阶段**：真实项目日更 1–2 周（用 `resume` + 词法 recall，不加载模型）；Windows 复跑；之后再谈 rerank/冲突合并/扩题集。
- **边界**：aiflow 不调 LLM；不做语义路由、不做自治多 Agent；记忆由 CC 提议、用户确认。

---

## 2. 快速上手

### 2.1 安装（绿色纯净版，唯一方式）

**方式 A：git clone（推荐；日常使用 + 想改 aiflow 时用同一份）**

```bash
git clone https://github.com/ChenMJack/aiflow-os.git
cd aiflow-os
./aiflow-installer            # Windows: 双击 aiflow-installer.cmd
```

首次运行会自动从 release 下载对应系统的 runtime（含 Python），校验 SHA-256 后解压到 `./runtime`，然后打开本地安装向导。之后：

- `runtime/` 自动使用**仓库源码**（`aiflow/`），改代码后重启 CC 即生效；
- `vault/`、`data/` 在仓库根，已被 `.gitignore` 忽略，个人记忆不会被 push；
- `git pull` 只更新源码，不动 `runtime/`、`vault/`、`data/`。

**方式 B：只下载 release（不开发）**

从 [GitHub Releases](https://github.com/ChenMJack/aiflow-os/releases) 下载对应平台压缩包，解压后运行：

```bash
tar -xzf aiflow-<版本>-green-pure-linux-x86_64-cp311.tar.gz
./runtime/aiflow-installer
```

```powershell
Expand-Archive aiflow-<版本>-green-pure-windows-x86_64-cp311.zip -DestinationPath .
.\runtime\aiflow-installer.cmd
```

- **不依赖系统 Python**，不创建 `.venv`，不写系统目录/全局 pip。
- 浏览器会打开本地安装向导（`127.0.0.1:8768`）：检查 → 安装 → 注册 MCP/skills。
- 发行包内含 pytest；日常使用不需要它。要走仓库测试脚本（`scripts/test.sh|ps1`），请用上面的 git clone 模式。
- 离线/内网：`./aiflow-installer --runtime-zip <本地 runtime 包>`；GitHub 不可达时也可用。
- RAG 可选：安装第 2 步按平台自动预填 Linux/Windows addon 与模型 URL，也可选择离线包。
- 语义重排可选：release 另有 `aiflow-0.1.0-models-bge-reranker-base.tar.gz`（约 944MB，**Linux/Windows 通用**，MIT）；
  安装器第 2 步可在线/离线安装，或解压到 `data/models/`；之后可用 `aiflow recall --strategy rerank`，不装则自动回退 hybrid。

> 为什么叫“绿色”：解压即用、不污染系统、可整体复制到 U 盘/换机器、删除目录即移除。详细步骤见 `docs/ONBOARDING.md`；Windows 说明见 `docs/WINDOWS.md`。
> aiflow **不调用任何 LLM/API**，不需要 API key；RAG/reranker 不默认安装。

### 2.2 在 CC + VS Code 中使用（示例）

前提：VS Code + Claude Code 扩展（或终端里的 `claude`）；安装向导已完成“安装”。

1. Reload Window / 新开 CC 会话。
2. 用 VS Code 打开你要分析或开发的项目目录（不是 aiflow 目录）。
   新项目第一次接手：CC 先跑 `aiflow onboard <项目路径>`（一条命令完成 profile/attach/seed），再继续。
3. 直接说目标。示例：
   - “先帮我理解这个项目，只读，不要改代码。”
   - “这个 bug：<现象/日志>。先收集证据，再给修复方案。”
   - “按这个需求开发：<需求>。先给方案，我确认后再改。”
   - “编译并运行，失败就看日志定位。”
   - 新开会话：“继续这个项目。”CC 先跑 `aiflow resume` 恢复一屏，再按需读 handoff。
4. CC 会说明它选择的路线（哪个剧本/角色/阶段）、准备做什么、需要你确认什么；不可逆动作会先问你。
5. 你确认后，CC 调用 aiflow 完成执行/证据/记忆；结束时给你结论、diff、产物和下一步。

**你不需要记 aiflow 的命令或工具名。** `brief`/`doctor`/`build`/`logs` 等是 CC 调用的 MCP 工具，不是你输入的命令。

如果 CC 里看不到 aiflow：

- 确认安装向导第 3 步“安装”已完成；
- Reload Window / 新开 CC 会话；
- 仍不行就重新打开安装器 → 完整性检查 → 安装（更新 MCP 路径）。

aiflow 的 MCP 注册是全局的（`~/.claude.json`），可在任意 VS Code 工作区使用；项目代码不复制进 aiflow；`vault/`、`data/` 在 aiflow 工具侧；移动 aiflow 目录后重跑安装。

### 2.3 协作方式

- 日常：你说目标、贴需求或日志；CC 读 aiflow 的剧本/角色索引选路线，你确认。
- 开发：CC 默认 patch-based；它应用 patch、生成权威 diff；build/run 通过后才进入复审。
- 记忆：每个阶段结束生成记忆候选，你确认后写入 vault。
- 回退、预算、角色工具白名单由 CC 执行，aiflow 只做校验。
- 边界：选剧本/角色是 CC 的判断；aiflow 只提供索引、状态、工具和存储，不做语义分析、不做路线推荐、不调 LLM。

### 2.4 第一次进项目（示例对话）

```text
你：先帮我理解这个项目，只读，不要改代码。
CC：我选择 project_onboarding_docs 路线：brief → doctor → 代码/文档分析 → teach-back。
    全程只读，不写项目。可以吗？
你：可以。
CC：（给出已验证/推断/未知、关键模块和下一步）
```

```text
你：这个 bug：<现象和日志>。
CC：我选择 debug_crash：澄清 → 证据 → 假设 → 修复 → 验证 → 复审。
    先只收集证据，不改代码。
```

- 项目目录零写入；profile/DB/记忆在 aiflow 工具侧。
- 缺少的信息（板子 IP、串口、探针、服务、工具链路径）CC 会问你。
- 你只需要确认路线、回答问题和审结果。

### 2.5 CC 如何使用 aiflow（你不需要操作）

- CC 读 `vault/playbooks` 和 `vault/roles` 的索引，按目标选择剧本/角色。
- CC 通过 MCP 调用 aiflow 工具（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
- 阶段推进、交接、记忆候选由 CC 组织；aiflow 提供状态、校验和存储。
- 新会话恢复：CC 先跑 `aiflow resume --project <p>`（state + summary + 最近记忆），再按需读 `handoffs/<task>/summary.md`。
- 这些细节写给 CC 和维护者：`docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`。

### 2.6 Codex（experimental）

安装第 1 步可勾选 **Codex**；只注册 MCP，不安装 CC skills。把
[`docs/harness/codex/AGENTS.md`](docs/harness/codex/AGENTS.md) 放到项目根（或合并到
`~/.codex/AGENTS.md`），Codex 会按“先 brief/doctor、不可逆先确认”的方式使用 aiflow。
配置与限制见 [`docs/HARNESS_CODEX.md`](docs/HARNESS_CODEX.md)。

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
vault/                     # git clone 模式在仓库根；release 模式在 runtime/ 下；单独携带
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
- `vault/` 实际位置：git clone 模式在仓库根；只下载 release 时在 `<解压目录>/runtime/app/vault`。`data/` 同理。
- 项目记忆在 `vault/projects/<p>/`；profile/db/ledger/artifacts 留在 `data/workspaces/`（迁移已完成）。
- 大包（RAG 模型/wheels）放云/U 盘，按需挂载。
- 本体包 = 代码 + 文档；资产包 = `vault/`（单独携带，避免公司数据进代码仓库）。

---

## 5. aiflow 给 CC 的能力（你不需要直接调用）

这些是 MCP 工具，由 CC 调用；你只需要说目标。

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown） |
| `doctor` | 环境/能力检查 |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包 |
| `workflow` | 工作流多路复用 |

低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve）和管理命令走 CLI，仅供 CC、排错和开发使用；日常使用不需要你执行。

---

## 6. 无痕

- 已有项目：分析/开发阶段未授权零写入。
- 新建项目：`scaffold` 显式授权 + dry-run + manifest + rollback。
- 不建 `.aiflow/`、`.mcp.json`、项目 `CLAUDE.md`；不改公司项目 `.gitignore`（本仓库 `.gitignore` 改动走确认档）。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- 公司数据：默认只存派生规则 + 引用；复制需显式确认；离开时可让 CC 执行 `company purge` 或手动清理 data/vault 项目记忆；不默认云同步。

---

## 7. 卸载

1. 打开安装器主页 → **卸载**，勾选要移除的 MCP/skills（vault/data 默认保留）。
2. 删除绿色纯净版目录（`runtime/` 或整个解压目录）即移除运行时。

卸载后项目目录保持原样；`vault/`、`data/` 默认保留，aiflow 不生成项目文件。命令行卸载/清理只给维护者排错用，见 `docs/ONBOARDING.md`。

---

## 8. 文档地图

唯一文档地图在 [`docs/READING_MAP.md`](docs/READING_MAP.md)：按“任务 → 读哪些”组织，并标明唯一事实源与默认不要读的历史/分析稿。`CLAUDE.md` 是 1 页路由。

**新对话先读** [`docs/STATUS.md`](docs/STATUS.md) §1.0（最新断点）→ §0/§3/§7。旧 P/W/C 路线与历史报告在 `docs/archive/`，不在接手路径。

---

## 9. 开发者/维护者（可选）

用户不需要这些；只有改 aiflow、跑测试或排错时用：

- 测试：`scripts/test.sh full` / `scripts/test.ps1 full`（绿色纯净版 runtime 自带 pytest）
- 自检：`<runtime>/aiflow --help`、`<runtime>/aiflow serve --check`
- 文档：`TESTING.md`、`ARCHITECTURE.md`、`docs/CONDUCTOR.md`

## 10. 当前阶段

Phase -1 ~ Phase 4、P4-10、P5-1 均已完成；记忆闭环 P0/P1 + 生命周期已实现；当前处于**真实项目日更验证**阶段。当前状态与下一步只看 `docs/STATUS.md` §1.0/§0/§7；路线见 `docs/EVOLUTION.md`。

---

_最后更新：2026-12-05｜v4.3 绿色纯净版；用户说目标、CC 选路线/调工具；Current/Target 见 `docs/STATUS.md` §0。_