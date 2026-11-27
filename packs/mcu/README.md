# packs/mcu

Phase 2 第一批 MCU 行业包（ADR-066）。只写通用方法，不含公司/芯片专有信息。

## 区域

- `areas/iar/`：IAR 工程/构建/调试
- `areas/keil/`：Keil MDK / uVision
- `areas/jlink/`：J-Link / SWD / JTAG
- `areas/serial/`：串口/启动
- `areas/rtos/`：FreeRTOS / RT-Thread

## 约束

- `packs/` 是 git 跟踪的核心知识；公司数据只进 `vault/projects/`（gitignored）。
- 烧写/擦除/部署是不可逆动作，先确认。
- 新增领域知识优先加文件，不改 Python 核心。
- Schema：`docs/schema/pack.schema.yaml`；加载：`aiflow pack validate`。