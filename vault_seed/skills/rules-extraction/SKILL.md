---
name: rules-extraction
description: 从公司文档提取 standards/limits/permissions/workflow 到 rules.md。
---

# rules-extraction

1. 只写派生规则 + 来源锚点，不复制公司原文。
2. 分类：standards（命名/错误码/评审/文档）、limits（禁止 API/性能/内存/依赖）、permissions（能改/不能改/部署）、workflow（构建/测试/发布/评审）。
3. 每条标来源（文档路径/`file:line`）与置信度。
4. 没有文档：写 `no docs found: using personal defaults + industry pack`，让用户确认。
5. 不直接写 `standards/`；主 CC 在用户确认后写入。
