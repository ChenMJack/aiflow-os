# aiflow 架构（v6：purpose-first + 侧车）

> 层级：L0 边界/红线/模型｜状态：✅ 当前有效｜最后更新：2026-12-10
> 上位：`docs/PURPOSE.md`（为什么）、`docs/NOW.md`（当前）。
> 本文回答“概念是什么关系、哪些承诺是真的、扩展点在哪、常见怎么走歪”；命令/字段查 `docs/OPERATIONS.md` / `docs/PROFILES.md`。

---

## 0. 标签约定

文档里任何“aiflow 会做/强制 X”必须带标签；**唯一“强制”声明在第 4 节矩阵**。

- `[Current]`：代码已有，测试或命令可复现。
- `[Target]`：已决定但未实现；必须在 `docs/BACKLOG.md` 有触发条件。
- `[Decision]`：`docs/DECISIONS.md` 中的当前决策。
- `[Hypothesis]`：待验证，不能当事实。

规则：`[Target]` 没有触发条件 → 不允许写；说“aiflow 强制 X”前必须找到矩阵里 `[Current]` 行 + 证据。

---

## 1. 概念模型

### 1.0 关系图（文字版）

```text
用户意图
  → conductor（主 CC，唯一 owner）
      → 读 playbook 索引 + state/NOW
      → 选 2–3 个候选（面板）或记录 auto 理由
  → playbook（family / variant / ladder）
      → stage 序列（role plan）
  → 每个 stage：
      role（契约 + SKILL + 工具白名单 + 输出）
      execution = hat（主 CC 戴帽子）| agent（隔离子 CC）；conductor stage 由主 CC 执行；chain 不支持
      → packet（有界输入包）[Current]
      → handoff artifact（角色产物）
      → stage finish 校验（产物/frontmatter/entry）
  → state / delta / memory
  → 下一 stage，或收工写记忆
```

### 1.1 术语表

| 术语 | 谁拥有/创建 | 生命周期 | 说明与反例 |
|---|---|---|---|
| **role** | 人/`vault_seed/roles` | 长期资产，跨项目带走 | 契约 + SKILL + 交付产物 + 工具白名单；不是“一个 agent 进程” |
| **playbook** | 人/`vault_seed/playbooks` | 长期资产，按任务选用 | family/variant/ladder + stage 计划；是建议，不是执行器 |
| **stage** | playbook 内的一个节点 | 单次任务 | 一个 role + entry + inputs + outputs + budget + gate |
| **conductor** | 主 CC | 每个会话 | 唯一 owner；不是 worker role，没有 `role.yaml`；负责选路/派发/中转/验证/写记忆 |
| **hat** | 主 CC 的执行形态 | 单 stage | 主 CC 戴角色检查表；当前只有 developer 可 hat；算“有角色”，不等于 0 角色 |
| **agent** | 主 CC 派出的隔离子 CC | 单 stage | 用于需要独立视角的角色（requirement/reviewer/architect/tester/debugger） |
| **chain** | — | 未支持 | 多角色顺序执行；已从 `EXECUTIONS` 删除（ADR-121），不要在剧本里声明 |
| **packet** | conductor | 单 stage | 生成物 `handoffs/<task>/packet.md` 是项目快照，含下一 stage 的 SKILL 路径、bounded inputs、前置产物、预算、禁止项、证据规则；主 CC 仍按它组装 compact role brief。`[Current]` |
| **handoff** | role/stage | 单任务，`handoffs/<task>/` | 每任务产物集，带 frontmatter/status/evidence；下一角色只读它 |
| **artifact** | role | 单任务 | 消歧：**handoff artifact** = 角色交付产物（requirement.md/diff.patch…）；**build output** = 构建产物。文档禁止裸用 “artifact” |
| **delta** | `project.state.json` | 每次会话 | `resume/brief --delta` 的 changed/unknown/suggested（≤5 文件） |
| **lean_escape** | stage finish | 单 stage | 显式记录的跳角色/跳 stage；不是静默省略 |
| **user_gate** | playbook 声明 | 单 stage | 用户决策点；`blocking: true` 在对应 stage start 时阻断；`memory_confirmation` 未批准时不自动写 memory，只留 candidates。`[Current]`；非 blocking gate 仍由主 CC 询问 |
| **evidence_id** | collect/工具 | 单任务 | 证据引用；配合 file:line/exit code 使用，不能用手填数字代替 |

