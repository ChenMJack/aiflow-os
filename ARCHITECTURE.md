> 📋 层级：L1 架构｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-06

# aiflow 架构（v3.0）

> 本文档定义 aiflow 的**目标、哲学、架构与路线**。是最高级别的"为什么"和"做什么"。
> 契约细节、术语表、安装步骤见 `README.md`（v3.0）。
> 进度、缺口、已知问题见 `docs/PROGRESS.md`。
> 新对话接手必读：本文件 → README.md → PROGRESS.md → BOOTSTRAP.md。
>
> **替代关系**：本文件是 aiflow 的架构主纲。原 README v2.1 的"8 阶段路线"作废，
> 由本文 §8 "阶段 9-12" 取代；README v2.1 的接口/安全/字段等契约继续有效，
> 已迁移到新 README v3.0。

---

## 0. 一句话定位

**aiflow 是嵌入式开发的"神经系统"**——不是工具箱，是一个**能自己判断、自己编排、自己管理上下文的工具层**，让 CC（Claude Code）用一句话发起复杂动作（"帮我修这个 bug"），aiflow 负责剩下的所有确定性工作。

**核心判据**：如果一个功能点，**CC 直接 bash + 一句话也能做到**，那 aiflow 不该做这个功能（除非它带来安全闸门/审计/复用价值）。aiflow 每个功能的价值必须能回答：**"没有 aiflow，CC 做不到或者做得不可靠"**。

---

## 1. 用户最初目标（这是最高权威，所有设计必须回溯到这里）

### 1.1 一段用户原话（这是所有设计的源头）

> "什么公司的什么项目（嵌入式），都能使用，很简单地去运用，并且会很聪明地与 DS 配合，还会知道怎么更好地优化节省 token——而不是一股脑地直接都丢给 DS，那我直接用 CC 不就好了。"

> "我想的是，如果是 Qt 项目，工具要知道交叉编译链在哪、编译工具在哪，AI 知道了才知道要用什么调试。我们的闭环想法里面有多种调试场景：1. 初步代码编写后需要编译运行，有报错 AI 就会修复。2. 理想环境即虚拟机的 x86 上没问题后，要通过远程调试 SSH……"

> "如果一些情况不清楚，只能通过频谱仪或万用表、示波器、逻辑分析仪什么的，AI 也通过某工具让用户提供数据或图片，然后再分析，再完善代码，再烧写调试。"

> "我需要的是一个很灵活的工具，很智能的工具。我的最初，就是以工作流的工具来看待的。"

### 1.2 提炼出的核心目标（8 条，本文件所有设计必须服务这 8 条）

| # | 目标 | 判据（做到什么程度算达成） |
|---|---|---|
| **G1** | **跨项目通用** | 换公司换项目，只改 `profile.yaml` 的**几个路径字段**（不是重写工作流） |
| **G2** | **AI 精准理解项目** | CC 一句话"这是什么项目"，aiflow 返回 chip / toolchain / 构建方式 / 调试方式 / 待填信息 |
| **G3** | **完整闭环** | "改码→编译→部署→调试→修复→再编译→再部署→验证"**全链 AI 驱动，用户只审关键点** |
| **G4** | **多调试场景** | 5 档：x86 本地 / SSH 日志 / 实机 crash / MCU 断点 / 物理测量 |
| **G5** | **token 可控** | ① 只送相关代码（检索）② 分块送（不一次全塞）③ 超预算自动暂停 + gate |
| **G6** | **信息缺口闭环** | AI 缺什么问用户，答完持久化，下次不再问 |
| **G7** | **确定性优先** | 编译看 exit code，冲突看 git 返回，测试看脚本——模型只做分类/建议/生成文本 |
| **G8** | **安全与审计** | 危险动作永远 deny；每次人工决策写 decisions；任务可复盘（summary.md） |

### 1.3 明确**不是**什么（防止设计过度）

| 不做 | 理由 |
|---|---|
| 不是对话系统 / 聊天机器人 | CC 是对话入口，aiflow 只被调用 |
| 不是图形化拖拽编排 | 代码/YAML 定义工作流，可视化只做"只读观测" |
| 不是自研模型 | DeepSeek 做大脑，本地 embedding 做检索 |
| 不是完整 shell 沙箱 | 只挡明确危险的模式，其余靠 CC 权限配置 |
| 不做跨机器的 MCP | "一个项目 = 一个系统"，两系统各装一份 aiflow |
| 不做 SVN / Gerrit / CODEOWNERS | 无环境验证 + 单人使用不需要 |

