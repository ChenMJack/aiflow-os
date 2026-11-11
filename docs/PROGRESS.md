> 📋 层级：L3 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-11

# aiflow 开发进度（跨对话交接）

> **本文件用途**：记录“现在做到哪、还缺什么”。架构、目标、路线见 `ARCHITECTURE.md`。使用和契约见 `README.md`。
> **最后更新**：2026-11-11，阶段 13 已完成（Code RAG、离线模型容错、绝对无痕架构、双轨检索兜底、Datasheet RAG）；阶段 15（动态调试器与多模态接入）代码完成（证据矩阵 / 调试器增强 / 多模态接入）（`core/evidence.py` + 10 单测）。测试 714 passed（以 pytest 输出为准）。

---

## 0. 当前状态速览

### 阶段完成度

| 阶段 | 内容 | 状态 | 关键 commit |
|---|---|---|---|
| 0~8 | 基础工具、配置、Git、MCU 核心 adapter | ✅ | 略 |
| 9~10 | 编排层 + 认知层骨架、Qt-Linux 闭环 | ✅ 端到端真机验证成功 | `24fbb3b`…`532dfdd` |
| **11** | **MCU 闭环 + 认知增强（含 Windows 适配）** | ✅ 底层 CLI 全链路真机跑通 | `be2f92d`…`f073d7d` |
| **11.5**| **交互层驯化与零配置** | ✅ 代码已落地，Windows 侧真机验证通过 | `4bee2bc` / `d08a666` / `75418e1` |
| **13** | **本地 RAG 与无痕架构** | ✅ 已完成 Code RAG、Datasheet RAG 与无痕重构 | `20f2d41` |
| 14 | 全平台通用化生态 | ⬜ 未开始 | — |
| **15** | **动态调试器融入工作流 + 多模态视觉初步接入** | ✅ 代码完成（文档收尾中） | `537a4de`…`23ec5e5` |

### 关键数字
- **测试**：714 passed（以 `pytest` 输出为准）
- **MCP 工具**：33 个（以 `aiflow serve --check` 为准，单一事实源）
- **CLI 子命令**：23 个顶层

### 阶段 11（已完成）核心战绩
1. **打破了 Windows 环境的“假死”**：原来不是 DSE 拦截，而是缺包、乱码、时序错误。
2. **补齐跨平台兼容层**：
   - `core/textio.py`：解决 GBK 源码乱码。
   - `core/text_patch.py`：**彻底摆脱对 Git 的依赖**，纯 Python 实现 diff 替换，兼容传统工程。
   - 修复了 Windows 跨盘符导致的相对路径找不到补丁文件的 bug。
3. **实机闭环证明**：用 CC 的 CLI 模式在 Windows 上打通了 HC32L110 的“分析→修改→Keil编译→JLink烧写”全链路，消耗仅 3000 token。
4. **暴露出最大痛点**：直接让 CC 对话时，CC 疯狂使用原生 `grep` 查代码和联网搜索，**拒绝使用 aiflow 工具**，导致 token 严重浪费且结果不可控。这就是阶段 11.5 要解决的问题。

---

## 1. 环境状态（这台机器）

| 项 | 值 |
|---|---|
| 主开发环境 | Ubuntu 22.04（Python 3.10） |
| 目标板 | RK3568（IP: 192.168.31.172），HC32L110（通过 JLink 连 Windows） |
| Windows 侧 | `E:\aiflow\aiflow-git`（Python 3.12），已配好 Git 拉取与 CC 环境 |
| 环境避坑 | 详见 `docs/env-and-testing.md`（乱码修复、Git SSH、非 Git 补丁等） |

---

## 2. 已完成战役：阶段 11.5（交互层驯化）

**目标**：让 CC 听话，不再乱烧 token 瞎搜，精准调用 aiflow。

| 任务 | 说明 | 状态 |
|---|---|---|
| **1. `CLAUDE.md` 强约束** | 已提供模板 | ✅ 已完成 |
| **2. 工具描述大修** | 重写核心工具的 `description`，强制其走工作流 | ✅ 已完成 |
| **3. 统一 Key 解析** | `llm.py` 自动读 `~/.claude/settings.json` | ✅ 已完成 |
| **4. Windows 环境自愈** | `doctor` 增加 Windows 缺包/乱码/SSH 专项检测 | ✅ 已完成 |

### 阶段 11.5 真机联调复盘（2026-11-09）
**成果**：CC 被彻底驯化。在 Windows 侧发起“排查配网超时”指令后，CC 拒绝自行 bash 查代码，精准调用 `start_workflow`，并在遇到 gate 时原样展示 aiflow 的结论。更惊喜的是，CC 识别出 aiflow 生成的 patch 修改了 `readonly_paths`（driver/）且与问题无关，主动建议用户拒绝。

