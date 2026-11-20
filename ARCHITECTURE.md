> 📋 层级：L1 架构｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-19
> **上位文件**：`docs/WHAT_IT_IS.md`（宪法性定义）。本文件与其冲突时，以 `WHAT_IT_IS.md` 为准。
> **下游文件**：`README.md`（契约细节）、`docs/PROGRESS.md`（当前进度）、`RESUME.md`（中断恢复点）、`docs/ROUTE.md`（当前 W0-W6 路线）、`docs/OPERATING_MODEL.md`（项目接管）、`docs/PROFILES.md`（Profile v2）、`docs/WORKFLOWS.md`（真实闭环）、`docs/EVIDENCE_AND_RAG.md`（证据/数据）、`docs/archive/ROADMAP.md`（长期扩展愿景）。

# aiflow 架构（v5.0 - 感知-执行层 + 架构红线）

> 本文定义 aiflow 的**核心架构、架构红线、设计原则与演进路线**。
> **一句话定位**：aiflow 是给 AI 在嵌入式世界装上"眼睛"和"手"的感知-执行层。见 `docs/WHAT_IT_IS.md`。
> **核心底线**：外挂式增强工具，可随时插拔，零侵入。有它，排错体验质变；删它，用户原有的 VSCode+CC+DS 环境毫发无伤。
> **路线分工**：**当前路线**见 `docs/ROUTE.md`（W0-W6：D8013 → D500 IAR → HC32 Keil → 泛化 → 证据/Token）；本文 §8 的 P0/P1/P2 是**质量债**；**长期扩展愿景**（P2 之后往哪走，阶段 B/C/D/E）见 `docs/archive/ROADMAP.md`。

---

## 1. 五层架构：从编排到认知

```text
┌──────────────────────────────────────────────────────┐
│ 交互层   CC 对话（系统提示词约束） | CLI（aiflow xxx）│
├──────────────────────────────────────────────────────┤
│ 编排层   Workflow Engine + 动态语义调度               │
│   - 节点注册表、动态选链、Gate 审批、Token 刹车       │
├──────────────────────────────────────────────────────┤
│ 认知层   Project Cognition (RAG / Memory)            │
│   - 症状意图解析、代码符号索引、历史故障库            │
│   - 文档解析（芯片手册 PDF RAG）                       │
├──────────────────────────────────────────────────────┤
│ 执行层   确定性原子能力                               │
│   - build_keil、deploy_ssh、serial、core_dump、git…  │
├──────────────────────────────────────────────────────┤
│ 安全层   硬编码底线 (Deny) + Workspace 越界检查       │
└──────────────────────────────────────────────────────┘
```

**分层原则**：上层依赖下层，下层不感知上层。交互层不直接调执行层；执行层不感知工作流的存在。

### 1.1 运行模型（2026-11-19 重构）

**核心稳定，项目差异外置。**

```text
CC / AI
  ↕ MCP（10 个高层工具）/ CLI
aiflow
  ├─ Recon：brief / doctor（项目侦察 + 能力清单）
  ├─ Act：build / run / deploy / flash / serial / debug / logs
  ├─ Evidence：压缩摘要 + artifact + evidence_id + case file
  ├─ Guard：policy / 无痕 / 公司数据隔离 / redact
  └─ Adapters：QtKit / IAR / Keil / JLink / gdbserver / ssh / systemd
```

**三条原则**：

1. **项目差异用 Profile v2 + Adapter + Capability 描述**，核心不写死任何公司/芯片/工具链知识（见 `docs/PROFILES.md`、`docs/extending.md`）。
2. **默认 evidence 模式**：MCP 工具只返回证据，CC 负责推理；`start_workflow` 的 autonomous 模式仅用于 CLI/daemon/明确需要（见 `docs/OPERATING_MODEL.md`、`docs/EVIDENCE_AND_RAG.md`）。
3. **没有 adapter 也能用**：brief + 原语（ssh/serial/run/collect）+ CC 自己分析，是永久 fallback。

---

## 2. 架构红线（四大病根，任何新功能不得违背）

> **本章是九轮审计的沉淀。它不是"最佳实践建议"，是"已犯过的错，不得重犯"。**
> 每一个新功能、每一次改动，在提交前必须对照本章自检。

### 红线 1：无痕是硬约束，不是软偏好

