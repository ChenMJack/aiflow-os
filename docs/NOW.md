# NOW：aiflow 当前状态

> 层级：L1 当前状态｜状态：✅ 当前有效｜最后更新：2026-12-10
> 规则：这是唯一的“现在在哪”来源。只写当前阶段、一个目标、证据、缺口、决策队列、下一步、停止条件；不写编年史。
> 方向为什么：见 `docs/PURPOSE.md`；模型/边界：见 `ARCHITECTURE.md`；操作/选路/扩展：见 `docs/OPERATIONS.md`。

## 当前阶段

**Phase 7 契约硬化进行中**（2026-12-10）：文档交接契约已合并。已完成：stage finish 失败释放锁 + lock 命令；全 worker stage 强制 role lifecycle；packet 自带 role brief 素材；blocking user_gates 阻断 stage start。

## 当前唯一目标

继续 Phase 7：去掉隐式路由、真实 token 计量、bootstrap hat 冲突、chain 词表收口；memory_confirmation 的自动写入 gating 仍为 Partial。

## 已验证证据

- 测试基线：`scripts/test.sh fast` = **1933 passed, 1 skipped, 194 deselected**（2026-12-10，Phase 7 gates 后）；`full` = **2126 passed, 2 skipped**（同日）。
- 三路只读审计：文档强在方向/状态/证据纪律，弱在概念模型、扩展契约、决策 rubric、失败模式；Current/Target 混写。
- 运行现实：只有 `single_change` 声明 `execution`；`user_gates` 未被运行时消费；packet 不含 SKILL 路径/stage.inputs/前置产物/预算/禁止项；token 手填；`test`/`deliver` family 无剧本；`tester`/`git` 未被任何剧本使用；`chain` 只是词表；scaffold 无 git init。
- `docs/original.md` 已按用户要求删除（原文在 git 历史）；删除后 ACTIVE 恢复为 8 份。
- `[Current]`/`[Target]` 标签已补到 `ARCHITECTURE`/`OPERATIONS`（PROFILES 只有边界说明）；结构 drift guard 已加（章节/术语/注册/目录）。
- 全新 AI 接手演练三轮：一/二/三轮均 8/8（文档口径）；第二轮发现 2 处直接冲突，已修；**第三轮未发现直接冲突**，剩余 7 处含糊已修（基线/阶段标签/debugger 位置/命令索引/eval 推荐）。严格复核口径 6/8，原因是演练禁止读运行时代码，属预期限制。

## 决策队列

1. **debugger**：已决定“窄恢复”为 agent-only/read-only，放 `debug_crash/hypothesis`（ADR-116，`[Target]`）；代码阶段实施。当前 `bug` 仍映射 developer。
2. **test/deliver**：暂不建空剧本；触发=第一次真实测试/发布任务（BACKLOG §2，`family: test` / `family: deliver`）。
3. **插件/可视化**：暂缓；触发=手工编辑角色/剧本经常出错且现有 edit UI 不够（BACKLOG §4）。
4. **自动记忆**：要 gated；默认先提案、用户确认后写（BACKLOG §2）。
5. **PURPOSE 的“9 剧本”**：签字表述，不改；库存不是规格。

## 未证明 / 缺口

1. 接手演练已三轮；第三轮 8/8（文档口径）且未发现直接冲突。严格复核 6/8 是演练限制，不是文档缺口。
2. Phase 7 剩余：真实 usage、隐式路由、bootstrap hat 冲突、chain；memory_confirmation 自动写入 gating。锁安全（ADR-117）、lifecycle（ADR-118）、packet（ADR-119）、blocking gates（ADR-120）已完成。
3. Phase 8 角色/剧本：debugger 资产、test/deliver、scaffold git init、tester/git 接线。
4. Phase 9：第二项目/第二家公司冷启动、带 B 臂成本、Windows 真机、runtime/dist 重建、cc_skills 去重。
5. 真实 vault 的 `vault/roles/developer/SKILL.md` 仍含已删除的 `--recipe` 指令（seed/cc_skills 已修）；需要 Phase 7 的 vault 升级机制。

## 下一步选项（按顺序）

1. 重启 CC/MCP 让新文档/代码生效；确认后可 push（先确认）。
2. 用户确认后进入 Phase 7 契约硬化（代码）。
3. 之后 Phase 8 角色/剧本、Phase 9 验证/分发。

## 停止条件

- 两份文档回答同一问题 → 停，先修单一事实源。
- 文档写“已实现/强制”但没有 `[Current]` 证据 → 降为 `[Target]`/`unknown`。
- `[Target]` 没有 BACKLOG 触发条件 → 停，补触发或删除。
- 用户未签字 PURPOSE → 不做方向性修改。
- 接手演练 ≤5 题正确或出现失败信号 → 回 C2–C5 修文档，不放行。
- 任何“完成/更好”没有 file:line/命令/exit code → 降为 `unknown`。

## 基线与证据

- Fast：1923 passed, 1 skipped, 194 deselected（2026-12-10，`main`）。
- Full：2126 passed, 2 skipped（同日）。
- 当前分支：`main`（ff-only 合并完成；未 push）。
- 历史证据/审计：`docs/HISTORY/`（默认不读；查“当时为什么”时读）。