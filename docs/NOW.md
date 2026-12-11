# NOW：aiflow 当前状态

> 层级：L1 当前状态｜状态：✅ 当前有效｜最后更新：2026-12-11
> 规则：这是唯一的“现在在哪”来源。只写当前阶段、一个目标、证据、缺口、决策队列、下一步、停止条件；不写编年史。
> 方向为什么：见 `docs/PURPOSE.md`；模型/边界：见 `ARCHITECTURE.md`；操作/选路/扩展：见 `docs/OPERATIONS.md`。

## 当前阶段

**Phase 7 已收口；debugger 窄恢复、vault seed 升级/漂移已实现；真实项目 d8007 onboarding 全流程完成（2026-12-11，已 push）**：brief_doctor → code_structure → rules → profile → teach_back → memory 全部执行，产物 9 份；host build 成功；项目零写入；teach-back 已由用户确认。真实 usage 留到 B 臂成本验证。

## 当前唯一目标

等真实项目任务（B 类）或真实 aiflow 触发（A/C 类）；不为“验证/多跑一轮”造项目任务。任务归属门已写入 CLAUDE/OPERATIONS/ARCHITECTURE/conductor skill。

## 已验证证据

- 测试基线：`scripts/test.sh fast` = **1950 passed, 1 skipped, 194 deselected**；`full` = **2143 passed, 2 skipped**（2026-12-11，`main`）。
- 端到端 smoke（临时项目）：`onboard → conductor start architecture → stage start scope → role start/end architect → stage finish` 成功；next stage=architecture；锁已释放；刷新后的 packet 含角色包/SKILL 路径/前置产物。
- Gate smoke（临时项目）：feature_development 的 requirement stage 未批准 `requirement_clarification` 时 start 退出 1；`conductor gate approve` 后 start 成功。
- 冷启动（d8007 lab 副本，隔离 vault/data）：`onboard → brief → doctor → conductor start` 成功；type=c-qmake，write_paths=COMMON/FIRMWARE，entry 现在引用 `.pro SOURCES`；target/deploy/串口/run 未知；项目 git status 零改动；新 AI 评分 **4/5**（修复前 3/5）。
- 冷启动 polish（fresh vault 复跑）：profile 有 `run.host` 骨架；doctor unknown 含 `run.host.command`，notes 说明“build 可列但 target/deploy 未齐 / 只有 host”；packet 显示 `gap:`、`note:` 与 inferred why。
- 真实项目 d8007 onboarding（持久 vault/data）：6 stages 全部 finish；产物 brief/doctor/project-analysis/architecture/glossary/rules/profile-notes/my-understanding/summary；`aiflow build --host` exit 0，`D8007.bin` x86-64 ELF 4.2M；项目 git status 零改动；teach-back 用户确认。
- 真实分析预算：project-analyst `code_structure` 实际 86 tool calls > 预算 30；已按用户要求关闭预算硬限制（个人 vault），不再用未校准数字卡真实工作。
- 三路只读审计：文档强在方向/状态/证据纪律，弱在概念模型、扩展契约、决策 rubric、失败模式；Current/Target 混写。
- 运行现实（剩余）：token 仍手填；`memory_confirmation` 只生成 pending candidates；`test`/`deliver` family 无剧本；`tester`/`git` 未被任何剧本使用；`debugger` 仍是 Target；scaffold 无 git init；真实 vault 的 developer SKILL 仍含旧 `--recipe`。
- `docs/original.md` 已按用户要求删除（原文在 git 历史）；删除后 ACTIVE 恢复为 8 份。
- `[Current]`/`[Target]` 标签已补到 `ARCHITECTURE`/`OPERATIONS`（PROFILES 只有边界说明）；结构 drift guard 已加（章节/术语/注册/目录）。
- 全新 AI 接手演练四轮：均 8/8（文档口径）。第二轮发现 2 处直接冲突，第三轮 0 处，第四轮（合并后）发现 5 处直接冲突（NOW 旧快照、execution 枚举、bootstrap 残留），已修；第五轮 8/8、1 处直接冲突（cc_skills lifecycle 旧 Target）已修。严格复核口径 6/8，原因是演练禁止读运行时代码，属预期限制。

