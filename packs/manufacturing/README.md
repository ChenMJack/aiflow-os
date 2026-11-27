# packs/manufacturing

工业制造行业包（Phase 3，通用方法）。不含公司/芯片专有信息。

## 区域

- `areas/plc/`：PLC 集成
- `areas/industrial_network/`：Modbus/OPC UA
- `areas/hmi/`：HMI/上位机

## 边界

- 生产设备写操作/重启人工确认。
- 公司数据只进 `vault/projects/`。
- 只加文件，不改核心。