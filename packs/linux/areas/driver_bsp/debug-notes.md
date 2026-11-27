# Driver / BSP debug notes

## 顺序

1. 收集证据：完整 `dmesg`、内核版本/config、DTB、驱动源码版本
2. 缩小范围：按 probe 阶段、总线、时钟/电源、pinctrl 分段
3. 一次只改一个变量，记录前后证据

## 常用手段

- `dmesg -w`、`printk` 级别、`dynamic_debug`
- `ftrace`（function_graph）、`perf`
- `/sys/kernel/debug/*`、`/proc/device-tree`
- `strace`/`ldd`（用户态配合）

## 常见根因

- probe defer（依赖未就绪）
- 时钟/regulator 未使能
- pinctrl 冲突或复用错误
- DMA 地址/缓存一致性
- 设备树与驱动绑定不匹配

## 边界

- 先证据后假设；没有日志不声称已验证
- 重启/烧写/改板级配置前先确认