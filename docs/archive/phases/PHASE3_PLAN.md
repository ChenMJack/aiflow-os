# Phase 3 执行计划（完整角色 + 行业包 + 离线性）

> 层级：L2 计划｜状态：✅ 完成（P3-1~P3-12；P3-10 部分、P3-11 基线）｜日期：2026-11-27
> 上位：`docs/BLUEPRINT.md` §6、`docs/STATUS.md` §7、`docs/PHASE2_REPORT.md`
> 目标：补齐 manager/mentor、测试/Git 角色、scaffold/import、行业包、离线性；第三次真实项目验收。
> 规则：每个 P3-x 一个原子单元；完成 → 测试 → 文档 → 停下报告；不 commit/push 未确认。

---

## 0. Phase 3 验收（整体）

1. `tester` 角色可用：test-plan / test-script / test-run 流程跑通。
2. `git` 角色正式化：分支/提交信息/冲突模板；主 CC 帽子仍可用。
3. `manager`（People Manager，轻量）可用：需求/计划/风险/干系人模板。
4. `mentor` 完整：5 场景评估 + 季度学习计划 + 复盘闭环。
5. `aiflow scaffold`：显式授权 + dry-run + manifest + rollback；只对新项目。
6. `aiflow import` + export 往返：版本校验、脱敏、不覆盖。
7. 行业包：automotive / manufacturing / consumer 纸面知识 + 加载/引用（通用，不含公司数据）。
8. offline/air-gapped：无云安装/更新；wheels/models 可分离。
9. 文档生成/重构：需求/设计/接口/测试/决策可批量生成/补全并 lint。
10. 权限硬化：role tools 白名单（V-10）+ 角色硬零写入（V-6，hooks 或策略）。
11. 完整角色评估：9 角色 × 5 场景打分并记录。
12. 第三次真实项目（授权副本）验收：tester/git/manager 参与；Phase 3 报告。

**硬约束**：公司项目零写入（除授权副本）；子 agent 默认只读；patch 由主 CC 应用；权威 diff 由项目 git 生成；所有契约有测试。

---

## 1. 原子单元序列

### P3-1 `tester` 角色 + 测试流程 ✅ 已完成（2026-11-27）

- `vault/roles/tester/{role.yaml,SKILL,CHANGELOG,evals}`：stages [test]。
- 输出：`test-plan.md`、`test-script.py`、`test-run.json`（VAULT §3.3）。
- 流程：test-plan → 用户确认 → 执行（只读/沙箱）→ test-run → 失败回退。
- 测试：role schema/5 场景；handoff gate 新增 test 门（test-plan + test-run）。
- 依赖：P3-2? 无。

### P3-2 `git` 角色 + 模板 ✅ 已完成（2026-11-27）

- `vault/roles/git/`：stages [deliver]；输出 commit plan / branch / message。
- 模板：`vault/templates/commit-message.md`、`branch-strategy.md`、`conflict.md`。
- 主 CC 帽子保留；独立角色 Phase 3。
- 测试：role validate；模板布局；不自动 commit/push。
- 依赖：P3-1。

### P3-3 `manager`（People Manager，轻量）✅ 已完成（2026-11-27）

- `vault/roles/manager/`：stages [management]；输出 plan/risk/stakeholder/decision。
- `vault/personal/career/management/` 模板完善。
- 明确“轻做”：不做绩效/人事系统。
- 测试：role validate/5 场景。
- 依赖：P3-4（Career 完整）。

### P3-4 `mentor` 完整 + Career 闭环自动化 ✅ 已完成（2026-11-27）

- mentor 5 场景评估落地；季度 learning-plan 更新流程。
- `aiflow career` 或 conductor 流程：任务后 1-3 复盘 + 架构视角 + 跨行业对比 → reflections/questions。
- 测试：career schema（V-13）扩展；复盘落盘/不自动写。
- 依赖：无（Career 已在 P2-4）。

### P3-5 `aiflow scaffold` ✅ 已完成（2026-11-27）

- 新项目脚手架：显式授权 + `--dry-run` + manifest + rollback。
- 只对新项目；不写已有公司项目；不改 `.gitignore`。
- 模板：C/C++ Makefile、Qt qmake、Linux 最小项目。
- 测试：dry-run 不写；apply 后 manifest/rollback；路径越界拒绝。
- 依赖：P3-2。

### P3-6 `aiflow import` + export 往返 ✅ 已完成（2026-11-27）

