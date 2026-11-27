# IAR build notes

- 用 `IarBuild.exe`/`iarbuild` 命令行构建指定配置：
  `iarbuild project.ewp -build Debug`
- 输出：`.out`/`.hex`/`.bin`（按配置）；map 文件用于 section/大小检查。
- 常见失败：芯片型号/链接文件不匹配、包含路径缺失、宏未定义、flash loader 不匹配。
- 记录：IAR 版本、工程配置、芯片型号、构建命令与返回码。
- 不改公司工程文件（`.ewp` 等），除非用户授权。