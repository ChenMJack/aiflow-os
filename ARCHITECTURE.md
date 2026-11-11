> 📋 层级：L1 架构｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-07

# aiflow 架构（v4.0 - 垂直 Agent 形态）

> 本文定义 aiflow 的核心架构、设计哲学与未来四个阶段的演进路线。契约细节见 `README.md`；当前进度见 `PROGRESS.md`。

---

## 1. 五层架构：从编排到认知

```
┌──────────────────────────────────────────────────────┐
│ 交互层   CC 对话 (系统提示词约束) | CLI（aiflow xxx）│
├──────────────────────────────────────────────────────┤
│ 编排层   Workflow Engine + Function Calling 约束      │
│   - 节点注册表、动态选链、Gate 审批、Token 刹车       │
├──────────────────────────────────────────────────────┤
│ 认知层   Project Cognition (RAG / Graph / Memory)    │
│   - 代码图谱 (AST)、向量检索、历史故障库 (Bug Memory)│
│   - 文档解析 (芯片手册 PDF RAG)                       │
├──────────────────────────────────────────────────────┤
│ 执行层   确定性原子能力                               │
│   - build_keil, deploy_ssh, serial, core_dump, git...│
├──────────────────────────────────────────────────────┤
│ 安全层   硬编码底线 (Deny) + Workspace 越界检查       │
└──────────────────────────────────────────────────────┘
```
**现状对照**：执行层、安全层、审计层完整；编排层刚实现，但交互层亟需驯化；认知层仅具备基础词法检索（阶段 12 将大改）。

### 1.1 统一配置与零配置化（环境自适应）
- **无感体验**：`llm.py` 自动探测环境变量或 `~/.claude/settings.json`（统一读取 cc-switch 的 Key）。
- **跨平台 Doctor**：`aiflow doctor` 静默处理 Windows 编码、PowerShell 管道、非 Git 补丁等环境差异。

### 1.2 交互层驯化（System Prompt & Functions）
- 重写 29 个工具的 `description`，明确**“触发条件、禁止事项”**。
- 提供预置 `CLAUDE.md` 模板，强制约束 CC “能调工具就绝不自己 bash grep”。

### 1.2.1 绝对无痕与绿色便携架构（v5.0 演进核心）
- **工具与资产统一**：工具源码、`.venv`、模型库（2.2GB）、各项目记忆，全部集中在工具根目录下的 `data/` 文件夹内。实现“拷贝文件夹即换电脑”。
- **产品项目纯白无瑕**：产品的代码仓库中绝对不产生任何多余文件（无 `.aiflow/`，无 `.mcp.json`，无 `CLAUDE.md`）。
- **按需分配的记忆库**：所有项目的 `profile.yaml`、历史记录、RAG 向量库统一存放在 `data/workspaces/<project_name>_<hash>/` 与 `data/rag_db/` 下。
- **全局挂载**：通过 `aiflow setup` 命令向用户的 CC 全局配置（`~/.claude.json`）注册。依靠当前工作路径（CWD）动态关联全局记忆。
- **一键拔插**：运行 `aiflow clean --purge --global-cache --yes`，可一键注销 CC 配置并删除 `data/`，彻底无痕卸载。

### 1.3 认知进化：Graph RAG 与 Memory
- **Graph RAG**：引入 Tree-sitter 提取跨文件/多线程调用关系。解决“多层关系”排查。
- **短期记忆**：长任务上下文滑动窗口压缩，防大模型断片。
- **长期记忆**：将成功的修 bug 策略抽象为 `bug_patterns.json`，遇同类报错直接复用。
- **证据矩阵（阶段 15）**：`core/evidence.py` 按症状选证据源（jlink / gdb / core_dump / journalctl / serial_tail / vision），纯规则、0 token。运行时缺口由节点内 `_gate` 承担，不新建 `detect_gaps` 节点（见 `docs/PROGRESS.md` §2.5）。

### 1.4 多模态与文档 RAG
- **手册解析**：PDF RAG，检索寄存器定义辅助判断。
- **仪器视觉**：利用视觉模型解析示波器/万用表截图，参与排错。

---

## 2. 核心工作流：简单与深度的动态调节

不要用大炮打蚊子，通过前置的“意图分类器”进行选链：
- **Fast Track（快轨）**：简单编译报错 → 直接 `build` 抓错 → 轻量 LLM 生成 1 行 Patch 修复。
- **Deep Track（深链）**：死机/多线程冲突 → 走完整 14 节点闭环（Graph RAG 检索 → 分析 → 烧写 → 物理证据/串口验证）。

### 2.1 链 1：Qt-Linux 改码调试闭环（12 节点）
`collect_evidence` → `retrieve_context` → `analyze_crash` → `locate` → `propose_fix` → `review_diff`(gate) → `apply_patch` → `build_x86` → `build_cross` → `deploy` → `verify` → `summarize`。
**循环**：编译失败回 `propose_fix`（3次）；验证失败回 `propose_fix`（2次）。