### 1.2 生命周期

- **长期资产**：`vault_seed/roles/*`、`vault_seed/playbooks/*` → `vault/roles`、`vault/playbooks`（seed 只补缺，不覆盖已有）；跨公司/项目带走。
- **单项目**：`vault/projects/<p>/`（state/memory/knowledge/handoffs）；`project.state.json` 文件级连续性。
- **单任务**：`handoffs/<task>/` 产物；任务结束后由主 CC 汇总进 memory，不把聊天全文塞进去。
- **单 stage**：packet + 角色执行 + stage finish 校验；失败按第 6 节回退。

---

## 2. 分层

```text
1. Portable runtime      绿色 Python/runtime/installer/vault·data 分离
2. Project model         项目模型（构建/运行/烧写/调试/环境/板子/模块/风险）缓存
3. Capability layer      工具/适配器 + profile（build/run/deploy/debug/telemetry）
4. Process layer         conductor + playbook/stage/role（hat/agent）
5. Memory layer          事件 + handoff + 结构化记忆 + 索引 + 选择性检索
6. Safety/audit          hooks/policy/确认/证据账本
```

### 2.1 Project model

- 项目模型/记忆存 vault；profile 只存执行配置（build/run/deploy/debug/telemetry）；下次会话直接读，不重扫。
- `state.yaml` = 项目级阶段/任务/playbook；`project.state.json` = 文件级 hash/已读/理解/session/next。
- **build/run/deploy 命令只来自 profile**，不来自 `project.state`；`project.state` 不是命令执行层。

### 2.2 Capability layer

- 工具是确定性命令/适配器：build/run/deploy/serial/debug/logs/collect/RAG。
- profile 是执行层单一来源；host/target 用 `build.host` / `build.target`。
- `project.state.json` 的 `recipes` 字段已删除，旧数据保留但不读取/不展示。不写项目根构建脚本，不把 shell 命令塞进 `project.state`。
- **build/run 只由 `aiflow build/run` + profile 执行**；缺 `build.target` 时停下问用户，不手跑 qmake/make。

### 2.3 Process layer

- 基础 3 模式：Explore / Change / Verify；可选 playbook/stage/role。
- **角色 = 契约（role.yaml）+ SKILL + 交付产物 + 工具白名单**；worker stage 执行形态是 `hat`（主 CC 戴帽子）或 `agent`（子 CC）；conductor stage 由主 CC 执行；`chain` 已删除。
- 主 CC 是唯一 owner；角色默认只读/返回产物；写权限唯一口径见 §3。
- 小任务 lean；多文件/高风险/新项目才升级角色/剧本。角色始终存在，按剧本缩放。
- 选路、hat/agent 硬规则、角色/剧本目录见 `docs/OPERATIONS.md` §3。

### 2.4 Memory layer

- 事件日志、handoff、结构化记忆（项目模型/决策/风险/code-map/环境/任务）、索引。
- 检索选择性、按预算：项目模型 → 任务 → 文件/符号 → 证据；不整库读；RAG/向量 opt-in。
- 生命周期：去重、supersede、merge、due、stale；旧结论不能和新结论同时命中。

### 2.5 Safety/audit

- write guard（opt-in）+ policy 三档 + 危险命令黑名单 + 审计日志。
- 不可逆动作（deploy/restart/flash/commit/push/删除）先确认；guard 拦截即停。
- 证据账本：命令/exit code/日志/产物可追溯；无证据写 `unknown`。

---

## 3. 职责与写权限

| 谁 | 做什么 | 不做什么 |
|---|---|---|
| 主 CC（conductor） | 理解目标、选场景/剧本、编排角色、组装 packet、应用 patch、执行/验证、写记忆 | 不把流程变成仪式；不替用户思考；不自治 |
| 角色 | 职责内只读分析/复审/测试计划/诊断，返回问题/报告/产物 | 不自治、不投票；公司项目默认不直接写 |
| aiflow | 提供 onboard/模型/工具/记忆/检索/守卫/审计 | 不做语义路由、不调 LLM、不做通用 RAG 平台 |