**已犯过的错**：
- `cli.py` / `mcp_server.py` 的 `--db` 默认值 `.aiflow/aiflow.db` 在 CWD 创建目录
- `init_project` 修改用户 `.gitignore`，追加三行忽略规则
- `doctor` 在检测到 RAG 缺失时执行 `pip config set global.index-url`
- `clean --purge` 仍在删除 v5.0 声明"绝不生成"的 `CLAUDE.md` / `.mcp.json`

**红线**：
- **不修改用户任何已有文件**（`.gitignore`、`README`、源码、配置，一律不改）
- **不创建用户未授权的目录**（`.aiflow/`、`.mcp.json`、任何项目根目录下的隐藏文件）
- **不修改用户的全局配置**（`pip.conf`、终端环境、系统级设置）；aiflow 自己的 `~/.aiflow/` 资产（policy / models / rag_db）不属于此列，但必须可由 `clean --purge --global-cache` 清理
- **默认路径必须在工具侧**（`data/workspaces/<project>_<hash>/`，不在 CWD）

**验收**：每个改动必须能通过一条测试：`git status --porcelain` 为空，且 `~/.config/pip/pip.conf` 的 mtime 未变。

**做错过的判断**：曾以为"追加 `.gitignore` 不算污染，因为只是加了忽略规则"。**错。** 修改用户已有文件就是污染，不管改的是什么。`direnv`、`pre-commit` 的"写 `.gitignore` / `.git/hooks`"都是用户显式运行的独立命令，不是 `init` / `doctor` 的隐式副作用。

### 红线 2：契约必须被执行，不是只被定义

**已犯过的错**：
- `gate.validate_answer` 定义了 6 种 gate 的 answer schema，但 `submit_gate` 从未调用
- `workflow_requires` 读取了 YAML 的 `requires` 段，但没有任何消费方
- `state.update_task` 支持 `token_used_delta`，但只有 2 个节点调用它，`g-token-budget` gate 在多数链路下永不触发（**P1-1 已修复，2026-11-14**）
- `vision.analyze_image` 的 `evidence_quality` 完全信任 LLM 自评，`VISION.md` §2 的"低置信不作决策依据"没有 enforcement
- `debug_jlink` 不检查 `returncode`，JLink 未连上时仍返回 `ok=True`
- `ssh_run` 对 `policy.action == "ask"` 只加 warning，不阻止执行

**红线**：
- **定义了 schema，必须有校验**（`validate_answer` 必须被 `submit_gate` 调用）
- **定义了 requires，必须有校验**（工作流启动前校验 `profile.type` 和 `profile_fields`）
- **定义了 token 预算，必须有数据接线**（每个 LLM 调用节点的 `tokens_used` 必须累加进 `tasks.token_used`）
- **定义了置信度分层，必须有 enforcement**（oscilloscope + 计数/毛刺问题 → 强制降级为 `suggestive`）
- **定义了 `always_ask`，必须真的阻止执行**（`ask` 时返回 `policy_denied`，不是 warning）
- **承诺了"确定性优先"，必须有确定性判据**（returncode 非零 = 失败，日志文本只是辅助）

**验收**：每个契约必须有对应测试，且测试必须断言"违约时失败"。**没有测试的契约等于没有契约。**

**做错过的判断**：曾以为"契约写进文档就等于会执行"。**错。** 文档定义的是"应该怎样"，代码执行的是"实际怎样"。两者之间必须有调用链。没有调用链的契约是装饰品。

### 红线 3：副作用必须有事务性边界，durable execution 不是 checkpoint

**已犯过的错**：
- 节点副作用先于 `completed_nodes` 持久化，崩溃恢复时节点被重新执行
- `apply_patch` 失败时不返回 `backup_dir` / `backup_manifest`，`_restore_applied_backup` 以 `ok` 为门槛，导致失败时备份永不恢复
- `text_patch.apply_unified_diff` 逐文件写入，部分失败不回滚
- `deploy_ssh` 直接 scp 到最终路径，无临时文件 + 原子 rename
- `_apply_retry` 回滚只覆盖 `apply_patch`，`deploy` 等有副作用节点无补偿
- `verify` 与 `build_cross` 共享 `retry_counts["propose_fix"]`，重试预算互相蚕食
- `heartbeat()` 存在但零调用，30 分钟租约无续租（**P1-2 已修复，2026-11-14**）