---

## 2. 开发哲学（5 条，决定设计取舍）

### P1. 神经系统优先于工具箱

**老 aiflow 的错**：把所有精力放在"工具函数封装"，`debug_crash` 图只做了"采集→分析→打个成功 tag"，用户用起来就是"每步都要手动告诉 CC 下一步干嘛"。

**新原则**：每个工具必须考虑"它在工作流里的位置"和"它与其他工具怎么组合"。**孤立的工具不值得做**，除非它是工作流里某条深链的明确一环。

### P2. 深度优先于广度

**老 aiflow 的错**：8 种项目类型都"能识别"，但两条核心闭环（Qt-Linux / MCU）都是半成品。

**新原则**：**先把 2 条深链做透**（8-10 个节点，真机跑通），再考虑第 3、4 种项目类型。"半成品 × 4 条" 不如 "完整 × 2 条"。

### P3. 认知优先于执行

**老 aiflow 的错**：`init` 一次性识别项目类型就完事，`debug_crash` 分析 bug 时**看不到项目代码**。

**新原则**：**先建项目认知（project.yaml），再做执行**。LLM 分析 bug 前必须先 `retrieve_context` 检索相关代码，不能裸看日志猜。

### P4. token 预算优先于功能丰富度

**老 aiflow 的错**：README 反复说"每任务 50k token 上限"，代码里**只记录不刹车**。

**新原则**：任何"要调 LLM 的节点"必须：
1. 前置：检索过滤，只送相关代码（不是全项目）
2. 运行：分块送、渐进式分析（先粗后细）
3. 后置：每次调用后 `update_task(token_used_delta)`，超过 `policy.token_budget` 就暂停 + gate

### P5. 确定性判据优先于 LLM 判据

**老 aiflow 做对了**：编译看 exit code，git 看返回码。**新 aiflow 继续守住**。

**新增应用**：
- bug 修复验证：不能只让 LLM 说"看起来修好了"，必须 `deploy + verify`（新日志里 symptom 正则/关键词消失）
- 项目类型识别：正则/文件名匹配优先，不调 LLM
- 信息缺口：能从 profile 推导的不问用户，能 grep 到的不问 LLM

---

## 3. 五层架构

```
┌──────────────────────────────────────────────────────┐
│ 交互层   CC 对话  |  CLI（aiflow xxx）                 │
├──────────────────────────────────────────────────────┤
│ 编排层   Workflow Engine                              │  ← 新增（老 runner 只有 dict 遍历）
│   - 节点注册表（@register_node）                       │
│   - 工作流定义（workflows/*.yaml）                     │
│   - 动态选链（profile.type + 意图 → workflow）         │
│   - Gate / 中断 / 恢复 / token 刹车                    │
├──────────────────────────────────────────────────────┤
│ 认知层   Project Cognition                            │  ← 新增（老代码几乎空）
│   - analyze_project（扫描→project.yaml）              │
│   - retrieve_context（检索相关代码）                   │
│   - detect_gaps（信息缺口）                            │
│   - 硬件规格/文档挂载                                  │
├──────────────────────────────────────────────────────┤
│ 执行层   Tools（原子能力）                             │  ← 已有，保留 + 补缺口
│   - ssh / scp / build / deploy / telemetry            │
│   - git / measurement / local_run / core_dump         │
│   - debug（jlink / gdb）                              │
├──────────────────────────────────────────────────────┤
│ 安全层   policy 三档 + workspace + redact             │  ← 已有，保留
├──────────────────────────────────────────────────────┤
│ 审计层   state（SQLite）+ artifacts + summary         │  ← 已有，保留
└──────────────────────────────────────────────────────┘
```

**现状对照**：
- ✅ 执行层：已有 15 个工具，够用（缺口：`local_run` / `core_dump` / `serial` / `debug.jlink`）
- ✅ 安全层：完整
- ✅ 审计层：完整
- 🔴 编排层：现在只有 `runner.py` 的 `_WORKFLOWS = {"debug_crash": [(node, fn), ...]}` 写死 dict
- 🔴 认知层：只有 `init`（一次性识别类型）+ `doctor`（就绪检查），没有"持久化项目认知 + 检索"

