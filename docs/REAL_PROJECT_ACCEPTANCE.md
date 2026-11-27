# 真实项目验收（授权副本）

> 层级：L2 报告｜状态：✅ 完成｜日期：2026-11-27
> 上位：`docs/PHASE1_REPORT.md`、`docs/PHASE1_PLAN.md`（P1-10）
> 授权：指挥官明确授权“拷贝项目到临时目录 + git init + 直接改副本”；**原公司目录未被修改**。

---

## 1. 结论

- 在真实项目 `test-crash-app`（Qt Core 控制台）的**授权副本**上跑通完整
  `feature_development`：需求 → 开发 → 构建 → 独立复审 → 测试 → done。
- 新增 `--choice <1|2|3>`；构建/信号/不读 stdin/非法用法/交互回归全部通过。
- 原文件校验：`/opt/.../test-crash-app/main.cpp` sha256 = `ad9a0e11…`，与副本基线提交完全一致。

## 2. 场地与授权

| 项 | 值 |
|---|---|
| 原项目 | `/opt/App/OtherApp/err_test/test-crash-app`（只读引用） |
| 副本 | `/tmp/aiflow-real-crash-app`（拷贝 `main.cpp` + `.pro`；PDF/pro.user 未拷贝） |
| 版本控制 | 副本 `git init` + baseline commit（真实 git 项目） |
| vault | `/tmp/aiflow-real-vault`（4 roles + 6 playbooks；项目 `realcrash`） |
| 原始目录 | **未写入**；main.cpp 哈希与副本基线一致 |

## 3. 端到端流程

1. `project attach` + `role/playbook validate`（4/6）。
2. onboarding：project-analyst 只读 `main.cpp`/`.pro` → `project-analysis.md`。
3. requirement：`--choice` 契约 D1-D8 / AC-B/N/U/I/C，0 问题 approved。
4. `handoff check --next-stage development` 通过。
5. developer 只回 `main.cpp` diff；主 CC `git apply` → 权威 diff **52 行**，sha256 `a6f5b101…`。
6. 构建：`qmake test-crash-app.pro && make` rc 0，无警告（Qt 5.15.3）。
7. 验收：**0 failed**
   - `--choice 1` → SIGSEGV（-11），stdout 有 PID banner + crash 行；
   - `--choice 2` → SIGABRT（-6）；
   - `--choice 3` → rc 0 + "Invalid choice"；
   - stdin 保持打开不写入 → 仍立即退出（证明不读 stdin）；
   - 13 种非法用法 → rc 2、stdout 0 字节、stderr 含 `Usage:`/`--choice`；
   - 交互回归：stdin 1/2/9、EOF、菜单/提示文案一致；
   - flag 与交互分支消息文本一致。
8. reviewer 只读权威 diff（sha 校验）→ **approved，0 blocking**。
9. state：`code_init → requirement → development → review → test → done`。
10. 记忆：`knowledge/sessions/2026-11-27-choice.md`；复盘：`personal/career/reflections/2026-11-27-realcrash-choice.md`。

## 4. 运行中发现的问题

| # | 问题 | 处理 |
|---|---|---|
| 1 | reviewer 写 `confidence: high`，gate 只允许 verified/inferred/unknown | gate 正确拒绝；改为 verified 后通过 |
| 2 | gate 失败后 state 仍前进（shell 管道/分号掩盖 rc）——**第二次出现** | 记录为 Phase 1/2 硬化项：`state set --next-stage` 原子门 |
| 3 | N1：reviewer 无法读原始 build/acceptance 日志 | 记录；建议 reviewer 证据 allowlist 或 verify 内联 |
| 4 | 空指针写 UB（-O2）理论可能被优化 | 本构建实测 SIGSEGV，未触发；保留 volatile 后备方案 |
| 5 | 副本 `.qmake.stash`/Makefile/二进制未入库 | 正常构建产物；权威 diff 只含 main.cpp |

## 5. 边界

- 验收在**副本**上完成；原公司目录未修改，也未把副本放进 aiflow 仓库或上传。
- 若要落地到原项目，需你另行决定：把 52 行 diff 应用到原仓库/分支，或在原项目重新走一遍（原项目非 git，需先建版本控制或授权）。
- Phase 1 的机制验收（lab + 真实项目副本）已完成；这不等于原公司项目已变更。

## 6. 证据（不提交）

- `/tmp/aiflow-real-vault/projects/realcrash/handoffs/T-20261127-003/`（9 个交接物 + diff）
- `evidence/{build.log,acceptance.log,verify_real.py}`
- `events.jsonl`
- `/tmp/aiflow-real-crash-app/`（patch 已应用未提交）

---

_最后更新：2026-11-27｜真实项目授权副本验收完成；原目录未修改。_