**红线**：
- **有副作用的节点必须声明副作用类型**（`workspace` / `target_device` / `remote` / `none`）
- **失败路径必须携带补偿信息**（`apply_patch` 失败时也必须返回 `backup_dir` / `backup_manifest` / `side_effects_started`）
- **补偿门槛不能用 `ok`**（用 `side_effects_started` 判断是否发生过副作用，而不是用 `ok` 判断是否成功）
- **文件写入必须原子**（临时文件 + `os.replace`，或 `git apply` 的原子语义）
- **远程部署必须原子**（scp 到临时文件 + `ssh remote mv -f`）
- **重试计数必须按 `(node, reason)` 隔离**，不能按回退目标共享
- **锁必须有心跳线程**（每 `lease/3` 续租，且心跳线程必须用自己的 SQLite 连接）

**验收**：模拟每个副作用节点在"副作用已发生但完成标记未持久化"时崩溃，恢复后工作区和目标设备的状态必须一致（要么都回到 patch 前，要么都完成）。

**做错过的判断**：曾以为"有了 `completed_nodes` 就算 durable execution"。**错。** `completed_nodes` 只覆盖"成功完成后"的状态，没有覆盖"副作用已发生但完成标记未持久化"的窗口。真正的 durable execution 的核心是**"副作用必须由业务逻辑保证幂等 + 框架负责补偿调度"**，不是"保存一个状态列表"。

### 红线 4：知识外置，代码只做加载/调度/执行

**已犯过的错**：
- `workflow_engine._SELECT_RULES` 硬编码 `mcu-` / `linux-` / `qt-` 前缀
- `summary._STATE_SUMMARIZERS` 硬编码 workflow 名称字典
- `init._WRITE_HINTS` / `_READONLY_HINTS` 硬编码目录名（`kernel` / `third_party` / `src`）
- `init._detect_project_type` 硬编码 `*.uvprojx` / `*.ewp` / `arm-none-eabi` 特征
- `evidence.py` 的 `check("mcu_dead", ...)` 标签名与 `classify_symptom` 的 prompt 枚举无契约绑定

**红线**：
- **代码只做三件事**：加载配置、调度节点、执行原子操作。
- **代码绝不"知道"任何领域知识**：芯片型号、工具链差异、项目类型、目录约定、症状标签、工作流选择规则——全部外置。
- **领域知识的外置位置**：
  - 项目配置 → `profile.yaml`
  - 领域思考 → `skills/<name>/prompt.md`
  - 工序 → `workflows/*.yaml`
  - 工具链差异 → `adapters`（每个 adapter 只认识自己的工具链）
  - 症状词表 → `skills/symptom_keywords/*.yaml`
- **新增项目类型、新增工序、新增领域，都不应改 Python 代码**。
- **判断标准**：这次改动改的是"加载/调度/执行"，还是"知识"？如果是知识，它就应该进配置，不进 Python。

**验收**：新增一个 `freertos-` 项目类型，不需要修改任何 `.py` 文件，只新增 `profiles/freertos-template.yaml` 和对应的 `workflows/*.yaml`，即可完整闭环。

**做错过的判断**：曾以为"防硬编码就是防'死机/卡死'这种口语硬编码"。**不完整。** "死机/卡死"只是表层（用户说什么），"项目类型/目录名/工作流名/标签名"才是深层（系统认什么）。两者都要外置。

---

## 3. 设计原则（以下设计已过审计，不要重构掉）

> **本章是"必须保留的正确设计"。** 新对话看到这些设计时，不要以为"还有改进空间"就直接改——它们经过了九轮审计的验证，是扎实的。要改，先读 `DECISIONS.md` 里的 ADR。

### 原则 1：Explicit Deny 的安全模型
`policy.check` 的优先级是：硬编码底线（dangerous pattern、force push、protected branch）→ workspace 越界 → project policy → global policy → 默认档。**硬编码底线在 store 加载之前返回 deny，项目/全局规则无法覆盖。** 这与 AWS IAM 的 Explicit Deny 模型一致。**模型本身不动**。`source_path` 校验（结论 O → P0-9）和 `ssh_run` 的 `ask` 阻断（结论 AG → P0-10）已在组 A 修复。

### 原则 2：SQLite + WAL + busy_timeout 的状态层
`state._connect` 设置了 `PRAGMA journal_mode=WAL`、`PRAGMA busy_timeout=5000`，`acquire_lock` / `claim_task` 用 `BEGIN IMMEDIATE` 做原子 SELECT-then-write。**这一层是扎实的**，不要为了"更高级的锁"而推翻它。心跳线程已在 P1-2 修复；"两套锁系统并存"已在 P2-1 处理（删除 `not_implemented` 存根 `locks.py`，`state.py` 是唯一真实实现）。

