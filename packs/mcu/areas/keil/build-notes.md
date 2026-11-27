# Keil build notes

- 命令行：`UV4.exe -b project.uvprojx -t "Target 1" -o build.log`
- 输出：`.axf`/`.hex`/`.bin`；map 检查 section/大小。
- 常见失败：芯片/启动文件不匹配、scatter 地址错、宏/路径缺失、工具链版本不一致。
- 记录：MDK 版本、Target、芯片型号、构建命令与返回码。
- 不改公司工程文件，除非用户授权。