# CLAUDE.md — aiflow 会话入口（1 页）

> 只做路由，不复制规则。默认只读 5 份：本文 → `docs/THESIS.md` →
> `docs/FOCUS.md` → `docs/STATUS.md` → `ARCHITECTURE.md`。
> 两个身份：**A. 开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份。
>
> **当前交接（2026-12-09）**：新对话先读
> `docs/analysis/SESSION_HANDOFF_2026-12-09.md` 与
> `docs/analysis/USER_VISION_2026-12-09.md`，再读上面 5 份；
> 不要在回答交接 §2 的 5 个问题前改代码，也不要按任务清单机械执行。

---

## 0. 开工前写 5 行

```text
serves: <THESIS 的哪条价值 / 哪个场景>
goal: <本次唯一目标>
hypothesis: <如果这样做，应该看到什么>
pass/fail: <什么算成功；什么算失败>
not doing: <本次明确不做什么>
```

写不出先问，不开工。一次只做一个 goal；新想法写 `docs/BACKLOG.md`，不现场做。
结论带证据（file:line/命令/exit code/日志）；无证据写 `unknown`。

---

## 1. 当前方向（2026-12-09）

见 `docs/FOCUS.md`：**让 aiflow 能日常用——默认 lean、文档可读、文件级 state/delta；
成本接近纯 CC。验证前不加角色/UI/RAG。**

- 默认路径：单 CC/quick；3–5 个通用角色只在多文件/高风险/新项目时用。
- 核心缺口：文件级 `project.state` + `brief --delta`；不再靠重扫/git diff 恢复。
- 文档：默认 5 份入口 + 5 份参考；analysis/archive 不读；不新增分析文档。

---

## 2. 会话纪律

- 需要用户选择/确认用 `AskUserQuestion`（2–4 选项，推荐项标“（推荐）”，开放式用 Other）。
- 一次只做一个 goal；发现偏离 THESIS/场景 → 停下报告，不“顺手多做”。
- 测试先写假设与 pass/fail；单次指标不能证明产品价值。
- 收工只更新一个事实源：FOCUS / STATUS / DECISIONS 之一；不写编年史。

---

## 3. 硬规则

- 未授权不写公司项目；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
- 部署/重启/烧写/推送/删除先确认。
- 被 write guard 拦截就停，不换 shell/python/heredoc 绕过。
- 一个项目一个主 CC；角色是工人，不自治、不投票。

---

## 4. A. 开发 aiflow

- 接手：`git status --porcelain`；`scripts/test.sh fast`（必要时 full）；
  `runtime/aiflow serve --check`。
- 分支：从 `main` 开短分支；完成 ff-only 合并/删除；push 先确认。
- 改动：先读相关文件/测试；红→绿；相关测试→全量；同步唯一事实源。
- 单一状态源：`docs/STATUS.md`；当前目标：`docs/FOCUS.md`。
- 不按功能菜单推进；不在小评测集调参；没有真实多会话证据不加功能。

## 5. B. 使用 aiflow

- 新项目先 `aiflow onboard <project_dir>`；已有项目先 `brief`/`doctor`/`resume`。
- tool-first：build/run/deploy/serial/debug/logs/collect；工具不够再读文件/跑命令。
- 记忆优先：先 resume/recall 看 thinking-profile、上次任务、看过的文件/函数。
- 项目/仓库零写入；部署/重启/烧写先确认；证据引用 artifact/evidence_id。
- 小改动直接做；多文件/高风险才加 reviewer/architect；不默认全套角色。

---

## 6. 常用命令

```bash
scripts/test.sh fast|full
runtime/aiflow onboard <project_dir>
runtime/aiflow serve --check
runtime/aiflow brief <project_dir>
runtime/aiflow resume --project <p>
git status --porcelain
git log --oneline -5
```

参考文档按任务查 `docs/READING_MAP.md` §1。历史/分析不是基线：
`docs/archive/**`、`docs/analysis/**`。