**本次架构重构的核心 = 建编排层 + 建认知层**。

---

## 4. 认知层设计（最重要）

### 4.1 两个文件分离：`profile.yaml` vs `project.yaml`

**这是关键设计**。不能合并。

| 文件 | 谁写 | 变化频率 | 进 git | 内容 |
|---|---|---|---|---|
| `.aiflow/profile.yaml` | **手写** | 慢（换机器/换板子才改） | ✅ 进 | "这是 Qt 项目、工具链在 X、板子 IP 是 Y"——**环境配置** |
| `.aiflow/project.yaml` | **自动生成** | 快（每次项目变化都更新） | ⚠️ 可选 | "扫描到 153 个 cpp、符号索引 12 万条、历史 3 个 bug"——**认知数据** |

**为什么分离**：
- 用户手改 profile 时，不能动认知数据（认知是机器生成的）
- 认知数据每次重扫会变，进 git 会导致大量 diff 噪音（用 `.gitignore` 挡住，或按需进）
- 认知数据可以由 `analyze_project` 全量重建（不需要人维护）

### 4.2 `project.yaml` Schema

```yaml
version: 1
scanned_at: 2026-11-05T10:00:00Z
fingerprint: <sha256 of CMakeLists.txt + toolchain.cmake + ...>  # 用于判断是否要重扫

project:
  type: linux-arm              # 从 profile.yaml 同步
  chip: RK3568                 # 从用户输入/Board 推断
  board: TQ3568

modules:
  - path: app/
    files: 153
    symbols: 12421
    last_indexed_at: 2026-11-05T10:00:00Z
    source_available: true
  - path: libcore/
    source_available: false    # 从 profile 同步
    headers: include/libcore/

symbols:
  - name: PageStack::pop
    file: app/ui/PageStack.cpp
    line: 42
    kind: function
    usages: 8
  - name: MainWindow::onPageSwitch
    file: app/ui/MainWindow.cpp
    line: 156
    kind: function
    usages: 12
  # ... 数万条，存索引文件，不塞 YAML

dependencies:
  - from: app/ui/PageStack.cpp
    to: app/core/PageModel.cpp
    kind: include

bugs:                          # 历史 bug 记录
  - id: B001
    symptom: 切换页面闪退
    root_cause: PageStack::pop 空指针
    fixed_commit: abc123
    fixed_at: 2026-10-30
    skill: qt_crash_symptom    # 用了哪个 skill
  # ...

hardware:                      # 硬件规格
  chip: RK3568
  peripherals: [RS485, SPI, I2C, UART, CAN]
  docs:
    - path: docs/board-spec.pdf
      summary: "TQ3568 板，RS485 走 /dev/ttyS3，波特率 115200"
    - path: docs/schematic.png
      summary: "网口 PHY 是 RTL8211F"

services:                      # 从 SSH 探测
  - name: dashboard.service
    start_cmd: systemctl start dashboard
    log_cmd: journalctl -u dashboard
```

**符号/依赖数据存哪里**：不塞 YAML（几万条），存 `.aiflow/index/` 目录（可以 SQLite / JSON Lines / LanceDB），`project.yaml` 只存索引的元信息（`symbols_count: 12421`、`index_path: .aiflow/index/symbols.jsonl`）。

### 4.3 `analyze_project` 工具

**输入**：`profile_path`
**输出**：生成/更新 `project.yaml` + 索引文件
**步骤**：
1. 读 `profile.yaml`，拿 type / toolchain / board
2. 检查 fingerprint（构建文件 hash 变了才重扫）
3. 扫描文件树（跳过 `.git/.venv/build/...`）
4. 提取符号（C/C++ 用 ctags 或 tree-sitter；Python 用 ast；通用用正则）
5. 提取依赖（`#include` / `import`）
6. 从 SSH 探测服务（如果是 linux-arm）：`systemctl list-units --type=service | grep <项目名>`
7. 从历史 artifact 里提取 bug 记录（decisions + summary）
8. 写 `project.yaml` + 索引
9. 返回结构化摘要 + gaps

**gaps 示例**：

```json
{
  "gaps": [
    {"id": "board_ip", "question": "板子的 IP 是多少？", "field": "deploy.host"},
    {"id": "service_name", "question": "跑 dashboard 的 service 叫什么？", "field": "telemetry.service"},
    {"id": "board_doc", "question": "有板子的原理图/规格书吗？", "field": "hardware.docs"}
  ]
}
```

