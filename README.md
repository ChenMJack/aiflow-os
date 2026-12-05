# aiflow：个人项目操作系统

> 版本：v4.3 绿色纯净版｜最后更新：2026-12-05
> **aiflow 是一个个人跨公司、跨项目的“项目操作系统”**：主 CC 指挥 + 角色子对话 + 项目资产库 + 交接协议 + aiflow 执行层 + 可选看板。
> **使用形态**：Claude Code（VS Code 扩展或终端）+ aiflow 绿色纯净版；解压即用、不依赖系统 Python、不创建 `.venv`。
> **Current vs Target**：执行层、`vault/`、角色/剧本、state/handoff、conductor skill 均已实现；残留 Target 见 `docs/STATUS.md` §0。
> **范围**：只做嵌入式相关公司（Linux 优先、MCU 第二、汽车/制造/消费后置）；任务 + 学习并重；不做互联网/Web 通用。
> 产品见 `docs/BLUEPRINT.md`；架构见 `ARCHITECTURE.md`；当前状态见 `docs/STATUS.md`。

---

## 1. 它是什么

- **主 CC（Claude Code 主对话）**：指挥官。读状态/剧本，提路线，派角色子对话，收交接，处理回退。
- **角色子对话**：project-analyst / requirement / developer / reviewer 等；`git` 在 Phase 1 由主 CC 帽子执行，Phase 3 才是独立角色。各自读记忆、提问、产出、退出。
- **Vault**：你的资产库：角色、剧本、项目记忆、个人知识、导出包。
- **aiflow 执行层**：build/run/deploy/serial/debug/logs/collect/RAG；只做执行/证据/存储/校验。
- **可选看板**：本地只读，显示阶段/角色/时间/token 估算/产物。

**不是**：通用 agent 框架、workflow DSL、RAG 系统、自治多 Agent 蜂群。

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

> 为什么叫“绿色”：解压即用、不污染系统、可整体复制到 U 盘/换机器、删除目录即移除。详细步骤见 `docs/ONBOARDING.md`；Windows 说明见 `docs/WINDOWS.md`。
> aiflow **不调用任何 LLM/API**，不需要 API key；RAG 不默认安装。

### 2.2 在 CC + VS Code 中使用（示例）

前提：VS Code + Claude Code 扩展（或终端里的 `claude`）；aiflow 绿色纯净版已完成安装向导。

1. 安装器完成注册后，在 VS Code 里 **Reload Window**（或开一个新的 CC 会话）。
2. 用 VS Code 打开你要分析/开发的项目目录（不是 aiflow 目录）。
3. 在 CC 对话里输入 `/mcp`，应能看到 aiflow 的 10 个工具（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
4. 直接说目标，例如：
   - “用 aiflow brief 看一下这个项目，先只读侦察。”
   - “这个项目要加一个串口日志功能，先给方案，不要改代码。”
   - “编译一下；失败就看 logs，再定位。”
5. 主 CC 会调用 aiflow 的 MCP 工具，把证据和下一步给你；不需要你背命令。

如果 `/mcp` 里没有 aiflow：

- 确认安装器第 3 步“安装”已完成；
- Reload Window / 新开 CC 会话；
- 终端执行 `<你的解压目录>/runtime/aiflow serve --check`（Windows：`.\runtime\aiflow.cmd serve --check`），应显示 10 tools。

VS Code 工作区与 aiflow 目录的关系：

- aiflow 的 MCP 注册是全局的（`~/.claude.json`），可以在任意项目工作区使用；
- 项目代码不复制进 aiflow；`vault/`、`data/` 在 aiflow 工具侧；
- 如果移动了 aiflow 解压目录，重新运行安装器的“安装”以更新 MCP 路径。

### 2.3 手动注册与排查（一般不需要）

安装器已完成注册；如需手动执行：