### 写权限（唯一口径）

- 公司/未授权项目：**零写入**；只读分析、返回 patch，**由用户应用**；主 CC 只在明确授权的 lab/副本应用 patch。
- 个人 lab/明确授权的项目根：developer 可直接改；仍受 profile `write_paths` 与 write guard 约束。
- 角色与主 CC 同一写权限边界：公司项目 patch-only；授权 lab 才可直接改。
- 任何 guard 拦截：停下报告，不换 shell/python/heredoc 绕过。

---

## 4. 强制执行矩阵

> 这是唯一“aiflow 强制 X”的声明处。`[Partial]` 表示只有部分路径生效；`[Target]` 表示尚未实现。

| 不变量 | 代码 | 测试 | 文档/自律 | 状态 | 证据 |
|---|---|---|---|---|---|
| 零写入公司/未授权项目 | write guard 拦子 agent；policy 拦危险命令 | `test_hooks_write_guard`、`test_policy_deny` | 本页/`PURPOSE` | `[Partial]` | 主 CC 仍靠自律；build adapter 会写项目树（qmake `<root>/build`、PlatformIO `.pio`） |
| 公司项目 patch-only | role_guard/apply_patch 阻断 ask/deny | `test_apply_patch_rollback` | 本页 | `[Partial]` | 只在显式工具入口生效，原生 Write/Edit 靠 guard |
| build/run 只走 profile | dispatcher + `select_build` | `test_project_type_mapping`、`test_build` | `OPERATIONS`/`PROFILES` | `[Partial]` | 无代码门禁止主 CC 手跑 qmake/make |
| 主 CC 唯一 owner | stage 级 session lock | `test_session_lock` | 本页 | `[Partial]` | 不是全局进程/身份门；锁 45 分钟可过期 |
| 证据优先 | result/handoff 字段 | 部分契约测试 | `CLAUDE`/`OPERATIONS` | `[Partial]` | 无自动校验；靠主 CC/角色自律 |
| 单一事实源 + 8 份预算 | — | `test_docs` | 本页 §8 | `[Current]` | ACTIVE 恰好 8；链接/引用检查 |
| 角色三处注册一致 | `vault_schema.ROLES` | `test_state_schema`、`test_role_contracts` | `OPERATIONS` recipe | `[Current]` | enum、state schema、seed 目录同集合 |
| playbook schema/唯一性 | `playbooks.py` 校验 | `test_playbook_schema` | `OPERATIONS` recipe | `[Current]` | name/stage/role/outputs 校验 |
| 剧本路由 | 非 onboard/非 quick 必须显式 `--playbook`；onboard/quick 用 intent 默认 | `test_conductor_start`（routing 测试） | `OPERATIONS` | `[Current]` | ADR-125；拒绝隐式 fallback |
| seed 升级/漂移 | `.seed-manifest.json` 哈希；missing/outdated 安全复制，modified 需 `--force` | `test_vault_seed` | `OPERATIONS` | `[Current]` | `setup --seed-status/--seed-upgrade`；ADR-129 |
| hat 仅 developer | `HAT_ELIGIBLE` | `test_conductor_roles` | `OPERATIONS` | `[Current]` | role start 拒绝其他角色 hat |
| reviewer 必须 agent | role start 校验 | `test_conductor_roles` | `OPERATIONS` | `[Current]` | worker stage finish 要求 lifecycle；role start 拒绝 reviewer hat |
| role start/end 强制 | 所有 worker stage；conductor 豁免 | `test_conductor_roles`、`test_conductor_start` | `OPERATIONS` | `[Current]` | ADR-118；`execution` 只表达 hat/agent，不再决定是否强制 |
| role 工具白名单 | role start 返回 `tools` | `test_conductor_roles` | `OPERATIONS`/role schema | `[Partial]` | 只在显式入口检查；原生 Write/Edit 仍靠 hook |
| lean_escape 记录 | stage finish 可记录 | 部分 | `OPERATIONS` | `[Partial]` | 不是所有 stage 必填；不作为强制门 |
| stage finish 失败释放锁 | finish 的 finally 释放本 stage 锁；`conductor lock status/release` | `test_conductor_start`（锁测试） | `OPERATIONS` | `[Current]` | 只释放 stage id 匹配的锁；45 分钟过期兜底 |
| user_gates 运行时消费 | blocking gate 阻断 stage start；memory_confirmation 阻止自动写 memory；`conductor gate status/approve` | `test_conductor_start`（gate 测试） | `OPERATIONS` | `[Current]` | 非 blocking gate 仍由主 CC 主动询问 |
| packet 完整字段 | `_packet_role_brief` 生成 SKILL/inputs/prior/budget/forbidden/evidence | `test_conductor_start`（packet 测试） | `OPERATIONS` | `[Current]` | packet.md 是快照；role brief 仍由主 CC 组装 |
| 真实 token 计量 | `usage import --latest/--since`；`conductor stage finish --usage-*` | `test_usage_transcript`、`test_conductor_start` | `OPERATIONS` | `[Partial]` | transcript（含 subagents）是真实来源；手填仍标 manual/unknown；自动 hook 未做 |
| debugger 角色 | `vault_seed/roles/debugger` + debug_crash hypothesis | `test_state_schema`、`test_role_contracts` | `OPERATIONS` | `[Current]` | agent-only/read-only；ADR-116/128 |
| test 剧本 + tester 接线 | `vault_seed/playbooks/test_run.yaml`；`INTENTS` 含 `test` | `test_playbook_schema`、`test_conductor_start` | `OPERATIONS` | `[Current]` | 2026-12-11；deliver/git 仍 `[Target]` |
| scaffold git init/文档目录 | 当前只写构建模板 | 部分 | `BACKLOG` | `[Target]` | `new_project_architecture` 只产出 docs-plan |

