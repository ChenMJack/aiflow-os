# RTOS checklist

- 调度：优先级/时间片/抢占；tick 频率
- 任务：栈大小/优先级/阻塞点
- 同步：mutex/semaphore/queue；优先级反转
- ISR：ISR 安全 API、临界区、延迟处理
- 内存：堆/池/碎片；溢出检测

## 证据

- 任务列表/栈水位/CPU 占用（若可观测）
- 崩溃现场/日志；claim 需证据