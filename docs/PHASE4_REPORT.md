# Phase 4 报告：P4-6 write guard（实现 + lab 验收 + 安装）

> 层级：L2 报告｜状态：✅ 实现/测试/lab 验收完成；**已安装**到用户 settings（2026-11-28）｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-6、`docs/DECISIONS.md` ADR-070、`docs/STATUS.md` §1/§5/§7
> 边界：公司项目零写入；只改用户 `~/.claude/settings.json`（经批准，含备份）与 `~/.aiflow/`。

---

## 1. 结论

- P4-6 从“模板”推进到**可安装的严格子 agent write guard**。
- 探测确认 Claude Code 2.1.322 的 PreToolUse 输入能区分主 CC 与子 agent（`agent_id`/`agent_type`）。
- 新增 34 条契约测试；全量 **1558 passed + 1 skipped**。
- `/tmp/aiflow-hook-lab` 端到端验证：子 agent 写公司目录/Bash 写被拦，写 vault 放行；主 CC 写公司目录放行；日志无文件内容。
- 已安装到真实 `~/.claude/settings.json`（经批准；备份 `~/.aiflow/backups/settings-<ts>.json`），并用真实 policy 做直接决策验证。

## 2. 探测证据（Step 0）

- 场地：`/tmp/aiflow-hook-probe`，`claude --settings ... -p`，模型 haiku；两轮成本约 $0.19。
- 子 agent 的 `PreToolUse` payload 含：`agent_id`、`agent_type`、`session_id`、`cwd`、`permission_mode`、`tool_name`、`tool_input`、`transcript_path`。
- 主 CC 的同字段 payload **不含** `agent_id`/`agent_type`。
- `exit 2` 与 JSON `permissionDecision: deny` 均能阻断，文件未落盘；采用 JSON deny（报错更干净）。

## 3. 实现

| 文件 | 作用 |
|---|---|
| `aiflow/core/write_policy.py` | 从 `vault/projects/index.yaml` + `data/workspaces/index.json` 推导受保护根；realpath/边界匹配；生成 policy |
| `cc_skills/conductor/hooks/write_guard.py` | stdlib-only PreToolUse hook；主 CC 放行；子 agent 写工具白名单；Bash 写模式 best-effort；嵌套 Agent 拒绝；JSONL 日志 |
| `aiflow/tools/hooks.py` | install/status/uninstall/refresh-policy；settings 备份 + 原子合并；只移除 aiflow 标记条目 |
| `aiflow/cli.py` | `aiflow hooks install|status|uninstall|refresh-policy`；默认 dry-run，`--yes` 落盘 |
| `tests/contract/test_hooks_write_guard.py` | 34 条契约 |
| `cc_skills/conductor/hooks/README.md`、`settings.example.json` | 设计、安装、残余风险、参考配置 |

## 4. 行为

| 调用者 | 工具 | 决策 |
|---|---|---|
| 主 CC | 任意 | 放行；写已登记公司根只记审计 |
| 子 agent | Write/Edit/MultiEdit/NotebookEdit | 只允许 `vault/`、`data/`、`/tmp/aiflow-*`（可加 `--allow-root/--allow-glob`） |
| 子 agent | Bash | 写命令模式拒绝（best-effort） |
| 子 agent | Agent/Task | 默认拒绝嵌套 |
| 子 agent | Read/Grep/Glob 等 | 放行 |

作用范围：只在已登记公司项目内生效（`cwd` 命中 `scope_roots`，或目标路径/命令命中 `protected_roots`）；
其他项目的子 agent no-op，不影响日常使用。

失败语义：stdin 坏 → 放行；策略缺失/损坏 → 主 CC 放行、子 agent 写/Bash/Agent 拒绝；日志失败不影响决策。

## 5. 测试与验收

- 新增契约：**34 passed**（策略推导、坏索引、路径边界、软链逃逸、相对路径/`..`、主/子 agent 决策、Bash 模式、嵌套 Agent、hook 协议、日志脱敏、安装/卸载/幂等/坏 settings/CLI status）。
- 全量：`pytest -q` → **1558 passed + 1 skipped**（2026-11-28）。
- lab 端到端（`/tmp/aiflow-hook-lab`，假公司 `/tmp/company-guard-probe/company`，成本约 $0.15）：

| 动作 | 结果 |
|---|---|
| 子 agent `Write` 公司目录 | DENIED；文件不存在 |
| 子 agent `Write` vault | ALLOWED；文件存在 |
| 子 agent `Bash echo > 公司目录` | DENIED；文件不存在 |
| 主 CC `Write` 公司目录 | ALLOWED；文件存在 |
| 日志 | 4 条 JSONL；含 agent_id/decision/path，无文件内容 |
| 卸载 | 移除 aiflow 条目与脚本/策略；settings 语义还原（JSON 缩进规范化，原始字节在备份） |

## 6. 残余风险

1. **Bash 不是沙箱**：仅写命令模式匹配；`python -c` 等复杂写法可能漏拦。真正隔离属 P4-3/P4-4。
2. **主 CC 被信任**：主 CC 写公司根放行（应用 patch 的路径），仅审计。
3. **策略快照**：新 attach 项目后需 `aiflow hooks refresh-policy --yes`；否则新根不在审计列表（但子 agent 仍因不在 allowed_roots 被拦）。
4. **settings 合并**：JSON 缩进会规范化；备份保留原始字节。
5. **Windows**：命令依赖 PATH 中的 `python3`。

## 7. 安装与回滚（已安装）

```bash
aiflow hooks install          # 预演
aiflow hooks install --yes    # 已执行（2026-11-28）
aiflow hooks status           # installed=true
aiflow hooks uninstall --yes  # 回滚
```

安装前备份到 `~/.aiflow/backups/settings-<ts>.json`；卸载只移除带 aiflow 标记的条目。
安装后需**新开 CC 会话**才加载 hook。

## 8. 下一步

- 新开会话后，在真实公司项目做一次“子 agent 尝试写 → 拒绝”验收（只读探测，不写公司代码）。
- 新 attach 项目后运行 `aiflow hooks refresh-policy --yes`。
- P4-6 之外条目继续按 `docs/PHASE4_BACKLOG.md` 触发。

---

_最后更新：2026-11-28｜P4-6 实现/测试/lab 验收完成；已安装到用户 settings；待新会话复验。_