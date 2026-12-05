# Codex harness（experimental）

> 层级：L2 操作｜状态：🚧 MVP（MCP only）｜最后更新：2026-12-05
> 目标：让 Codex 通过 MCP 使用 aiflow 的执行层；不承诺 CC skills/conductor 的等价能力。

## 1. 能力边界

- **可用**：aiflow 的 10 个 MCP 工具（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
- **不可用/不等价**：CC 的 conductor/usage/router/角色 skills；Codex 不会自动读 `vault/playbooks` 选路线。
- **路线**：用户说目标，Codex 自己判断；需要剧本/角色索引时可用 CLI `playbook list` / `role list`，但由用户确认。
- **无痕**：安装器只写 Codex 配置；不写公司项目、不装 CC skills。

## 2. 安装

### 2.1 安装器（推荐）

安装向导第 1 步勾选 **Codex**（Claude Code 默认安装），第 3 步会写：

- `$CODEX_HOME/config.toml`（默认 `~/.codex/config.toml`）
- 一个带标记的 managed block：`# >>> aiflow managed >>> ... # <<< aiflow managed <<<`

不会覆盖你已有的其他 `[mcp_servers.*]`；如果已有未标记的 `[mcp_servers.aiflow]`，安装器拒绝覆盖并提示手动处理。

### 2.2 手动（`codex mcp add`）

```bash
codex mcp add aiflow -- <runtime>/aiflow serve
```

Windows 建议用 runtime 的 python 直接启动（避免 `.cmd` 直接 exec 的差异）：

```powershell
codex mcp add aiflow -- <runtime>\python\python.exe -P -m aiflow.cli serve
```

也可以在 `~/.codex/config.toml` 手写：

```toml
[mcp_servers.aiflow]
command = "/path/to/runtime/python/bin/python3"   # Windows: C:\\path\\runtime\\python\\python.exe
args = ["-P", "-m", "aiflow.cli", "serve"]

[mcp_servers.aiflow.env]
PYTHONPATH = "/path/to/runtime/app:/path/to/runtime/pylib"
# 开发模式（runtime 在仓库内）可加：
# AIFLOW_DEV_REPO = "/path/to/aiflow-repo"
```

Windows 的 `PYTHONPATH` 用 `;` 分隔，并补 `pylib\win32`、`pylib\win32\lib`。

## 3. 最小指令（AGENTS.md）

Codex 没有 CC skills，需要一份最小约束。模板：

- [`docs/harness/codex/AGENTS.md`](harness/codex/AGENTS.md)

用法：

1. 复制到项目根 `AGENTS.md`（Codex 会自动读取）；或
2. 合并到 `~/.codex/AGENTS.md`（全局）。

模板只约束：先 brief/doctor、不可逆动作先确认、证据优先、不自动选路线、记忆需用户确认。
不会写项目目录（由你手动放置）。

## 4. 验证

```bash
codex mcp list          # 应看到 aiflow
```

在 Codex 里让它执行：

```text
先调用 aiflow brief 看一下这个项目，只读，不要改代码。
```

若失败：

- 检查 `~/.codex/config.toml` 的 managed block；
- 确认 command 路径存在、`PYTHONPATH` 指向 runtime 的 `app`/`pylib`；
- Windows 检查 `.pyd` 是否被运行中的进程锁住；先停 aiflow/MCP。

## 5. 卸载

安装器主页 → 卸载 → 勾选“移除 Codex MCP 条目”。
或手动删除 `config.toml` 里 `# >>> aiflow managed >>>` 到 `# <<< aiflow managed <<<` 的整段。

## 6. 已知限制

- Codex 只支持 stdio MCP；aiflow 当前正好是 stdio。
- 没有 CC 的 conductor/角色编排；需要时由用户/Codex 用 CLI 索引手工推进。
- Token/模型统计不在 aiflow 侧；Codex 侧统计需自行查看。
- Cursor/Workbuddy/Codebuddy/DeepSeek 尚未适配。