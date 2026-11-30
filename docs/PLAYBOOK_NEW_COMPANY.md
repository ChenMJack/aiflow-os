# 新公司使用手册（v4）

> 层级：L2 操作｜状态：✅ 当前有效｜最后更新：2026-11-30
> **Current vs Target**：执行层/安装已实现；v4 角色/剧本/vault/export/scaffold 是 Target。先读 `STATUS.md` §0。
> 上位：`BLUEPRINT.md`、`CONDUCTOR.md`、`ROLES.md`、`PLAYBOOKS.md`、`VAULT.md`
> 目标：用户不敲命令；主 CC 给选项/执行/验证；公司项目零写入。

---

## 0. 你要带的东西

| 包 | 内容 | 放哪 |
|---|---|---|
| **本体包** | aiflow 代码 + 文档 + 脚本 | GitHub/Gitee 私有仓库、U 盘、云盘 |
| **资产包** | `vault/`：角色、剧本、项目记忆、个人知识、导出 | 单独私有仓库/U 盘/云盘（git-ignored） |
| **配件包（可选）** | wheels / RAG 模型 | U 盘/云盘；在线安装可不带 |

- `vault/` 是资产；Phase 0 在本仓库 `.gitignore` 增加 `vault/`（需批准）。
- **Current**：项目记忆仍在 `data/workspaces/`；Phase 1 迁到 `vault/projects/`。
- 大包外置；本体包小。
- aiflow **不调用 LLM/API**；不需要 API key。

---

## 0.5 对话阶段总表（保留旧体系）

> 旧文档 `docs/archive/PRODUCT_MODEL.md` 的“第一个对话安装 / 第二个对话懒初始化”仍然有效；这里是 v4 的对照表。

| 阶段 | 场景 | 做什么 | 产物 |
|---|---|---|---|
| **第 0 次：工具准备（第一个对话）** | 新电脑/新公司 | 安装/注册/重启；**只能用 CLI，没有 MCP** | `.venv`、`~/.claude.json`、可选 skills |
| **第 1 次：项目接入（第二个对话，有代码）** | 打开公司项目 | 选模式/行业包/角色包；`brief`/`doctor`/`init`/`analyze`；建项目指示/记忆 | profile、`PROJECT.md`、`state.yaml`、`index.yaml`、knowledge |
| **第 0.5 次：文档分析（只有文档）** | 只有文档/说明书 | project-analyst 读文档（原路径或你放的 `docs/`）→ 记忆 | knowledge、open_questions、my-understanding |
| **第 2 次：日常** | 提需求 | 主 CC 读 state/playbook；派角色子对话 | handoff、patch、review |
| **离开** | 换公司 | export/purge；检查项目 `git status` | 脱敏导出、清理 |

**旧体系保留的三个关键点**：
1. **第 0 次不能用 MCP**：注册后必须重启 CC；只能用 CLI。
2. **第 1 次懒初始化**：第二个对话收到需求后先 `brief`/`doctor`；没有 profile 就 `aiflow init`，不单独拆一个 Phase。
3. **profile 完善闭环**：第一次接项目问 5 个问题，第二次应只问 0-1 个；知识沉淀在工具侧，不在公司仓库。

---

## 1. 第一个对话：工具准备

在 aiflow 仓库（或解压后的工具目录）打开 CC。

### 1.1 检查

- OS/架构、Python ≥3.10、git、磁盘（RAG 约 4-6GB）。
- 是否已有 `.venv`、`wheels/`、`data/models/bge-m3`。

### 1.2 安装（CC 问，用户选）

- 路线：**绿色运行时**（推荐；无 Python/禁 venv）或 `.venv`（需 Python ≥3.10）。绿色完整自举见 `docs/BOOTSTRAP_GREEN.md`。
- 本体：core / core+dev。
- RAG：要 / 不要（默认不要）。绿色运行时用 P4-10 外挂包（Linux 已验收 PASS，Windows 待做）；`.venv` 用已验证的 1.8GB RAG 包。
- 网络：在线 / 离线。
  - 在线：`./install.sh` / `.\install.ps1`；RAG 加 `--with-rag` / `-WithRag`。
  - 离线：`./install.sh --offline` / `.\install.ps1 -Offline`；配件包解压到 `wheels/`。
- 镜像：默认华为云；失败给备用；不偷偷测速。

### 1.3 注册（CC 问）

- `aiflow setup`：写 `~/.claude.json` 的 MCP 条目（opt-in、可卸载）。
- `aiflow setup --install-cc-skills`：**当前只安装 legacy**（onboarding/usage/router/architect/developer/qa）；v4 conductor/roles 在 Phase 1 加入 manifest 后再安装。
- 不写项目目录；不建 `.mcp.json`/`.aiflow/`/项目 `CLAUDE.md`。

### 1.4 自检与重启

```bash
aiflow --version
aiflow serve --check        # 10 tools + stale
./scripts/test.sh full      # 全量；日常 ./scripts/test.sh fast；Windows 用 .\scripts\test.ps1（基线见 docs/STATUS.md）
```

结束语：**“环境已就绪，请重启 CC / 重载窗口，再打开公司项目。”**

---

## 2. 第二个对话：项目接管

> **Target**：主 CC 按剧本/角色走。**Current**：还没有 `vault/`/playbook/conductor；先用 `brief`/`doctor`/`init`/`analyze` + CC 手工分析，Phase 1 后再切剧本。

在公司项目打开 CC。MCP 出现 `aiflow`。

### 2.1 只有文档（第 0 次对话）

用户：“这是新公司的产品资料，只有文档，先帮我建立产品理解。”

