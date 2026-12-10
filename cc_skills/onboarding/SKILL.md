---
name: aiflow-onboarding
description: 第一次在新电脑/新公司使用 aiflow：使用绿色纯净版，检查环境、安装/注册 MCP、可选 RAG、重启 CC。
---

# aiflow onboarding（第一个对话）

适用：用户说“第一次在新公司/新电脑用 aiflow”“安装/注册 aiflow”。
场景：**在绿色纯净版根目录**（含 `aiflow` + `RUNTIME.json`，通常在解压包的 `runtime/` 下）；**不是公司项目目录**。
目标：用户只回答选项；CC 执行、验证，最后明确提示重启。

完整流程与可复制提示词：aiflow 工具目录下的 `README.md` 与 `docs/OPERATIONS.md` §5；历史命令见 `docs/HISTORY/`。

## 0. 硬边界（先读）

- 第一个对话**还没有 MCP**；只能走 CLI。注册后必须重启 CC/重载窗口，MCP 才会出现。
- 绿色纯净版只写 runtime 目录 + `~/.claude.json`；不碰系统 Python/pip，不建 `.venv`。
- 不写公司项目目录；不建 `.mcp.json` / `.aiflow/` / 项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- 不改全局 `pip.conf` / 终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- aiflow 不调用任何 LLM/API；不需要读取、回显或写盘 API key。
- **不要在 aiflow 源码仓库根目录或 `runtime/app/` 里执行本流程**：那里的 `CLAUDE.md` 是“开发 aiflow”，不是“安装 aiflow”。若当前目录有这种 `CLAUDE.md`，停下并让用户改开 **runtime 根目录**（含 `aiflow` + `RUNTIME.json`）。

## 1. 运行方式（唯一）

只有 **绿色纯净版**：自带 Python，解压即用，不依赖系统 Python，不创建 `.venv`。
Linux RAG 外挂已真实验收 PASS；Windows 绿色纯净版资产需在 Windows 上构建后发布。

## 2. 检查（只读）

- 当前目录是否有 `aiflow`（Windows `aiflow.cmd`）和 `RUNTIME.json`；
- 磁盘余量（解压后约 150-200MB；RAG 另需约 4-6GB）；
- 是否有可选的 RAG 外挂包/模型包；
- 不需要检查系统 Python，也不需要 `.venv`/wheels。

把结论按“已验证 / 未知”两栏告诉用户。

## 3. 问选项（一次问清）

1. RAG：要 / 不要（默认不要）。
2. 网络：在线 / 离线（core 不需要联网；在线 RAG 才需要）。
3. 下载源：默认 release 固定资产；失败时给备用选项，**不要偷偷全量下载或改全局配置**。
4. 是否执行 `setup` 注册 MCP（默认是）。
5. 是否安装全局 CC skills：`setup --install-cc-skills`（opt-in）。
   - 先跑 `setup --help` 确认参数存在；不存在就跳过，不要硬跑。

## 4. 执行

### 4.1 绿色纯净版

首次安装：在解压目录运行 `runtime/aiflow-installer`（Windows `runtime\aiflow-installer.cmd`），按向导完成完整性检查 → 安装。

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

- 绿色纯净版下 `setup` 应把 MCP 命令指向 `runtime/aiflow`（或 `runtime\aiflow.cmd`），不是 `runtime/python/bin/aiflow`。若指向后者，说明 runtime 是旧包，必须用当前 HEAD 重建。
- `setup --status` 是只读诊断：报告 MCP 是否注册/是否 stale、skills 是否缺失/过期、RAG 是否可用，并给出下一步；stale 时提示重载窗口/新会话。
- 不要启动长驻进程。

可选 RAG（仅在用户确认、且 runtime 含 `runtime add-rag` 时）：

```bash
./aiflow runtime add-rag --from <rag-addon.tar.gz> \
  --model-from <models-bge-m3.tar.gz> --yes
./aiflow runtime add-rag --status
./aiflow doctor
```

如果 `runtime add-rag` 不存在：runtime 是旧包，先让用户用当前 HEAD 重建（见 `docs/HISTORY/archive-2026-12-09/phases/PHASE4_P4-10_REPORT.md`），不要手写复制 wheel。

### 4.2 卸载

停止向导/CC 后删除整个绿色纯净版目录；项目、`vault/`、`data/` 不受影响。

## 5. API（aiflow 不需要）

- aiflow 不调用 LLM/API；内部 LLM 已退役（2026-11-25）。
- 不需要配置 `DEEPSEEK_API_KEY`，也不读取 CC/CCswitch 的 key。
- evidence 模式：CC 推理，aiflow 只提供工具与证据。

## 6. 自检

```bash
./aiflow --version
./aiflow serve --check      # 应显示 10 tools；stale 时提示重启
```

`scripts/test.sh` 仅开发机/仓库内需要。

失败时按：MCP 缺失→重启 CC；stale→重启；下载失败→换显式镜像或离线包；Windows 乱码→`chcp 65001` + `PYTHONIOENCODING=utf-8`。

## 7. 结束语（必须原样说）

> 环境已就绪，请重启 CC / 重载窗口，再打开公司项目。

然后提示用户：第二个对话第一句可以说“用 aiflow 初始化这个项目，先做项目侦察”。

## 参考

- aiflow 工具目录 `README.md` 与 `docs/OPERATIONS.md`（安装/注册/第二个对话）
- `docs/HISTORY/PORTABLE_DISTRIBUTION_2026-12-09.md` §2B（历史）
- `docs/HISTORY/WINDOWS_2026-12-09.md`（Windows 历史细节）
- `docs/HISTORY/archive-2026-12-09/phases/PHASE4_P4-10_REPORT.md`（RAG 外挂包历史证据）