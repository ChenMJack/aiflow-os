# aiflow 架构（v6：purpose-first + 侧车）

> 层级：L0 边界/红线｜状态：✅ 当前有效｜最后更新：2026-12-10
> 上位：`docs/PURPOSE.md`（为什么）、`docs/NOW.md`（当前）。
> 本文只写分层、边界、红线、单一事实源；工具字段/命令按需查 `docs/OPERATIONS.md` / `docs/PROFILES.md`。

---

## 1. 六层

```text
1. Portable runtime      绿色 Python/runtime/installer/vault·data 分离
2. Project model         项目模型（构建/运行/烧写/调试/环境/板子/模块/风险）缓存
3. Capability layer      工具/适配器 + profile（build/run/deploy/debug/telemetry）
4. Process layer         3 模式 Explore/Change/Verify + 可选 playbook/role
5. Memory layer          事件 + 结构化记忆 + 索引 + 选择性检索
6. Safety/audit          hooks/policy/确认/证据账本
```

### 1.1 Project model

- 项目模型/记忆存 vault；profile 只存执行配置（build/run/deploy/debug/telemetry）；下次会话直接读，不重扫。
- `state.yaml` = 项目级阶段/任务/playbook；`project.state.json` = 文件级 hash/已读/理解/session/next。
- **build/run/deploy 命令只来自 profile**，不来自 `project.state`；`project.state` 不是命令执行层。

### 1.2 Capability layer

- 工具是确定性命令/适配器：build/run/deploy/serial/debug/logs/collect/RAG。
- profile 是执行层单一来源；host/target 用 `build.host` / `build.target`。
- build/run/deploy 命令只来自 profile 的 `build.host`/`build.target`（必要时 profile `scripts`）；`project.state.json` 的 `recipes` 字段已删除，旧数据保留但不读取/不展示。不写项目根构建脚本，不把 shell 命令塞进 `project.state`。
- **build/run 只由 `aiflow build/run` + profile 执行**；缺 `build.target` 时停下问用户，不手跑 qmake/make。

### 1.3 Process layer

- 基础 3 模式：Explore / Change / Verify。
- playbook = 检查清单/流程模板；role = 有界上下文 + SKILL + 工具白名单 + 输出契约。
- 主 CC 是唯一 owner；角色默认只读/返回产物；写权限唯一口径见 §2（公司 patch-only；授权 lab 可直接改）。
- 小任务默认 lean；多文件/高风险/新项目才升级角色/剧本。角色始终存在，按剧本缩放（hat/agent/chain）。

### 1.4 Memory layer

- 事件日志、handoff、结构化记忆（项目模型/决策/风险/code-map/环境/任务）、索引。
- 检索选择性、按预算：项目模型 → 任务 → 文件/符号 → 证据；不整库读；RAG/向量 opt-in。
- 生命周期：去重、supersede、merge、due、stale；旧结论不能和新结论同时命中。

---

## 2. 职责边界

| 谁 | 做什么 | 不做什么 |
|---|---|---|
| 主 CC | 理解目标、选场景/模式、编排角色、应用 patch、执行/验证、写记忆 | 不把流程变成仪式；不替用户思考 |
| 角色 | 职责内只读分析/复审/测试计划，返回问题/报告 | 不自治、不投票；公司项目默认不直接写 |
| aiflow | 提供 onboard/模型/工具/记忆/检索/守卫/审计 | 不做语义路由、不调 LLM、不做通用 RAG 平台 |

### 写权限（唯一口径）

- 公司/未授权项目：**零写入**；只读分析、返回 patch，**由用户应用**；主 CC 只在明确授权的 lab/副本应用 patch。
- 个人 lab/明确授权的项目根：developer 可直接改；仍受 profile `write_paths` 与 write guard 约束。
- 角色与主 CC 同一写权限边界：公司项目 patch-only；授权 lab 才可直接改。
- 任何 guard 拦截：停下报告，不换 shell/python/heredoc 绕过。

---

## 3. 红线

1. **零写入**：未授权不写已有项目；不建 `.aiflow/`/`.mcp.json`/项目 `CLAUDE.md`；不改公司 `.gitignore`。
2. **工具-first**：build/run/deploy 只走 `aiflow build/run/deploy` + profile；不手跑 qmake/make/cmake/ninja，不建项目根构建脚本。
3. **事务边界**：副作用（patch/build/deploy/commit）可预览/可回滚；部署前备份；不可逆动作先确认。
4. **契约执行**：role/stage/工具白名单/预算/确认必须真校验；没有测试的承诺等于没有。
5. **单一 Conductor**：一个项目一个主 CC；不做多 Agent 投票/协商/自治蜂群。
6. **不重造原生 CC**：memory/skills/subagents/hooks 用原生；aiflow 只做可带走的 purpose/角色/项目证据/硬件执行/零写入。
7. **单一事实源**：文档冲突先修源；不许新 CC 读哪份信哪份。

---

## 4. 单一事实源矩阵

| 内容 | 唯一位置 | 何时读 |
|---|---|---|
| 为什么/非协商项/反目标/失败判据 | `docs/PURPOSE.md` | 每次会话开始 |
| 当前阶段/目标/证据/缺口/下一步 | `docs/NOW.md` | 每次会话开始 |
| 边界/红线/写权限/事实源 | `ARCHITECTURE.md` | 设计/权限/跨层改动前 |
| 工具用法/profile/roles/playbooks | `docs/OPERATIONS.md` / `docs/PROFILES.md` | 使用对应工具前 |
| 数据/字段契约 | `docs/schema/*.yaml` | 改数据结构前 |
| 决策/撤回 | `docs/DECISIONS.md` | 改既有决策前 |
| 想法/触发 | `docs/BACKLOG.md` | 想加功能时 |
| 历史/审计/旧思想 | `docs/HISTORY/` | 只查“当时为什么” |

**文档预算**：默认 3 份（CLAUDE/PURPOSE/NOW）+ 按需 3 份（ARCHITECTURE/OPERATIONS/PROFILES）+ 账本 2 份（DECISIONS/BACKLOG），共 8 份。计数集合只含这 8 个核心事实源；README、`docs/harness/`、`docs/schema/`、`docs/HISTORY/` 不计入。新增文档必须先合并/删除一份；analysis/archive 不进接手路径。

---

## 5. 设计原则

- 机制/策略分离；文本可组合；幂等 + dry-run/apply。
- 侧车而非主子：不规定怎么工作，只记录/召回/守卫/复用。
- 缓存/增量：项目模型/索引/记忆增量更新。
- 有界上下文：角色只拿职责相关输入；检索返回紧凑包。
- 证据账本：命令/exit code/日志/产物可追溯；无证据写 `unknown`。
- 一个焦点：每个 session 一个 goal/假设/停止条件（见 CLAUDE.md 的推理契约）。

---

## 6. 明确不做

- 通用 workflow DSL/执行器、自治多 Agent、内部 LLM、通用 RAG 平台。
- 重造原生 CC memory/skills/subagents/hooks；重造 Serena/Aider/Repomix/J-Link 等成熟工具。
- 把角色/剧本/UI/RAG 做成必须经过的默认路径。
- 没有真实多会话/第二项目证据就继续扩功能。
- 用单次测试/功能存在证明价值；用 proxy metric 当唯一 gate。
- 把 `project.state.recipes` 或项目根构建脚本当成 build 执行路径。