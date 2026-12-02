---
name: docs-first
description: 有文档先读文档，再读代码；证据带路径/行号。
---

# docs-first

1. 先找 README、规范、设计文档、CI/构建脚本、权限/部署说明。
2. 文档与代码冲突：两边都列，标 `conflict`，不擅自站队。
3. 没有文档：明确 `no docs found`，再用代码/配置推断，并标 `inferred`。
4. 每条结论带来源（文档路径/`file:line`）。
