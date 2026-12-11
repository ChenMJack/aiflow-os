# CLAUDE.md — aiflow 会话入口（1 页）

> 两个身份：**A. 开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份。
> 默认只读 3 份：本文 → `docs/PURPOSE.md` → `docs/NOW.md`。
> 不读 aiflow 源码猜用法；按需参考见 §7“问题 → 事实源”。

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

4. 只读任务需要的一份参考：概念/边界 → `ARCHITECTURE.md`；选路/扩展/证据 → `docs/OPERATIONS.md`；配置 → `docs/PROFILES.md`；数据 → `docs/schema/`。

---

## 1. 任务归属门（开工前必答）

在写推理契约之前，先分清这是哪一种任务：

| 类型 | 判定 | 交付物 | 约束 |
|---|---|---|---|
| **A. 开发 aiflow** | 改 aiflow 的代码/文档/测试 | aiflow 的可验证变化（测试/行为/文档） | 必须说出：改哪个文件/能力、服务 PURPOSE 哪条、做完怎么验证 |
| **B. 用户项目工作** | 分析/修改用户真实项目 | 项目结论、证据、patch | 零写入/公司项目 patch-only；**不冒充 aiflow 改进** |
| **C. 验证/实验** | 验证某个 aiflow 能力或假设 | 一条可复现的证据 | 必须事先说明验证哪个能力；**不拿真实项目当合成测试** |

**硬规则**：

- 先答“这是 A/B/C？做完对 aiflow 有什么可验证影响？”答不出 → 停，问用户。
- A 类才允许改 aiflow；B 类只产出项目结论/patch；C 类必须有明确的 aiflow 验证目标，不能为了“多跑一轮”而做。
- **不把“我想验证角色流程”当成做用户项目分析的理由**；验证已在 onboarding 等真实流程中完成，不重复造任务。

---

## 2. 接手 6 问（新接手 / 交接后 / 冲突后）

不要每件小事都做；以下场景必须答，答不出就回读或问用户：

1. 当前阶段、唯一目标、停止条件是什么？（`docs/NOW.md`）
2. 这个问题的唯一权威在哪？（§7）
3. 相关概念和边界是什么？（`ARCHITECTURE.md` §1）
4. 这是 **Current** 还是 **Target**？代码/测试/文档各证明什么？（`ARCHITECTURE.md` §4 强制执行矩阵）
5. 该走哪条路线、hat 还是 agent、哪些 gate 要问用户？（`docs/OPERATIONS.md` §3）
6. 改动属于哪一级、谁签字、什么证据算通过、什么会推翻？（§3 + `docs/DECISIONS.md`）

**通过标准**：有结论 + file:line 证据；Current/Target 判断正确；unknown 要说明缺什么证据。不是“写了一份理解文档”就算通过。

---

## 3. 变更分级（先分类，再动手）

| 级别 | 范围 | 谁拍板 | 要求 |
|---|---|---|---|
| **direction** | `PURPOSE`、价值顺序、非协商项、反目标 | **用户**（用自己的话） | AI 只提案；不擅自改 |
| **contract** | schema / role / playbook / adapter / user_gate / 零写入边界 | 用户确认行为变化 | ADR + 测试 + 文档同步 |
| **implementation** | 既有契约内的代码/测试 | 主 CC | 红→绿；相关测试→fast/full；同步 `NOW` |
| **experiment** | lab/副本里的试错 | 主 CC | 不写成文档事实；结果进 BACKLOG/NOW |

文档里写“已实现/强制”必须有 `[Current]` 证据；否则写 `[Target]`，并在 `BACKLOG` 有触发条件。

---

## 4. 思考门（防止走歪）

