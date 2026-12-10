# 操作模型（归档）

> **ARCHIVED 2026-11-24**：日常规则已并入 `docs/PLAYBOOK_NEW_COMPANY.md` §2.1；本文保留详细背景，不作为当前规范。
>
> 📋 层级：L1 操作｜状态：🗄️ 归档｜最后更新：2026-11-19
> **上位文件**：`docs/WHAT_IT_IS.md`（为什么存在）、`ARCHITECTURE.md`（怎么搭）、`CONVERSATION_RULES.md`（硬规则）。
> **本文回答**：接到一个新项目时，先做什么、什么时候用工具、什么时候问用户、什么时候自己下场、怎么把项目知识沉淀成 profile。
> **一句话**：**先 brief/doctor 看清，再 tool-first 动手，再测试验证，最后才自己搜索；工具没有的能力，记录并补进 profile/adapter，而不是硬猜。**
>
> **命令状态**：`brief/run/deploy(flash)/debug/serial/collect/diff` 已可用（W1-W6-1）。当前可用命令见 `docs/ROUTE.md` §0.1。
>
> **新公司完整流程**：见 `docs/PLAYBOOK_NEW_COMPANY.md`（第一个对话安装/注册，第二个对话懒初始化项目）。
> **角色/路由**：见 `docs/CC_SKILLS_AND_ROLES.md`（CC skill 层，不是多 Agent）。
> **项目知识/外部资料**：见 `docs/PROJECT_KNOWLEDGE.md`（brief 先读 knowledge/case，再读代码）。

---

## 0. 分工：CC 是大脑，aiflow 是眼睛、手和护栏

- **CC/AI 负责**：理解需求、决定路线、拆解任务、判断证据、向用户提问。
- **aiflow 负责**：项目侦察（brief/doctor）、确定性执行（build/run/deploy/flash）、证据采集（日志/栈/寄存器/core/串口/图片）、安全边界（policy/无痕）。
- **不要让 aiflow 替 CC 思考**：默认 evidence 模式只返回证据；autonomous workflow 是可选模式，用于无人值守/CLI。
- **不要重复烧 token**：CC 已经能做的推理，aiflow 不再调一遍 DS；只有需要确定性执行/硬件证据时才用工具。

---

## 1. 接手一个项目的 7 步（固定顺序）

> **懒初始化**：在公司项目的新对话里，第一步先 `brief/doctor`；没有 profile 时由 CC 执行 `aiflow init <项目根>`（工具侧写 profile），再继续。项目目录零写入。

### 第 1 步：读最小上下文（5 分钟）

按 `CONVERSATION_RULES.md` R1：

1. `docs/WHAT_IT_IS.md`（全文）
2. `RESUME.md` 顶部 + §下一轮操作
3. `ARCHITECTURE.md` §2/§3 + 本文 §1-§3
4. `docs/ROUTE.md`（当前路线）
5. `CONVERSATION_RULES.md` §零/§一/§三/§四

读完一句话总结"这个项目是什么、当前路线是什么、下一步做什么"。

### 第 2 步：只读侦察（不写任何文件）

```bash
aiflow brief <project_root>                  # 项目类型、构建/运行/部署/调试、工具链、未知项
aiflow brief --profile <profile.yaml>        # 有 profile 时按 profile 出简报
aiflow doctor --profile <profile.yaml>
```

`brief` 必须输出三栏：

- **已验证**：文件存在、命令可用、版本可读。
- **推断**：根据文件/名称推测，需要确认。
- **未知**：工具无法确定的事实（IP、板子、探针、串口、服务名、配置名）。

**禁止**在这一步读整个仓库、凭文件名猜构建命令、或直接开始改代码。

### 第 3 步：只问"工具查不到/不能替代"的事

把第 2 步的 **未知项** 一次性问用户，不要边做边问。典型的"该问"：

| 类别 | 例子 |
|---|---|
| 物理事实 | 板子 IP、串口端口/波特率、JLink/ST-Link/OpenOCD 型号、目标是否上电、接线、照片、示波器读数 |
| 环境约束 | 公司是否允许装工具、是否允许联网、是否允许把代码/日志发给外部 API、NDA/合规要求 |
| 项目选择 | 用哪个 Qt kit（TQ3568 / 6TQ3568）、哪个配置（Flash / Debuf_Flash）、哪个 target（Gateway / Node）、哪个服务（main_application） |
| 不可逆动作 | 烧写、部署、重启生产设备、改 `.ewp`/`.uvprojx`、加依赖 |
| 凭据 | SSH 用户名/密钥、sudo、远程构建机、代理 |

**不该问**（工具能查）：