**暴露出的 aiflow 核心缺陷（已由阶段 12 第一阶段修复）**：
1. **无日志时的幻觉**：串口为空（0 行）时，`retrieve_context` 用 "DHCP/scan/clock" 硬配出了 adc/rtc，LLM 强行生成修改 ADC 驱动的假修复。必须增加“无日志时直接终止并提示用户”的强判断。
2. **Prompt 跑偏**：明明是 `si24r1` 射频配网，LLM 却在猜测 Wi-Fi/BLE，说明 `skills/analyze_crash/mcu/` 的 Prompt 缺乏具体业务的强约束。
3. **无意义的节点消耗**：`generate_breakpoint_script` 因为大模型未输出合法 JSON 而报错，白白消耗 token。

**阶段 12 第一阶段修复成果（2026-11-09）**：
- **✅ 空日志拦截**：`analyze_crash` 检测到日志为 0 字节时直接返回拦截提示，不再调用 LLM 产生幻觉。
- **✅ Prompt 重写**：重写了 `skills/analyze_crash` 和 `skills/propose_fix` 的 Prompt，注入硬件背景，严禁跨领域瞎猜和乱改无关代码。
- **✅ JSON 容错与防呆**：修复了 `llm.py` 中未剥离 Markdown 导致的 JSON 解析失败；`mcu_nodes.py` 增加了非 MCU 项目跳过 JLink 脚本生成的逻辑，阻止空转烧 token。

---

## 2.5 当前战役：阶段 15（动态调试器与多模态接入）

**目标**：把已有的 `gdb_attach` / `debug_jlink` 从“工具存在”推进到“工作流按症状自动触发并结构化回流分析”；同时让 `collect_physical` 具备把示波器/万用表/逻辑分析仪/IDE 错误栈截图交给视觉模型分析的初步能力。

### 2.5.1 已定决策（2026-11-11）

1. **证据矩阵抽象层**：新建 `core/evidence.py`，`select_evidence(project_type, symptom, log_text, params)` 纯规则返回 `EvidenceRequest` 列表，按症状选证据源（jlink/gdb/core_dump/journalctl/serial_tail/vision），0 token、可单测。`analyze_crash` 按列表采集，不把逻辑硬编码在节点里。
2. **运行时缺口 gate**：`EvidenceRequest.requires_context` 字段缺失时（如 chip_model、service_name），节点内直接返回 `_gate`（`g-runtime-context`），复用现有 gate/retry 机制，**不新建 `detect_gaps` 节点**（该节点在代码中从未实现，仅 ARCHITECTURE §5 规划）。答案写回 `state_dict["runtime_context"]` 与 profile `runtime_hints`。
3. **多 agent 显式排除**：aiflow 定位为集中式编排的垂直 agent（CC = orchestrator，工作流 = 确定性编排层，工具 = bounded tools）。DeepMind 2025 研究：集中式编排误差放大 4.4x、独立多 agent 17.2x；45% 饱和规则——单 agent 基线 >45% 时加 agent 净负收益。判据：工具空间 >100 且单 agent 在困难任务准确率显著下降才评估，当前 33 工具远未到。
4. **视觉置信度分层**：datasheet 时序图、IDE 错误栈截图、代码配置对照 → 高置信；波形“有无信号”描述 → 中置信；数时钟个数、测毛刺 → 低置信，**只给 `suggestive`/`inconclusive`，不作自动决策依据**。

### 2.5.2 人性约束（工程师调试心理）

1. **gate 给默认推断值**，让用户“确认/纠正”而非从零回答。
2. **每次最多问 1 个问题**，永远带“跳过用默认假设”选项，跳过后 LLM 分析显式标注假设。
3. **证据包标 `confidence`**（`deterministic | suggestive | inconclusive`）；`verify` 失败 gate 给方向建议，不只用继续/终止。
4. **连续无进展计数**：`verify` 连续失败 N 次或 `analyze_crash` 连续两次同假设 → 强制挂 gate 问“工具可能走偏了，你直觉在哪个方向”。
5. **调试器失败可见**：`warnings.append(...)`，gate 里展示“尝试了什么、为什么失败”，不静默降级（R29）。
6. **证据来源优先级**：确定性证据（栈/日志/寄存器/exit code）> 物理证据（vision）> 用户口述。口述仅用于补充工具拿不到的现象，不替代工具能拿到的证据。

### 2.5.3 任务表

| # | 任务 | 状态 | commit |
|---|---|---|---|
| 1 | `core/evidence.py` + 10 单测 | ✅ 已完成 | `537a4de` |
| 2 | `analyze_crash` 接入 `select_evidence` + 证据包 + 修 R29 | ✅ 已完成 | `7d3576e` |
| 3 | `debug_jlink` 加 `profile.debug.jlink_script` + `parsed` + 临时文件清理；`debug_gdb` 的 `process_name` 兼容 PID | ✅ 已完成 | `e9e7ae1` / `a0c2e62` |
| 4 | `vision.py` 加 `image_kind` + 准入检查；`physical_nodes` gate 补 IDE/调试器截图 | ✅ 已完成 | `23ec5e5` |

### 2.5.4 关键发现（读码后修正的预期）

