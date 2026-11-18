# RESUME：中断恢复点

> 层级：L2 状态｜状态：🚧 当前有效｜必读：是｜最后更新：2026-11-18
> 用途：让下一个对话 5 分钟内知道"现在做到哪、下一步、有什么阻塞"。
> 格式固定，不要省字段，不要写成叙事。
> **历史归档**：已完成批次、P0/P1 详细记录、旧分组表、旧轮次修改文件 → `docs/HISTORY.md`。**接手时不要读历史文件。**

---

## 最后更新
2026-11-18

## 当前任务
**P1 组 D1（P1-15 / P1-16 / P1-14，3 条）已全部完成，2026-11-18。组 D1 收尾。**

- P1-15 ✅：`CMakeAdapter.command` 去掉 `shell=True`，改 `shlex.split` + argv；含 `;` / `&` / `|` / `` ` `` / `$(` / `>` / `<` 直接拒绝（2026-11-17，7 条测试 `test_build_command_injection.py`）
- P1-16 ✅：`KeilAdapter` 构建前删除旧日志，UV4 未写新日志时 `has_zero_errors=False`（2026-11-17，4 条测试 `test_keil_success_detection.py`）
- P1-14 ✅：`make_failure` 加 `next_actions`；`build` 6 处 / `build_keil` 9 处失败点；`start_workflow` 前置检查 workflow 存在性（2026-11-18，9 条测试 `test_failure_recoverable_hints.py`，全量 842 passed）

## 任务状态
✅ 批次 0 ｜ ✅ P0（12/12）｜ ✅ P1 组 A / 组 B / 组 C1 / 组 C2 / 组 D1 ｜ ⬜ P1 组 D2 / D3 / P1-18

## 环境状态
主开发 Ubuntu 22.04（Python 3.10）；MCU 调试切 Windows（`E:\aiflow\aiflow-git`，Python 3.12）。详见 `docs/PROGRESS.md` §4 和 `docs/environment.md`。

## 阻塞点
无。

## 未决问题
0. **`gdb_attach` 的 `always_ask` 批准语义**：P0-10 只修了 `ask_once_then_allow` 的阻断，`always_ask` 的"批准后放行"未设计；`attach_gdb` 默认 `always_ask`，改后永远无法批准。建议 P1 阶段统一处理。
0.1 **`default_project_policy_path` 旧路径迁移**：P0-12 把路径从 `project_root/.aiflow/policy.yaml` 改到 `data/workspaces/<name>_<hash>/policy.yaml`。旧路径 policy 会被忽略（退回默认档），当前未做迁移。
0.2 **`default_workspace_dir` hash 规则复用**：`init.py` 仍自己算 hash，未统一调 `paths.default_workspace_dir`；P2 级一致性问题。

## 下一轮操作

### 第 1 步：接手（只读，不写）

按 `CONVERSATION_RULES.md` R1 六步。重点读：
1. `docs/WHAT_IT_IS.md`（全文，L0 锚点）
2. `RESUME.md` 顶部 + §下一轮操作（不要读 `docs/HISTORY.md`）
3. `ARCHITECTURE.md` §2（红线）+ §3（设计原则）+ §8（批次）
4. `CONVERSATION_RULES.md` §零（元规则）/ §一（R1）/ §三（R12.2）/ §四（输出与证据）
5. CC 自己跑 sanity check（文件存在、`git status`、P 编号总数、分组求和）

读完一句话总结"读懂了什么"。

### 第 2 步：sanity check（只报告，不修改）

- 16 份文档是否都存在（见 `README.md` §7；含新增的 `docs/HISTORY.md`）
- P0 12/12、P1 14/19 在 `ARCHITECTURE.md` §8 / `PROGRESS.md` §1 / §2 / 本文件是否一致
- 分组条数之和是否等于当前批次 P 编号总数
- 本文件"下一轮操作"是否指向本轮任务

报告完停下。

### 第 3 步：确认本轮做哪组（R1.6）

**组 D1（P1-15 / P1-16 / P1-14）已完成。** 下一步开新对话做 **组 D2（P1-6 / P1-7，2 条）** 或 **组 D3（P1-11 / P1-19，2 条）**：
- **D2** = RAG 分块 / embedder 缓存（P1-6 涉及是否引 tree-sitter，需先拍板）
- **D3** = daemon 吞异常 / user_execute warnings（P1-11 撞「严禁吞错」，P1-19 与 P1-12 warnings 模式同构）

P1-18（评估集）留待后续单独做——它是评估集，依赖 P1-4/5 行为稳定。组 D2/D3 边界由指挥官在下一个对话按 R1.6 最终确认。

### 第 4 步：TDD 三轮开工（R12.2）

对组内**每一条** P 编号：
- **红阶段**：只写测试（`tests/contract/` 或 `tests/unit/`），不碰业务代码。跑，确认因**断言失败**而红，贴完整失败输出。红的形式符合预期 → **直接进绿**；形式不对、或发现要改文件清单外的东西 → 停下报告。
- **绿阶段**：改业务文件（按 R5 分批），跑相关测试，贴完整 `collected N items` + `N passed`。通过 → **直接进文档+提交**；不通过自己排错，但不得删测试或放宽断言。
- **文档同步+提交**：按 R1.4.2 全仓 `rg` 扫描 + 步骤 2.5 语义扫描，逐条处理所有命中；按 R8.1 准备提交，commit message 必须含"文档同步核对"段（rg 输出 N 行 + 处理 M 处 + 保留 K 处 + M+K=N + 语义扫描，见 R1.4.4）；更新 `RESUME.md`。**提交前按 R-Meta-9 征求确认。**
- **P 编号边界停下报告**，等指挥官确认再开下一条（R-Meta-10）。

### 约束（每轮都适用）

- 同一个 P 编号的红→绿→文档+提交连续走，不切对话（R12.2.1）
- 本组做完就停，开新对话做下一组（R1.3 / R-Meta-13）
- 发现文档与代码冲突先报告，不擅自改（R-Meta-6）
- 不确定就问，不猜（R-Meta-3）
- **不 push**，除非指挥官明确批准（R-Meta-9）

## 最近两轮摘要
- **2026-11-18 第二十六轮**：P1-14 完成（组 D1 收尾）；同批修 `README.md` 错误类型枚举补 `workflow`、`DEEPSEEK_API_NOTES.md` 的 P1-17 引用、`TESTING.md` 新增 T-5.10；全量 842 passed。
- **2026-11-17 第二十五轮**：P1-16 完成（Keil 旧日志误判）；全量 833 passed。

## 历史
→ `docs/HISTORY.md`（旧轮次、P0/P1 记录、分组表；接手不读）

---

_本文件每轮对话结束前必须更新。不更新的后果是：下一个对话失忆。_

_最后更新：2026-11-18｜CC 原生化：RESUME 瘦身，历史移入 `docs/HISTORY.md`；"下一轮操作"按 CC 连续 TDD（红→绿→P 边界停）改写；未决问题只保留 3 条未解决项。_