## 决策队列

1. **debugger**：已实现 agent-only/read-only，放 `debug_crash/hypothesis`（ADR-116/128）；`bug` 映射 debugger。
2. **test/deliver**：暂不建空剧本；触发=第一次真实测试/发布任务（BACKLOG §2，`family: test` / `family: deliver`）。
3. **插件/可视化**：暂缓；触发=手工编辑角色/剧本经常出错且现有 edit UI 不够（BACKLOG §4）。
4. **自动记忆**：要 gated；默认先提案、用户确认后写（BACKLOG §2）。
5. **PURPOSE 的“9 剧本”**：签字表述，不改；库存不是规格。

## 未证明 / 缺口

1. 接手演练已五轮，均 8/8（文档口径）；第四/五轮发现的 NOW 旧快照、枚举、cc_skills lifecycle 冲突已修。严格复核 6/8 是演练限制，不是文档缺口。
2. d8007 剩余未知：目标板部署目录/服务名、串口/波特率、目标 kit/toolchain、入口/pro_file/X86 仍需用户确认；run/debug 只有骨架。
3. 真实 usage 仍只有旁路 `usage import`；手填 `--tokens` 标 manual/unknown，仅留到 B 臂成本验证（不阻塞日常）。
4. 预算硬限制已在个人 vault 关闭（`budgets.yaml: enabled: false`），因为数字尚未用真实使用校准；`code_structure` 实际 86 calls 不再被 30 卡住。
5. Phase 8 角色/剧本：test/deliver、scaffold git init、tester/git 接线（debugger 已完成）。
6. Phase 9：第二家公司冷启动、带 B 臂成本、Windows 真机、runtime/dist 重建、cc_skills 去重。
7. vault 资产升级/漂移机制已实现并用于真实 vault：`setup --seed-status/--seed-upgrade`，manifest 记录哈希；真实 vault 已备份 10 个旧文件到 `.seed-backup-20261211/` 后 `--force` 升级，当前 113 files current；developer SKILL 的 `--recipe` 已移除，debug_crash hypothesis 已是 debugger。

## 下一步选项（按顺序）

1. 重启 CC/MCP 让新代码生效；确认后可 push（先确认）。
2. 真实第二家公司/项目冷启动 + 带 B 臂成本验证（需用户提供真实项目；d8007 lab 副本只是预演）。
3. Phase 8（debugger/test/deliver）只在真实调试/测试/发布任务触发时做；Phase 9 分发同理。

## 停止条件

- 两份文档回答同一问题 → 停，先修单一事实源。
- 文档写“已实现/强制”但没有 `[Current]` 证据 → 降为 `[Target]`/`unknown`。
- `[Target]` 没有 BACKLOG 触发条件 → 停，补触发或删除。
- 用户未签字 PURPOSE → 不做方向性修改。
- 接手演练 ≤5 题正确或出现失败信号 → 回 `ARCHITECTURE`/`OPERATIONS`/`CLAUDE` 修文档，不放行。
- 任何“完成/更好”没有 file:line/命令/exit code → 降为 `unknown`。

## 基线与证据

- Fast：1950 passed, 1 skipped, 194 deselected（2026-12-11，`main`）。
- Full：2143 passed, 2 skipped（同日）。
- Full：2139 passed, 2 skipped（同日；`test_ui_daemon` 偶发，复跑通过）。
- 当前分支：`main`（Phase 7 收口合并完成，2026-12-11；已 push 到 origin/main）。
- 历史证据/审计：`docs/HISTORY/`（默认不读；查“当时为什么”时读）。