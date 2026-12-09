# CLAUDE.md — aiflow 会话入口（1 页）

> 只做路由，不复制规则。详细见 `docs/READING_MAP.md`。
> 两个身份：**A. 开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份。

---

## 0. 开工前只读 5 份

1. `docs/THESIS.md`（为什么/何时不该用/kill criteria）
2. `docs/SCENARIOS.md`（真实场景/最小路径）
3. `docs/FOCUS.md`（当前唯一目标）
4. `docs/SESSION_CONTRACT.md`（会话纪律）
5. `ARCHITECTURE.md`（六层/红线）

读完写 5 行：`serves / goal / hypothesis / pass-fail / not doing`；写不出来先问，不开工。
**当前唯一验证**：`docs/SIDECAR_PILOT.md`（D8007 A/B 三会话）；验证前不加功能。

## 1. 会话纪律（摘要）

- **需要用户选择/确认时用 `AskUserQuestion`**（2–4 选项，推荐项标“（推荐）”，开放式用 Other）；
  报告完有多个下一步时先给面板再停。
- 一次只做一个 goal；新想法写 `docs/BACKLOG.md`，不现场做。
- 发现偏离 thesis/场景 → 停下报告，不“顺手多做”。
- 结论带证据（file:line/命令/exit code/日志）；无证据写 `unknown`。
- 测试必须先有假设与 pass/fail；单次指标不能证明产品价值（见 THESIS §6）。
- 收工只更新一个事实源：FOCUS / STATUS / DECISIONS 之一；不写编年史。

## 2. 硬规则

- 未授权不写公司项目；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
- 部署/重启/烧写/推送/删除先确认。
- 被 write guard 拦截就停，不换 shell/python/heredoc 绕过。
- 一个项目一个主 CC；角色是工人，不自治、不投票。

## 3. A. 开发 aiflow

- 接手：`git status --porcelain`；`scripts/test.sh full`；`runtime/aiflow serve --check`。
- 分支：每个任务从 `main` 开短分支，完成 ff-only 合并/push/删除。
- 改动：先读相关文件/测试；红→绿；相关测试→全量；文档同步唯一事实源。
- 单一状态源：`docs/STATUS.md`；当前目标：`docs/FOCUS.md`。
- 不按功能菜单推进；不在小评测集上调参；没有真实多会话证据不加功能。

## 4. B. 使用 aiflow

- 新项目先 `aiflow onboard <project_dir>`（profile/attach/seed）；已有项目先 `brief`/`doctor`/`resume`。
- tool-first：build/run/deploy/serial/debug/logs/collect；工具输出不够再读文件/跑命令。
- 记忆优先：先 resume/recall 看 thinking-profile、上次任务、看过的文件/函数；不重复问背景。
- 项目/仓库零写入；部署/重启/烧写先确认；证据引用 artifact/evidence_id。
- 角色/剧本按风险选；1 个文件的小改动不要上全套角色。

## 5. 常用命令

```bash
scripts/test.sh fast|full
runtime/aiflow onboard <project_dir>
runtime/aiflow serve --check
runtime/aiflow brief <project_dir>
runtime/aiflow resume --project <p>
git status --porcelain
git log --oneline -5
```

参考文档按任务查：`docs/READING_MAP.md` §1。历史/分析不是基线：`docs/archive/**`、`docs/analysis/**`。