# Conductor hooks（Phase 4 P4-6：write guard）

> 目标：让“子 agent 默认只读”从**约定**变成 **PreToolUse 硬拦**；主 CC 仍可应用授权 patch。
> 默认**不安装**；安装/卸载都要用户批准。不写公司项目、不写项目 `.claude/`。

## 结论（2026-11-28 探测）

- Claude Code 2.1.322 的 PreToolUse 输入里，子 agent 的调用带 `agent_id` + `agent_type`，主 CC 不带。
- `exit 2` 与 JSON `permissionDecision: deny` 都能拦截；本实现用 JSON，报错信息更干净。
- 因此采用**严格子 agent 模式**：只拦子 agent，不影响主 CC。

## 行为

| 调用者 | 工具 | 决策 |
|---|---|---|
| 主 CC | 任意 | 放行；写已登记公司根只记审计日志 |
| 子 agent | `Write` / `Edit` / `MultiEdit` / `NotebookEdit` | 只允许 `allowed_roots` / `allowed_globs`（默认 `vault/`、`data/`、`/tmp/aiflow-*`） |
| 子 agent | `Bash` | 按写命令模式拒绝（best-effort，**不是沙箱**） |
| 子 agent | `Agent` / `Task` | 默认拒绝嵌套派工 |
| 子 agent | `Read` / `Grep` / `Glob` 等 | 放行 |

被拒的写不会落盘；返回 patch/报告，由主 CC 应用。

**作用范围**：只在已登记公司项目内生效——`cwd` 命中 `scope_roots`，或目标路径/命令命中 `protected_roots`；
其他项目的子 agent 不受影响（no-op）。

## 安装 / 检查 / 卸载

```bash
# 默认 dry-run，只打印计划
aiflow hooks install

# 真正写入（会先备份 ~/.claude/settings.json）
aiflow hooks install --yes

aiflow hooks status
aiflow hooks refresh-policy --yes   # 项目注册表变化后重算受保护根
aiflow hooks uninstall              # 默认 dry-run
aiflow hooks uninstall --yes
```

安装产物：

- `~/.aiflow/hooks/write_guard.py`（本目录 `write_guard.py` 的副本）
- `~/.aiflow/hooks/write-policy.json`
- `~/.claude/settings.json` 里一条 PreToolUse 条目

备份在 `~/.aiflow/backups/settings-<ts>.json`；卸载只移除带 aiflow 标记的条目，保留用户其他 hooks。

## 策略文件

`write-policy.json` 由 `aiflow/core/write_policy.py` 生成：

- `allowed_roots`：`vault/`、`data/`（可加 `--allow-root`）
- `allowed_globs`：默认 `/tmp/aiflow-*`
- `protected_roots`：`vault/projects/index.yaml` + `data/workspaces/index.json` 里的 `code_root`
- `bash_policy`：`deny_write_patterns` | `deny` | `audit`
- `log_path`：默认 `~/.aiflow/logs/write-guard.jsonl`

日志只记工具/路径/决策/agent，不记文件内容；只记拒绝、子 agent 写/嵌套派工、主 CC 写受保护根，只读 Bash 不记。

## 失败语义

- stdin 不是合法 JSON → 放行（坏 hook 不能锁死编辑器）。
- 策略缺失/损坏 → 主 CC 放行；子 agent 的写/Bash/Agent 拒绝（fail-closed）。
- 日志写入失败 → 不影响决策。

## 残余风险（必须知道）

1. **Bash 不是沙箱**：只做写命令模式匹配；已覆盖重定向、heredoc/解释器 stdin、`scp`/`rsync`、构建/安装、`systemctl`、`aiflow` 写命令等；`rg`/`git status`/`aiflow brief|doctor|list` 等只读命令放行。真正的隔离需要 P4-3/P4-4。
2. **guard_bypass 观测**：同一 session+agent 在 10 分钟窗口内被拒绝后，若再次尝试同路径写入会直接拒绝并记 `bypass: true`；后续写能力工具/写命令也会在日志标 `bypass: true`（审计，不一定拒绝）。状态文件在 `~/.aiflow/logs/write-guard-state/`（可用 `AIFLOW_WRITE_GUARD_STATE` 覆盖）。
2. **主 CC 被信任**：主 CC 写公司根放行（这是应用 patch 的路径）；只记审计。
3. **策略是静态快照**：新 attach 项目后要 `aiflow hooks refresh-policy --yes`，否则新 code_root 不在审计列表（子 agent 仍因不在 allowed_roots 而被拦）。
4. **settings 合并会规范化 JSON 缩进**：语义不变，原始字节在备份里。
5. **Windows**：命令用 `python3`；需确保 PATH 里有 Python 3。
6. **日志无轮转**：`~/.aiflow/logs/write-guard.jsonl` 只追加；量大时手动归档/清理。

## 验证

- `tests/contract/test_hooks_write_guard.py`（34 条）：策略、路径逃逸、决策、hook 协议、安装/卸载。
- `/tmp/aiflow-hook-lab` 端到端：子 agent 写假公司目录 → 拒绝；写 vault → 放行；Bash 写 → 拒绝；主 CC 写公司目录 → 放行；公司目录仅主 CC 文件存在。
- 证据与残余风险见 `docs/HISTORY/archive-2026-12-09/phases/PHASE4_REPORT.md`。