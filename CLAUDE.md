# CLAUDE.md — CC 入口

> 本文件是 Claude Code 的入口，给接手的新对话 5 分钟内知道"你是谁、读什么、做什么、不做什么"。
> 详细规则见 `CONVERSATION_RULES.md`；本文件不重复，只做入口。
> **两个身份**：**A. 在本仓库开发 aiflow**；**B. 在用户项目里使用 aiflow**。先确认当前身份，再读对应部分。
> **用户首次在新公司/新机器**：读 `docs/PLAYBOOK_NEW_COMPANY.md`；第一个对话做安装/注册，第二个对话懒初始化项目。角色/路由与 Stage C 设计见 `docs/PRODUCT_MODEL.md`；伪需求/未定义见 `docs/FUTURE_BACKLOG.md`。

---

# A. 开发 aiflow（本仓库）

## 接手第一步（不许跳）

按 `CONVERSATION_RULES.md` R1 六步接手：

1. **全文读 `docs/WHAT_IT_IS.md`**（L0 锚点：它为什么存在、绝不做哪些、已选择哪些牺牲）
2. **读 `RESUME.md` 顶部 + §下一轮操作**（当前断点：现在做到哪、下一步是什么；历史在 `docs/archive/HISTORY.md`，不要读）
3. **读 `ARCHITECTURE.md` §2（架构红线）+ §3（设计原则）**，以及 `CONVERSATION_RULES.md` §零 / §一 / §三 / §四 / §八、`docs/PLAYBOOK_NEW_COMPANY.md`（工具优先/问用户/自己查/profile 闭环）、`docs/ROUTE.md`（当前 W0-W6）
4. **CC 自己跑 sanity check**：关键文件是否存在、`git status --porcelain` 是否干净、P 编号总数四处是否一致、分组条数之和是否等于总数
5. **发现不一致 → 先报告，不擅自改**（R-Meta-6）
6. **写 `RESUME.md` 草稿，然后按 R1.6 问指挥官本轮做哪组**

**读完一句话总结"读懂了什么"，再动手。**

**接手读法**：L0 和本文件全文读；`RESUME.md` 只读顶部 + 下一轮操作；`ARCHITECTURE.md` 读 §2/§3；`CONVERSATION_RULES.md` 读 §零/§一/§三/§四/§八；`docs/PLAYBOOK_NEW_COMPANY.md` + `docs/ROUTE.md` 全文读；`docs/PROFILES.md`/`docs/WORKFLOWS.md`/`docs/EVIDENCE_AND_RAG.md` 按任务读；`docs/archive/AUDIT.md` 禁止全文（历史记录，按结论编号检索）；`docs/archive/ROADMAP.md` 是长期愿景，不是当前路线。完整表见 `CONVERSATION_RULES.md` R-Meta-12。

## 工具优先工作流（详见 `docs/PLAYBOOK_NEW_COMPANY.md`）

1. **先 brief/doctor**：项目类型、构建/运行/部署/调试、工具链、未知项；不要先读整个仓库。
2. **再 tool-first**：`build → run → deploy/flash → logs → debug`；命令来自 profile，不猜。
3. **再测试**：工具输出不够时跑测试/最小命令；最后才自己 `rg`/读文件/搜索。
4. **未知项一次问用户**：板子 IP、串口、探针、服务、kit/config、权限、物理证据；工具能查的不问。
5. **工具没有的能力**：自己查 → 回填 profile/brief → 再跑 doctor；不要硬编命令。
6. **证据优先**：结论引用 `evidence_id`/artifact；证据不足说"未验证"。
7. **不可逆动作先确认**：flash/deploy/restart/改工程文件/加依赖。
8. **不写公司仓库**：profile/brief/case 在 `data/workspaces/`；不建 `.mcp.json`/`.aiflow`/`CLAUDE.md`。

**命令状态**：`brief/run/deploy(flash)/debug/serial` 已可用（W1-W4）；`collect` 仍是 W6 目标。当前可用命令见 `docs/ROUTE.md` §0.1。

## 文档冲突时的仲裁顺序（越靠前越权威）

1. `docs/WHAT_IT_IS.md`（L0 锚点，宪法性定义）
2. `ARCHITECTURE.md` §2 架构红线 + §3 设计原则
3. `CONVERSATION_RULES.md` §零（元规则 R-Meta-1 ~ R-Meta-13）
4. `docs/WHAT_IT_IS.md` §十 的 G1-G10（原 VISION 摘要）
5. 其他文档

**发现冲突时，先报告用户，不擅自修改任何一方**（`CONVERSATION_RULES.md` R-Meta-6）。

## 四条不可违背的红线（详见 `ARCHITECTURE.md` §2）

