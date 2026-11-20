# IDEAS：想法缓冲区

> 层级：L2 状态｜状态：🚧 待评估｜必读：否｜最后更新：2026-11-20
> 规则：看到不相关 bug / 异味 / 改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-11）。

## 待评估

- **install.ps1 仍设置 `$env:PIP_INDEX_URL`**（2026-11-20，P2-16 勘察时发现）：
  `install.ps1:7` 直接 `$env:PIP_INDEX_URL="https://repo.huaweicloud.com/..."`，
  与 P2-16 修复前的 install.sh 同类（覆盖用户源且无提示）。P2-16 范围仅
  install.sh；建议后续改为 `pip install -i` 参数 + 提示。