- `aiflow import <bundle> --project <p>`：版本/角色依赖校验；脱敏；不覆盖已有（除非 `--force`）。
- export/import 往返测试（V-9 扩展）。
- 依赖：P3-5。

### P3-7 行业包 automotive / manufacturing / consumer ✅ 已完成（2026-11-27）

- `packs/{automotive,manufacturing,consumer}/pack.yaml` + areas（通用方法）。
- 只加文件；`pack validate` 覆盖；不含公司/芯片专有。
- 依赖：P2-6（pack loader）。

### P3-8 offline / air-gapped ✅ 已完成（2026-11-27）

- 离线安装/更新：wheels + 模型可分离；无云调用。
- 打包脚本/文档；测试：离线安装 rsync/wheelhouse。
- 依赖：P3-6。

### P3-9 文档生成/重构 ✅ 已完成（2026-11-27）

- 用 `vault/templates` 批量生成/补全需求/设计/接口/测试/决策。
- 文档 lint（标题/链接/必需章节）；不自动复制公司原文。
- 测试：模板/章节/lint；用户确认后写。
- 依赖：P3-1。

### P3-10 权限硬化（V-6/V-10）✅ 部分完成（2026-11-27；hooks 未安装）

- `role.tools` 白名单生效（V-10）：aiflow 工具入口 + conductor 检查。
- 角色硬零写入（V-6）：CC hooks 或子 agent 只读工具集；写仅 vault/handoffs。
- 测试：越权拒绝；零写入 checksum；hook 配置不影响其他项目。
- 依赖：P3-1。

### P3-11 完整角色评估 ✅ 基线完成（2026-11-27；独立评估待做）

- 9 角色 × 5 场景；`aiflow role eval` 记录；失败场景回退角色契约。
- 产出 `vault/roles/*/evals/scores.md`（本地）。
- 依赖：P3-1~P3-4。

### P3-12 第三次真实项目验收 ✅ 已完成（2026-11-27，轻量 T-005）

- 授权副本；流程含 tester（test-plan/run）+ git（commit plan）+ manager（plan/risk）可选。
- 产出 `docs/PHASE3_REPORT.md`。
- 依赖：P3-1~P3-5 + P3-10。

---

## 2. 顺序

```text
P3-1 → P3-2 → P3-5 → P3-6 → P3-8
  │      │
  ├──> P3-9
  ├──> P3-10
P3-4 → P3-3
P3-7（可并行）
P3-11（收尾）
P3-12（最终验收）
```

**先做**：P3-1 tester（测试是复审后的自然下一步）。
**再做**：P3-2 git → P3-5 scaffold（写操作需最严授权）。
**收尾**：P3-10 权限硬化 → P3-11 全量评估 → P3-12 验收。

---

## 3. 测试与文档纪律

- 每个 P3-x 先写/确认契约测试；测试用 `tmp_path`，不写真实 vault/data/公司目录。
- 新增角色/剧本过 `role/playbook validate`；5 场景记录。
- 每完成一个 P3-x：更新 `docs/STATUS.md` §1/§3/§5；必要时 `TESTING.md` §10。
- scaffold/import/offline 必须有 rollback/版本校验/失败不覆盖。
- 不把公司/芯片知识写进 `packs/`。

---

## 4. 风险与回退

| 风险 | 缓解 |
|---|---|
| scaffold 写坏新项目 | 显式授权 + dry-run + manifest + rollback；只对新项目 |
| import 覆盖/泄密 | 版本校验 + 脱敏 + 默认不覆盖；用户确认 |
| offline 包过大 | wheels/models 分离；按需挂载 |
| 行业包写窄/写错 | 通用方法；按真实项目补；公司数据只进 vault |
| 权限 hooks 影响其他项目 | 只作用于 aiflow 子 agent/项目；可卸载；先测试 |
| manager 范围膨胀 | 轻量模板，不做绩效/人事系统 |
| 角色评估主观 | 5 场景 + 双人/复盘；分数变化写证据 |

**No-Go 条件**：scaffold 无法保证 rollback；import 无法防覆盖/泄密；hooks 无法隔离且影响其他项目。出现任一 → 停下问指挥官。

---

## 5. 明确不做（Phase 4）

- UI 编辑器、全自动测试、内嵌运行时、并行只读 agent。
- 通用 workflow DSL、自治 Agent 蜂群。
- 互联网/Web 通用行业包。

---

_最后更新：2026-11-27｜P3-1~P3-12 完成（P3-10 部分、P3-11 基线）；Phase 3 完成；下一步 Phase 4。_