- **Proxy check**：这个指标代表什么用户价值？指标变好但价值没变，会怎样？token/成本不得成为唯一 gate。
- **Handoff check**：我是在执行任务清单，还是回答了“为什么”？不能指向 PURPOSE → 停。
- **Evidence check**：这是 Current 还是 Target？有 file:line/命令/exit code 吗？没有 → `unknown`。
- **Feature check**：有真实场景/触发吗？没有 → BACKLOG，不施工。
- **Tool check**：aiflow 有工具吗？有就先用工具；缺字段就修 profile/工具，不写项目根脚本、不手跑 qmake/make。
- **User ownership check**：重大方向是否由用户用自己的话确认？AI 只能提案。

---

## 5. 硬规则

- 未授权/公司项目零写入；公司项目默认 patch-only；不建项目 `.aiflow/`/`.mcp.json`/`CLAUDE.md`。
- 部署/重启/烧写/推送/删除先确认；push 先确认。
- 被 write guard 拦截就停，不换 shell/python/heredoc 绕过。
- 一个项目一个主 CC；角色是工人，不自治、不投票。
- 一次一个 goal；新想法写 `docs/BACKLOG.md`，不现场做。
- 收工只更新一个事实源：`docs/NOW.md`（或 DECISIONS/BACKLOG）；不写新分析稿。
- 文档预算：8 份核心事实源（本文、PURPOSE、NOW、ARCHITECTURE、OPERATIONS、PROFILES、DECISIONS、BACKLOG）；新增文档必须先合并/删除一份。

---

## 6. A. 开发 aiflow / B. 使用 aiflow

### A. 开发 aiflow

- 接手：`git status --porcelain`；`scripts/test.sh fast`（必要时 full）；`runtime/aiflow serve --check`。
- 分支：从 `main` 开短分支；完成 ff-only 合并/删除；push 先确认。
- 改动：先读相关文件/测试；红→绿；相关测试→全量；同步 `docs/NOW.md`。
- 不按功能菜单推进；没有真实多会话/第二项目证据不加功能。
- build/run 只走 `aiflow build/run` + profile；不手写 qmake/make、不建项目根 `build-*.sh`。
- 扩展角色/剧本/adapter 前先读 `docs/OPERATIONS.md` §3.6/3.7 与 `docs/PROFILES.md` §7。

### B. 使用 aiflow

- 新项目先 `aiflow onboard <project_dir>`；已有项目先 `brief`/`doctor`/`resume`。
- tool-first：build/run/deploy/serial/debug/logs/collect；工具不够再读文件/跑命令。
- 记忆优先：先 resume/recall 看 thinking-profile、上次任务、看过的文件/函数。
- 项目/仓库零写入；部署/重启/烧写先确认；证据引用 artifact/evidence_id。
- 在授权 lab/副本内，小改动直接做；公司/未授权项目只返回 patch，不直接改；多文件/高风险才加 reviewer/architect；不默认全套角色。

---

## 7. 问题 → 事实源（一题一主）

| 问题 | 唯一来源 |
|---|---|
| 为什么做、什么不能做、成功/失败判据 | `docs/PURPOSE.md` |
| 现在在哪、唯一目标、证据、缺口、决策队列、停止条件 | `docs/NOW.md` |
| 概念关系、执行流、边界、强制矩阵、失败模式、设计取舍 | `ARCHITECTURE.md` |
| 选路、hat/agent、user_gate、扩展 recipe、证据协议、接手自检 | `docs/OPERATIONS.md` |
| profile 字段、adapter、project.type 映射 | `docs/PROFILES.md` |
| 数据/字段契约 | `docs/schema/*.yaml` |
| 以前为什么、否决、何时重评 | `docs/DECISIONS.md` |
| 想法、触发、kill criteria | `docs/BACKLOG.md` |
| 历史/审计/旧思想 | `docs/HISTORY/`（默认不读） |

**冲突门**：两份文档回答同一问题 → 停，先修单一事实源；schema 与 prose 冲突 → schema 是机器契约；代码与 `[Current]` 文档冲突 → 修文档或降 `[Target]`。

---

## 8. 常用命令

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