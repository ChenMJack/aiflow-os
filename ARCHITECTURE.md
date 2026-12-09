# aiflow 架构（v5：侧车 + 可选流程）

> 层级：L0 锚点｜状态：✅ 当前有效｜最后更新：2026-12-09
> 上位：`docs/THESIS.md`（为什么/何时不用）、`docs/SCENARIOS.md`（场景/最小路径）。
> 本文只写分层、边界、红线；具体字段/命令按 `docs/READING_MAP.md` 查 reference。

---

## 1. 六层

```text
1. Portable runtime      绿色 Python/runtime/installer/vault·data 分离
2. Project model         项目模型（构建/运行/烧写/调试/环境/板子/模块/风险）缓存
3. Capability layer      工具/适配器 + 项目配方（命令、脚本、参数）
4. Process layer         3 模式 Explore/Change/Verify + 可选 playbook/role
5. Memory layer          事件 + 结构化记忆 + 图谱/索引 + 选择性检索
6. Safety/audit          hooks/policy/确认/证据账本
```

### 1.1 Portable runtime

- 绿色纯净版：解压即用，不写系统 Python/注册表/全局 pip；`vault/` 是资产，`data/` 可重建。
- 安装器/卸载/换机器是分发层，不是日常价值；不为它牺牲核心体验。

### 1.2 Project model（一次建立、增量更新）

缓存的最小项目模型：

- code_root / 语言/框架/构建系统；host/target 构建命令；运行/烧写/调试/串口/日志命令；
- 板子/IP/工具链/SDK/公司脚本；模块/入口；已知风险/未知项；文档路径。

由 `aiflow onboard` + 有界 Explore 生成；存 vault（项目侧）与 profile；**下一次会话直接读，不重扫。**

### 1.3 Capability layer

- 工具是**确定性命令/适配器**：build/run/deploy/serial/debug/logs/collect/RAG。
- 项目配方（recipe）是工具的项目化参数/脚本：首次由用户确认，之后由 CC 维护、随项目变化更新。
- 工具不思考；CC 决定用哪个、何时确认、如何根据项目调整。配方是“可二次优化”的扩展点。
- **这是 aiflow 最强差异化**：不重造 J-Link/串口/构建/代码索引，只做项目经验层。

### 1.4 Process layer

- **基础 3 模式**：Explore / Change / Verify（见 `docs/SCENARIOS.md`）。
- **playbook** = 检查清单/流程模板：3 个基础 + 项目专用；不是 workflow DSL，不是自治引擎。
- **role** = 有界上下文 + 可复用 SKILL + 工具白名单 + 输出契约；按风险选用，不默认派。
- 主 CC 是唯一 owner；角色只读/返回产物；写/构建/部署由主 CC 执行并确认。

### 1.5 Memory layer

- 事件日志（events）、handoff（详情）、结构化记忆（项目模型/决策/风险/code-map/环境/任务）、图谱/索引。
- 检索是**选择性、按预算**：项目模型 → 任务 → 文件/符号 → 证据；不整库读；RAG/向量是 opt-in。
- 生命周期：去重、supersede、merge、due、stale 检测；旧结论不能和新结论同时命中。

### 1.6 Safety/audit

- write guard/policy：未授权项目零写入；Bash 写模式 best-effort 拦截；绕过=FAIL。
- 不可逆动作（部署/重启/烧写/推送/删除）必须用户确认；证据账本记录命令/exit code/产物。

---

## 2. 职责边界

| 谁 | 做什么 | 不做什么 |
|---|---|---|
| 主 CC | 理解目标、选场景/模式、编排角色、应用 patch、执行/验证、写记忆 | 不把流程变成仪式；不替用户思考 |
| 角色 | 职责内只读分析/复审/测试计划，返回问题/报告 | 不自治、不投票、不直接写公司项目 |
| aiflow | 提供 onboard/模型/工具/记忆/检索/守卫/审计 | 不做语义路由、不调 LLM、不做通用 RAG 平台 |

---

## 3. 红线（不可违背）

1. **无痕**：未授权不写已有项目；不建 `.aiflow/`/`.mcp.json`/项目 `CLAUDE.md`；不改公司 `.gitignore`。
2. **契约执行**：role/stage/工具白名单/预算/确认必须真校验；没有测试的承诺等于没有。
3. **事务边界**：副作用（patch/build/deploy/commit）可预览/可回滚；部署前备份。
4. **知识外置**：项目流程/角色/配方/记忆进 vault/profile，不进 Python 核心。
5. **单一 Conductor**：一个项目一个主 CC；不做多 Agent 投票/协商/自治蜂群。

---

## 4. 设计原则

- 机制/策略分离（Linux）；文本可组合（Unix）；幂等 + dry-run/apply（Ansible/Terraform）。
- 侧车而非主子（git）：不规定怎么工作，只记录/召回/守卫/复用。
- 缓存/增量（Bazel/LSP）：项目模型/索引/记忆增量更新。
- 有界上下文：角色只拿职责相关输入；检索返回紧凑包。
- 证据账本：命令/exit code/日志/产物可追溯；无证据写 unknown。
- 一个焦点：每个 session 一个目标/假设/停止条件（`SESSION_CONTRACT.md`）。

---

## 5. 明确不做

- 通用 workflow DSL/执行器、自治多 Agent、内部 LLM、通用 RAG 平台。
- 重造原生 CC memory/skills/subagents/hooks；重造 Serena/Aider/Repomix/J-Link 等成熟工具。
- 把角色/剧本/UI/RAG 做成必须经过的默认路径。
- 没有真实多会话证据就继续扩功能。
- 用单次测试/功能存在证明价值。

---

## 6. 参考文档（不是接手必读）

- 数据/字段：`docs/VAULT.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/COMPANY_CONTEXT_MODEL.md`
- 操作：`docs/ONBOARDING.md`、`docs/OPERATIONS.md`、`docs/PROFILES.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/WINDOWS.md`
- 检索/RAG：`docs/EVIDENCE_AND_RAG.md`
- 测试：`TESTING.md`、`docs/REAL_USE_TEST.md`
- 旧架构：`docs/archive/2026-12-09-reset/ARCHITECTURE.md`（只作历史）