### 原则 3：统一的 `ToolResult` 返回结构
`result.py` 的 `ToolResult` 包含 `status` / `errors` / `policy_decision` / `next_actions` / `raw_tail`，与 MCP 的错误恢复语义对齐。**这是好的契约**，只需补齐 `workflow` 错误类型（结论 R3-5）。

### 原则 4：节点自注册 + YAML 声明工作流
`@register_node` + `workflows/*.yaml` 声明节点链。`build_ninja.py` 证明了"新增 adapter 只加文件不改核心"的扩展性目标可以达成。**这是正确的架构方向**，不要为了"更灵活"而改成运行时动态 import 或 DSL。

### 原则 5：脱敏的内置密钥规则
`redact.py` 的 Bearer / AWS / GitHub / JWT 规则覆盖完整。P2-12 已改为**安全优先**：内置密钥规则先扫原始文本，alias/custom 之后再扫一遍，避免 alias 拆分密钥导致漏扫（结论 Q）；不要为了"更全"而加一堆通用正则（会误杀）。

### 原则 6：prompt 外置到 `skills/`
`skills/<name>/prompt.md` 的加载机制是正确的，`analyze_crash` 和 `propose_fix` 的 prompt 质量也高。**只需强化 `classify_symptom` 的 prompt**（增加"多标签全部列出"和"不确定时返回 unknown"），不要为了"更灵活"而把 prompt 内联回 Python。

### 原则 7：6 种 gate_type 的定义
`gate.py` 定义的 6 种类型（`review_diff` / `conflict_strategy` / `push_approval` / `gap_answer` / `hardware_anomaly` / `workspace_override`）本身是好的。**问题在节点层滥用**（`user_execute_script` 和 `collect_physical` 都用了 `review_diff`）。保留类型定义，修节点层的使用（结论 AP）。

### 原则 8：严格解码的编码回退
`textio.read_text_fallback` 的"严格解码不吞坏字节"是正确的，`UTF-8 → GBK → Latin-1` 的顺序也是合理的。**只需加 GBK 部分成功的防护**（检查替换字符比例），不要改成 `errors="replace"`（会吞坏字节）。

### 原则 9：MCP + CLI 双入口共用一套代码
`cli.py` 和 `mcp_server.py` 共用 `tools/` 和 `nodes/`，policy 检查在工具函数入口处，两个入口都会经过。**这是正确的设计**，不要为了"CLI 更轻量"而拆成两套逻辑。

### 原则 10：集中式编排（已选择的牺牲）
见 `WHAT_IT_IS.md` §5。**这是已放弃的方向，不是没做的方向。** 新对话看到"多 Agent 更聪明"的提议时，先读 `DECISIONS.md` 的 ADR-001。

---

## 4. 核心工作流：基于实际证据的动态调节

> **2026-11-19 更新**：当前真实闭环以 `docs/WORKFLOWS.md` 为准（D8013 Qt/Linux、D500 IAR/LPC、HC32 Keil）。下面的两条链是历史/autonomous 模式示意；tool-first 的 evidence 模式不强制走完整链。

不要用大炮打蚊子，也不要让用户来"适应工具"。由 CC 理解意图后，aiflow 进行动态调度：
- **Fast Track（快轨）**：简单编译报错、语法错误 → 直接 `build` 抓错 → 轻量 LLM 生成 Patch。
- **Deep Track（深链）**：多线程冲突、无响应、实机死机 → 走完整闭环（代码检索 → 多源硬件证据采集 → 分析 → 烧写 → 验证）。

### 4.1 链 1：Qt-Linux 改码调试闭环
`collect_evidence` → `retrieve_context` → `analyze_crash` → `locate` → `propose_fix` → `review_diff`(gate) → `apply_patch` → `build_x86` → `build_cross` → `deploy` → `verify` → `collect_physical` → `summarize`。

**循环**：编译失败回 `propose_fix`（3 次，`build_max_retries`）；验证失败回 `propose_fix`（2 次，`verify_max_retries`）。

**注意**：`collect_physical` 在 `verify` **之后**，只在 verify 失败但用户放行时才触发。

### 4.2 链 2：MCU 烧写断点调试闭环
`collect_evidence`(串口/RTT) → `retrieve_context` → `analyze_crash` → `locate` → `generate_breakpoint_script` → `user_execute_script`(JLink 自动执行，失败降级人工) → `propose_fix` → `review_diff`(gate) → `apply_patch` → `build_cross`(Keil/IAR) → `deploy` → `verify` → `collect_physical` → `summarize`。

**注意**：`collect_physical` 在 `verify` **之后**（P0-8 已修复，2026-11-14；此前 `mcu_debug_crash.yaml` 误放在 `analyze_crash` 之后）。