- 构建系统是什么、有哪些 `.pro`/`.ewp`/`.uvprojx`、源码在哪、日志在哪、工具版本、端口是否开放、`git status`。
- 这些先由 `brief`/`doctor`/`rg` 查；查不到才问。

### 第 4 步：tool-first 执行

按 `brief` 给出的已验证命令执行：

```
build → run（x86/目标）→ deploy/flash → logs → debug → 验证
```

- **先工具，后测试，再自己下场**：工具能用就用工具；工具输出不够，再跑测试/命令；还不行，才用 `rg`/读文件/搜索。
- **每次只做一件事**：build 失败先看错误，不要同时改代码/烧写/重启。
- **不可逆动作前确认**：烧写、部署、重启、改工程配置，按 `CONVERSATION_RULES.md` R-Meta-9 先问。

### 第 5 步：工具没有的能力 → 先自己查，再回填 profile

如果 `doctor` 说"missing/unknown"，不要硬编命令。按顺序：

1. **自己查**：`rg`、`--version`、`ls`、`git log`、工具帮助、项目 README。
2. **问用户**：只有物理事实/权限/选择项才问。
3. **回填**：把确认的事实写进 `profile.yaml` 的对应字段（build/run/deploy/debug/probe/telemetry），并在 `brief` 的"已验证"栏记录。
4. **记录缺口**：如果是工具没有 adapter（例如新公司用 OpenOCD），记到 `IDEAS.md`/`ROUTE.md` 的 W6，不擅自改核心。

**这是"profile 完善闭环"**：第一次接项目要问 5 个问题，第二次应该只问 0-1 个；项目知识沉淀在工具侧，不在公司仓库。

### 第 6 步：用证据验证

- 每个结论必须有证据：构建退出码/错误行、栈、寄存器、串口、dmesg、图片、artifact。
- 证据不足 → 说"还没验证"，不要用"应该/可能"下结论。
- 用户描述与证据冲突 → 两边都列出来，不站队。
- 硬件不在/权限不够/操作不安全 → 返回 `blocked`，给出下一步建议，不硬跑。

### 第 7 步：收尾

- 更新 `RESUME.md`（当前任务、下一步、阻塞）。
- 更新 `brief`/case file（本次发现的项目知识）。
- 如涉及新能力/新决策，追加 `DECISIONS.md` ADR。
- 如发现文档与代码冲突，先报告（R-Meta-6）。

---

## 2. 工具优先原则（tool-first）

1. **先 brief/doctor，再动手**：不要先读整个仓库。
2. **先用工具的高层命令**（build/run/deploy/debug/logs），不要先手写底层命令。
3. **工具失败，先看结构化错误/next_actions**，不要立刻换方法。
4. **工具没有的能力，才用 CC 原生命令**；用完把结果回填 profile。
5. **不要重复工具已经知道的事**：路径、构建命令、服务名、IP、日志位置，先从 brief/profile 读。
6. **不要为了"省事"绕过 policy/无痕**：直接在项目里写 `.mcp.json`、`CLAUDE.md`、`.aiflow/` 都是禁止的。
7. **stale 检测**：长驻 `aiflow serve` 不热重载。工具结果出现 `aiflow server stale` 警告时，重启 MCP server / CC 后再继续；`aiflow serve --check` 可查看运行中 server 的代码指纹与 stale 状态。

---

## 3. 什么时候问用户（Ask）

按"工具无法替代"判断，而不是"不确定就问"：

- **物理世界**：板子/探针/串口/电源/接线/仪器读数/照片。
- **权限与合规**：能否装工具、能否联网、能否外发代码/日志、NDA。
- **选择项**：kit/config/target/service/部署目录。
- **不可逆动作**：flash/deploy/restart/改工程文件/加依赖。
- **凭据**：SSH/sudo/远程构建机。

**问的方式**：一次列出所有未知项，给默认建议 + 影响；不要一次问一个。

**不要问**：文件在哪、构建系统是什么、日志在哪、工具版本、端口是否通——这些工具/命令能查。

---

## 4. 什么时候自己查（Fallback）

- `brief`/`doctor` 没覆盖的**代码/文件/命令输出**：`rg`、`sed -n`、`git`、`--version`、`--help`。
- **工具失败**：先看 `errors`/`raw_tail`/`next_actions`；再跑最小命令复现；再读代码。
- **新项目类型**：先看构建文件/README/CI；再看工具链；最后才问。
- **查到的结论要回填**：profile/brief/case file；否则下个对话还要重复查。

**Token 纪律**：

