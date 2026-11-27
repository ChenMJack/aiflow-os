---
name: aiflow-onboarding
description: 第一次在新电脑/新公司使用 aiflow：检查环境、选择安装方式、注册 MCP、重启 CC。
---

# aiflow onboarding（第一个对话）

适用：用户说“第一次在新公司/新电脑用 aiflow”“安装/注册 aiflow”。
场景：**在 aiflow 仓库或解压后的工具目录**，不是公司项目目录。
目标：用户只回答选项；CC 执行、验证，最后明确提示重启。

## 0. 硬边界（先读）

- 第一个对话**还没有 MCP**；只能走 CLI。注册后必须重启 CC/重载窗口，MCP 才会出现。
- 不写公司项目目录；不建 `.mcp.json` / `.aiflow/` / 项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- 不改全局 `pip.conf` / 终端环境；全局写入仅限三类，均 opt-in、可卸载：`~/.claude.json`、可选 `~/.claude/skills/`、可选 `~/.aiflow/policy.global.yaml`。
- aiflow 不调用任何 LLM/API；不需要读取、回显或写盘 API key。

## 1. 检查（只读）

确认 OS/架构、Python ≥3.10、git、磁盘余量（RAG 约需 4-6GB），以及是否已有 `.venv`、`wheels/`、`data/models/`。
把结论按“已验证 / 未知”两栏告诉用户。

## 2. 问选项（一次问清）

1. 本体：`core` 还是 `core+dev`（默认 core+dev）。
2. RAG：要 / 不要（默认不要）。
3. 网络：在线 / 离线。
4. 下载源：默认镜像；失败时给备用选项，**不要偷偷测速或改全局配置**。
5. 是否执行 `aiflow setup` 注册 MCP。
6. 是否安装全局 CC skills：`aiflow setup --install-cc-skills`（opt-in）。
   - 先跑 `aiflow setup --help` 确认该参数是否存在；
   - **不存在就跳过**并告诉用户“该能力待后续实现”，不要硬跑不存在的命令。

## 3. 执行

- 在线：`./install.sh`（Linux/macOS）或 `.\install.ps1`（Windows）；RAG 加 `--with-rag` / `-WithRag`。
- 离线：Linux `./install.sh --offline`；Windows `.\install.ps1 -Offline`（2026-11-24 真机验收通过）。配件包用 `scripts/bundle_wheels.sh` / `.ps1` 生成并解压到 `wheels/`。
- 安装只进工具目录 `.venv`；不碰系统 pip。
- 注册：`aiflow setup`；装 skills：`aiflow setup --install-cc-skills`（若可用）。

## 4. API（aiflow 不需要）

- aiflow 不调用 LLM/API；内部 LLM 已退役（2026-11-25）。
- 不需要配置 `DEEPSEEK_API_KEY`，也不读取 CC/CCswitch 的 key。
- evidence 模式：CC 推理，aiflow 只提供工具与证据。

## 5. 自检

```bash
aiflow --version
aiflow serve --check      # 应显示 10 tools；stale 时提示重启
pytest -q                 # 仅开发机/仓库内需要
```

失败时按：MCP 缺失→重启 CC；stale→重启；下载失败→换显式镜像或离线包；Windows 乱码→`chcp 65001` + `PYTHONIOENCODING=utf-8`。

## 6. 结束语（必须原样说）

> 环境已就绪，请重启 CC / 重载窗口，再打开公司项目。

然后提示用户：第二个对话第一句可以说“用 aiflow 初始化这个项目，先做项目侦察”。

## 参考

- `docs/PLAYBOOK_NEW_COMPANY.md` §1
- `docs/PORTABLE_DISTRIBUTION.md`