### 4.3 重试与 gate 的语义（必须在实现层对齐）

| 场景 | 回退目标 | 独立计数键 | 上限参数 |
|---|---|---|---|
| 编译失败 | `propose_fix` | `retry_counts[("propose_fix", "build")]` | `build_max_retries`（默认 3） |
| 验证失败 | `propose_fix` | `retry_counts[("propose_fix", "verify")]` | `verify_max_retries`（默认 2） |
| 补丁应用失败 | `propose_fix` | `retry_counts[("propose_fix", "apply")]` | `build_max_retries`（默认 3） |

**关键**：三类失败**不共享计数**。这是红线 3 的具体化。

---

## 5. token 经济学（G5）：诚实说明当前状态

**目标**：避免把整个工程 200k+ tokens 一股脑塞给 CC。单次任务闭环控制在 20k–50k 内。

**三道控制**：
1. **入口控制**：无源码模块、二进制库、大文件不读。
2. **检索控制**：`retrieve_context` / `rag_search_code` 只返回必要片段，渐进式分析。
3. **预算刹车**：节点后检查 `token_used`，超限挂起并拉起 `g-token-budget` gate。

**当前状态（必须诚实标注）**：
- 入口控制 ✅ 已实现（`_MAX_FILE_BYTES` 限制）。
- 检索控制 🟡 部分（固定 50 行分块，符号索引不跨行）。
- 预算刹车 🟡 数据接线已完成（P1-1，2026-11-14：`generate_breakpoint_script` / `collect_physical` 已累加，连同 `analyze_crash` / `propose_fix` 共 4 个 LLM 节点全部接线）；`g-token-budget` gate 的集成触发测试待补（T-3.2）。

**P0 批次完成后，P1 阶段必须完成（P1-1 已于 2026-11-14 完成）**：所有 LLM 调用节点返回 `token_used_delta`，`runner` 统一累加进 `tasks.token_used`（对应 P1-1）。

---

## 6. 无痕外挂架构（v5.0 核心）

- **工具与资产统一**：工具源码、`.venv`、模型库、各项目历史记忆与配置，全部集中在工具根目录下的 `data/` 文件夹内。实现"拷贝文件夹即换电脑"。
- **产品项目纯白无瑕**：用户的代码仓库中**绝对不产生任何多余文件**（无 `.aiflow/`，无 `.mcp.json`，无 `CLAUDE.md`），**也不修改用户已有的 `.gitignore`**。
- **默认路径在工具侧**：所有状态、索引、artifacts 存放在 `data/workspaces/<project_name>_<hash>/` 下，**不在 CWD 建 `.aiflow/`**。
- **双向无损插拔**：
  - **加入**：运行 `aiflow setup`，自动向 CC 全局配置注册服务，依靠当前工作路径（CWD）动态关联对应的全局记忆。
  - **移除**：运行 `aiflow clean --purge --global-cache --yes`，一键注销配置并删除 `data/`。工具消失后，开发者依然可以用原生的 VSCode + CC + DS 正常裸跑代码。
- **不修改全局配置**：`pip.conf`、终端环境、`~/.claude.json` 以外的一切设置，一律只读。

**历史违背点（P0-6 已修复）**：以下四条曾在 v5.0 声明后仍存在，已于 P0-6 修复，由 `TESTING.md` T-1.1~T-1.5 覆盖：
- `--db` 默认值 `.aiflow/aiflow.db` → 已改为 `data/workspaces/<name>_<hash>/aiflow.db`（`paths.default_db_path()`）
- `init` 修改 `.gitignore` → 已删除该逻辑
- `doctor` 执行 `pip config set` → 已删除该调用，只输出建议命令
- `clean --purge` 删除 `CLAUDE.md` / `.mcp.json` → 已删除该逻辑（v5.0 不生成这些文件）

---

## 7. 关键数据流

> 两种模式：**evidence（默认，CC 主导）** 与 **autonomous（可选，workflow 主导）**。

**evidence 模式（默认）**：

```text
项目目录
  → brief（已验证 / 推断 / 未知）
  → doctor（can_run / missing / unknown）
  → 用户补未知 → profile（Profile v2）
  → tool-first：build / run / deploy / logs / debug
  → 结构化证据（evidence_id / artifact）
  → CC 分析、决策、提问
```

**autonomous 模式（可选，CLI/daemon/明确需要时）**：下面的历史链路。