主 CC 走 `project_onboarding_docs`：

1. **文档放哪读哪**：原路径，或你手动放到 `vault/projects/<p>/docs/`；aiflow 不自动复制。文档清点/索引（大 PDF 用 RAG）；
2. project-analyst 分析产品/架构/术语/入口/开放问题；
3. 批量问 5-8 个问题；
4. teach-back：用户用自己的话回答 5 个问题，写 `my-understanding.md`；
5. 差异进 `open_questions.md`；
6. 记忆归档；项目目录零写入。

### 2.2 有代码，无需求（第一次正式对话）

用户：“代码拉下来了，帮我接管。”

主 CC 走 `existing_code_onboarding`：

1. **代码不动**：代码在 git 克隆处；VS Code + CC + aiflow 在原目录打开；aiflow 可放任意位置。
2. **选模式/行业包/角色包**：`mode`（lite/standard/field/compliance/...）、`industry`（linux/mcu/...）、`role`（developer/architect/tech_lead/...）；写入 `state.yaml`，后续可改。
3. `brief`/`doctor`/`init`/`analyze`/`retrieve`；目录/技术栈/入口/关键模块。
4. 生成 profile 草稿；标未知；一次性问物理事实（IP/串口/探针/目标目录/规范）；`doctor` 到 Ready。
5. **建项目指示（Target）**：`vault/projects/<p>/PROJECT.md` + `state.yaml` + `vault/projects/index.yaml`；`workspace.code_root` 指向原代码，**不复制**；profile 留 `data/workspaces`。
6. **文档**：默认读原路径（`references/index.json` 登记）；你也可以把文档放 `vault/projects/<p>/docs/`；aiflow 不自动复制。
7. teach-back；记忆归档；项目目录零写入。

### 2.3 日常开发

用户直接提需求。主 CC 走 `feature_development`：

1. 读 state/记忆/规范/决策；
2. 提路线（需求→开发→build/run→复审→git）；
3. 需求角色批量提问 + teach-back；
4. 开发角色返回 patch/impact/code-notes；
5. 主 CC 应用 patch、build/run；通过才复审；
6. 复审只读 diff；失败分类回退；
7. git（模板化；commit+push 确认）；
8. 记忆归档（用户确认）。

### 2.4 调试

用户描述症状（原话）。主 CC 走 `debug_crash`：

1. 澄清；
2. `collect/serial/debug/logs` 取证；
3. 假设 + 证据；
4. 需要物理证据时请用户拍照/测量；
5. 修复 → build/flash → 验证；
6. 复审 → case → 记忆。

---

## 3. 工具完善（回 aiflow 仓库）

- 把公司项目暴露的问题写成 IDEAS/case（脱敏）。
- 判断层次：
  - 项目/工具链参数 → profile；
  - 新工具链 → 薄 adapter + 模板 + 测试；
  - 新角色/剧本 → `vault/roles`/`vault/playbooks`；
  - 加载/调度/执行核心 bug → 核心代码 + 测试 + ADR。
- 红 → 绿 → 文档 → push。
- 公司机器 `git pull` → 重启 CC（stale 检测）→ `./scripts/test.sh fast`（Windows `.\.scripts\test.ps1 fast`）；合并前 `full`。

---

## 4. 离开公司

1. 停掉你启动的服务/进程。
2. 公司仓库 `git status` 必须干净。
3. 导出自己的记忆：`aiflow export <project> --out <usb/...>`（已实现；按 `confidentiality` 脱敏）。
4. 清公司数据：`aiflow company purge --company <X> --yes`（默认 dry-run；同时清 data+vault）。
5. 卸载注册/技能：`./scripts/uninstall.sh --yes`（可选 `--remove-tool-dir`）。
6. 清工具侧缓存：`aiflow clean --purge --global-cache --yes`（**只删 `data/`，不删 `vault/`**；迁移完成前 data 含 knowledge/cases/references，先备份/迁移）。
7. 只带走：aiflow 本体 + `vault/`（含你放置的文档，按公司合规决定）+ 脱敏导出；不带公司代码/日志/未授权原始资料。

---

## 5. 故障处理

| 现象 | 处理 |
|---|---|
| MCP 没出现 | 重启 CC/重载窗口；`aiflow serve --check` |
| `server stale` | 代码变了；重启 CC/MCP server |
| 下载慢/失败 | 换镜像（显式 `PIP_INDEX_URL`）；离线包 |
| Windows 乱码/WinError 32 | `chcp 65001`、`PYTHONIOENCODING=utf-8`；改依赖前退出 CC |
| 无 API | 不需要；aiflow 不调 LLM |
| 公司禁止外发 | aiflow 不用 LLM；代码/日志不外发；用 evidence + CC 本地推理 |
| profile 缺失/多项目 | 按 cwd 向上解析；显式 profile 优先；先 `aiflow init` |

---

## 6. 验收

- 用户只回答选项/物理事实，不手敲安装/配置命令。
- 第一个对话结束明确“重启后可用”。
- 第二个对话能完成项目接管/侦察，随后直接提需求。
- 公司项目 `git status` 全程干净（除授权 patch/scaffold）。
- 记忆可导出/清理；换公司不带上家数据（`export` 已实现，导出 vault 项目 + profile 引用；`company purge` 同时覆盖 data 与 vault）。
- 离线包可在无网络机器安装（Linux/Windows 已验证；细节见 `PORTABLE_DISTRIBUTION.md`、`WINDOWS_ACCEPTANCE.md`）。

---

_最后更新：2026-11-30｜v4.2：嵌入式范围、模式/行业包/角色包选择、Linux 优先、Current/Target。_