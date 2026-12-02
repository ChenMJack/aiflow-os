---
name: aiflow-onboarding
description: 第一次在新电脑/新公司使用 aiflow：选择绿色运行时或 .venv，检查环境、安装/注册 MCP、可选 RAG、重启 CC。
---

# aiflow onboarding（第一个对话）

适用：用户说“第一次在新公司/新电脑用 aiflow”“安装/注册 aiflow”。
场景：**在 aiflow 工具目录**——绿色运行时的根目录（含 `aiflow` + `RUNTIME.json`），或解压后的 `.venv` 工具目录；**不是公司项目目录**。
目标：用户只回答选项；CC 执行、验证，最后明确提示重启。

完整流程与可复制提示词：aiflow 工具目录下的 `docs/ONBOARDING.md`；绿色运行时完整命令历史见 `docs/archive/onboarding-legacy/BOOTSTRAP_GREEN.md`。

## 0. 硬边界（先读）

- 第一个对话**还没有 MCP**；只能走 CLI。注册后必须重启 CC/重载窗口，MCP 才会出现。
- 绿色路线只写 runtime 目录 + `~/.claude.json`；不碰系统 Python/pip，不建 venv。
- `.venv` 路线只写工具目录 `.venv` + `~/.claude.json`；不碰系统 site-packages/pip.conf。
- 不写公司项目目录；不建 `.mcp.json` / `.aiflow/` / 项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- 不改全局 `pip.conf` / 终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- aiflow 不调用任何 LLM/API；不需要读取、回显或写盘 API key。
- **不要在 aiflow 源码仓库根目录或 `runtime/app/` 里执行本流程**：那里的 `CLAUDE.md` 是“开发 aiflow”，不是“安装 aiflow”。若当前目录有这种 `CLAUDE.md`，停下并让用户改开 **runtime 根目录**（含 `aiflow` + `RUNTIME.json`）。

## 1. 先选路线（问用户，默认绿色）

| 条件 | 路线 |
|---|---|
| 机器没有 Python / 禁止 venv / 想拷 U 盘 | **绿色运行时**（推荐） |
| 有 Python 3.10+，且现在就要用已验证的 RAG | `.venv` 路线 |
| 只要 core、不急着 RAG | 绿色运行时 |

绿色运行时 RAG 外挂 Linux 已真实验收 PASS；Windows 尚未验收。Windows 或急着用 RAG 时优先 `.venv` 的 1.8GB 已验证包。

## 2. 检查（只读）

**绿色路线**：
- 当前目录是否有 `aiflow`（Windows `aiflow.cmd`）和 `RUNTIME.json`；
- 磁盘余量（解压后约 150-200MB；RAG 另需约 4-6GB）；
- 是否有可选的 RAG 外挂包/模型包；
- 不需要检查系统 Python。

**`.venv` 路线**：
- OS/架构、Python ≥3.10、git、磁盘余量（RAG 约 4-6GB）；
- 是否已有 `.venv`、`wheels/`、`data/models/`。

把结论按“已验证 / 未知”两栏告诉用户。

## 3. 问选项（一次问清）

1. 路线：绿色 / `.venv`（默认绿色）。
2. RAG：要 / 不要（默认不要）。
3. 网络：在线 / 离线（`.venv` 路线必需；绿色 core 不需要联网）。
4. 下载源：默认镜像；失败时给备用选项，**不要偷偷测速或改全局配置**。
5. 是否执行 `setup` 注册 MCP（默认是）。
6. 是否安装全局 CC skills：`setup --install-cc-skills`（opt-in）。
   - 先跑 `setup --help` 确认参数存在；不存在就跳过，不要硬跑。

## 4. 执行

### 4.1 绿色运行时

```bash
cd <runtime 根目录>
./aiflow --version
./aiflow serve --check
./aiflow setup
./aiflow setup --status
./aiflow serve --check
```

Windows：

```powershell
cd <runtime 根目录>
.\aiflow.cmd --version
.\aiflow.cmd serve --check
.\aiflow.cmd setup
.\aiflow.cmd serve --check
```

- 绿色运行时下 `setup` 应把 MCP 命令指向 `runtime/aiflow`（或 `runtime\aiflow.cmd`），不是 `runtime/python/bin/aiflow`。若指向后者，说明 runtime 是旧包，必须用当前 HEAD 重建。
- `setup --status` 是只读诊断：报告 MCP 是否注册/是否 stale、skills 是否缺失/过期、RAG 是否可用，并给出下一步；stale 时提示重载窗口/新会话。
- 不要启动长驻进程。

可选 RAG（仅在用户确认、且 runtime 含 `runtime add-rag` 时）：

```bash
./aiflow runtime add-rag --from <rag-addon.tar.gz> \
  --model-from <models-bge-m3.tar.gz> --yes
./aiflow runtime add-rag --status
./aiflow doctor
```

如果 `runtime add-rag` 不存在：runtime 是旧包，先让用户用当前 HEAD 重建（见 `docs/archive/phases/PHASE4_P4-10_REPORT.md`），不要手写复制 wheel。

### 4.2 `.venv` 路线

- 在线：`./install.sh`（Linux/macOS）或 `.\install.ps1`（Windows）；RAG 加 `--with-rag` / `-WithRag`。
- 离线：Linux `./install.sh --offline`；Windows `.\install.ps1 -Offline`；配件包解压到 `wheels/`。
- 安装只进工具目录 `.venv`；不碰系统 pip。
- 注册：`aiflow setup`；装 skills：`aiflow setup --install-cc-skills`（若可用）。

## 5. API（aiflow 不需要）

- aiflow 不调用 LLM/API；内部 LLM 已退役（2026-11-25）。
- 不需要配置 `DEEPSEEK_API_KEY`，也不读取 CC/CCswitch 的 key。
- evidence 模式：CC 推理，aiflow 只提供工具与证据。

## 6. 自检

```bash
# 绿色
./aiflow --version
./aiflow serve --check      # 应显示 10 tools；stale 时提示重启

# .venv
aiflow --version
aiflow serve --check
```

`pytest -q` 仅开发机/仓库内需要。

失败时按：MCP 缺失→重启 CC；stale→重启；下载失败→换显式镜像或离线包；Windows 乱码→`chcp 65001` + `PYTHONIOENCODING=utf-8`。

## 7. 结束语（必须原样说）

> 环境已就绪，请重启 CC / 重载窗口，再打开公司项目。

然后提示用户：第二个对话第一句可以说“用 aiflow 初始化这个项目，先做项目侦察”。

## 参考

- aiflow 工具目录 `docs/ONBOARDING.md`（安装/注册/第二个对话）
- aiflow 工具目录 `docs/PORTABLE_DISTRIBUTION.md` §2B
- aiflow 工具目录 `docs/WINDOWS.md`（Windows 特有）
- aiflow 工具目录 `docs/archive/phases/PHASE4_P4-10_REPORT.md`（RAG 外挂包历史证据）