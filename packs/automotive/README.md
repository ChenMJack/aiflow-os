# packs/automotive

汽车电子行业包（Phase 3，通用方法）。不含公司/芯片专有信息。

## 区域

- `areas/can_lin/`：CAN/LIN 总线
- `areas/diagnostics/`：UDS/OBD
- `areas/functional_safety/`：功能安全概念

## 边界

- 安全关键变更人工确认；不替代认证。
- 公司数据只进 `vault/projects/`。
- 只加文件，不改核心。