```text
用户："板子跑一会儿就闪退，报 139"（甚至更口语化）
  ↓
CC 理解 -> 调 start_workflow(name="auto", intent="debug_crash",
                            params={"symptom": "<原话>", "profile": "<路径>"})
  ↓
aiflow 选链 -> acquire_lock -> 动态选源（Symptom -> Evidence 映射）
  ↓
collect_evidence（拉串口/日志）+ jlink/gdb（按需自动抓现场）
  ↓
analyze_crash（LLM 结合确定性现场分析）
  ↓
propose_fix（调 DS）-> review_diff gate
  ↓
[用户 accept] -> apply_patch -> build -> deploy -> verify
  ↓
summarize -> release_lock（将本次经验沉淀至 data/rag_symptom）
```

**注意**：`start_workflow` 的实际签名是 `(name, project, params, db, intent)`，`symptom` 和 `profile` 在 `params` 里。`CLAUDE.md` 的示例必须与此对齐，否则 CC 按文档调用会触发 `invalid_arguments`。

---

## 8. 演进路线：按批次推进，不再用"阶段"叙事

> **旧版用"阶段 11.5-16"叙事，导致新对话把"已规划"当"已完成"。新版按批次推进，每批次完成才进入下一批。**
>
> **2026-11-19 更新**：当前开发路线以 `docs/ROUTE.md` 为准（W0-W6：D8013 → D500 IAR → HC32 Keil → 泛化 → 证据/Token）。本节 P0/P1/P2 是**质量债/历史路线**，不是下一轮的主线；修 P 编号不改变 W 路线。`docs/archive/ROADMAP.md` 是长期扩展愿景。

### 批次 P0：安全与正确性（✅ 已完成 12/12）

**共同特征：不修会导致设备损坏、代码污染、或安全漏洞。批次内部无依赖，可并行。**

| # | 动作 | 对应审计结论 |
|---|---|---|
| P0-1 ✅ | `gdb_attach` 的 `process_name` 用 `shlex.quote`，或改为 `bash -c '...' -- process_name` 传参 | AD |
| P0-2 ✅ | `scp_put` 的两处 `startswith` 改为 `Path.is_relative_to()` | AE |
| P0-3 ✅ | `apply_patch` 失败路径也返回 `backup_dir` / `backup_manifest` / `side_effects_started`；`_restore_applied_backup` 改为检查 `side_effects_started` | AJ |
| P0-4 ✅ | `text_patch.apply_unified_diff` 改为"全部 hunk 成功后原子替换" | L |
| P0-5 ✅ | `deploy_ssh` 改为 scp 到同目录临时文件 + `ssh remote mv -f` | X |
| P0-6 ✅ | `init` 删除 `.gitignore` 追加逻辑；`doctor` 删除 `pip config set` 调用 | AS / AT |
| P0-7 ✅ | `retry_counts` 的 key 改为 `(target, retry_kind)` | AK |
| P0-8 ✅ | `mcu_debug_crash.yaml` 的 `collect_physical` 移到 `verify` 之后 | AU |
| P0-9 ✅ | `policy.check` 增加 `source_path` 校验（`scp_put` 的本地源文件必须在 `profile.root` 内，`scp_put` 工具入口同步补校验） | O |
| P0-10 ✅ | `ssh_run` 在 `policy.action == "ask"` 时返回 `policy_denied`，不执行命令；`always_ask` 档必须真的阻止 | AG |
| P0-11 ✅ | `deploy_ssh` 的 `target_dir` 用 `shlex.quote`，或改用 SFTP 的 `mkdir` / `put`（不经过远程 shell） | AA |
| P0-12 ✅ | `default_project_policy_path` 无痕化（返回工具侧 `data/workspaces/<name>_<hash>/policy.yaml`，不在项目目录建 `.aiflow/`） | R4-2 补充 |

### 批次 P1：核心承诺接线（第一轮迭代）

**共同特征：它们不是"bug"，而是"文档承诺了但代码没执行"的功能。不修不会崩溃，但产品价值打折扣。**