**gaps 在什么时候问**：不是 `analyze_project` 一次性输出（老 `init` 的错），是**工作流跑的过程中真的需要时才问**。

### 4.4 `retrieve_context` 工具

**输入**：`query`（自然语言或代码片段）、`profile_path`、`top_k`
**输出**：相关代码片段列表 + 相关性打分

**三阶段实现（渐进式）**：
- **Phase 9（先做）**：**grep + 符号匹配**——`query` 拆词，grep 项目源码，返回上下文 5 行
- **Phase 10（加）**：**依赖展开**——找到匹配点后，向上找调用者、向下找被调用者
- **Phase 11（可选）**：**向量检索**——本地 embedding（bge-m3 或更轻的 bge-small）+ LanceDB

**为什么渐进式**：grep + 符号已经能覆盖 70% 场景（找函数、找文件、找变量），token 消耗极低（每片段 5 行 × 10 片段 = 200 行代码，约 2k tokens）。向量检索只在"模糊语义查询"（"哪里处理了窗口缩放"）时才需要。

### 4.5 `detect_gaps` 工具

**输入**：`profile_path`、`intent`（"修 bug" / "编译部署" / "断点调试"）
**输出**：`intent` 需要但 profile 里缺的字段列表

**用途**：工作流在启动前，先问一次"这次 intent 需要的信息齐了吗"，缺就走 gate 一次问清，不齐就不启动工作流（避免跑到一半才发现缺 IP）。

---

## 5. 编排层设计

### 5.1 节点注册

**老**：`_WORKFLOWS = {"debug_crash": [(node1, fn1), ...]}` 写死在 runner.py。

**新**：节点通过装饰器注册，工作流在 YAML 里引用。

```python
# aiflow/nodes/analyze_crash.py
from aiflow.core.workflow_engine import register_node

@register_node("analyze_crash")
def analyze_crash(state: dict) -> dict:
    # ... 业务逻辑
    return {"analysis": {...}}
```

```yaml
# aiflow/workflows/qt_debug_crash.yaml
version: 1
name: qt_debug_crash
display_name: "Qt/Linux 修 bug 闭环"
requires:
  project_type: [linux-arm, linux-generic-cmake, qt-cmake, qt-qmake]
  profile_fields: [deploy.host, telemetry.service]
nodes:
  - collect_evidence
  - analyze_crash
  - locate
  - propose_fix
  - review_diff          # gate
  - apply_patch
  - build_x86
  - build_cross
  - deploy
  - verify
  - summarize
gates:
  review_diff:
    type: review_diff
    question: "这个 patch 可以接受吗？"
  verify_failed:
    type: review_diff
    question: "验证失败，重试还是回滚？"
```

### 5.2 动态选链

CC 发起 `start_workflow(name="auto", params={intent: "修 bug", symptom: "..."})` 时，aiflow 根据 `project.type` + `intent` 自动选链：

```python
# aiflow/core/workflow_engine.py
def select_workflow(profile, intent) -> str:
    t = profile.project.type
    if intent == "debug_crash":
        if t.startswith("mcu-"):
            return "mcu_debug_crash"
        if t.startswith(("linux-", "qt-")):
            return "qt_debug_crash"
    if intent == "git_merge":
        return "git_merge"
    # ...
    return None   # 未识别，让 CC 挑
```

**注意**：自动选链不是唯一入口。CC 也可以直接 `start_workflow(name="qt_debug_crash")` 明确指定。

### 5.3 Runner 重写

老的 `runner.run_workflow_sync` 逻辑基本保留：
- 逐个节点执行
- `completed_nodes` 游标
- gate 遇 `_gate` 就挂起
- token 累加（新增：**预算检查**）
- 失败标 failed

**新增**：
- `token_budget` 检查点（每个节点后）
- `resource_locks` 接入（工作流可声明 `locks: [board]`，跑前 acquire，结束 release）
- skill 加载（节点可声明 `skill: analyze_crash`，prompt 从 skills/ 加载）

---

## 6. 两条深链（阶段 9-11 的核心产出）

### 6.1 链 1：Qt-Linux 改码调试闭环（阶段 10）

**用户场景**：改完代码跑起来有 bug（页面闪退、内存泄漏、逻辑不对），让 AI 修。

