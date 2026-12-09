# aiflow 架构（蓝图 v4：Conductor + Roles + Vault + Substrate）

> 层级：L1 架构｜状态：✅ 当前有效｜最后更新：2026-12-02
> 上位：`docs/WHAT_IT_IS.md`（宪法）、`docs/BLUEPRINT.md`（产品形态）。
> 下游：`docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`、`docs/STATUS.md`。
> **本文描述 v4 分层**；Phase 0-4 后大部分已实现，Current 见 `docs/STATUS.md` §0。
> 旧架构文档（W0-W6/P0-P2/C1-C6）已归档；不再作为主线。

---

## 1. 五层架构

```text
┌──────────────────────────────────────────────────────────────┐
│ L4  UI / 观测（可选，后置，独立进程）                        │
│     只读看板 + 会话工作台（分阶段，见 docs/UI_WORKBENCH.md）   │
├──────────────────────────────────────────────────────────────┤
│ L3  Conductor（主 CC + conductor skill）                     │
│     读 state/playbook → 提路线 → 派角色 → 收报告 → 校验 →     │
│     更新状态 → 回退 → 汇总                                    │
├──────────────────────────────────────────────────────────────┤
│ L2  Roles（角色子对话/子 agent）                             │
│     project-analyst / requirement / developer / reviewer /    │
│     git / architect / tester / product                        │
├──────────────────────────────────────────────────────────────┤
│ L1  Vault + State + Handoff（资产与协议） + packs/（行业包） │
│     roles/ playbooks/ projects/ personal/ exports/            │
│     packs/linux/ packs/mcu/（git 跟踪）                       │
│     state.yaml / handoffs/<task>/ / events.jsonl              │
├──────────────────────────────────────────────────────────────┤
│ L0  Substrate（aiflow 执行/证据层）                          │
│     brief/doctor/build/run/deploy/serial/debug/logs/collect   │
│     profile/adapter/policy/no-trace/ledger/RAG                │
└──────────────────────────────────────────────────────────────┘
```

**分层原则**：上层依赖下层；下层不感知上层。
- Conductor 不直接读仓库/改代码；
- 角色不直接问你/写项目；
- aiflow 不思考/不编排；
- Vault 不执行。

---

## 2. 职责边界

| 层 | 负责 | 不负责 |
|---|---|---|
| 主 CC（Conductor） | 流程、派角色、汇总、回退、更新状态 | 不读全仓库、不做具体分析、不直接改代码 |
| 角色子对话 | 自己的分析/需求/开发/评审/测试 | 不直接问用户、不直接写项目、不决定流程 |
| Vault | 角色/剧本/项目记忆/个人知识/导出 | 不执行、不推理 |
| aiflow | 执行、证据、存储、校验、渲染 | 不思考、不编排角色 |
| 你 | 目标、判断、确认、回答 | 不重复背景（记忆负责） |

---

## 3. 架构红线（不得违背）

### 红线 1：无痕是硬约束

- 已有项目：分析/开发阶段未授权零写入。
- 新建项目：`scaffold` 显式授权 + dry-run + manifest + rollback。
- 不建 `.aiflow/`、`.mcp.json`、项目 `CLAUDE.md`；不改公司项目 `.gitignore`（本仓库 `.gitignore` 改动走确认档）。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份（含 `defaults.yaml`、`policy.global.yaml`）、`~/.claude.json` 的 MCP 条目、可选 `~/.claude/skills/`；均 opt-in、可卸载。
- 默认路径在工具侧：`vault/`（资产）、`data/workspaces/`（执行配置/缓存），不在 CWD。

**验收**：`git status --porcelain` 为空（除授权 patch）；`pip.conf` mtime 不变；无痕契约测试通过。

### 红线 2：契约必须被执行

- 定义了 schema 必须有校验；
- 定义了 `requires` 必须有校验；
- 定义了 gate 必须有 `validate_answer` 调用；
- 定义了无痕必须有测试；
- 定义了预算必须有数据接线。
- **没有测试的契约等于没有契约。**

### 红线 3：副作用必须有事务性边界

- 有副作用的节点/操作声明类型（workspace/target_device/remote/none）。
- 失败路径携带补偿信息（backup/manifest/side_effects_started）。
- 文件写入原子（临时文件 + `os.replace`）。
- 远程部署原子（scp 临时文件 + `ssh mv -f`）。
- 重试计数按 `(node, reason)` 隔离。
- 锁必须有心跳线程（每 lease/3 续租，独立 SQLite 连接）。
- 开发默认 patch-based；主 CC 应用；复审看权威 diff。

### 红线 4：知识外置

- 代码只做加载/调度/执行。
- 项目配置 → `profile.yaml`；角色 → `vault/roles/`；剧本 → `vault/playbooks/`；记忆 → `vault/projects/`；工具链差异 → adapters。
- 新增项目类型/角色/剧本/适配器，不应改 Python 核心。
- **判断标准**：这次改的是“加载/调度/执行”，还是“知识”？

### 红线 5：单一 Conductor

- 一个工作流 = 一个主 CC；角色是工人，不是自治 agent。
- 不做多 Agent 投票/协商。
- 角色之间只通过 handoff 交接，不共享聊天上下文。

---

## 4. 关键契约（摘要）

### 4.1 `role.yaml`

