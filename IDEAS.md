# IDEAS：想法缓冲区

> 层级：L2 状态｜状态：🚧 待评估｜必读：否｜最后更新：2026-11-20
> 规则：看到不相关 bug / 异味 / 改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-11）。

## 待评估

- **生产代码的 subprocess 解码（2026-11-20，G5 顺带发现，待评估）**：`aiflow/tools/*`、`aiflow/nodes/qt_debug_nodes.py`、`aiflow/doctor/checks.py`、`aiflow/core/host.py` 多处 `subprocess.run(..., text=True)` 未显式 `encoding`；中文 Windows 下若工具输出 UTF-8（如 GCC/CMake/中文日志），可能 `UnicodeDecodeError` 或乱码，导致证据误判。是否统一走一个 `run_capture()` 帮助函数需指挥官决定。G5 未改生产代码。

