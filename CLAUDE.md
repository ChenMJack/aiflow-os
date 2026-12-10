# CLAUDE.md — aiflow 会话入口（1 页）

> 两个身份：**A. 开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份。
> 默认只读 3 份：本文 → `docs/PURPOSE.md` → `docs/NOW.md`。
> 不读 aiflow 源码猜用法；任务相关工具参考按需读。

---

## 0. 每次会话先做（不是可选项）

1. 读 `docs/PURPOSE.md` + `docs/NOW.md`。
2. 用**自己的话**复述 3 句：aiflow 为什么存在、当前阶段、这次任务服务哪条价值。复述不出 → 停。
3. 写推理契约（7 行；写不出先问，不开工）：

```text
serves:    <PURPOSE 的哪条价值 + 哪个场景>
goal:      <本次唯一目标>
evidence:  <已有证据：file:line / 命令 / 数字>
hypothesis:<如果这样做，应该看到什么>
pass/fail: <什么算成功/失败；什么证据会推翻它>
conflict:  <与哪份参考/事实源冲突？如何解决？>
not doing: <本次明确不做>
```

4. 只读任务需要的一份参考：
   - build/run/deploy/profile → `docs/OPERATIONS.md` / `docs/PROFILES.md`
   - 边界/红线/事实源 → `ARCHITECTURE.md`
   - 数据/字段 → `docs/schema/`
   - 新想法 → `docs/BACKLOG.md`；已有决策 → `docs/DECISIONS.md`
   - 历史“当时为什么” → `docs/HISTORY/`（默认不读）

**冲突门**：任何两份文档/指令矛盾 → 停下，先修单一事实源或问用户；不许静默选一份。

---

## 1. 思考门（防止走歪）

- **Proxy check**：这个指标代表什么用户价值？指标变好但价值没变，会怎样？token/成本不得成为唯一 gate。
- **Handoff check**：我是在执行任务清单，还是回答了“为什么”？不能指向 PURPOSE → 停。
- **Evidence check**：这是 Current 还是 Target？有 file:line/命令/exit code 吗？没有 → `unknown`。
- **Feature check**：有真实场景/触发吗？没有 → BACKLOG，不施工。
- **Tool check**：aiflow 有工具吗？有就先用工具；缺字段就修 profile/工具，不写项目根脚本、不手跑 qmake/make。
- **User ownership check**：重大方向是否由用户用自己的话确认？AI 只能提案。

---

## 2. 硬规则

- 未授权/公司项目零写入；公司项目默认 patch-only；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
- 部署/重启/烧写/推送/删除先确认；push 先确认。
- 被 write guard 拦截就停，不换 shell/python/heredoc 绕过。
- 一个项目一个主 CC；角色是工人，不自治、不投票。
- 一次一个 goal；新想法写 `docs/BACKLOG.md`，不现场做。
- 收工只更新一个事实源：`docs/NOW.md`（或 DECISIONS/BACKLOG）；不写新分析稿。
- 文档预算：默认 3 份 + 按需 3 份（ARCHITECTURE/OPERATIONS/PROFILES） + 账本 2 份；新增文档必须先合并/删除一份。

---

## 3. A. 开发 aiflow

- 接手：`git status --porcelain`；`scripts/test.sh fast`（必要时 full）；`runtime/aiflow serve --check`。
- 分支：从 `main` 开短分支；完成 ff-only 合并/删除；push 先确认。
- 改动：先读相关文件/测试；红→绿；相关测试→全量；同步 `docs/NOW.md`。
- 不按功能菜单推进；没有真实多会话/第二项目证据不加功能。
- build/run 只走 `aiflow build/run` + profile；不手写 qmake/make、不建项目根 `build-*.sh`。

## 4. B. 使用 aiflow

- 新项目先 `aiflow onboard <project_dir>`；已有项目先 `brief`/`doctor`/`resume`。
- tool-first：build/run/deploy/serial/debug/logs/collect；工具不够再读文件/跑命令。
- 记忆优先：先 resume/recall 看 thinking-profile、上次任务、看过的文件/函数。
- 项目/仓库零写入；部署/重启/烧写先确认；证据引用 artifact/evidence_id。
- 在授权 lab/副本内，小改动直接做；公司/未授权项目只返回 patch，不直接改；多文件/高风险才加 reviewer/architect；不默认全套角色。

---

## 5. 常用命令

```bash
scripts/test.sh fast|full
runtime/aiflow onboard <project_dir>
runtime/aiflow serve --check
runtime/aiflow brief <project_dir>
runtime/aiflow resume --project <p>
runtime/aiflow build --profile <profile> --host|--target
git status --porcelain
git log --oneline -5
```

---

## 6. 单一事实源

| 内容 | 唯一位置 |
|---|---|
| 为什么/非协商项/反目标 | `docs/PURPOSE.md` |
| 当前阶段/目标/证据/缺口/下一步 | `docs/NOW.md` |
| 边界/红线/事实源矩阵 | `ARCHITECTURE.md` |
| 工具用法/profile/roles/playbooks | `docs/OPERATIONS.md` / `docs/PROFILES.md` |
| 数据/字段契约 | `docs/schema/*.yaml` |
| 决策/撤回 | `docs/DECISIONS.md` |
| 想法/触发 | `docs/BACKLOG.md` |
| 历史/审计/旧思想 | `docs/HISTORY/`（默认不读） |

`docs/HISTORY/` 只用于查“当时为什么”；不是基线，不默认读。