---

## 5. 扩展地图

| 要加/改什么 | 先看 | 注册点 | 验证 |
|---|---|---|---|
| 角色 | `docs/OPERATIONS.md` §3.6 | `aiflow/core/vault_schema.py` 的 `ROLES`、`docs/schema/state.schema.yaml` 的 `role.enum`、`vault_seed/roles/<name>/` | `test_state_schema`、`test_role_contracts`、`role validate` |
| 剧本 | `docs/OPERATIONS.md` §3.7 | `vault_seed/playbooks/<name>.yaml` | `test_playbook_schema`、`playbook validate`、conductor 定向测试 |
| build/run/deploy adapter | `docs/PROFILES.md` §7 | `build_<name>.py`/`deploy_<name>.py` + `registry` + `init` 的 project.type 映射 | `test_adapter_contract`、`test_project_type_mapping` |
| profile 字段 | `docs/PROFILES.md` §2 | `aiflow/core/profile.py`、示例、测试 | `test_profile_v2_schema`、`doctor` |

---

## 6. 失败模式（怎么识别 aiflow 走歪）

| 模式 | 症状 | 检测 | 处理 |
|---|---|---|---|
| role theater | 剧本有角色，但没跑 role start/end，产物也空 | 所有 worker stage finish 要求 role lifecycle（ADR-118） | 补 role start/end；或显式 `lean_escape` 并记录理由 |
| 假完成 | 没 build/exit code 就宣称通过 | 缺 `build_ok`/证据 | 降 `unknown`；回 stage |
| 隐式路由 | 没让用户选剧本，Python 映射直接选 | 非 onboard/非 quick 会拒绝；`chosen_by=fallback` 只在 onboard 允许 | 先给面板；显式 `--playbook` + `chosen_by=user` |
| state/build 混用 | 把命令塞进 `project.state`、写项目根脚本 | 出现 `--recipe`/`build-*.sh` | 停；命令只进 profile |
| gate 被忽略 | blocking gate 没批准仍进入 stage | stage start 会拒；`conductor gate status` 查 pending | 先 `conductor gate approve`；optional gate 仍靠主 CC 询问 |
| packet 污染 | 子角色重读全仓/上轮聊天 | packet 缺边界；上下文膨胀 | 有界 packet；只读 stage.inputs + 前置产物 |
| 锁过期 | stage finish 失败后不能继续 | active lock 未释放 | finish 失败已自动释放；仍可用 `conductor lock status/release`；45 分钟兜底 |
| 文档漂移 | 文档说“强制”，代码没做 | 矩阵状态与证据不符 | 降 `[Target]`/`[Partial]`；修单一事实源 |
| 手填 token | `stage finish --tokens` 没有来源 | `tokens_source=manual` | 标 `unknown`；不作为结论 |
| 项目工作冒充 aiflow 验证 | 拿真实项目代码做没有 aiflow 交付物的调查/分析 | 任务归属门答不出“做完 aiflow 有什么变化” | 停；标为 B 类项目工作或写 BACKLOG，不混入 aiflow 改进 |