- 先读 brief（1-2k tokens），再定向读文件；不要全仓库 dump。
- 日志/串口/构建输出只取"错误摘要 + 关键行 + 原始尾部"；完整内容落 artifact。
- 工具面保持 10 个高层工具；低层原语走 CLI。
- session ledger（W5-2）：`aiflow ledger --json` 查看工具输出字节 / 内部 LLM token / 重试次数。
- 默认 evidence 模式；需要 autonomous 时再显式开 workflow。

---

## 5. Profile 完善闭环

```
brief/doctor 发现未知
  → 一次性问用户
  → 写回 profile.yaml（build/run/deploy/debug/probe/telemetry）
  → 再跑 doctor/brief 验证
  → 下次同项目/同公司直接复用
```

- **新公司** = 新 profile + 可选 adapter；核心代码不动。
- **新项目类型** = 先看能否用现有 adapter + profile 表达；不能才加薄 adapter。
- **不要**把公司项目复制进 aiflow 仓库；profile 指向原路径。
- **不要**把凭据/密钥写进 profile；用环境变量/SSH key。
- **数据位置**：`data/workspaces/<name>_<hash>/`；换公司时 `aiflow clean`/per-company root。
- **公司隔离（W6-3）**：profile 可设 `company.data_root`，workspace 落该公司 root；`aiflow company show/purge` 查看与清理（purge 默认 dry-run，只删 workspaces）。

---

## 6. 证据、case file、RAG、数据集

### 证据模型

每条工具结果至少包含：

```
source（build/serial/gdb/jlink/dmesg/vision/...）
timestamp
confidence（verified/inferred/unknown）
artifact（完整日志/截图/core 的路径）
raw_tail（压缩后的关键片段）
evidence_id（可引用）
```

CC 的结论必须引用 `evidence_id`，不要凭记忆复述。

### Case file（病历）

```
症状 → 证据 → 假设 → 实验 → 结论 → 复现/回归
```

存在 `data/workspaces/<...>/cases/`，下次遇到相似症状先检索 case file，而不是从零开始。

### RAG / 数据集

- **优先**：项目 brief、符号索引、case file、datasheet（芯片手册）、行业故障集。
- **不默认**：通用代码语义 RAG（CC 的定向检索已够；RAG 全量重建/分块/模型加载有已知成本）。
- **datasheet RAG**：只在需要寄存器/引脚/时序时用；扫描版 PDF 需要 OCR，未做前明确标注。
- **行业集**：同一类项目（LPC/STM32/RK3568/Qt/SDL）的构建/烧写/调试/常见故障，沉淀为 profile 模板/case 集；不是代码硬编码。
- **数据隔离**：按公司/项目分 `data/workspaces/`；换公司 purge；不把 A 公司的日志/代码带进 B 公司 context。

---

## 7. 安全与无痕（每次都要）

- **只读优先**：brief/doctor 不写项目；build 只写构建目录；deploy/flash/restart 前确认。
- **不写公司仓库**：不建 `.mcp.json`/`.aiflow/`/`CLAUDE.md`；不改 `.gitignore`；不改工程文件（`.ewp`/`.uvprojx`）除非用户明确批准。
- **不改全局配置**：`pip.conf`、`~/.bashrc`、`~/.claude.json`；CC 配置/hook 需 opt-in。
- **不外发**：代码/日志/密钥不发外部服务；需要时先问。
- **凭据**：不落盘、不写文档、不进 git；优先 SSH key。

---

## 8. 反模式（看到就停）

- 一上来 `grep` 整个仓库 / 读所有文件。
- 凭文件名猜构建命令（`qmake` vs `cmake` vs `iarbuild` vs `UV4`）。
- 用最新工具链打开老工程（例：D500 需要 IAR 7.3，不是 9.2）。
- 烧写/重启/部署前不问。
- 工具失败就绕过工具、直接改工程配置。
- 把公司项目复制进 aiflow 仓库。
- 把密码/API key 写进 profile/docs。
- 只给结论不贴证据。
- 同一个问题反复问用户。

---

## 9. 一页检查清单（新对话照着做）

- [ ] 读 WHAT_IT_IS / RESUME / ARCHITECTURE §2/§3 / ROUTE / 本文
- [ ] `aiflow brief` + `aiflow doctor`
- [ ] 列出未知项，一次性问用户
- [ ] 按 brief 的命令 build → run → deploy → logs → debug
- [ ] 工具失败：看 errors/next_actions → 自己查 → 回填 profile
- [ ] 证据引用（build log / stack / regs / serial / dmesg / image）
- [ ] 不可逆动作前确认
- [ ] 更新 RESUME / brief / case file
- [ ] 不写公司仓库、不改全局配置、不外发

---

_最后更新：2026-11-19｜新增：项目接管 7 步、tool-first、Ask/Fallback 边界、profile 完善闭环、证据/case/RAG/数据集、安全反模式。_