---
name: aiflow-usage
description: 在公司项目里使用 aiflow 的硬规则：先 brief/doctor、tool-first、无痕、证据引用、不可逆动作先确认。
---

# aiflow usage（公司项目日常）

适用：任何公司/客户项目。目标：项目目录零写入；结论有证据；危险动作先确认。

## 0. 开场固定顺序

1. `brief`（只读侦察）+ `doctor`（能力清单）。
2. 有 profile 就复用；没有就执行 `aiflow init <项目根>`（CLI，写工具侧 `data/workspaces/`），再 `brief` / `doctor`。
3. 只问工具查不到的字段，一次问清。
4. 再进入需求。

## 1. tool-first（顺序不可倒）

`brief` / `doctor` → `build` → `run` → `deploy`/flash → `serial`/`debug`/`logs` → 测试/最小命令 → 最后才自己 `rg`/读文件/搜索。

- 命令来自 profile，不猜构建系统。
- 工具失败先看 `errors` / `next_actions`，再自己查；不要把“改工程配置”当第一反应。
- 没有 adapter 也能用：brief + 原语 + CC 分析是永久回退。

## 2. 问用户 vs 自己查

- 该问：物理事实（IP/串口/探针/供电/接线/仪器读数/照片）、权限/合规、选择项（kit/config/target/service）、不可逆动作、凭据。
- 该自己查：文件、构建系统、日志位置、工具版本、端口、git status、代码检索。
- 一次列出未知项，给默认建议 + 影响。

## 3. 证据

- 结论引用 `evidence_id` / artifact / `raw_tail`。
- 证据不足就说“未验证”，不用“应该/可能”下结论。
- 用户描述与证据冲突：两边都列，标 conflict，不站队。
- 构建/烧写以 return code 为确定性判据，日志文本只是辅助。

## 4. 不可逆动作

flash / deploy / restart / 改工程文件 / 加依赖 / git push：先给选项与影响，等用户确认。
工具返回 `awaiting_input` 或 `failed`：原样展示 aiflow 结论与 diff，问下一步；不要自己猜原因。

## 5. 无痕（硬约束）

- 不写公司项目目录；不建 `.mcp.json` / `.aiflow/` / 项目 `CLAUDE.md`；不改公司项目 `.gitignore`。
- profile / DB / artifacts / case 全部在工具侧 `data/workspaces/<project>_<hash>/`。
- 不复制公司代码进 aiflow；profile/`code_root` 指向原路径；文档读原路径或用户放 `docs/`。
- 不改全局 `pip.conf` / 终端环境；不把密钥写进 profile。

## 6. 症状与工作流

- 用户说“修 bug / 排错 / 死机”：优先用 `collect`/`serial`/`debug`/`logs` 取证，CC 自己分析；需要一次性证据链时可用
  `workflow(action="start", mode="autonomous", intent="debug_crash", params={"symptom": "<原话>", "profile": "<绝对路径>"})`。
- workflow 只做确定性证据链（collect → retrieve → analyze 规则 → locate → summarize），**不调 LLM、不生成补丁、不自动烧写**；分析和修复由 CC 完成。
- 不提炼关键词、不改写成“死机/连接失败”这种短标签；把**用户原话**交给 aiflow 的关键词/证据矩阵。
- 参数名必须放在 `params` 里，写错会触发 `invalid_arguments`。

## 7. 知识顺序

`brief` → 项目知识（knowledge/references，若已有；`aiflow knowledge list/search`、`aiflow reference list/index`）→ case → 代码/符号检索 → 外部 datasheet（`aiflow rag index-datasheet --path <pdf|dir>` / `search-datasheet`；纯扫描 PDF 会返回 `ocr_required`，不要当成功）→ 网络（仅按全局 WebSearch 规定，本地能答不联网）。
- 检索报 `index_dim != model_dim`：先 `aiflow rag status <profile>`；代码索引用 `aiflow rag index`（自动重建），datasheet 用 `rag index-datasheet --path ...` 重建。

## 8. 反模式

- 一上来 `grep` 全仓、读整个仓库。
- 凭文件名猜构建系统。
- 工具失败就改工程配置。
- 只给结论不贴证据。
- 在项目目录留下任何文件。

## 参考

- `docs/PLAYBOOK_NEW_COMPANY.md` §2.1
- `docs/EVIDENCE_AND_RAG.md`