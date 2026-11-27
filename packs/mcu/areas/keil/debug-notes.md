# Keil debug notes

- uVision：下载算法、复位方式、断点/观察点。
- printf：ITM/SWO 或 UART 重定向；确认时钟/引脚。
- HardFault：保存 LR/PC/xPSR、栈帧；先证据后改代码。
- 优化等级影响变量可见性；必要时临时 -O0。
- 烧写/擦除先确认；证据：构建日志、调试输出、串口日志。