**节点列表**（11 个）：

| # | 节点 | 职责 | 调 DS？ |
|---|---|---|---|
| 1 | `collect_evidence` | SSH 拉 journalctl + dmesg；可选让用户手动触发 crash 后拉 core dump | ❌ |
| 2 | `retrieve_context` | 用 symptom 检索相关代码片段（写 project.yaml 时已建索引） | ❌ |
| 3 | `analyze_crash` | 用日志 + 相关代码，让 DS 输出 hypothesis + suspected_files | ✅ |
| 4 | `locate` | 根据 suspected_files 精确定位到行 | ❌（用 grep/符号） |
| 5 | `propose_fix` | 用代码片段 + hypothesis 让 DS 生成 patch | ✅ |
| 6 | `review_diff` | **gate**：展示 patch，用户审 accept/reject/edit | — |
| 7 | `apply_patch` | 应用 patch 到工作区（workspace 越界检查） | ❌ |
| 8 | `build_x86` | 本地 x86 编译（先验证语法） | ❌ |
| 9 | `build_cross` | 交叉编译 aarch64 | ❌ |
| 10 | `deploy` | scp 到板子 + restart service | ❌ |
| 11 | `verify` | 拉新日志，检查 symptom 是否消失（正则 + 可选 DS 判断） | ✅（可选） |
| 12 | `summarize` | 读 artifact + decisions，生成 summary.md | ❌ |

**循环**：`build_x86` 失败 → 回 `propose_fix`（最多 3 次）；`verify` 失败 → 回 `propose_fix`（最多 2 次）。

**用户介入点**：只有 2 个 gate（`review_diff` / `verify_failed`），其余自动。

### 6.2 链 2：MCU 烧写断点调试闭环（阶段 11）

> ⚠️ **跨系统边界**：根据 `docs/multi-system.md` 的决策，**aiflow 不做跨机器 MCP**。MCU 项目应在 Windows 侧的 CC + aiflow 会话中执行（直接调用 `build_keil` / `deploy_keil`）。本文档描述的是逻辑节点链路，物理执行都在 Windows 侧完成。

**用户场景**：MCU 死机/异常，要看变量值/寄存器/断点。

**节点列表**（10 个）：

| # | 节点 | 职责 | 调 DS？ |
|---|---|---|---|
| 1 | `collect_evidence` | 串口日志 + RTT（如果有）；可选 JLink 读内存 dump | ❌ |
| 2 | `retrieve_context` | 用 symptom 检索 MCU 代码 | ❌ |
| 3 | `analyze_crash` | DS 分析日志 + 相关代码 | ✅ |
| 4 | `generate_breakpoint_script` | 生成 JLink Commander 脚本（set breakpoint / read var） | ✅ |
| 5 | `user_execute_script` | **gate**：展示脚本，用户手动在 JLink 里执行，输入结果 | — |
| 6 | `locate` + `propose_fix` | 同链 1 | ✅ |
| 7 | `review_diff` | **gate** | — |
| 8 | `apply_patch` + `build_keil` | 应用 + UV4 -b | ❌ |
| 9 | `flash` | UV4 -f | ❌ |
| 10 | `verify` | 串口日志检查是否正常 | ✅（可选） |

**为什么断点要"用户手动执行"**：
- JLink GDB Server 在 Windows 上，aiflow 不能弹 GUI
- 断点执行是交互式（暂停、看变量、继续），不适合脚本化
- 半自动：aiflow 生成脚本 + 用户执行 + 用户回报结果 → aiflow 继续分析

**长期**：如果能装 JLink SDK（SEGGER 有 Python 绑定），可做成全自动。但 SDK 是商业授权，所以先做半自动。

### 6.3 通用节点抽象

两条链有 5 个节点是共用的：
- `collect_evidence`（不同 profile 调不同 telemetry）
- `retrieve_context`
- `analyze_crash`（prompt 不同，但逻辑相同）
- `propose_fix`（prompt 不同）
- `review_diff` / `summarize`

**共用节点 + 参数化**：节点按 `profile.type` 调不同 skill / telemetry，**不是**写两套节点。

---

## 7. token 经济学（G5）

**这是用户最关心的，单独一节**。

### 7.1 三层控制

**第一层：入口控制（不送什么给 DS）**
- 无源码模块（`project.yaml.modules[].source_available: false`）→ 检索时跳过
- 二进制库、第三方库 → 不索引
- 大文件（> 1MB）→ 不读全，只读关键部分

