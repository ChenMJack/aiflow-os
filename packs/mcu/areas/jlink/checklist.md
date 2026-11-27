# J-Link checklist

- 接口：SWD/JTAG、目标电压、接线/地
- 设备名/芯片型号；速度（kHz）
- 复位方式（normal/reset pin/halt）
- 脚本：`JLinkExe`/`JLinkGDBServer`/RTT
- 烧写/擦除/解锁是不可逆动作，先确认

## 证据

- J-Link 版本、命令/脚本、连接日志
- 目标芯片/板级信息来自 profile/文档