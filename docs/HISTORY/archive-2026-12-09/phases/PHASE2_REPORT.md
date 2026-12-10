# Phase 2 验收报告（真实项目授权副本）

> 层级：L2 报告｜状态：✅ 完成｜日期：2026-11-27
> 上位：`docs/PHASE2_PLAN.md`、`docs/STATUS.md` §7
> 证据：`/tmp/aiflow-real-vault/projects/realcrash/handoffs/T-20261127-004/`（本地，不提交）；`/tmp/aiflow-real-crash-app/`
> 授权：指挥官授权拷贝到 `/tmp` + git init + 直接改副本；**原公司目录未修改**（main.cpp sha256 `ad9a0e11…` 与副本基线一致）。

---

## 1. 结论

- Phase 2 的 12 个单元 P2-1~P2-12 全部完成。
- 第二次真实验收用 `test-crash-app` 副本跑：
  `architecture_review` → `feature_development_reviewed`（含 product 需求评审 + user 用户评审）→ done。
- 全程使用 Phase 2 新能力：`stage advance` 原子门、architect/product/user 角色、角色评估、记忆写入、dashboard。
- 全量测试 **1469 passed + 1 skipped**。

## 2. 端到端任务

- 任务：`T-20261127-004` — 给 `test-crash-app` 增加 `--version`（非崩溃探测，不读 stdin）。
- 场地：`/tmp/aiflow-real-crash-app`（已授权副本；lab 提交：baseline `602da95`、T-003 `2f30def`）。
- vault：`/tmp/aiflow-real-vault`（9 roles / 7 playbooks）。
- 流程：
  1. `architecture_review`：architect 只读产出 architecture/interfaces/adr/risks。
  2. requirement（rev1→rev3）+ product 评审 **3 轮**：前两轮 changes_requested（共 5 个 blocking：伪需求、AC-V2 不可测、AC-V5 无基线、`--choice` 语义冲突、19 vs 22 字节），修订后 approved。
  3. `stage advance --next-stage development` 原子过门。
  4. developer 只回 diff；主 CC 应用 → 权威 diff **49 行** sha256 `b31aaf69…`；qmake 构建 rc0 无告警；AC **0 failed**。
  5. `stage advance --next-stage review`；reviewer 首轮 changes_requested：发现 T-003 未提交导致 diff 把 `--choice` 当作新增（**真实 provenance 问题**）；修复（补提交 `2f30def`、重生成 diff）后 approved，0 blocking。
  6. user 评审 approved（非阻塞 UX：usage 未列无参模式、`<1|2|3>` 复制易误解）。
  7. `stage advance --next-stage git --phase test` → `--phase done`；state done/git。
  8. role eval：architect AR1 11、product PR1 11、requirement RQ3 11、developer DV1 11、user UR1 12、reviewer RV1 12。
  9. 记忆：session + decision（baseline provenance）；dashboard 显示 done、2 handoffs、events 可读。

## 3. P2-1~P2-12 结果

| 单元 | 结果 |
|---|---|
| P2-1 gate→state 原子转移 | ✅ `aiflow stage advance`，8 tests |
| P2-2 architect 正式角色 | ✅ vault/roles/architect + 5 场景 |
| P2-3 tech_lead + mentor | ✅ 5 场景各 |
| P2-4 Career 完整 + schema | ✅ career.yaml + V-13 9 tests |
| P2-5 文档模板 | ✅ 5 模板 + 6 tests |
| P2-6 MCU pack + loader | ✅ packs/mcu + V-12 6 tests |
| P2-7 记忆写入 | ✅ `project remember` + 10 tests |
| P2-8 export | ✅ V-9 6 tests |
| P2-9 只读看板 | ✅ `aiflow dashboard` + 7 tests |
| P2-10 角色评估 | ✅ `role eval` + 6 tests |
| P2-11 可选评审 | ✅ product/user + reviewed playbook |
| P2-12 第二次验收 | ✅ 本报告 |

## 4. 关键发现

1. **product 评审有效**：3 轮抓到 5 个 blocking（含 AC 字节数、可测性、语义冲突），不是橡皮图章。
2. **provenance 是真实风险**：T-003 已验收但未提交，导致 T-004 权威 diff 把 `--choice` 当新增；reviewer 抓住并阻塞。修复：先提交已验收状态再生成下一任务 diff。
3. **stage advance 消除了 Phase 1 的 gate/state 分裂**：本次所有阶段推进均原子过门。
4. **user 评审提供 UX 视角**：usage 文案/复制风险，非阻塞但可行动。
5. **角色评估可复现**：6 个角色各 1 场景打分并落盘。
6. **no-trace 保持**：原目录 main.cpp sha256 与副本基线一致；崩溃测试 RLIMIT_CORE=0。

## 5. 边界与残余

- 验收在副本上完成；原公司目录未修改、未放入 aiflow 仓库/未上传。
- user UX nits（F1/F2）未在本任务修；留待后续 usage polish。
- 角色评估每角色仅 1 个场景（harness 支持 5 个；完整评估可后续跑）。
- reviewer 仍无法直接读 build/acceptance 日志；依赖 verify.md 转述（Phase 2 未改证据 allowlist）。

## 6. 下一步

- Phase 3：`manager`/`mentor` 完整、汽车/制造/消费 pack、`new_project_architecture`/scaffold、测试计划/脚本、Git 模板、export/import、offline/air-gapped、文档重构。
- 持续：按真实项目补 packs；跑完整 5 场景角色评估；UX polish。

---

_最后更新：2026-11-27｜Phase 2 完成（P2-1~P2-12）；原公司目录未修改。_