# Driver / BSP checklist

## 先确认（读原路径，不复制公司资料）

- SoC / 板级型号、内核版本、defconfig、DTB 来源
- 外设总线：i2c / spi / gpio / pwm / adc / irq
- 时钟、regulator、pinctrl、电源域
- 原理图 / BOM / 器件手册的路径（只登记指针）

## 驱动结构

- probe/remove 的失败路径是否释放已申请资源
- 并发：锁、中断上下文、workqueue/threaded IRQ
- suspend/resume、runtime PM
- DMA 与缓存一致性
- 设备树绑定与文档是否一致

## 证据

- `dmesg`、`/proc/device-tree`、`/sys/class/*`、`lsmod`/`modinfo`
- 构建日志与工具链版本
- 结论引用日志/文件；不足标 `unknown`

## 边界

- 未授权不写板子/生产设备；不改公司工程文件
- 不把公司/芯片专有信息写进 pack；只写通用方法