| # | 动作 | 对应审计结论 |
|---|---|---|
| P1-1 ✅ | token 预算完全接线（所有 LLM 节点返回 `token_used_delta`） | G |
| P1-2 ✅ | `run_workflow_sync` 启动心跳线程（注意 SQLite 连接不能跨线程） | H |
| P1-3 ✅ | `fn(merged)` 用线程 + `join(timeout)` 包装 | I |
| P1-4 ✅ | `classify_symptom` 增加 schema 校验 + validate-repair-retry | W |
| P1-5 ✅ | `skills/classify_symptom/prompt.md` 增加多标签/unknown 显式规则 | AR |
| P1-6 ✅ | `indexer._chunk_code_file` 升级为函数边界启发式，或接入 tree-sitter | T |
| P1-7 ✅ | `embedder.get_model()` 改为模块级单例缓存 | R |
| P1-8 ✅ | `submit_gate` 调用 `gate.validate_answer` | R4-4 |
| P1-9 ✅ | `gate_type` 语义化（`collect_physical` / `user_execute_script` 从 `review_diff` 改为 `gap_answer`，方案 G） | AP |
| P1-10 ✅ | `start_workflow` 创建任务前调 `workflow_requires` 校验 | AX |
| P1-11 ✅ | `daemon_loop` 的吞异常改为记录 + 连续失败上限（max_failures，默认 5） | A / R3-4 |
| P1-12 ✅ | `retrieve.py` 的 RAG fallback 附加 `warnings` | S |
| P1-13 ✅ | `debug_jlink` 检查 `returncode`；`get_default_script` 不静默回退到 `.uvprojx` 的 `<Device>` | AF / R7-4 |
| P1-14 ✅ | 所有工具失败信息携带"可恢复建议"（`make_failure` 加 `next_actions`；`build` 6 处 / `build_keil` 9 处 / `start_workflow` 不存在时列可用 workflow；其余工具调用点留作延续） | K / R3-5 |
| P1-15 ✅ | `CMakeAdapter.command` 分支去掉 `shell=True`，改 `shlex.split` + argv 列表；含 `;` / `&&` / `|` / `$(` / `` ` `` 等元字符直接拒绝（多命令改用 steps） | Y |
| P1-16 ✅ | `KeilAdapter` 成功判定：构建前删除旧日志，`axf_updated` 为空时不无条件信任 `returncode==0` | Z |
| P1-17 ✅ | `vision.analyze_image` 对 `evidence_quality` 做后置校验（`oscilloscope` + 计数/毛刺问题强制降级为 `suggestive`） | R7-7 |
| P1-18 ✅ | `classify_symptom` 增加评估集（≥100 条口语变体 + 负面样本），标签准确率 ≥ 阈值 | R1-6 |
| P1-19 ✅ | `user_execute_script` 降级到人工前，把自动执行失败的 `errors` 记录到 `state_dict["warnings"]` | AM |

### 批次 P2：一致性与可维护性（常规迭代）

| # | 动作 | 对应审计结论 |
|---|---|---|
| P2-1 ✅ | 删除 `locks.py` 死存根；删除 `graphs/git_merge.py` 死代码 | N / AV |
| P2-2 ✅ | `_SELECT_RULES` / `_STATE_SUMMARIZERS` 移到 workflow YAML（selection 已由 W4-2 外置；summary 渲染器由 YAML `summary` 声明） | J |
| P2-3 ✅ | `init` 的硬编码启发式保留为默认，允许 `profile.scan_hints` 覆盖（write_dirs/readonly_dirs/skip_dirs/project_type） | AW |
| P2-4 ✅ | `DeployAdapter.artifact` 语义统一 | AB |
| P2-5 ✅ | MCP 工具按 namespace 分组（W5-1 已消解：工具面 10 个，达到分组目标，不再拆子 server） | C |
| P2-6 ✅ | `_get_api_key` 只读 `DEEPSEEK_API_KEY` | U |
| P2-7 ✅ | `install.sh` 默认 `EXTRAS="core,dev"`（rag 需 `--with-rag`） | AZ |
| P2-8 ✅ | `DoctorReport` 增加 `info` 状态（`env_*` 用 `info`，不计入 `ok`） | AY |
| P2-9 ✅ | LanceDB 改为 `merge_insert` 增量更新 | V |
| P2-10 ✅ | `generate_breakpoint_script` 的 `snippets` 从 `retrieved["results"]` 拼接；`analyze_crash_logs` 增加独立 `evidence` 参数 | AL / AN |
| P2-11 ✅ | `collect_evidence` 的自动救场信息写入 `collect.serial_fallback` 结构化字段，不拼进 `logs_text` | AO |
| P2-12 ✅ | `redact()` 在 alias 替换后对原始文本单独扫描内置规则 | Q |
| P2-13 ✅ | `git_merge` 的 `ai_suggest` 要么实现，要么移除（选择移除：空壳等同 manual） | AQ |
| P2-14 ✅ | 补 `workflows/git_merge.yaml` 或从 `_SELECT_RULES` 移除 `git_merge`（W4-2 已补 YAML + selection；选链/runner 可跑通） | AV |
| P2-15 ✅ | `mcu-generic` 要么在 `_detect_project_type` 增加识别，要么从 `requires` 移除（选择移除：init 从不产出该类型） | BA |
| P2-16 ✅ | `install.sh` 不再 export `PIP_INDEX_URL`；镜像/用户源经 `pip install -i` 仅作用于本次安装并打印提示 | R9-7 |
| P2-17 ✅ | `resolve_profile_path` 增加 O(1) 索引（`WORKSPACES_DIR/index.json`），避免每次 MCP 工具调用触发线性扫描 | M |
| P2-18 ✅ | `build_qmake` 多个 `.pro` 时返回 `make_failure`，要求用户显式配置 | AC |
| P2-19 ✅ | `serial_read` 用 reader thread + `queue.Queue` 替代主线程轮询，让 `timeout_sec` 语义精确 | AH |
| P2-20 ✅ | `debug_jlink.run_jlink_script` 增加 `start_new_session=True` + 超时 `os.killpg` 清理子进程组 | AI |

**批次内顺序**：P0 全部完成后进入 P1；P1 全部完成后进入 P2。**不要跳批次**——P2 的问题虽然不紧急，但在 P0/P1 未完成时动它们，会掩盖真正的优先级。

### P2 之后：发展路线见 `docs/archive/ROADMAP.md`

**P2 不是终点。** 本章（§8）只覆盖**完善路线**（修已知缺陷，做完即止）。P2 全部完成后，进入**发展路线**——让工具"好用、能组合、能进化"。

**P2 之后的发展路线（阶段 B / C / D / E）不在本文定义**，见 `docs/archive/ROADMAP.md`。关键边界：

- **本文是"完善路线"，改它需要理由**；`docs/archive/ROADMAP.md` 是"发展路线"，可调但四条原想不变。
- **P0/P1/P2 修完前，不要读 ROADMAP**——它只在 P2 快完成、开始规划下一阶段时才需要。**不要因为 ROADMAP 存在就"顺手多做"**（R-Meta-1 无痕 / R1.3 对话边界的精神：做完该做的就停，不加戏）。
- **如果 P0/P1/P2 修复过程中发现某个问题"其实属于发展路线"**（例如"需要 hook 机制才能修好"），先报告指挥官，确认是否调整批次归属，不要顺手把发展路线的活混进完善路线。

---

## 9. 明确不做（防过度设计）

- 不自己训练模型（依托前沿 API）。
- 不做重型可视化 GUI。
- 不做跨机器通信（MCP 本地 stdio 足够）。
- **绝不在核心代码中写死任何特定行业、品牌、芯片、口语化的关键词**（必须配置化，见红线 4）。
- **绝不在用户的项目目录中留下强制残留**（含 `.gitignore` 修改，见红线 1）。
- **不做多 Agent 拆分**（集中式编排是已选择的牺牲，见 `WHAT_IT_IS.md` §5）。
- **不做"更智能的意图推断"**（aiflow 只做被动机执行，CC 是大脑）。
- **不做"永不犯错"的承诺**——只承诺"犯错了能被发现"（可观测、可验证、可回滚）。
- **不做通用 workflow DSL / 通用 workflow engine 扩写**——只保留薄模板（autonomous 可选）。
- **不在默认 MCP 模式调用内部 DS**——evidence-first；autonomous 仅 CLI/daemon/明确需要。
- **不保留 33 个平铺 MCP 工具**——目标 10 个高层工具 + CLI（见 `docs/ROUTE.md` W5）。
- **不把通用代码 RAG 作为默认路径**——先 brief / 符号索引 / case / datasheet（见 `docs/EVIDENCE_AND_RAG.md`）。
- **不复制公司项目进 aiflow；不改公司 `.ewp`/`.uvprojx`/`.gitignore`**——Profile 指向原路径，无痕。

---

_最后更新：2026-11-19｜按真实项目重构运行模型：新增 §1.1（brief/doctor + Profile v2 + adapter/capability + evidence/autonomous + fallback）；§4 指向 `docs/WORKFLOWS.md`；§7 新增 evidence 数据流；§8 指向 `docs/ROUTE.md`（W0-W6），P0/P1/P2 降为质量债；§9 增加"不做通用 workflow DSL / 默认内部 DS / 33 工具 / 通用代码 RAG / 项目复制"。上一版（2026-11-18）：文档体系 CC 原生化 + §2 红线 1 澄清。_