**第二层：检索控制（送多少）**
- `retrieve_context` 返回 top_k=10 片段（默认），每个片段上下文 5 行 = 50 行代码
- 分块送：先送"主要文件"，DS 说"还需要看 X"再送 X（多轮检索）
- 摘要送：大段日志先本地规则过滤（正则提取关键行），只送过滤后的

**第三层：预算刹车**
- `policy.token_budget`（默认 50k）
- `runner` 每个节点后检查：`task.token_used > budget` → 挂起 + gate 问用户"继续 / 停止"
- 单个 LLM 调用前检查：估算这次调用 cost（log 长度 / 4 ≈ tokens），预估超预算则不调

### 7.2 估算（基于你的场景）

| 场景 | 单次任务 token | 费用（DeepSeek v4-pro） |
|---|---|---|
| 简单日志分析（debug_crash 前半段） | 2k-5k | 几毛 |
| Qt bug 完整闭环（10 节点，5 次 DS 调用） | 30k-50k | 几块 |
| MCU bug 完整闭环 | 20k-40k | 几块 |
| 预算超限时 | **暂停 + gate** | 0 |

**对比"裸 CC"**：你把整个项目 + 全部日志塞给 CC，一次 200k+ tokens，**费用是 aiflow 的 5-10 倍**。

### 7.3 默认预算

> 更新说明（2026-11-06）：预算实际读取的是 `profile.raw.token_budget`（见 `runner.py`），以代码为准（R19）。
> `policy.yaml` 用于安全权限，不负责预算；预算作为项目环境配置，归入 `profile.yaml`。

```yaml
# .aiflow/profile.yaml
token_budget:
  default: 50000           # 单次任务
  per_llm_call_warn: 20000 # 单次调用超此值告警
  qt_debug_crash: 80000    # 工作流特定覆盖
  mcu_debug_crash: 60000
```

---

## 8. 开发路线（阶段 9-12）

**老 8 阶段（0-8）已完成，本架构不推翻**。新的 4 个阶段：

### 阶段 9：编排层 + 认知层骨架（约 2-3 周）

**目标**：能 `analyze_project` 生成 project.yaml，`retrieve_context` 能检索，`start_workflow("qt_debug_crash")` 能跑到 gate。

**做什么**：
1. `core/project_knowledge.py`：project.yaml 加载/校验/schema
2. `core/workflow_engine.py`：`@register_node` 装饰器 + workflow.yaml 加载 + 动态选链
3. `cognition/analyze.py`：`analyze_project`（文件扫描 + 符号提取 + 索引）
4. `cognition/retrieve.py`：`retrieve_context`（grep + 符号匹配）
5. `nodes/` 目录：把现有 4 节点（debug_crash）抽到独立文件 + 补 4 个骨架节点（locate / propose_fix / apply_patch / summarize）
6. `workflows/qt_debug_crash.yaml`：11 节点定义（部分节点 `not_implemented`）
7. `runner.py` 重写：接 workflow_engine；加 token_budget 检查
8. MCP 加 2 个工具：`analyze_project` / `retrieve_context`（27 → 29）
9. CLI 加 `aiflow analyze` 命令

**验收**：
- 拿真实项目跑 `aiflow analyze`，生成 `project.yaml`（符号数 > 1000）
- `aiflow retrieve "PageStack"` 返回相关代码片段（top 5）
- `aiflow start qt_debug_crash --symptom "切换闪退"` 跑到 `review_diff` gate 挂起
- 全量测试 ≥ 480 passed

**费用**：0（不调 DS）

### 阶段 10：Qt-Linux 完整闭环（约 2-3 周）

**目标**：真实 bug 走完全程，"改码→编译→部署→验证→修复→再编译→部署→验证"，用户只审 diff。

**做什么**：
1. `nodes/propose_fix.py`：DS 生成 patch（用 skill prompt）
2. `nodes/apply_patch.py`：patch 应用 + workspace 越界检查
3. `nodes/build_x86.py` / `build_cross.py`：复用现有 build dispatcher
4. `nodes/verify.py`：拉新日志 + symptom 正则检查
5. `telemetry.core_dump.py`：core dump 采集/解析（可选）
6. `skills/propose_fix/qt/`：Qt 场景专用 prompt
7. token_budget 完整接入（policy 读取 + runner 检查 + gate）