- `detect_gaps` **未实现**（`grep` 只命中 docstring），`workflow_requires()` 函数存在但无调用点。
- gate/retry 机制是节点内生的：节点返回 `{"_gate": ...}` 或 `{"_retry_from": ...}`，runner 自动处理。`runtime_gap` 复用现有机制，**零改 runner/YAML**。
- `debug_jlink` 已能执行脚本但只抓 `regs`，无栈回溯；`gdb_attach` 依赖 `pgrep -f`，只支持服务进程名，不支持 PID 或本地模式。
- `vision.py` 已能调用 DS 视觉并返回结构化 JSON，缺的是图片准入、`image_kind` 分类、artifact 落库图片本体。
- `collect_physical` 的 gate 文案目前只列“示波器/万用表/实机照片/UI截图/串口截图”，缺 IDE 错误栈/调试器窗口截图。

### 2.5.5 遗留与后续（阶段 15 代码完成后的诚实记录）

- **`runtime_gap` gate 未实现**：`select_evidence` 已返回 `requires_context`，但 `analyze_crash` 当前只把缺失上下文记入 `warnings`，未挂 gate 问用户。这是**有意为之**——先让证据矩阵跑通，运行时缺口 gate 待真实使用中确认“哪些缺失真的阻塞决策”再做，避免过度设计。
- **`_collect_one_evidence` 的 `journalctl` 分支**：服务名解析依赖 `_resolve_service`，非服务进程场景回退 `ssh` 后实际拉不到日志，记 `warnings` 不阻塞。
- **视觉图片尺寸检查**：只做 10MB 字节准入，未做长边像素检查（需 PIL 依赖，R24 未确认，暂不引入）。
- **IAR / OpenOCD adapter**：阶段 14 范畴，阶段 15 只在 `profile.debug` 留字段缝。
- **多 agent**：按 2.5.1-3 判据，当前不拆。

### 2.5.6 明确不做

- 不拆分多 agent（判据见 2.5.1-3）。
- 不做 OpenOCD / pyOCD / IAR C-SPY adapter（阶段 14 范畴，阶段 15 只留 `debug.adapter` profile 字段缝）。
- 不做多图/多通道视觉分析（初步只单图）。
- 不把视觉“数时钟/测毛刺”结果作为自动决策依据。

## 3. 已知缺口与小瑕疵

### 3.1 阶段 13 战役与最新成果

**✅ 已完成：RAG 核心基建**
- 引入 `LanceDB` + `bge-m3`，实现了 `aiflow rag index` 与 `aiflow rag search`。
- 验证了强大的语义检索（纯中文搜英文代码“空指针导致界面崩溃”精准命中）。
- 注册了 MCP 工具 `rag_search_code`（工具总数当时增至 32，现已 33，见 §0）。
- 实现了离线模型加载（`~/.aiflow/models/bge-m3`）与 `doctor` 的一键安装依赖功能。

**✅ 已完成：无痕架构大重构（阶段 13.5）**
- **成果**：已实现 `aiflow setup` 全局挂载（实测产品目录无任何痕迹即可拉起 33 个工具）；`clean --purge` 实现一键无痕卸载；RAG 数据库已迁移至工具目录 `data/`。

**✅ 已完成：Datasheet RAG（手册库）**
- 已实现 `aiflow rag index-datasheet` 命令与 `rag_search_datasheet` 工具。支持解析项目内 PDF 芯片手册并存入 LanceDB，实测精准命中 HC32L110 的 ADC 配置参数。

**⬜ 待办**
- **RAG 兜底融合**：`retrieve_context` 已实现双轨制，grep 无结果自动触发本地向量检索。
- **过度思考（已缓解，需持续优化）**：AI 容易将简单的“传参错误、漏初始化”分析成复杂的“并发死锁”。已通过 Prompt 引入快慢轨策略（先简单后复杂），后续需在代码层引入 AST 辅助判断。
- **Graph RAG 缺失**：多线程/复杂调用链目前查不准，需后续引入 Tree-sitter 或依赖图谱。
- **多模态扩展**：接入具备 Vision 能力的模型，解析仪器波形图/示波器截图（阶段 15 初步接入）。

### 3.2 近期已解决的缺口（阶段 11.5 - 12）
- **✅ `verify` 节点串口支持**：已融合串口实时验证，且新增了**串口盲扫嗅探与自动救场**能力，解决串口号漂移痛点。
- **✅ 上下文膨胀**：通过 `CLAUDE.md` 和 MCP 工具描述大修，CC 已被驯化，不再乱烧 token。
- **✅ 空日志幻觉**：`analyze_crash` 已拦截 0 字节日志，并注入硬件上下文防跑偏。

### 3.3 技术债（不影响使用，后续顺手清）
- `runner.py` 里存在 `except Exception: pass` 吞异常，违反 R29。
- 资源锁的 heartbeat 续租未接入。
- 跨行 C/C++ 函数声明未索引。
- Windows 侧的 `setuptools` 缺失需在新机器上手动装一次（后续可由 `doctor` 自愈）。
