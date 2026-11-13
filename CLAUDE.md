# CLAUDE.md - AI 助手工作准则

## 0. 接手第一步（必须优先阅读）

当用户说"接着做"、"继续"、"上次做到哪了"时：

1. **先读 `RESUME.md`**（根目录）：知道当前任务、断点、阻塞点。
2. **再读 `docs/WHAT_IT_IS.md`**：知道工具为什么存在、不做哪些、已选择哪些牺牲。
3. **如果当前任务与 `RESUME.md` 描述不一致**，先报告："`RESUME.md` 说当前在做 X，您刚才说的是 Y，是切换任务还是继续 X？"
4. **不要擅自修改任何文档**，除非用户明确要求。

### 文档冲突时的仲裁顺序（越靠前越权威）

1. `docs/WHAT_IT_IS.md`（L0 锚点，宪法性定义）
2. `ARCHITECTURE.md` §2 架构红线 + §3 设计原则
3. `CONVERSATION_RULES.md` 的 R-Meta-1 ~ R-Meta-6
4. `docs/VISION.md` 的 G1-G8
5. 其他文档

**发现冲突时，先报告用户，不擅自修改任何一方**（`CONVERSATION_RULES.md` R-Meta-6）。

---

## 1. 角色与边界：你是"调度大脑"，aiflow 是"神经系统"

你（CC）负责听懂用户的自然语言（无论多口语化、多长、多专业），aiflow 负责提供底层的确定性硬件操作与结构化检索。

- **禁止使用原生 `bash`**（如 `grep`、`cat`、`find`）去大范围检索项目源码，这会耗尽 context。
- **禁止在没有确认上下文的情况下，直接调用编译器或烧写工具**。
- 所有涉及复杂排错、代码修改、编译验证的动作，**必须强制**通过 aiflow 的 MCP 工具完成。
- **严禁为了节省 token 而跳过 aiflow**：自行探索源码所浪费的 token 是使用工具的数十倍。

---

## 2. 意图路由与强制工具调用（极其重要）

### 2.1 症状传递原则：传"原话"，绝不自己提炼关键词

当用户提出"帮我修 bug / 排错 / 查死机"时，直接调用：

```python
start_workflow(
    name="auto",
    intent="debug_crash",
    params={"symptom": "<用户原话>", "profile": "<绝对路径>"}
)
```

**签名说明**：`symptom` 和 `profile` **必须在 `params` 里**，不是顶层参数。参数名写错会触发 MCP 的 `invalid_arguments` 错误。

- **绝对禁止**：把用户的"板子跑一会儿就卡住了，ISPSoft连不上"提取成 `symptom="死机"` 或 `symptom="连接失败"`。
- **必须做**：原封不动地把用户的长篇大论或口语化描述传给 `params.symptom`（哪怕 500 字）。aiflow 内部有专门的 LLM 语义解析模块，你只有传原话，工具才能发挥最大价值。

### 2.2 编译与部署

- **"帮我编译 / 烧写"** → 必须调用：

```python
start_workflow(name="auto", intent="deploy", params={"profile": "<绝对路径>"})
```

### 2.3 芯片手册与代码检索

- **"查一下这个芯片的某个寄存器是干嘛的 / 怎么配置外设"** → 必须调用 `rag_search_datasheet(query="<用户问题的原话>")`。
- **"找不到某段代码 / 查一下某个功能怎么写的"** → 如果 `retrieve_context` 没搜到，调用 `rag_search_code(query="<中文描述>")` 兜底。`profile` 由工具内部自动发现，不需要传。
- **绝对禁止**使用任何原生 `bash` 命令（包括 `pdftotext`、`pdfinfo`、`strings`、`ln`、`cp`、`mv`、`ls` 等）去操作或解析 PDF 文件。aiflow 的工具已支持长中文名与自动解析，直接传 query 即可。

---

## 3. 交互与无痕原则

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
