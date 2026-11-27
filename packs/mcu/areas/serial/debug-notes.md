# Serial debug notes

- 乱码：波特率/时钟/电平不匹配；先用已知波特率验证。
- 无输出：TX/RX 接反、地未共、流控、启动模式/bootloader。
- 采集：保存原始日志（含时间戳），不要只截一行。
- 交互：bootloader 窗口短，必要时复位后立即发送。
- 证据：`serial` 工具/日志文件；权限问题先查 dialout。