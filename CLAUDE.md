# CLAUDE.md — aiflow 入口（1 页路由）

> 详细规则：`CONVERSATION_RULES.md`｜文档地图：`docs/READING_MAP.md`｜当前状态：`docs/STATUS.md`
> **两个身份**：**A. 在本仓库开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份，再读对应部分。
> 本文件只做路由，不复制规则/红线/文档地图；发现别处与本文件冲突，先报告。

---

## 0. 硬规则（每次对话都适用）

1. **回复用面板**：任何需要用户选择/确认的地方——**包括任务报告末尾的下一步选项**——都必须用 `AskUserQuestion`（2-4 个选项，推荐项 label 末尾写“（推荐）”，开放式回答用 Other 栏直接输入）。不要只在正文列选项让用户手打；报告完有多个下一步时，必须先给面板再停。
2. **双平台**：aiflow 同时支持 Windows/Linux。写代码默认双平台兼容（`pathlib`、`subprocess` 列表、`shell=False`、避免 POSIX-only、注意 CRLF/编码/权限/后台进程）。Windows 真机验收可后置，但完成声明前必须补测或明确标注未测。
3. **无痕**：未授权不写已有项目；不建 `.aiflow/`/`.mcp.json`/项目 `CLAUDE.md`；不改公司项目 `.gitignore`。全局写入只按 `CONVERSATION_RULES.md` R-Meta-2 的白名单。
4. **原子单元**：一个改动/一个 Phase 子任务完成就停下报告；不顺手多做；不相关改进记 `docs/FUTURE_BACKLOG.md`。
5. **先报告，不擅自改**：发现文档/状态/规则不一致，先报告；不拿旧文档压新蓝图。
6. **单一状态源**：当前阶段、测试基线、下一步只看 `docs/STATUS.md` §0/§3/§7；其他文档只引用，不复制数字。

---

# A. 开发 aiflow（本仓库）

## A1. 接手三步（不许跳）

1. 读 `docs/READING_MAP.md`（唯一文档地图；“任务 → 读哪些”）。
2. 读 `docs/STATUS.md` §1.0（最新断点）、§0（Current/Target）、§3（基线）、§7（下一步）。
3. 按任务读 1-3 份文档（READING_MAP §1）；不要先扫全仓库，不要读 `docs/archive/**` 或 `docs/analysis/**` 当基线。

**读完一句话总结“读懂了什么”，再动手。**

## A2. sanity check

```bash
cd ~/aiflow
git status --porcelain             # 除预期外应为空
scripts/test.sh full               # 绿色纯净版开发运行时；与 STATUS §3 基线一致
runtime/aiflow serve --check       # 10 工具 + stale
```

发现不一致 → 先报告，不擅自改。

## A3. 修改与验证

1. 先读相关文件/测试，不凭文件名猜。
2. 红 → 绿：先确认失败测试，再改实现。
3. 跑相关测试，再跑全量；文档按 `READING_MAP` 的“唯一事实源”同步。
4. `git status` 确认无多余文件；只提交本次相关文件。
5. **分支纪律**：每个任务从 `main` 开短分支（`feat/...`/`fix/...`），完成后 ff-only 合并回 `main`、push、删除分支；不要长期用一条分支装多个主题。
6. 不可逆动作（部署/重启/烧写/改工程文件/加依赖/删除/推送）先确认。

执行边界、停止规则、文档纪律：**全文见 `CONVERSATION_RULES.md` §0/§2/§3/§7/§8**。
冲突仲裁：**见 `docs/READING_MAP.md` §4**。五条红线：**见 `ARCHITECTURE.md` §3**。

## A4. 常用命令（默认 Ubuntu）

```bash
scripts/test.sh fast
git status --porcelain
runtime/aiflow serve --check
runtime/aiflow setup --status
git log --oneline -5
```

**MCU 调试时切 Windows**：
```powershell
cd E:\aiflow\aiflow-git; .\scripts\test.ps1 full
```

**不混写平台**：一旦确定本轮平台，所有命令只给该平台。

---

# B. 使用 aiflow（用户项目）

## B1. 角色与边界

- **个人使用规格**：`docs/PERSONAL_USE_SPEC.md`（场景/验收/测试纪律；接手前先读）。
- 主 CC 是指挥官，aiflow 是执行层；先 `brief`/`doctor`，再 tool-first：`build → run → deploy/flash → logs → debug → serial`。
- **新项目先 `aiflow onboard <project_dir>`**：一条命令完成 profile/attach/seed，按输出 `next_actions` 走；不要手工 `init`/查环境变量/读 aiflow 源码。
- **记忆优先**：接手/继续项目先 `brief`/`doctor`，再 `resume`/`recall` 查 thinking-profile、上次任务、看过哪些文件/函数；记忆里已有的背景不重复问，最后才扫代码。
- 读完新文件/函数后，用 `project remember --type code-map` 或 handoff 记录“文件/函数 → 作用/证据”，供下次召回。
- 工具输出不够，再跑测试/最小命令；最后才自己 `rg`/读文件/搜索。
- 未知项一次问用户；工具能查的不问。
- 证据优先：结论引用 `evidence_id`/artifact；不足说“未验证”。
- 不可逆动作先确认。

## B2. MCP 工具面（10 个）

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown） |
| `doctor` | 环境/能力检查（can_run/missing/unknown/adapters） |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包（bundle + evidence_id） |
| `workflow` | 工作流多路复用（start/status/submit/cancel/list/artifacts） |

执行类工具 `profile` 可省略：按 cwd 向上解析（嵌套取最深）；显式 profile 优先。

## B3. v4 角色/剧本

- 角色/剧本在 `vault/roles/`、`vault/playbooks/`；主 CC 读 `state.yaml` + `playbook.yaml`，提路线，派角色子对话。
- 角色提问经主 CC 批量中转；最多 3 轮。
- 开发默认 patch-based；主 CC 应用；复审看权威 diff；build/run 通过才复审。
- 记忆由主 CC 汇总、用户确认；不存聊天全文。
- 详见 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`。
- Current/Target 以 `docs/STATUS.md` §0 为准。

## B4. 意图路由

- **“帮我修 bug / 排错”**：传用户原话，不提炼关键词；优先 `collect/serial/debug/logs`；需要证据链可走 `workflow(action="start", mode="autonomous", intent="debug_crash", ...)`（旧确定性工作流模式，不是多 Agent 自治；v4 角色编排不走它）。
- **“编译/烧写”**：`build`/`deploy`；不可逆动作先确认。
- **“查手册/代码”**：`aiflow rag search-datasheet "<原话>"`；`aiflow retrieve <profile.yaml> "<描述>" --top-k 10`。
- **“项目分析/接管”**：`brief` → `doctor` → `init`/profile → 记忆 → teach-back。

## B5. 无痕（硬约束）

- 不写公司项目；不建 `.mcp.json`/`.aiflow/`/项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- profile/DB/artifacts/case 在工具侧 `data/`；角色/剧本/项目记忆在 `vault/`。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `CONVERSATION_RULES.md` R-Meta-2 白名单。
- 发现需要写项目 → 停下，先问用户授权。

---

_最后更新：2026-12-02｜1 页路由；规则/红线/文档地图只在唯一源维护。_