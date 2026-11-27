# J-Link debug notes

- 连接失败：电压/地/线序、SWD 引脚复用、芯片保护/读保护。
- `JLinkExe` 命令：`connect`、`erase`、`loadfile`、`r`、`g`、`halt`。
- GDB：`JLinkGDBServer -device <chip> -if SWD -speed 4000`，再连 gdb。
- RTT：`JLinkRTTClient`；确认 RTT 控制块地址。
- 烧写/擦除/解锁前确认；先保存日志与现场。