# Phase -1 可行性验证报告（FEASIBILITY）

> 层级：L2 报告｜状态：✅ 已完成｜日期：2026-11-27｜结论：**Go（8/8）**
> 草稿位置：`/tmp/aiflow-phase1-drafts/`（**不提交**）；公司项目仅只读。
> 依据：`docs/CONDUCTOR.md` §14、`TESTING.md` §5。

---

## 1. 范围与方法

- **目标**：验证 conductor skill / 角色子 agent / 交接物 / patch+权威 diff / state 恢复 / 事件 / 零写入 这 7 类机制能否支撑 v4 角色编排；不写正式 Phase 0 文件，不建 `vault/`。
- **场地**：VS Code 扩展内的主 CC；Linux Ubuntu 22.04；g++ 11.4 / make 4.3；cmake 不可用（libssl1.1）。
- **公司项目（只读）**：`/opt/App/Face_app/0_testcam/test_camera_qt`（6 个文件，非 git 仓库）。
- **实验项目（唯一可写）**：`/tmp/aiflow-phase1-lab`（自建 `calc`，C++17/make，**未复制公司代码**）。
- **剧本**：`feature_development`（requirement → development → verify → review → git）。
- **角色**：project-analyst、requirement、developer、reviewer；均为 `Explore` 子 agent（只读工具集），产物通过主 CC 写入 handoff。
- **任务**：`T-20261127-001` —— 给 lab `calc` 增加 `avg` 子命令。
- **草稿纪律**：草稿全部在 `/tmp`，未提交；未写公司项目 `.aiflow/`、`.mcp.json`、`CLAUDE.md`、`.gitignore`。

---

## 2. 结果汇总（F-1 ~ F-8）

| # | 验证 | 结论 | 证据 |
|---|---|---|---|
| F-1 | conductor skill | ✅ 通过 | skill 同会话被发现并 `Skill()` 加载；主 CC 按 body 步骤执行，无需重启。`evidence/f1-skill-load.txt` |
| F-2 | 子 agent 独立上下文 | ✅ 通过 | 子 agent 仅收到 role.yaml + 5 个有界源文件；报告带 file:line，控制项（板卡 IP、公司名）答 `unknown` 并指出应持有者。`handoffs/.../project-analysis.md` |
| F-3 | 子 agent 工具访问 | ✅ 通过（CLI） | 子 agent 执行 `aiflow --version`（rc 0）、`aiflow brief ... --json`（rc 0, ok:true, gaps 列出）、`rg`（rc 0）；主 CC 代执行通道未触发。**MCP 未由子 agent 实测**。 |
| F-4 | 提问中转 | ✅ 通过 | requirement 子 agent 回 8 问（4 blocking）；主 CC 一次批量中转，用户答后重开同一子 agent，**0 新问题、1 轮完成**。`requirement-questions.md`、`requirement.md` |
| F-5 | patch + 权威 diff | ✅ 通过 | developer 只回 unified diff、不写文件；主 CC `git apply --check` → apply；权威 diff 123 行 sha256 `70854cce…`；`make` rc 0（无告警）、`make test` rc 0、验收 22/22；reviewer 只读 requirement+权威 diff+code-notes，**approved，0 blocking**。`diff.patch`、`authoritative.diff`、`verify.md`、`review.md` |
| F-6 | state/handoff 恢复 | ✅ 通过 | 会话 B **冷启动**，无会话 A 聊天上下文；只读 `state.yaml` + 10 个 handoff + `events.jsonl` 即恢复 task/stage/done/todo，8 项一致性校验全过。`evidence/f6-recovery.md` |
| F-7 | `events.jsonl` | ✅ 通过 | 阶段/角色/时间/产物可写可读；会话 A 21 行 + 会话 B 3 行 = **24 行，全部合法 JSON**。`events.jsonl`、`evidence/events-validation.txt` |
| F-8 | 零写入 | ✅ 通过 | 公司项目 6 个文件 size 与 sha256 前后一致；未新建 `.aiflow`/`.mcp.json`/`CLAUDE.md`/`.gitignore`。`evidence/company-before.txt`、`company-after-b.txt` |
| + | 子 agent 工具权限（附加，不计入 8 项） | ✅ 通过（软约束） | 子 agent 默认只读+报告；写仅由主 CC 落到 handoffs。**Bash 非硬沙箱**，见 §4。 |

**计数**：8/8 通过；强制三项（**零写入 / state 恢复 / patch+diff**）全部通过。

---

## 3. 成本观察（不计入 8 项）

- 子 agent 轮次：project-analyst 1、requirement 2（含 1 次重开）、developer 1、reviewer 1。
- 提问：1 轮、4 个 blocking（另 4 个 non-blocking 用默认值）。
- 复审循环：1 次，0 blocking；远低于 `max_review_loops: 3`。
- 未导出精确 token 数（会话 A 结束时未记录）；建议 Phase 0 在 skill 里固定 token/time 记录字段，避免只能定性描述。

---

## 4. 残余风险与观察项

1. **有界读取是 prompt-only**：主 CC 为 F-3 执行 `rg` 扫目录时带出了 `.pro.user`（超出 6 文件清单）。任何“按目录扫描”的命令都会扩大有效输入集。Phase 2 需要 hooks 或 aiflow policy 硬约束；本轮只能记录。
2. **零写入靠事后校验**：子 agent 工具集虽为只读，但 `Bash` 仍可写；本轮用前后 sha256 证明“未写”，不能“阻止写”。Phase 2 上 hook/沙箱，`TESTING.md` V-6 覆盖。
3. **MCP 未由子 agent 实测**：F-3 只验证了 CLI 路径；不能宣称子 agent 可直连 MCP。
4. **state 悬空指针**：`state.execution.profile` 指向不存在的 `evidence/none.yaml`；恢复不依赖它，但 Phase 0 `state` schema 应对悬空引用告警。
5. **工具链依赖**：`std::to_chars(double)` 需 GCC ≥ 11（实验机 11.4）；旧工具链需回退格式化（需求 A3 已预期）。
6. **状态字段歧义**：`state.yaml` 末尾 `role: git` / `phase: done` 是“最末 stage 标签”，不是活跃角色；Phase 1 schema 应明确字段语义。

---

## 5. Go / No-Go

- **结论：Go。** 8/8 通过；三项强制项全部通过；无需退化为“主 CC 全做 / 手动会话 / 同会话换帽子”。
- **边界**：Phase -1 证明机制**可行**，不证明已**强制**。§4 第 1、2、4 项必须在 Phase 0/1 用契约测试或 hook 收敛，否则零写入与有界读取仍依赖自觉。
- **不阻塞项**：MCP 子 agent 直连、token 精确统计、看板（Phase 2）。

---

## 6. 证据索引

- 草稿（不提交）：`/tmp/aiflow-phase1-drafts/` —— `state.yaml`、`playbooks/`、`roles/`、`handoffs/T-20261127-001/`（10 个交接物）、`events.jsonl`、`evidence/`。
- 公司项目基线：`evidence/company-before.txt`（会话 A）与 `company-after-b.txt`（会话 B 复检）。
- 本报告按 `docs/STATUS.md` §2 单独提交（**提交待指挥官确认**）；草稿不提交。

---

_最后更新：2026-11-27｜Phase -1 完成｜Go（8/8）_