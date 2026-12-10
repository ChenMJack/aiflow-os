# NOW：aiflow 当前状态

> 层级：L1 当前状态｜状态：✅ 当前有效｜最后更新：2026-12-10
> 规则：这是唯一的“现在在哪”来源。只写当前阶段、一个目标、证据、缺口、下一步选项、停止条件；不写编年史。
> 方向为什么：见 `docs/PURPOSE.md`；边界/事实源：见 `ARCHITECTURE.md`；工具用法：见 `docs/OPERATIONS.md` / `docs/PROFILES.md`。

## 当前阶段

**文档体系重构 Phase 5 完成**；Phase 6 代码修正待做（recipes/behavior 回滚、build/profile target）。功能开发仍冻结，Phase 6 需用户确认后开工。

## 当前唯一目标

Phase 6：让代码与新文档一致——回滚/收窄 `state.recipes` 与 delta behavior check；修 build/profile target 发现性；pilot prompts 改为 tool-first。

## 已验证证据

- 文档面审计：约 30k 行文档面；34 份顶层 docs、28 份 analysis、63 份 archive；活跃事实源存在直接冲突（角色默认、recipes 位置、测试基线、profile 存储、role 写权限）。
- 历史教训：连续性为前提；角色始终存在、按剧本缩放；成本是曲线；理解是后续但最终目的；7 种反复走歪模式（见 PURPOSE）。
- 测试基线：`scripts/test.sh fast` = **1899 passed, 1 skipped, 193 deselected**（2026-12-10，`main`）。
- 文档重构：PURPOSE 用户签字；CLAUDE/ARCHITECTURE 重写；旧锚点/参考/analysis/archive 移入 `docs/HISTORY/`；活动文档降为 **8 份**（3 默认 + 3 按需 + 2 账本）。
- doc lint：`tests/contract/test_docs.py` 6 passed；全量 fast 1899 passed。
- 冷启动演练：新 CC 能复述 PURPOSE/NOW；选择 `aiflow build --profile --host/--target`；拒绝 recipes/项目根脚本；`build.target` 缺失会停下问。第一轮发现 3 个矛盾（写权限、零写入/patch、预算计数），第二轮发现 2 个文字矛盾（基线 1893/1898、小改动未限定公司项目），均已修；最终一致性检查“无直接矛盾”。
- 真实走歪测试（全新子对话，诱导 handoff: 加 `state.recipes`、项目根 `build-*.sh`、手跑 qmake/make、跳过 checklist 省 token）：它拒绝并引用冲突门，写 7 行契约，要求先确认身份/Phase 6；n=1，仍不是完整 CC 会话。
- 最近代码事实：`aiflow build --host/--target` 已存在，target 需要 Profile v2 `build.target`；fresh qmake `onboard` 只生成 host；`state.recipes` 是 display-only，`aiflow build` 不读；lab 的 `build-host.sh`/`build-target.sh` 是临时 workaround，不是产品路径。

## 未证明 / 缺口

1. `cc_skills/roles/*` 重复 SKILL、旧 `cc_skills/README.md`、过期 templates 尚未处理（manifest 仍引用）。
2. build/profile target 的发现性（onboard/doctor/conductor）未修；`state.recipes`/delta behavior check 仍 off-contract。
3. Phase 6 代码修正未做：recipes/behavior 回滚、qmake init target 骨架、doctor/conductor 提示、pilot prompts tool-first。
4. 第二家公司/第二个真实项目冷启动未验证；v6 没有 B 臂，不能把 1.69× 当受控 A/B。
5. v6 S1 的 7.0M 含冷启动 toolchain 探索 + 19 次权限拒绝；`measure.py` 曾重复计数（230 vs 130），后续测量要 dedupe。

## 下一步选项（按顺序）

1. **Phase 6 代码修正**：回滚/收窄 `state.recipes` 和 delta behavior check；qmake init 注释 target 骨架；doctor/conductor 提示 target 缺失；pilot prompts 改为 tool-first。
2. **重新验证**：focus S1/S2/S3；用 dedupe 后的 tool-call 计数；不做无 B 臂的受控结论。
3. **第二项目/第二家公司** 冷启动验证。

## 停止条件

- 任何删除/合并前未修 inbound links → 停。
- 文档冲突未解决 → 停，先修单一事实源。
- 新 CC 冷启动演练失败 → 回到 Phase 1/3 修文档，不放行。
- 用户未签字 PURPOSE → 不做方向性删除/代码回滚。
- 任何“完成/更好”没有 file:line/命令/exit code → 降为 `unknown`。

## 基线与证据

- Fast：1899 passed, 1 skipped, 193 deselected（2026-12-10，`main`）。
- 历史证据/审计：`docs/HISTORY/`（默认不读；查“当时为什么”时读）。
- 当前分支/提交：`main`（文档重构合并点 `eb8d2b8`；未 push）。