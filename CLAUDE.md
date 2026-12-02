# CLAUDE.md — aiflow 入口

> 本文件只做入口：5 分钟内知道“你是谁、读什么、做什么、不做什么”。
> 详细规则见 `CONVERSATION_RULES.md`；产品见 `docs/BLUEPRINT.md`；架构见 `ARCHITECTURE.md`。
> **两个身份**：**A. 在本仓库开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认身份，再读对应部分。

---

# A. 开发 aiflow（本仓库）

## 接手第一步（不许跳）

1. 读 `docs/BLUEPRINT.md`（L0：为什么、要什么、不做什么）。
2. 读 `docs/STATUS.md`（当前断点、下一步）。
3. 读 `ARCHITECTURE.md`（分层/红线/关键契约）。
4. 读 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`（按任务）。
5. 读 `CONVERSATION_RULES.md` §零/§一/§二/§三/§八。
6. 跑 sanity check：
   - 关键文件存在；
   - `git status --porcelain` 干净（除预期）；
   - `pytest -q` 与 STATUS 记录一致；
   - `aiflow serve --check` 10 工具。
7. 发现不一致 → 先报告，不擅自改。
8. 写本轮计划，问指挥官做哪一项。

**读完一句话总结“读懂了什么”，再动手。**

> **v4 文档分层**：`vault/`、`role.yaml`、`playbook.yaml`、`state.yaml`、`handoffs/`、conductor skill 均已落地；先读 `docs/STATUS.md` §0，残留 Target 以该表为准。

## 文档地图

| 文档 | 读什么 |
|---|---|
| `docs/BLUEPRINT.md` | 产品形态、运行模型、原则、路线 |
| `docs/STATUS.md` | 当前断点、测试基线、已知缺口 |
| `ARCHITECTURE.md` | 五层架构、职责边界、红线、设计原则 |
| `docs/CONDUCTOR.md` | 主 CC 怎么指挥、状态机、回退、预算、事件 |
| `docs/ROLES.md` | 角色契约、提问协议、角色清单、评估 |
| `docs/PLAYBOOKS.md` | 7 条剧本、阶段、失败回退、路线变更 |
| `docs/VAULT.md` | vault/state/handoff/memory schema、导出、合规 |
| `CONVERSATION_RULES.md` | 工作规则、边界、文档纪律、停止规则 |
| `docs/PROFILES.md` | 执行层 Profile v2 |
| `docs/EVIDENCE_AND_RAG.md` | 证据、知识、RAG |
| `TESTING.md` | 测试策略、Phase -1、角色评估 |
| `docs/PLAYBOOK_NEW_COMPANY.md` | 用户视角的新公司流程 |
| `docs/extending.md` | 加角色/剧本/工具/adapter |
| `docs/DECISIONS.md` | 活跃 ADR |
| `docs/FUTURE_BACKLOG.md` | 后置/待评估 |
| `docs/EVOLUTION.md` | 理想与现实、进化路线、Phase A–D 与 gate |
| `docs/REAL_USE_TEST.md` | 真实使用测试协议：总 CC 开子 CC 模拟用户 |
| `docs/environment.md` / `docs/PORTABLE_DISTRIBUTION.md` / `docs/WINDOWS_ACCEPTANCE.md` | 环境/便携/Windows 验收（按任务） |

**归档**：`docs/archive/` 是历史，不读全文；按编号/关键词检索。

## 文档冲突时的仲裁顺序

1. 指挥官本轮明确指令
2. `docs/WHAT_IT_IS.md`（宪法）
3. `docs/BLUEPRINT.md`（产品）
4. `ARCHITECTURE.md`（红线/原则）
5. `CONVERSATION_RULES.md`
6. 其他文档

**发现冲突 → 先报告，不擅自改。**

## 五条红线（详见 `ARCHITECTURE.md` §3）

1. **无痕**：未授权不写已有项目；scaffold 显式授权 + dry-run + manifest + rollback。
2. **契约执行**：schema 必须校验；gate 必须 `validate_answer`；无痕必须有测试。
3. **副作用边界**：副作用声明类型；失败携带补偿；文件/远程原子；重试按 `(node, reason)` 隔离。
4. **知识外置**：代码只做加载/调度/执行；角色/剧本/配置/记忆全部外置。
5. **单一 Conductor**：一个工作流 = 一个主 CC；角色是工人，不做自治蜂群。

## 执行边界（完整见 `CONVERSATION_RULES.md` §二）

| 档 | 动作 |
|---|---|
| **可自主** | 读文件、git 只读、`pytest`、本仓库内 `Write`/`Edit`（**L0/L1 文档除外**；改前先读） |
| **必须确认** | `git commit`/`push`、`pip install`、改 L0/L1 文档、单文件 `rm`、`mv`/`cp` 覆盖、`git restore`/`amend`/`rebase`、仓库外写入、改本仓库 `.gitignore`、公司项目工程文件/依赖/生产重启、起子 agent、联网、长驻进程 |
| **绝对禁止** | `sudo`、`rm -rf`、`git reset --hard`、`git push --force`、`git add .`、`git commit -am`、`pip config set`、写公司项目 `.aiflow/`/`.mcp.json`、改公司项目 `.gitignore`、`curl \| bash`、读/打印密钥 |

**拿不准按更高一档处理。**
**不可逆动作**：烧写/部署/重启生产/改工程文件/加依赖/删除/远程推送/覆盖配置 → 先确认。

## 自主循环刹车

- 一个原子单元（一个改动/一个 Phase 子任务）= 完成后停下报告。
- 不“顺手多做”；不相关 bug/改进记 `IDEAS.md`/`FUTURE_BACKLOG.md`。
- 一个对话只做一个主题，做完即停。

## 常用命令（默认 Ubuntu）

```bash
cd ~/aiflow && source .venv/bin/activate
pytest -q                          # 全量测试
git status --porcelain             # 确认工作区
aiflow serve --check               # 10 工具 + stale
git log --oneline -5
```

**MCU 调试时切 Windows**：
```powershell
cd E:\aiflow\aiflow-git; .venv\Scripts\activate
```

**不混写平台**：一旦确定本轮平台，所有命令只给该平台。

---

# B. 使用 aiflow（用户项目）

## 角色与边界：主 CC 是指挥官，aiflow 是执行层

- 先 `brief` / `doctor`；再 tool-first：`build → run → deploy/flash → logs → debug → serial`。
- 工具输出不够，再跑测试/最小命令；最后才自己 `rg`/读文件/搜索。
- 未知项一次问用户；工具能查的不问。
- 证据优先：结论引用 `evidence_id`/artifact；不足说“未验证”。
- 不可逆动作先确认。

## MCP 工具面（10 个）

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown） |
| `doctor` | 环境/能力检查（can_run/missing/unknown/adapters） |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包（bundle + evidence_id） |
| `workflow` | 工作流多路复用（start/status/submit/cancel/list/artifacts） |

执行类工具 `profile` 可省略：按 cwd 向上解析（嵌套取最深）；显式 profile 优先。

## v4 角色/剧本（已实现；按需使用）

> `vault/roles/`（12 角色）、`vault/playbooks/`（7 剧本）、`role.yaml`/`playbook.yaml`、`state.yaml`、`handoffs/`、conductor skill 均已落地。Current/Target 以 `docs/STATUS.md` §0 为准。

- 角色/剧本在 `vault/roles/`、`vault/playbooks/`；不在项目目录。
- 主 CC 读 `state.yaml` + `playbook.yaml`，提路线，派角色子对话。
- 角色提问经主 CC 批量中转；最多 3 轮。
- 开发默认 patch-based；主 CC 应用；复审看权威 diff；build/run 通过才复审。
- 记忆由主 CC 汇总、用户确认；不存聊天全文。
- 详见 `docs/CONDUCTOR.md`、`docs/ROLES.md`、`docs/PLAYBOOKS.md`、`docs/VAULT.md`。

## 意图路由

- **“帮我修 bug / 排错”**：传用户原话，不提炼关键词；优先 `collect/serial/debug/logs`；需要证据链可走 `workflow(action="start", mode="autonomous", intent="debug_crash", params={"symptom": "<原话>", "profile": "<路径>"})`。这里的 `autonomous` 是**旧确定性工作流模式**，不是多 Agent 自治；v4 角色编排不走它。
- **“编译/烧写”**：`build`/`deploy`；不可逆动作先确认。
- **“查手册/代码”**：`aiflow rag search-datasheet "<原话>"`；`aiflow retrieve <profile.yaml> "<描述>" --top-k 10`。
- **“项目分析/接管”**：`brief` → `doctor` → `init`/profile → 记忆 → teach-back。

## 无痕（硬约束）

- 不写公司项目；不建 `.mcp.json`/`.aiflow/`/项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- profile/DB/artifacts/case 在工具侧 `data/`；角色/剧本/项目记忆在 `vault/`（已落地）。
- 不改全局 `pip.conf`/终端环境；全局写入仅限 `~/.claude.json`、可选 `~/.claude/skills/`、可选 `~/.aiflow/policy.global.yaml`。
- 不复制公司代码；profile/`code_root` 指向原路径；文档读原路径或你放 `docs/`，aiflow 不自动复制。
- 发现需要写项目 → 停下，先问用户授权。

---

_最后更新：2026-11-27｜v4 入口；旧 P/W/C 路线已归档。_