角色契约：`name/version/purpose/stages/model/inputs/outputs/read_first/do_not_read/recommended_tools/forbidden_actions/question_protocol/stop_rules/handoff/eval`。
详见 `docs/ROLES.md`。

### 4.2 `state.yaml`

项目状态：`project/phase/goals/stack/constraints/open_questions/active_task/roles_used/playbook/route_overrides/git_profile/model_policy` + **`mode/industry/role`**（ADR-069）+ `workspace/execution`。
详见 `docs/VAULT.md`。

### 4.3 `playbook.yaml`

声明式流程：`stages/role/entry/outputs/edges/budgets`；主 CC 读取并建议，aiflow 不调度。
详见 `docs/PLAYBOOKS.md`。

### 4.4 `handoffs/<task>/`

任务交接：`requirement.md/impact.md/diff.patch/code-notes.md/review.md/test-plan.md/test-run.json/summary.md`；带 frontmatter；质量门。
详见 `docs/VAULT.md`。

### 4.5 `events.jsonl`

过程事件：stage/role/start/end/question/artifact/error；UI 读，不控制 CC。
详见 `docs/CONDUCTOR.md`。

---

## 5. 设计原则（已过审计，不要重构掉）

1. **Explicit Deny**：硬编码底线 → workspace 越界 → 项目 policy → 全局 policy → 默认档；ask 也阻断。
2. **SQLite + WAL + busy_timeout**：状态层；`BEGIN IMMEDIATE` 原子 SELECT-then-write；心跳续租。
3. **统一 `ToolResult`**：`status/errors/policy_decision/next_actions/raw_tail/artifact_ids`。
4. **Adapter registry**：新增 adapter 只加文件，不改派发器；capability descriptor。
5. **脱敏安全优先**：内置密钥规则先扫原始文本，alias/custom 再扫；不误杀。
6. **严格解码回退**：UTF-8 → GBK → Latin-1；不吞坏字节。
7. **MCP + CLI 双入口共用一套代码**：policy 在工具入口；两个入口都过。
8. **证据优先**：工具返回结构化证据，CC 推理；aiflow 不调 LLM。
9. **集中式编排**：Conductor 唯一；角色不自治。
10. **可解释优先**：你解释不了的机制，不进核心。

---

## 6. 明确不做（防过度设计）

- 不做自治多 Agent/投票/协商。
- 不做通用 workflow DSL/执行器。
- 不做重型/通用多用户 GUI；UI 分阶段：只读看板已实现，编辑器/workbench 按 `docs/UI_WORKBENCH.md`。
- 不做全自动写代码/全自动修复。
- 不做全自动 UI 测试（先计划/脚本，执行确认）。
- 不默认打包 1.8G RAG；RAG 可选。
- 不在核心代码写死行业/芯片/项目类型关键词（检测启发式逐步外置）。
- 不在已有项目留下未授权残留。
- 不保留内部 LLM；分析由 CC 做。
- 不把 33 个平铺 MCP 工具加回来；执行层保持 10 个。

---

## 7. 旧 aiflow 的关系

- **保留**：MCP 10 执行工具、adapter、profile、policy/无痕/ledger、knowledge/references/cases、RAG（可选）、gate 类型。
- **保留但重构/降级**：workflow engine（确定性证据链库）、apply_patch/text_patch（patch 能力）、token budget（任务预算）、autonomous/daemon（可选；这里的 autonomous 是旧确定性工作流模式，不是多 Agent 自治）、旧角色 skill（迁移）。
- **归档**：旧 autonomous 节点包装（build_x86/build_cross/deploy/review_diff/verify）、旧 ROUTE/PROGRESS/RESUME。
- **删除**：gate 存根、skill prompt 加载器、确认无用的骨架节点。
- **打包**：RAG 1.8G 默认包 → 可选独立包。

详见 `docs/STATUS.md` §5。

---

## 8. 演进路线

> Phase -1 ~ Phase 4、P4-10、P5-1 已完成（见 `docs/STATUS.md` §1）；以下保留为阶段定义。

- **Phase -1**：可行性验证（Go/No-Go）。
- **Phase 0**：纸面协议（vault/role/state/handoff/conductor skill/playbooks；`packs/linux/` + `pack.yaml` 纸面契约；schema 放 `docs/schema/{state,role,playbook,handoff,pack}.schema.yaml`）。
- **Phase 1**：行走骨架（CLI + conductor skill + 4 roles + 2 条主闭环 playbooks：`existing_code_onboarding` / `feature_development`；**Linux pack 第一优先**；`architect` 帽子/`architecture_review`；最小 Career 闭环（teach-back + thinking-profile + 架构视角）；Git 由主 CC 兼任；debug 先用 developer 帽子）。
- **Phase 2**：`architect` 正式角色 + `tech_lead` + Career 层（competency-map/learning-plan/reflections/mentor）+ 文档生成/补全 + MCU pack + 复审回退/记忆/看板/第二项目/评估。
- **Phase 3**：`manager`/`mentor` 完整实现、汽车/制造/消费 pack、`new_project_architecture`/scaffold、测试/Git 模板/export/offline。
- **Phase 4**：UI 编辑器/自动化/可选运行时。

详见 `docs/STATUS.md` 与 `docs/BLUEPRINT.md`。

---

_最后更新：2026-12-02｜蓝图 v4.2 架构；嵌入式范围 + 行业包×角色包 + Career 层；Phase 0-4 已实现；旧 W/P/C 路线已归档。_