### 2.2 链 2：MCU 烧写断点调试闭环（14 节点）
`collect_evidence`(串口/RTT) → `retrieve_context` → `analyze_crash` → `collect_physical`(拍照/仪器) → `locate` → `generate_breakpoint_script` → `user_execute_script`(已支持 JLink 自动执行，失败才降级人工) → `propose_fix` → `review_diff`(gate) → `apply_patch` → `build_cross`(Keil) → `deploy`(JLink) → `verify` → `summarize`。

---

## 3. token 经济学（G5）

**aiflow 的核心优势**：将整个项目塞给 CC 可能需要 200k+ tokens。而 aiflow 的单次任务闭环控制在 20k-50k 内。

### 3.1 三层控制
- **入口控制**：无源码模块、二进制库、大文件不读。
- **检索控制**：`retrieve_context` 只返回 top 10 片段，每片段 5 行；分块送、渐进式分析。
- **预算刹车**：节点后检查 `token_used`，超 `profile.raw.token_budget` 即挂起 + gate。

### 3.2 估算参考
- 简单日志分析（2k-5k tokens）。
- Qt/MCU 完整闭环（30k-50k tokens，费用几毛到几块）。

---

## 4. 开发路线（阶段 11.5 - 15）

### 阶段 11.5：交互层驯化与零配置化（🚧 当前核心战役）
- **目标**：让 CC 听指挥，让环境配置消失。
- **任务**：重构 MCP Tool 描述；增加统一 Key 解析（读 cc-switch 配置）；完善 Windows Doctor；制定 `CLAUDE.md` 约束。
- **验收**：CC 不再乱烧 token 瞎搜，直接精准触发 aiflow。

### 阶段 12：深度认知与记忆层（Code Graph & Memory）
- **目标**：解决“多层并发架构”与“公司特定坑”。
- **任务**：接入 AST 代码依赖图谱；接入轻量向量库解决中英跨语言检索；实现短期上下文压缩与长期 Bug 库沉淀。

### 阶段 13：本地 RAG 体系与无痕架构（Knowledge & Ghost Architecture）
- **✅ 已完成：Code RAG 与无痕架构（2026-11-09）**
  1. **双轨代码检索**：以 `grep` 为主，查不到自动触发 `LanceDB + bge-m3` 语义检索（已支持中英跨语言）。
  2. **绝对无痕化**：配置数据全局搬家，废除 `.mcp.json`，实现 `aiflow setup` 一键挂载与 `clean --purge` 一键卸载。
- **✅ 已完成：Datasheet RAG（手册库）**
  已实现 `aiflow rag index-datasheet` 命令与 `rag_search_datasheet` 工具。支持解析项目内 PDF 芯片手册并存入 LanceDB，实测精准命中 HC32L110 的 ADC 配置参数。
- **⬜ 待办：多模态扩展**
  接入具备 Vision 能力的模型，解析仪器波形图/示波器截图。

### 阶段 14：全平台通用化生态
- **目标**：换公司、换项目只改 profile。
- **任务**：完善 IAR/OpenOCD adapter；建立各行业脱敏 profile 模板库。

### 阶段 15：动态调试器与多模态接入（✅ 代码完成，2026-11-11）
- **目标**：把 `gdb_attach` / `debug_jlink` 从“工具存在”推进到“工作流按症状自动触发并结构化回流分析”；`collect_physical` 支持仪器截图 / IDE 错误栈截图 / 调试器窗口截图经 DS 视觉分析。
- **任务**：`core/evidence.py` 证据矩阵规则（✅ 第一批）；`analyze_crash` 接入 + 运行时缺口 gate；`debug_jlink` 加 profile 脚本字段与 `parsed`；`vision` 加 `image_kind` 与图片准入；`physical_nodes` gate 文案补 IDE/调试器截图。
- **明确不做**：不拆多 agent（集中式编排已是当前最优，判据见 `docs/PROGRESS.md` §2.5.1-3）；不做 OpenOCD / IAR adapter（阶段 14）；不做多图视觉；视觉“数时钟/测毛刺”只给 `suggestive`，不作自动决策依据。

---

## 5. 关键数据流（防偏差）

```
用户："切换页面闪退"
  ↓
CC 调 start_workflow(intent="debug_crash")
  ↓
aiflow 选链 → detect_gaps (检查 profile 信息齐不齐) → acquire_lock (占用板子)
  ↓
collect_evidence (拉日志, 0 token) → retrieve_context (检索 10 个片段, 0 token)
  ↓
analyze_crash (调 DS, 消耗 5k token) → 检查预算 (5k < 50k)
  ↓
propose_fix (调 DS, 消耗 10k token) → 挂 review_diff gate
  ↓
[用户 accept] → apply_patch → build_cross → deploy → verify
  ↓
summarize (生成总结) → release_lock (释放板子)
```

**注记（2026-11-11）**：上方数据流中的 `detect_gaps` 在当前代码中**未实现**（`grep` 仅命中 `workflow_engine.py:110` 的 docstring，`workflow_requires()` 无调用点）。阶段 15 的运行时缺口由节点内 `_gate`（`g-runtime-context`）承担，见 `docs/PROGRESS.md` §2.5.1-2。

---

## 6. 明确不做（防过度设计）
- 不自己训练模型（依托前沿 API）。
- 不做重型可视化 GUI（用 CLI + MCP 插件）。
- 不做跨机器通信（MCP 本地 stdio 足够）。