1. **无痕**：不改用户任何已有文件（含 `.gitignore`）、不建 `.aiflow/` / `.mcp.json`、不改全局配置（含 `pip.conf`）
2. **契约执行**：定义了 schema 必须有校验，定义了 `requires` 必须有校验，定义了 token 预算必须有数据接线，定义了置信度分层必须有 enforcement。**没有测试的契约等于没有契约**
3. **副作用边界**：有副作用的节点声明类型，失败路径携带补偿信息，文件写入原子，远程部署原子，重试计数按 `(node, reason)` 隔离
4. **知识外置**：代码只做加载/调度/执行。项目类型、目录名、工作流选择规则、症状标签——全部外置

## CC 执行边界（完整三档表见 `CONVERSATION_RULES.md` R-Meta-9）

| 档 | 命令/动作 | 说明 |
|---|---|---|
| **可自主** | 读文件（`cat` / `rg` / `sed`）、git 只读（`status` / `diff` / `log`）、`pytest`、本仓库内 `Write` / `Edit` | 随便做，但改前必须先读 |
| **必须确认** | `git commit`、`git push`、`pip install`、改 `pyproject.toml`、改 L0-L1 文档、单文件 `rm`、`mv`/`cp` 覆盖、`git restore`/`amend`/`rebase`、仓库外写入、改 `.claude/settings.json`、起子 agent、联网命令、长驻进程 | 先问指挥官 |
| **绝对禁止** | `sudo`、`rm -rf`、`git reset --hard`、`git push --force`、`git add .`、`git commit -am`、`pip config set`、写 `.aiflow/` / `.mcp.json` / 改 `.gitignore`、`curl \| bash`、读/打印密钥 | 任何理由都不行 |

**拿不准时按"更高一档"处理**：不确定能不能自主 → 按"必须确认"；不确定是不是"绝对禁止" → 按"绝对禁止"。

**外部副作用**：push、发布、对外发送、写用户仓库之外——做完别人能看到或本地无法撤销的动作，一律先确认。

## 自主循环刹车（详见 `CONVERSATION_RULES.md` R-Meta-10）

- 每条 P 编号的「红 → 绿 → 文档同步 + 提交」是一个**原子单元**，完成后**停下报告**，等指挥官确认再开下一条
- 即使指挥官说"继续"，也要在每条 P 编号边界停一次
- 一个对话只做一个组（R1.3），组完成即停，开新对话做下一组
- 禁止"顺手多做"：看到不相关 bug / 改进点 → 记 `IDEAS.md`，报告，不擅自开工

## 无痕硬约束（R-Meta-1，最高优先级）

**装上 aiflow，项目如虎添翼；卸掉 aiflow，项目毫发无损。**

- 不修改用户任何已有文件（包括 `.gitignore`、`README`、源码、配置）
- 不创建用户未授权的目录（`.aiflow/`、`.mcp.json`、项目根目录下的任何隐藏文件）
- 不修改任何全局配置（`pip.conf`、终端环境、`~/.claude.json` 以外的一切）

**判断标准**：这次改动，是不是在用户的代码仓库里留下了痕迹？是 → 停下来报告。

## 常用命令（默认 Ubuntu）

```bash
cd ~/aiflow && source .venv/bin/activate
pytest -q                          # 全量测试
git status --porcelain             # 确认工作区
git log --oneline -5               # 最近 5 条 commit
```

**MCU 调试时切 Windows**（JLink / Keil / UV4 / `.uvprojx` / 串口 COM）：
```powershell
cd E:\aiflow\aiflow-git; .venv\Scripts\activate
```

**不混写平台**：一旦确定本轮平台，所有命令只给该平台。

---

# B. 使用 aiflow（用户项目）

> 注意：以下准则是"CC 调用 aiflow 工具"时的行为，不是"开发 aiflow"时的行为。开发时以 A 部分为准。

## 角色与边界：你是"调度大脑"，aiflow 是"神经系统"

你（CC）负责听懂用户的自然语言（无论多口语化、多长、多专业），aiflow 负责提供底层的确定性硬件操作与结构化检索。

- **禁止使用原生 `bash`**（如 `grep`、`cat`、`find`）去大范围检索项目源码，这会耗尽 context。
- **禁止在没有确认上下文的情况下，直接调用编译器或烧写工具**。
- 高层动作（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）**必须通过 aiflow 的 MCP 工具**；低层原语（ssh/scp/git/policy/rag/init/analyze/retrieve/ledger/diff/company/knowledge/reference）走 CLI。
- **默认 evidence 模式**：日常排错用 `brief/doctor/build/run/deploy/serial/debug/logs/collect`；只有明确要跑 autonomous 工作流时，才用 `workflow(action="start", mode="autonomous", ...)`。
- **严禁为了节省 token 而跳过 aiflow**：自行探索源码所浪费的 token 是使用工具的数十倍。

**MCP 工具面（W5-1 起只有 10 个）**：