---

## 7. 设计取舍（为什么这样，而不是别的）

- **8 份文档**：读文档比干活久是失败判据；按“问题→唯一来源”分层，不新增分析文档。
- **角色 = 契约 + SKILL + 产物**：角色可复用、可带走；hat/agent 只是执行形态，不改变角色文件。
- **hat/agent 混合**：developer 按检查表做，hat 够用；requirement/reviewer/architect/tester 的价值是“不在主 CC 上下文里”，必须 agent；debugger 已恢复，同样必须 agent（`[Current]`）。
- **L0 `quick_change` 只作显式逃生**：默认应有最小角色计划；0 角色要记录 `lean_escape`。
- **删除 recipes**：两次 ADR 否决“state 当构建通道”；display-only 仍会诱导手跑 qmake/make。
- **暂不做插件/可视化/chain**：没有真实扩展需求；现有 edit UI 已能编辑角色/剧本/stage；先证明核心闭环。
- **侧车而非平台**：不重造原生 CC；aiflow 只做可带走的 purpose/角色/项目证据/硬件执行/零写入。
- **什么会推翻**：连续 2 个项目证明角色只增加成本不捕获问题；或 2–3 次会话成本仍 >1.2× 且无质量优势 → 收缩角色/流程。

---

## 8. 单一事实源矩阵

| 问题 | 唯一位置 | 何时读 |
|---|---|---|
| 为什么/非协商项/反目标/失败判据 | `docs/PURPOSE.md` | 每次会话开始 |
| 当前阶段/目标/证据/缺口/决策队列 | `docs/NOW.md` | 每次会话开始 |
| 概念关系/边界/强制矩阵/失败模式 | `ARCHITECTURE.md` | 设计/权限/跨层改动前 |
| 选路/hat-agent/gate/扩展 recipe/证据协议 | `docs/OPERATIONS.md` | 派角色/加角色剧本/写证据前 |
| profile 字段/adapter/project.type | `docs/PROFILES.md` | 改执行配置前 |
| 数据/字段契约 | `docs/schema/*.yaml` | 改数据结构前 |
| 当前决策/否决/何时重评 | `docs/DECISIONS.md` | 改既有决策前 |
| 想法/触发/kill criteria | `docs/BACKLOG.md` | 想加功能时 |
| 历史/审计/旧思想 | `docs/HISTORY/` | 只查“当时为什么” |

**规则：一个问题只能有一个 owner；两份文档回答同一问题就是 bug，停下修源。**

**文档预算**：默认 3 份（CLAUDE/PURPOSE/NOW）+ 按需 3 份（ARCHITECTURE/OPERATIONS/PROFILES）+ 账本 2 份（DECISIONS/BACKLOG），共 8 份。计数集合只含这 8 个核心事实源；README、`docs/harness/`、`docs/schema/`、`docs/HISTORY/` 不计入。新增文档必须先合并/删除一份。

---

## 9. 明确不做

- 通用 workflow DSL/执行器、自治多 Agent、内部 LLM、通用 RAG 平台。
- 重造原生 CC memory/skills/subagents/hooks；重造 Serena/Aider/Repomix/J-Link 等成熟工具。
- 把角色/剧本/UI/RAG 做成必须经过的默认路径。
- 没有真实多会话/第二项目证据就继续扩功能。
- 用单次测试/功能存在证明价值；用 proxy metric 当唯一 gate。
- 把 `project.state.recipes` 或项目根构建脚本当成 build 执行路径。