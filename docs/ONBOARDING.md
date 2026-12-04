# 新电脑 / 新公司使用手册（当前）

> 层级：L2 操作｜状态：✅ 当前有效｜最后更新：2026-12-02
> 本文合并旧 `docs/archive/onboarding-legacy/PLAYBOOK_NEW_COMPANY.md` + `docs/archive/onboarding-legacy/BOOTSTRAP_GREEN.md` 的当前流程；完整命令/历史日志在 `docs/archive/onboarding-legacy/`。
> 目标：用户不敲命令；主 CC 给选项/执行/验证；公司项目零写入。

---

## 0. 你要带的东西

| 包 | 内容 | 放哪 |
|---|---|---|
| 绿色纯净版 | 自带 Python + aiflow + 安装器；解压即用 | GitHub Releases / U 盘/云盘 |
| 资产包 | `vault/`：角色、剧本、项目记忆、个人知识、导出 | 单独私有仓库/U 盘（git-ignored） |
| 配件包（可选） | RAG addon + bge-m3 模型 | GitHub Releases / U 盘/云盘；在线安装可不带 |

- 只有一种运行方式：绿色纯净版；不需要系统 Python，不创建 `.venv`。
- 为什么叫“绿色”：运行所需文件都在解压目录内，不写系统 Python/注册表/全局 pip；删除目录即卸载。
- `vault/` 是资产；`data/` 是缓存，可重建；大包外置。
- aiflow 不调用 LLM/API，不需要 API key。

---

## 1. 第一个对话：工具准备

解压绿色纯净版后，在解压目录（含 `runtime/aiflow` + `runtime/RUNTIME.json`）打开 CC。

### 1.1 检查

- OS/架构、磁盘（RAG 约 4-6GB）；不需要系统 Python。
- 是否已有 RAG addon/模型包（可选）。
- `git` 仅在源码校验/在线修复时需要。

### 1.2 安装（唯一路线：绿色纯净版）

1. 从 GitHub Releases 下载对应平台压缩包（Linux `.tar.gz` / Windows `.zip`）。
2. 解压到任意目录（可放 U 盘/用户目录；不写系统目录）。
3. 运行 `runtime/aiflow-installer`（Linux）或 `runtime\aiflow-installer.cmd`（Windows）。
4. 浏览器打开 `127.0.0.1:8768` 向导：完整性检查 → 安装 → 注册 MCP/skills。
5. RAG 可选：第 2 步在线下载，或选择离线 addon/模型包。

- 卸载：停止向导 → 删除整个解压目录；项目、`vault/`、`data/` 不受影响。
- 内网/公司网络：把绿色纯净版 + 可选 RAG 包拷到 U 盘；不需要 pip、不需要系统 Python。
- Windows 绿色纯净版需在 Windows 上构建后发布；构建/验收见 `docs/WINDOWS.md`。

### 1.3 注册 MCP + skills

安装器会完成注册；手动执行用解压目录里的启动器：

```bash
./runtime/aiflow setup                         # 写 ~/.claude.json 的 aiflow MCP 条目（opt-in、可卸载）
./runtime/aiflow setup --install-cc-skills     # 安装 cc_skills/manifest.yaml（含 v4 conductor/usage/router/角色）
./runtime/aiflow setup --status                # 只读：MCP/skills/RAG/stale + 下一步
```

不写公司项目目录；不建 `.mcp.json`/`.aiflow/`/项目 `CLAUDE.md`。

### 1.4 指定持久工作集（推荐）

```bash
aiflow setup --default-workspace /path/to/workspace
# 要求 <workspace>/vault 与 <workspace>/data 存在；写 ~/.aiflow/defaults.yaml
aiflow setup --show-defaults
```

之后 CLI/MCP 默认使用该 vault/data；已有 MCP 需重启/Reload Window 才生效。

### 1.5 自检与重启

```bash
./runtime/aiflow --version
./runtime/aiflow serve --check        # 10 tools + stale
```

结束语：**“环境已就绪，请重启 CC / 重载窗口，再打开公司项目。”**

---

## 2. 第二个对话：项目接管

> 第一次是配置 aiflow；第二次开始才是正式使用。先 `brief`/`doctor`，再按剧本。

### 2.1 只有文档

