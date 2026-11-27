# Driver / BSP glossary

| 术语 | 含义 | 常见证据 |
|---|---|---|
| BSP | Board Support Package：板级初始化与驱动集合 | 内核源码、DTB、文档 |
| DTB / DTBO | Device Tree Blob / Overlay：硬件描述 | `/proc/device-tree`、`dtc` |
| defconfig | 内核默认配置 | `arch/*/configs/*_defconfig` |
| probe | 驱动绑定设备时的初始化入口 | `dmesg`、驱动源码 |
| pinctrl | 引脚复用/电气配置 | DTS、`/sys/kernel/debug/pinctrl` |
| regulator | 电压/电流调节 | DTS、`/sys/class/regulator` |
| DMA | 直接内存访问 | 驱动源码、`dmesg` |
| IIO | Industrial I/O 子系统 | `/sys/bus/iio` |
| runtime PM | 运行时电源管理 | `/sys/devices/.../power` |
| initramfs | 早期用户空间 | 启动日志 |