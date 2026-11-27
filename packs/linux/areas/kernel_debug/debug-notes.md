# Kernel debug notes

## 连接与断点

- kgdb/gdb：确认串口/网络、`nokaslr`、符号文件
- 断点优先放在失败路径与资源申请处
- 断点会改变时序；并发问题优先用 trace

## 追踪

- `ftrace` function_graph、事件过滤
- `perf` 采样
- `lockdep` 报告、`KASAN` 报告

## 崩溃后

- pstore/ramoops 读取上次崩溃
- kdump vmcore + crash 工具
- 保存原始日志到工具侧证据包，不复制公司代码

## 边界

- 一次只验证一个假设
- 同一错误 3 次仍无进展 → 停，要求新证据