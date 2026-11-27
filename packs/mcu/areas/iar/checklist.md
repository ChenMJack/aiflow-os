# IAR checklist

## 工程

- `.eww`/`.ewp` 工作区与工程；目标/配置（Debug/Release）
- 芯片型号、链接文件（`.icf`）、启动文件
- 工具链版本（IAR EWARM）与编译选项

## 构建

- 预处理/包含路径/宏
- 优化等级与调试信息
- 链接 map 与 section 放置

## 调试

- C-SPY 驱动（J-Link/ST-Link）
- 下载/复位/断点；flash loader
- 半主机/printf 重定向

## 证据

- 构建日志、map 文件、调试器输出
- 芯片/板级信息来自 profile/文档，不猜

## 边界

- 烧写/擦除/改工程文件先确认
- 不把公司工程/芯片知识写进 pack