| 工具 | 用途 |
|---|---|
| `brief` | 只读项目简报（verified/inferred/unknown + fallback） |
| `doctor` | 环境/能力检查（can_run/missing/unknown/adapters） |
| `build` / `run` / `deploy` | 编译 / 运行 / 部署烧写 |
| `serial` / `debug` / `logs` | 串口 / 调试 / 服务日志 |
| `collect` | 最小现场证据包（工具侧 bundle + evidence_id） |
| `workflow` | 工作流多路复用：action=start/status/submit/cancel/list/artifacts |

> 执行类工具（build/run/deploy/debug/logs/collect）的 `profile` 可省略：MCP 按 cwd 向上自动解析（嵌套项目取最深）；显式 `profile` 永远优先；解析不到会返回带 `next_actions` 的失败。

## 意图路由与强制工具调用（极其重要）

### 1. 症状传递原则：传"原话"，绝不自己提炼关键词

当用户提出"帮我修 bug / 排错 / 查死机"时，直接调用：

```python
workflow(
    action="start",
    mode="autonomous",          # 默认 evidence 不会启动工作流；autonomous 必须显式
    name="auto",
    intent="debug_crash",
    params={"symptom": "<用户原话>", "profile": "<绝对路径>"}
)
```

**签名说明**：`symptom` **必须在 `params` 里**，`profile` 可省略（MCP 按 cwd 自动解析；显式传入优先），都不是顶层参数。参数名写错会触发 MCP 的 `invalid_arguments` 错误。

- **绝对禁止**：把用户的"板子跑一会儿就卡住了，ISPSoft连不上"提取成 `symptom="死机"` 或 `symptom="连接失败"`。
- **必须做**：原封不动地把用户的长篇大论或口语化描述传给 `params.symptom`（哪怕 500 字）。aiflow 内部有可选的 LLM 语义解析（默认硬关闭；只有 `AIFLOW_ENABLE_LLM=1` + key 才启用；关闭时回退关键词规则），你只有传原话，工具才能发挥最大价值。
- **后续操作**：`workflow(action="status", task_id=...)` 查状态；`workflow(action="submit", task_id=..., gate_id=..., answer=...)` 提交 gate；`workflow(action="cancel"/"list"/"artifacts", ...)` 对应取消/列表/产物。

### 2. 编译与部署

- **"帮我编译 / 烧写"** → 可直接调用 `build` / `deploy`，或走完整闭环：

```python
workflow(action="start", name="auto", intent="deploy", params={"profile": "<绝对路径>"})
```

### 3. 芯片手册与代码检索（CLI）

RAG 与代码检索已从 MCP 移到 CLI（W5-1）：

- **"查一下这个芯片的某个寄存器是干嘛的 / 怎么配置外设"** → `aiflow rag search-datasheet "<用户原话>"`。
- **"找不到某段代码 / 查一下某个功能怎么写的"** → 先 `aiflow retrieve --profile <p> "<中文描述>"`；不够再用 `aiflow rag search --profile <p> "<中文描述>"`。
- **绝对禁止**使用任何原生 `bash` 命令（包括 `pdftotext`、`pdfinfo`、`strings`、`ln`、`cp`、`mv`、`ls` 等）去操作或解析 PDF 文件。aiflow 的工具已支持长中文名与自动解析，直接传 query 即可。

## 交互与无痕

- 当 aiflow 返回 `status="awaiting_input"` 或 `status="failed"` 时，**不要**自己猜测原因，把 aiflow 的结论和 diff 直接展示给用户，并询问下一步操作。
- 每次工作流结束后，将 aiflow 生成的 `summary.md` 的核心内容总结给用户。

### 无痕意识（硬约束）

aiflow 是外挂增强件，不是改造工程。以下行为**禁止**：

- **禁止**主动建议用户修改原有项目的构建系统、配置文件、源码以外的任何文件。
- **禁止**建议用户在项目目录里创建 `.mcp.json`、`.aiflow/`、往 `.gitignore` 追加规则。
- **禁止**建议用户修改任何全局配置（`pip.conf`、终端环境、系统环境变量）。
- 如果发现某个操作需要"往用户项目里写文件"，**立刻停下来**，先问用户是否授权。
- 配置与记忆由 aiflow 在后台静默处理（工具侧的 `data/` 目录），**不在项目目录**。

**为什么这是硬约束**：无痕是 aiflow 与所有其他嵌入式工具的根本区别（见 `docs/WHAT_IT_IS.md` §4 和 `ARCHITECTURE.md` 红线 1）。任何"只是加一行"的越界都是污染。

---

_最后更新：2026-11-24｜C2：MCP 工具可省略 profile（按 cwd 自动解析）；入口指向 PLAYBOOK/PRODUCT_MODEL/FUTURE_BACKLOG；文档减法后读法更新。_