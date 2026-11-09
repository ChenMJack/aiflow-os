> 📋 层级：L3 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-07

# aiflow 开发进度（跨对话交接）

> **本文件用途**：记录“现在做到哪、还缺什么”。架构、目标、路线见 `ARCHITECTURE.md`。使用和契约见 `README.md`。
> **最后更新**：2026-11-07，Windows 侧 MCU 闭环已通（非 Git 打补丁、GBK 编码、相对路径均已修复）。当前阶段正式进入 **11.5：交互层驯化与零配置化**。测试 685。

---

## 0. 当前状态速览

### 阶段完成度

| 阶段 | 内容 | 状态 | 关键 commit |
|---|---|---|---|
| 0~8 | 基础工具、配置、Git、MCU 核心 adapter | ✅ | 略 |
| 9~10 | 编排层 + 认知层骨架、Qt-Linux 闭环 | ✅ 端到端真机验证成功 | `24fbb3b`…`532dfdd` |
| **11** | **MCU 闭环 + 认知增强（含 Windows 适配）** | ✅ 底层 CLI 全链路真机跑通 | `be2f92d`…`f073d7d` |
| **11.5**| **交互层驯化与零配置** | ✅ 代码已落地，待 Windows 侧真机验证 | `4bee2bc` / `d08a666` / `75418e1` |
| **13** | **本地 RAG 与认知进化** | 🚧 **进行中** | — |
| 14 | 多模态、全平台通用化 | ⬜ 未开始 | — |

### 关键数字
- **测试**：685 passed
- **MCP 工具**：31 个
- **CLI 子命令**：23 个顶层

### 阶段 11（刚完成）核心战绩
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

## 2. 当前战役：阶段 11.5（交互层驯化）

**目标**：让 CC 听话，不再乱烧 token 瞎搜，精准调用 aiflow。

| 任务 | 说明 | 状态 |
|---|---|---|
| **1. `CLAUDE.md` 强约束** | 已提供模板 | ✅ 已完成 |
| **2. 工具描述大修** | 重写核心工具的 `description`，强制其走工作流 | ✅ 已完成 |
| **3. 统一 Key 解析** | `llm.py` 自动读 `~/.claude/settings.json` | ✅ 已完成 |
| **4. Windows 环境自愈** | `doctor` 增加 Windows 缺包/乱码/SSH 专项检测 | ✅ 已完成 |

**下一步**：由用户在 Windows 侧 `git pull`，运行 `aiflow doctor` 查看报告，并用 CC 重新发起排错对话，验证 CC 是否不再乱烧 token。

### 阶段 11.5 真机联调复盘（2026-11-09）
**成果**：CC 被彻底驯化。在 Windows 侧发起“排查配网超时”指令后，CC 拒绝自行 bash 查代码，精准调用 `start_workflow`，并在遇到 gate 时原样展示 aiflow 的结论。更惊喜的是，CC 识别出 aiflow 生成的 patch 修改了 `readonly_paths`（driver/）且与问题无关，主动建议用户拒绝。

**暴露出的 aiflow 核心缺陷（下一步解决）**：
1. **无日志时的幻觉**：串口为空（0 行）时，`retrieve_context` 用 "DHCP/scan/clock" 硬配出了 adc/rtc，LLM 强行生成修改 ADC 驱动的假修复。必须增加“无日志时直接终止并提示用户”的强判断。
2. **Prompt 跑偏**：明明是 `si24r1` 射频配网，LLM 却在猜测 Wi-Fi/BLE，说明 `skills/analyze_crash/mcu/` 的 Prompt 缺乏具体业务的强约束。
3. **无意义的节点消耗**：`generate_breakpoint_script` 因为大模型未输出合法 JSON 而报错，白白消耗 token。

**阶段 12 第一阶段修复成果（2026-11-09）**：
- **✅ 空日志拦截**：`analyze_crash` 检测到日志为 0 字节时直接返回拦截提示，不再调用 LLM 产生幻觉。
- **✅ Prompt 重写**：重写了 `skills/analyze_crash` 和 `skills/propose_fix` 的 Prompt，注入硬件背景，严禁跨领域瞎猜和乱改无关代码。
- **✅ JSON 容错与防呆**：修复了 `llm.py` 中未剥离 Markdown 导致的 JSON 解析失败；`mcu_nodes.py` 增加了非 MCU 项目跳过 JLink 脚本生成的逻辑，阻止空转烧 token。

---

## 3. 已知缺口与小瑕疵

### 3.1 阶段 13 当前战役与最新成果

**✅ 已完成：RAG 核心基建**
- 引入 `LanceDB` + `bge-m3`，实现了 `aiflow rag index` 与 `aiflow rag search`。
- 验证了强大的语义检索（纯中文搜英文代码“空指针导致界面崩溃”精准命中）。
- 注册了 MCP 工具 `rag_search_code`（工具总数增至 32）。
- 实现了离线模型加载（`~/.aiflow/models/bge-m3`）与 `doctor` 的一键安装依赖功能。

**🚧 正在进行：无痕架构大重构（阶段 13.5）**
- **目标**：彻底剥离产品项目与工具。废除项目内 `.aiflow`，将数据迁移至工具侧 `workspaces/`；废除项目内 `.mcp.json`，改用全局配置；新增一键卸载 `clean --purge`。

**⬜ 待办（无痕重构完成后）**
- **RAG 兜底融合**：在 `retrieve_context` 中，若 `grep` 为空，自动触发 `rag_search_code`。
- **Datasheet RAG（手册）**：解析芯片 PDF，建立寄存器索引，并提供 `retrieve_datasheet` 工具。
- **过度思考（已缓解，需持续优化）**：AI 容易将简单的“传参错误、漏初始化”分析成复杂的“并发死锁”。已通过 Prompt 引入快慢轨策略（先简单后复杂），后续需在代码层引入 AST 辅助判断。
- **Graph RAG 缺失**：多线程/复杂调用链目前查不准，需后续引入 Tree-sitter 或依赖图谱。

### 3.2 近期已解决的缺口（阶段 11.5 - 12）
- **✅ `verify` 节点串口支持**：已融合串口实时验证，且新增了**串口盲扫嗅探与自动救场**能力，解决串口号漂移痛点。
- **✅ 上下文膨胀**：通过 `CLAUDE.md` 和 MCP 工具描述大修，CC 已被驯化，不再乱烧 token。
- **✅ 空日志幻觉**：`analyze_crash` 已拦截 0 字节日志，并注入硬件上下文防跑偏。

### 3.2 技术债（不影响使用，后续顺手清）
- `runner.py` 里存在 `except Exception: pass` 吞异常，违反 R29。
- 资源锁的 heartbeat 续租未接入。
- 跨行 C/C++ 函数声明未索引。
- Windows 侧的 `setuptools` 缺失需在新机器上手动装一次（后续可由 `doctor` 自愈）。
