# aiflow on Codex（最小指令模板）

> 用法：把本文件内容放到项目根 `AGENTS.md`，或合并进 `~/.codex/AGENTS.md`。
> 这是给 Codex 的最小约束，不是 CC skills 的等价物。

本项目可能通过 MCP 提供 aiflow 工具：`brief` / `doctor` / `build` / `run` /
`deploy` / `serial` / `debug` / `logs` / `collect` / `workflow`。

## 先侦察，再动手

1. 用户说“理解/分析项目”时，先调用 `brief`，需要时再 `doctor`；只读，不写项目。
2. 用户说“编译/运行/部署/调试”时，先用 `doctor` 确认环境和 profile；缺信息就问用户。
3. `deploy` / 烧写 / 重启服务 / 改工程文件属于不可逆动作，必须先得到用户明确确认。
4. 没有用户授权，不写公司项目；不复制公司代码/机密到记忆或外部服务。

## 证据与结论

- 结论优先引用 aiflow 工具输出（artifact / evidence_id / 日志片段）；没有证据就说“未验证”。
- 工具输出不够时，再读必要的文件或跑最小命令；不要先猜。
- 构建失败先看 `logs`/`debug`，不要盲目改代码。

## 路线与角色

- aiflow 不替用户选剧本/角色；Codex 也不要假装有 CC 的 conductor skills。
- 若需要路线参考，可用 CLI：`<runtime>/aiflow playbook list`、`<runtime>/aiflow role list`，
  然后把候选路线和代价告诉用户，由用户确认。
- 用户确认后，按阶段推进；每阶段结束给出产物、证据和下一步。

## 记忆

- 项目记忆由用户确认后再写入；不要把聊天全文或公司机密写进 vault。