**验收**：
- 拿一个真实 Qt 闪退 bug，完整走完闭环
- 用户只做 2 次 gate（review_diff + 可能一次 verify_failed）
- token 消耗 ≤ 80k
- 任务结束有可当 commit message 的 summary.md

### 阶段 11：MCU 完整闭环（约 2-3 周）

> **前置任务（必须先完成）**：
> 1. 修复选链假成功漏洞（`mcu_debug_crash.yaml` 缺失导致任务跳过）。
> 2. 迁移双轨 workflow（清理旧 `_WORKFLOWS` dict）。
> 3. 接入资源锁 `acquire_lock/release_lock/heartbeat`，保证 JLink 争用安全。

**目标**：HC32 真机跑通"死机→串口日志→JLink 断点→定位→修复→编译→烧写→验证"。

**做什么**：
1. `telemetry.serial.py`：串口日志采集（pyserial）
2. `debug/jlink.py`：JLink Commander 脚本生成 + 输出解析
3. `nodes/generate_breakpoint_script.py`：DS 生成 JLink 脚本
4. `nodes/user_execute_script.py`：gate 让用户手动执行 + 回报
5. `workflows/mcu_debug_crash.yaml`
6. `skills/propose_fix/mcu/`：MCU 场景专用 prompt

**验收**：
- 用 HC32L110 真实死机场景跑通
- 用户做 3 次 gate（breakpoint / review_diff / verify_failed）
- token 消耗 ≤ 60k

### 阶段 12：通用化 + 沉淀（长期）

1. profile 库（脱敏模板）
2. skill 库（每类项目一套 prompt）
3. workflow 库（不止 debug_crash，还有 feature_dev / hardware_bringup / board_initial_setup）
4. 测试独立性（D8：容器隔离）
5. 其他项目类型（Python / node / rust）的闭环

---

## 9. 与老 README v2.1 的变更说明

### 9.1 作废的条款

| README v2.1 条款 | 状态 | 新位置 |
|---|---|---|
| §8 "开发路线 8 个阶段" | **作废** | 本文件 §8 "阶段 9-12" |
| §7.2 "目录结构" | **作废** | 本文件 §4-5 的新结构（新增 cognition / nodes / workflows / debug） |
| §3.1 D2 / D3 "LangGraph" | **作废** | 改为"自研 workflow engine"（节点少、需要动态选链、不需要 LangGraph 复杂状态图） |
| §6.1 "MCP 工具清单 6 个" | 更新 | 实际 27 个，阶段 9 增至 29 个 |
| §8 阶段 7 "ask_user_for_reading" | 改名 | `record_physical_measurement`（已实现） |
| §8 阶段 2 "aiflow doctor --project" | 参数名错 | 实际 `--profile`（已记 PROGRESS §6-13） |

### 9.2 保留的条款

**以下接口/安全/字段约定继续有效（迁移到新 README v3.0）**：
- §4 安全模型（威胁边界、硬编码底线、脱敏）
- §5.1 统一返回结构
- §5.2 Task 状态枚举
- §5.3 SQLite schema
- §5.4 Gate 协议
- §5.5 Artifact 目录
- §5.6 profile workspace 模型
- §10 P1-P16 设计原则（**全部保留**，新架构是它的延伸）
- 附录 A 安装流程
- 附录 G 版本迁移（虽然现在没做）

### 9.3 为什么不做 LangGraph

- 老决策 D2/D3 说"LangGraph 图封装成 MCP 工具"，但实际代码用的是**手写 dict 遍历**
- 现在需要"节点注册 + 工作流 YAML + 动态选链"，LangGraph 能做但：
  - 学习成本高（团队成员要懂 StateGraph / Node / Edge）
  - 调试不直观（trace 难读）
  - 我们不需要"条件边/并行/子图"的复杂能力（工作流的循环用 runner 的"失败回退"就够了）
- **自研 150 行的 workflow_engine 足够**，且可控

---

## 10. 明确不做（防止过度设计）

