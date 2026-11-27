# Keil MDK checklist

## 工程

- `.uvprojx`/`.uvoptx`；Target 配置
- 芯片型号、启动文件、scatter file（`.sct`）
- 工具链：ARMCC/ARMCLANG 版本与选项

## 构建

- 包含路径/宏/优化等级
- 链接 map 与 section 放置
- 输出 `.axf`/`.hex`/`.bin`

## 调试

- uVision 调试器（J-Link/ULINK/ST-Link）
- 下载算法、复位方式、断点
- printf/ITM/SWO

## 证据

- 构建日志、map、调试输出
- 芯片/板级信息来自 profile/文档

## 边界

- 烧写/擦除/改工程文件先确认