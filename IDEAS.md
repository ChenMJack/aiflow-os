# IDEAS：想法缓冲区

> 层级：L2 状态｜状态：🚧 待评估｜必读：否｜最后更新：2026-11-20
> 规则：看到不相关 bug / 异味 / 改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-11）。

## 待评估

- **evidence 矩阵的 gdb 可能 attach 到错误 PID**（2026-11-20，W-5.4 回放发现）：
  D8013 回放的 `evidence_package` 里 gdb 抓到的是 `bash` PID（1120846）在 `wait4()`，
  不是 `main_application`；LLM 在 hypothesis 中明确指出现场不是应用进程。
  需查 `_collect_one_evidence` / `debug_gdb` 的进程解析（可能取了父 shell 或错误匹配），
  避免把错误进程栈当硬件现场。
- **MCP server 长驻旧代码**（2026-11-20，W-5.4 回放发现）：修改 `aiflow/` 后，
  已运行的 `aiflow serve` 仍用旧模块，导致 S4 回放隔离在端到端重跑中未生效。
  需要重启 server 或提供 reload 机制；当前只能单测验证 + 重启后复验。

