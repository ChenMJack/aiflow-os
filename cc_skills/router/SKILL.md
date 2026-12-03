---
name: aiflow-router
description: 把用户意图路由到 1-2 个角色与对应工具；无匹配时回退 CC 自由分析，仍受 usage 硬规则约束。
---

# aiflow router（意图 → 角色 → 工具）

路由是**建议规则**，不是硬限制；硬边界仍是 policy / gate / 无痕 / 不可逆确认。
一次选 1-2 个角色**顺序**使用，不并发投票、不引入多 Agent。

## 1. 先分类意图

- onboarding：第一次安装/注册/重启。
- init / recon：初始化项目、看项目结构。
- debug：排错、死机、崩溃、串口无输出、连不上。
- build / deploy：编译、打包、烧写、部署、重启服务。
- analyze / architecture：模块边界、依赖、入口、数据流、风险评估。
- review：评审改动、回归风险、可测性。
- requirements / terminology：需求澄清、术语、文档。
- management：范围、里程碑、风险、投入（可选）。

## 1.1 意图 → 剧本（先选路线，再选角色）

用户用目标说话，不背命令。先按紧凑索引选剧本，最多问一句澄清：

| 用户说法 | 剧本 |
|---|---|
| 接管项目/看代码 | `existing_code_onboarding` |
| 只有文档/产品资料 | `project_onboarding_docs` |
| 加功能/改造 | `feature_development` |
| bug/崩溃/串口无输出/服务起不来 | `debug_crash` |
| 架构评审/设计方案 | `architecture_review` |
| 从零新项目/选型 | `new_project_architecture` |

选中后再读该剧本全文和当前 stage 的 `role.yaml`；不要为了选路线扫描全部 playbook/role。

**边界**：选择和判断是你（主 CC）的职责；aiflow 只提供索引/状态/工具，不做语义路由或角色推荐。不要等 aiflow 告诉你选哪个。

## 2. 意图 → 角色 → 工具

| 意图 | 角色（顺序） | 首选工具 |
|---|---|---|
| onboarding | 无（读 aiflow-onboarding） | CLI 安装/注册；无 MCP |
| init / recon | developer | `brief`、`doctor`；无 profile 时 `aiflow init` |
| debug | developer →（必要时）qa | `collect`、`serial`、`debug`、`logs`；workflow 为确定性证据链，可选 |
| build / deploy | developer | `build`、`run`、`deploy` |
| analyze / architecture | architect | `brief`、`aiflow analyze`、`aiflow retrieve`、`logs` |
| review | architect + qa | `brief`、`aiflow retrieve`、`aiflow diff`、`logs` |
| requirements / terminology | product（未实现时由 CC 直接承担） | `brief`、知识/资料索引 |
| management | manager（未实现时由 CC 直接承担） | `brief`、`collect`、`aiflow ledger` |
| 无匹配 | 无 | 回退 CC 自由分析 + 基础工具 |

## 3. 角色选择规则

- 先读 `aiflow-usage` 的硬规则，再进入角色技能。
- architect 回答“为什么/边界/风险”；developer 回答“怎么复现/怎么修/怎么验证”；qa 回答“怎么测/是否回归/证据够不够”。
- 需要两个视角时按顺序：architect → developer，或 developer → qa；不要同时“投票”。
- 角色不改变工具权限，也不绕过确认。

## 4. 回退

- 意图不清、角色不匹配、工具不可用：回退 CC 自由分析，但仍遵守无痕、证据、不可逆确认。
- 不确定用户要什么：先问一句，不要硬套角色或工作流。
- 不扩成通用 workflow DSL；确定性调试/修复仍走 `workflows/*.yaml`。