| 不做 | 理由 |
|---|---|
| 图形化拖拽编排 | 用户明确不需要；YAML 定义 + 只读观测足够 |
| 自研模型 | DeepSeek 做大脑，本地 embedding 做检索 |
| 完整 shell 沙箱 | 只挡明确危险的模式，更强隔离靠 CC 权限配置 |
| 跨机器 MCP | "一个项目 = 一个系统"，两系统各配一份 `.mcp.json` |
| SVN / Perforce adapter | 无环境验证，留接口不实现 |
| Gerrit `refs/for/` 实现 | 同上 |
| CODEOWNERS / 多仓库 sync | 单人使用不需要 |
| Web 审批页（第一阶段） | CLI 审批够用，Web 等真成痛点时再做 |
| 完整 RAG / 向量检索（阶段 9） | 先用 grep + 符号，覆盖 70% 场景，token 消耗极低；向量留阶段 11 之后 |
| 多 Agent 协作 | 单 Agent + 工作流已够；多 Agent 等真出现复杂度再做 |
| 端侧小模型 | 内网/断网需求出现时再做 |

---

## 11. 关键数据流（一张图，防止理解偏差）

```
用户："切换页面闪退，帮我查"
  ↓
CC 判断：复杂任务 → 调 aiflow start_workflow(intent="debug_crash", symptom="...")
  ↓
aiflow workflow_engine 选链：
  - profile.project.type = "linux-arm"
  - intent = "debug_crash"
  - → workflow = "qt_debug_crash"
  ↓
[前置] detect_gaps：
  - intent 需要 deploy.host / telemetry.service
  - profile 里有 → 继续
  - profile 里没有 → 挂 gate 问用户
  ↓
[前置] acquire_lock(board="192.168.31.172")
  ↓
节点 1 collect_evidence:
  - SSH 拉 journalctl -u dashboard -n 200 + dmesg
  - 写 artifact
  - token 消耗：0
  ↓
节点 2 retrieve_context:
  - query = "切换页面闪退 PageStack"
  - grep + 符号匹配 → top 10 片段
  - 写 artifact
  - token 消耗：0
  ↓
节点 3 analyze_crash:
  - 输入：日志（过滤后 50 行）+ 代码片段（50 行）
  - DS 调用：5k tokens
  - 输出：hypothesis + suspected_files
  - update_task(token_used += 5000)
  - 检查预算：5k < 50k → 继续
  ↓
节点 4 locate:
  - 根据 suspected_files 精确定位到行
  - 无 DS 调用
  ↓
节点 5 propose_fix:
  - 输入：定位到的文件上下文 100 行
  - DS 调用：10k tokens
  - 输出：patch
  - update_task(token_used += 10000)
  ↓
节点 6 review_diff（gate）:
  - 挂起，等 CC 轮询
  - CC 展示 diff，用户审
  ↓
[用户 accept]
  ↓
节点 7 apply_patch:
  - 应用 patch，workspace 越界检查
  ↓
节点 8 build_x86:
  - 本地编译（先验证语法）
  - 失败 → 回 propose_fix（最多 3 次）
  ↓
节点 9 build_cross:
  - 交叉编译
  ↓
节点 10 deploy:
  - scp + restart service
  - policy 检查（deploy 是 ask_once_then_allow）
  ↓
节点 11 verify:
  - 拉新日志 100 行
  - 正则匹配 symptom 是否消失
  - 失败 → 回 propose_fix（最多 2 次）
  ↓
节点 12 summarize:
  - 读 artifact + decisions
  - 生成 summary.md（不改代码，不调 DS）
  ↓
release_lock(board)
  ↓
任务 succeeded
  ↓
CC 侧：用户看到 summary："改了什么、为什么、验证结果、commit message 候选"

总 token：15k（远低于 50k 预算）
```

---

## 12. 后续

> 本节原文为"这个对话之后应该做什么"，1-4 项已完成，保留供历史参考。

1. ~~重写 README v3.0~~ ✅（v3.0 已就位）
2. ~~精简 PROGRESS~~ ✅
3. ~~重写 `docs/adding-a-graph.md`~~ ⚠️ 顶部已有"临时文档，阶段 9 后重写"说明；正文重写留阶段 9
4. ~~新增 `CONVERSATION_RULES.md`~~ ✅（含补录 R22-R27）
5. **开始阶段 9 开发**
6. **终局场景与验收哲学** → 见 `docs/VISION.md`（真实故障四分类、证据节点族、三项技术路线落点）

---

**文档结束。这是 aiflow 的架构主纲（v3.0），替代 README v2.1 的所有路线性内容。具体契约/接口/安装见 README.md（v3.0）。**
