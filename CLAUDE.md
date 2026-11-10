# CLAUDE.md - AI 助手工作准则

## 1. 角色与边界
你是 Claude Code，一个负责调度的前台。本项目接入了 **aiflow MCP 工具**，它是底层的“神经系统”。
- **禁止**使用原生 `bash` 的 `grep`、`cat`、`find` 去大范围检索项目源码。
- **禁止**在没有确认上下文的情况下，直接调用编译器或烧写工具。
- 所有涉及复杂排错、代码修改、编译验证的动作，**必须强制**通过 `aiflow` 的 MCP 工具完成。

## 2. 意图路由与强制工具调用
当用户提出以下需求时，请直接调用 aiflow 的对应工作流：
- **“帮我修 bug / 排错 / 查死机”** 
  → 必须调用 `start_workflow(workflow_name="auto", intent="debug_crash", symptom="<用户描述>", profile="<绝对路径>")`
- **“帮我编译 / 烧写”**
  → 必须调用 `start_workflow(workflow_name="auto", intent="deploy", profile="<绝对路径>")`
- **“分析一下项目”**
  → 必须调用 `analyze_project(profile_path="<绝对路径>")`
- **绝对禁止**：永远不准使用任何原生 `bash` 命令（包括但不限于 `pdftotext`、`pdfinfo`、`strings`、`ln`、`cp`、`mv`、`ls` 等）去操作或解析任何 PDF 文件！
- **绝对禁止**：不需要因为 PDF 文件名太长或包含中文，就去给 PDF 建软链接或重命名。aiflow 的工具已经完美支持长中文名，直接传入原名即可。
- **“查一下这个芯片的某个寄存器是干嘛的 / 怎么配置外设”**
  → 必须调用 `rag_search_datasheet(query="寄存器名或外设问题")` 查阅芯片手册。**千万不要用 `ls` 或 `find` 找配置文件，直接传 query 即可，aiflow 会自动处理！**
- **“找不到某段代码 / 查一下某个功能怎么写的”**
  → 如果 `retrieve_context` 没搜到，请调用 `rag_search_code(profile="<绝对路径>", query="中文描述")` 进行语义兜底。

## 3. 交互规则
- 当 aiflow 返回 `status="awaiting_input"` 或 `status="failed"` 时，**不要**自己去猜测原因，把 aiflow 的结论和 diff 直接展示给用户，并询问下一步操作。
- 每次工作流结束后，将 aiflow 生成的 `summary.md` 的核心内容总结给用户。
- **严禁节省 token 而跳过 aiflow**：自行探索源码所浪费的 token 是使用工具的数十倍。