```bash
./runtime/aiflow setup                 # 写 ~/.claude.json 的 MCP 条目
./runtime/aiflow setup --seed-vault    # 空 vault 时补齐 roles/playbooks（conductor start 也会自动补）
./runtime/aiflow serve --check         # 10 tools + stale
```

重启 CC / 重载窗口后，`/mcp` 可见 aiflow。

### 2.4 第一次进项目

这些主要是给主 CC 和排错用；日常直接对 CC 说目标即可。`<runtime>` 指你的绿色纯净版 runtime 目录（Windows 用 `aiflow.cmd`）。

```bash
cd <your-project>
<runtime>/aiflow brief                 # 只读侦察
<runtime>/aiflow init .                # 工具侧生成 profile 草稿
<runtime>/aiflow doctor                # can_run/missing/unknown
```

- 项目目录零写入；profile/DB/记忆在工具侧。
- 只补工具查不到的字段（板子 IP/串口/探针/服务/工具链路径）。
- `doctor` 到 Missing 明确后，再提需求。

### 2.5 v4 使用方式（已可用）

- **日常不要背命令**：直接说目标（“分析这个项目”“设计架构”“遇到这个 bug，现象是…”），主 CC 按剧本/角色索引选路线；下面的命令主要给主 CC 和排错用。
- **边界**：选剧本/角色是主 CC 的判断；aiflow 只提供索引、状态、工具和存储，不做语义分析或路线推荐。
- 不确定路线时先跑 `<runtime>/aiflow conductor suggest --profile <p>`；它只给建议，确认后再 `conductor start`。
- 每次 `stage finish` 生成 memory candidates；用 `<runtime>/aiflow project candidates list/confirm` 查看/确认（默认 dry-run）。
- 项目工作台：`<runtime>/aiflow dashboard --project <p>` 一次查看代码根/文档/profile/state/active_stage/handoff/候选/记忆（只读，不复制代码）。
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

## 5. MCP 工具面（10 个）

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown） |
| `doctor` | 环境/能力检查 |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包 |
| `workflow` | 工作流多路复用 |

低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve）走 CLI；`state/handoff/role/playbook` 等管理命令也已实现（见 `<runtime>/aiflow --help`）。

---

## 6. 无痕

- 已有项目：分析/开发阶段未授权零写入。
- 新建项目：`scaffold` 显式授权 + dry-run + manifest + rollback。
- 不建 `.aiflow/`、`.mcp.json`、项目 `CLAUDE.md`；不改公司项目 `.gitignore`（本仓库 `.gitignore` 改动走确认档）。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- 公司数据：默认只存派生规则 + 引用；`--copy` 显式；`company purge` 同时清 data 与 vault 项目记忆；不默认云同步。

---

## 7. 卸载

1. 打开安装器主页 → **卸载**，勾选要移除的 MCP/skills（vault/data 默认保留）。
2. 或手动执行：
   ```bash
   <runtime>/aiflow setup --uninstall-mcp --uninstall-cc-skills
   <runtime>/aiflow clean --purge --global-cache --yes   # 清理 data 缓存（可选）
   ```
3. 删除绿色纯净版目录（`runtime/` 或整个解压目录）即移除运行时。

卸载后项目目录保持原样；`vault/`、`data/` 默认保留，aiflow 不生成项目文件。

---

## 8. 文档地图

唯一文档地图在 [`docs/READING_MAP.md`](docs/READING_MAP.md)：按“任务 → 读哪些”组织，并标明唯一事实源与默认不要读的历史/分析稿。`CLAUDE.md` 是 1 页路由。

旧 P/W/C 路线与历史报告在 `docs/archive/`，不在接手路径。

---

## 9. 当前阶段

Phase -1 ~ Phase 4、P4-10、P5-1 均已完成；当前处于真实项目验证阶段。当前状态与下一步只看 `docs/STATUS.md` §0/§7；路线见 `docs/EVOLUTION.md`。

---

_最后更新：2026-12-02｜v4.2；嵌入式范围 + Linux 优先 + Career 层；Current/Target 见 `docs/STATUS.md` §0。_