# NOW：aiflow 当前状态

> 层级：L1 当前状态｜状态：✅ 当前有效｜最后更新：2026-12-10
> 规则：这是唯一的“现在在哪”来源。只写当前阶段、一个目标、证据、缺口、下一步选项、停止条件；不写编年史。
> 方向为什么：见 `docs/PURPOSE.md`；边界/事实源：见 `ARCHITECTURE.md`；工具用法：见 `docs/OPERATIONS.md` / `docs/PROFILES.md`。

## 当前阶段

**文档重构 Phase 5 完成；Phase 6（代码与文档一致）+ 高风险修正完成**，位于分支 `fix/full-remediation`（待合并）。功能开发仍冻结。

## 当前唯一目标

合并前验证：`scripts/test.sh full` 与手工场景（delta / build target / git ask / onboard / doctor）全绿；合并后进入第二项目冷启动验证（需用户确认）。

## 已验证证据

- 文档/代码审计：34 份顶层 docs、28 份 analysis、63 份 archive；活跃事实源曾存在直接冲突（角色默认、recipes 位置、测试基线、profile 存储、role 写权限）。
- 测试基线：`scripts/test.sh fast` = **1915 passed, 1 skipped, 194 deselected**；`full` = **2108 passed, 2 skipped**（2026-12-10，`fix/full-remediation`）。
- `runtime/aiflow serve --check` 报 STALE（运行中的 MCP server 仍是旧代码）；需重启 CC 窗口/MCP 才能加载本次修正，未自动重启。
- doc lint：`tests/contract/test_docs.py` 11 passed；`scripts/check_docs_links.py` 检查 10 个文件、0 断链；ACTIVE 恰好 8 份核心事实源。
- Phase 6 代码修正：`--recipe`/`state.recipes` 写入与展示已删除（旧 JSON 数据保留但忽略）；delta 不再输出硬编码 behavior check；qmake init 加注释 target 骨架；onboard/doctor/conductor 提示 `build.target` 缺失；doctor 接入 `validate_profile_file`。
- 高风险修正：`git_commit`/`git_push`/`git_apply_strategy`/`scp_put`/`apply_patch`/CMake command 的 policy `ask` 一律阻断并给可执行确认路径；空 `workspace.write_paths` 的 commit 被拒；profile 相对 `project.root` 按 profile 目录解析。
- 角色：`debugger` 从 enum/映射移除，`bug` 意图映射到 `developer`；测试校验“声明角色都有 seed 资产”。
- Windows：PATH 用 `os.pathsep`、命令拆分按平台、Keil 日志 UTF-8→GBK 回退、路径边界 `normcase`；**真机未验证**。
- 文档事实：TESTING 已归档为 `docs/HISTORY/TESTING_2026-11-30.md`；schema 与 cc_skills 的 `docs/*.md` 引用均存在；recipes 统一描述为“已删除/旧数据忽略”。

## 未证明 / 缺口

1. **契约强制边界**：主 CC 零写入、tool-first、patch-only 仍是“自律 + 子 agent guard + 审计”，不是全局硬门；build adapter 会写项目树（qmake 默认 `<root>/build`、PlatformIO `.pio`）。
2. `cc_skills/roles/*` 与 `vault_seed/roles/*` 重复、manifest/README 旧组合仍在；去重需 installer 支持 vault source。
3. Windows 真机验收未做；固定 `make` 选择（Windows 可能需 nmake/mingw32-make）等真机证据。
4. 第二家公司/第二项目冷启动未验证；v6 没有 B 臂，不能把 1.69× 当受控 A/B。
5. v6 S1 的 7.0M 含冷启动 toolchain 探索 + 19 次权限拒绝；`measure.py` 曾重复计数（230 vs 130），后续测量要 dedupe。
6. `docs/PURPOSE.md` 的“9 剧本”是用户签字的反目标表述，本轮未改；如需更新由用户用自己的话确认。
7. `/home/embedsky/aiflow-lab` 的 pilot prompts 仍是旧措辞（lab 是实验工件，不在仓库）；重跑 pilot 前单独更新。

## 下一步选项（按顺序）

1. **合并与验证**：重启 CC/MCP 使 `serve --check` 转 fresh → 合并 `fix/full-remediation`（push 先确认）。
2. **第二项目/第二家公司** 冷启动验证（PURPOSE 成功判据）。
3. **Windows 真机验收**：`scripts/accept_windows.ps1`，结果写回本页。
4. **cc_skills/installer 去重**：需用户确认安装面变化。

## 停止条件

- 任何删除/合并前未修 inbound links → 停。
- 文档冲突未解决 → 停，先修单一事实源。
- 新 CC 冷启动演练失败 → 回到 Phase 1/3 修文档，不放行。
- 用户未签字 PURPOSE → 不做方向性删除/代码回滚。
- 任何“完成/更好”没有 file:line/命令/exit code → 降为 `unknown`。
- Windows 未真机验证 → 不写“双平台通过”。

## 基线与证据

- Fast：1915 passed, 1 skipped, 194 deselected（2026-12-10，`fix/full-remediation`）。
- Full（合并前必跑）：以实际输出为准，更新本页；不手填。
- 历史证据/审计：`docs/HISTORY/`（默认不读；查“当时为什么”时读）。
- 当前分支/提交：`fix/full-remediation`（基于 `main` @ `6979283`；push 以远端状态为准）。