用户：“这是新公司的产品资料，只有文档，先帮我建立产品理解。”

主 CC 走 `project_onboarding_docs`：

1. 文档放哪读哪：原路径，或用户手动放 `vault/projects/<p>/docs/`；aiflow 不自动复制。
2. project-analyst 分析产品/架构/术语/入口/开放问题。
3. 批量提问（5-8 个/轮，最多 3 轮）。
4. teach-back：用户用自己的话回答，写 `my-understanding.md`。
5. 差异进 `open_questions.md`；记忆候选经用户确认后写入；项目目录零写入。

### 2.2 有代码，无需求

用户：“代码拉下来了，帮我接管。”

主 CC 走 `existing_code_onboarding`：

1. 代码不动：代码在原目录；VS Code + CC + aiflow 在原目录打开；aiflow 可放任意位置。
2. 选模式/行业包/角色包：`mode`、`industry`、`role`；写入 `state.yaml`。
3. `brief`/`doctor`/`init`/`analyze`/`retrieve`；生成 profile 草稿，标 unknown。
4. 一次性问物理事实（IP/串口/探针/目标目录/规范）；`doctor` 到 Ready。
5. 建项目指示：`vault/projects/<p>/PROJECT.md` + `state.yaml` + `index.yaml`；`code_root` 指向原代码，不复制；profile 在 `data/workspaces/`。
6. 文档默认读原路径；`references/index.json` 登记；不自动复制。
7. teach-back；记忆候选；项目目录零写入。

### 2.3 公司规则（Target，见计划）

公司规范/限制/权限的显式提取（`rules` stage）仍在计划中：`docs/COMPANY_CONTEXT_MODEL.md`。
当前：project-analyst 在规范明显时提取到 `vault/projects/<p>/standards/`；其余进 `knowledge/`。

### 2.4 日常

用户直接提需求。主 CC 读 state/记忆/规范/决策，提路线，派角色子对话：

- 功能/改造 → `feature_development`
- 修 bug → `debug_crash`
- 架构评审 → `architecture_review`
- 接管后无具体需求 → 留在 `code_init`，不编需求

详见 `docs/CONDUCTOR.md`、`docs/PLAYBOOKS.md`、`docs/ROLES.md`。

---

## 3. 离开公司 / 换机器

```bash
aiflow export <project> ...          # 脱敏导出 vault 项目 + profile 引用
aiflow company purge --company <X> --confirm
```

- 先确认公司项目 `git status` 干净；aiflow 不写公司项目。
- `vault/` 单独备份；`data/` 可删。
- **GitHub 凭证**：撤销 PAT / 删除 deploy key / 移除 SSH key；删除 `~/.config/aiflow/github-token`、`~/.ssh/id_ed25519_github*`；不要在公司项目里留个人 remote。
- **vault 不要上传个人 GitHub**：公司项目记忆可能含公司数据；用加密 U 盘/本地保存，离开前 `aiflow company purge` 或手动清理。
- 卸载：`aiflow setup --uninstall-mcp` / `--uninstall-cc-skills`；绿色纯净版直接删 runtime 目录；必要时 `aiflow clean --purge --global-cache --yes`。

---

## 4. 故障处理

| 症状 | 处理 |
|---|---|
| MCP 不出现 | `aiflow setup --status`；重启 CC/Reload Window；确认 command 路径 |
| `serve --check` stale | 重载窗口/新 CC 会话；或先用 `aiflow` CLI 跑新代码 |
| 找不到 vault/data | `aiflow setup --show-defaults`；设 `AIFLOW_VAULT_ROOT`/`AIFLOW_DATA_DIR` 或 `setup --default-workspace` |
| Windows 特有问题 | `docs/WINDOWS.md` |
| RAG 依赖缺失 | `./runtime/aiflow doctor`；用安装器或 `runtime add-rag` 安装 addon |

---

## 5. 历史

- 完整安装/绿色纯净版命令：`docs/archive/onboarding-legacy/BOOTSTRAP_GREEN.md`。
- 旧新公司流程：`docs/archive/onboarding-legacy/PLAYBOOK_NEW_COMPANY.md`。
- 当前状态/基线：`docs/STATUS.md` §0/§3。

---

_最后更新：2026-12-02｜合并当前 onboarding 流程；详细历史在 archive。_