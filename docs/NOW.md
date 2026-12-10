# NOW：aiflow 当前状态

> 层级：L1 当前状态｜状态：✅ 当前有效｜最后更新：2026-12-10
> 规则：这是唯一的“现在在哪”来源。只写当前阶段、一个目标、证据、缺口、下一步选项、停止条件；不写编年史。
> 方向为什么：见 `docs/PURPOSE.md`；边界/事实源：见 `ARCHITECTURE.md`；工具用法：见 `docs/OPERATIONS.md` / `docs/PROFILES.md`。

## 当前阶段

**文档体系重构（Phase 0–5）**。功能开发冻结；代码层的 recipes/behavior 回滚、build/profile target 修正属于 Phase 6，等文档验收后再做。

## 当前唯一目标

把默认入口从 5 份降到 **3 份**（`CLAUDE.md` / `PURPOSE.md` / `NOW.md`），删除/合并/归档旧文档，加入 7 行推理契约、冲突门、doc lint 和新 CC 冷启动演练，防止下一次新 CC 机械执行任务清单。

## 已验证证据

- 文档面审计：约 30k 行文档面；34 份顶层 docs、28 份 analysis、63 份 archive；活跃事实源存在直接冲突（角色默认、recipes 位置、测试基线、profile 存储、role 写权限）。
- 历史教训：连续性为前提；角色始终存在、按剧本缩放；成本是曲线；理解是后续但最终目的；7 种反复走歪模式（见 PURPOSE）。
- 测试基线：`scripts/test.sh fast` = **1893 passed, 1 skipped, 193 deselected**（2026-12-10，分支 `docs-purpose-first`）。
- 旧入口问题：`CLAUDE.md` 指向 untracked analysis handoff；`READING_MAP` 又说 analysis 默认不读；THESIS/FOCUS/STATUS 与 ADR-102/PROFILES 互相矛盾。
- 最近代码事实：`aiflow build --host/--target` 已存在，target 需要 Profile v2 `build.target`；fresh qmake `onboard` 只生成 host；`state.recipes` 是 display-only，`aiflow build` 不读；lab 的 `build-host.sh`/`build-target.sh` 是临时 workaround，不是产品路径。
- 文档重构已完成第一刀：PURPOSE 用户签字；CLAUDE/ARCHITECTURE 重写；FOCUS/STATUS/THESIS/READING_MAP/SESSION_CONTRACT/SCENARIOS 及旧参考/analysis/archive 移入 `docs/HISTORY/`；活动文档降为 7 份（CLAUDE/PURPOSE/NOW/ARCHITECTURE/OPERATIONS/PROFILES + DECISIONS/BACKLOG 账本）。

## 未证明 / 缺口

1. 文档 lint / 契约测试尚未加；旧文档的 inbound links 还在代码/历史文档里。
2. `cc_skills/roles/*` 重复 SKILL、旧 `cc_skills/README.md`、过期 templates 尚未处理（manifest 仍引用）。
3. build/profile target 的发现性（onboard/doctor/conductor）未修；`state.recipes`/delta behavior check 仍 off-contract。
4. 新 CC 冷启动演练未做；不能确认新入口真的防漂移。
5. 第二家公司/第二个真实项目冷启动未验证；v6 没有 B 臂，不能把 1.69× 当受控 A/B。
6. v6 S1 的 7.0M 含冷启动 toolchain 探索 + 19 次权限拒绝；`measure.py` 曾重复计数（230 vs 130），后续测量要 dedupe。

## 下一步选项（按顺序）

1. **文档 lint / 收尾**：检查默认 3 份、无 redirect/旧路径链接、build 路径唯一、基线带 fast/full、文档预算；处理 `cc_skills` 重复/旧 templates。
2. **新 CC 冷启动演练**：只给新文档 + 一个真实任务，检查它能否复述 PURPOSE、读对工具参考、用 `aiflow build`、遇到冲突停下。
3. **Phase 6 代码修正**：回滚/收窄 `state.recipes` 和 delta behavior check；qmake init 注释 target 骨架；doctor/conductor 提示 target 缺失；pilot prompts 改为 tool-first。
4. **重新验证**：focus S1/S2/S3；用 dedupe 后的 tool-call 计数；不做无 B 臂的受控结论。
5. **第二项目/第二家公司** 冷启动验证。

## 停止条件

- 任何删除/合并前未修 inbound links → 停。
- 文档冲突未解决 → 停，先修单一事实源。
- 新 CC 冷启动演练失败 → 回到 Phase 1/3 修文档，不放行。
- 用户未签字 PURPOSE → 不做方向性删除/代码回滚。
- 任何“完成/更好”没有 file:line/命令/exit code → 降为 `unknown`。

## 基线与证据

- Fast：1893 passed, 1 skipped, 193 deselected（2026-12-10，`docs-purpose-first`）。
- 历史证据/审计：`docs/HISTORY/`（默认不读；查“当时为什么”时读）。
- 当前分支/提交：`docs-purpose-first` / `d1125f0`（文档重构已提交；未 push）。