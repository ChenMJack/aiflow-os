# aiflow 跨公司适用性与长期发展分析（2026-11-27）

> 状态：🔎 战略分析稿（非 L0/L1，不进入接手顺序）
> 目的：二次明确 aiflow 的发展方向——它在不同公司/不同开发模式下能不能用好、该用什么模式、在 AI 快速进步下是否还值得做、长期路线是什么。
> 方法：你的愿景 + 当前文档/代码 + 2026 年公开资料检索。外部数据多为二手/估算，已在文末标注。

---

## 0. 结论先行

### 0.1 一句话判断

**aiflow 只在“嵌入式相关公司”内追求通用，不做互联网/Web 通用。**  
它在 **MCU/裸机/RTOS、嵌入式 Linux/驱动、汽车电子、制造/产测/消费电子** 这些嵌入式行业，以及 **开发/调试/架构/经理/测试** 这些岗位上有真实优势；在普通 Web 业务、单公司长期驻留、平台原生 Agent 已经顺手的场景，它的边际价值有限，容易变成“多一层流程”。

### 0.2 三个强适配 / 三个弱适配

| 强适配 | 原因 |
|---|---|
| **嵌入式 / MCU / 工业控制** | 通用 AI 编码工具不懂 IAR/Keil/JLink/串口/RTOS/硬件验证；aiflow 的执行层 + 证据链是差异化 |
| **强合规 / 离线 / 信创 / 等保** | 平台云工具常被限制；aiflow 的 pointer-only、脱敏、export/purge、离线包有现实价值 |
| **外包 / 咨询 / 多客户 / 跨公司** | 每个客户一套记忆、快速接管、离开时脱敏清理；这是平台账号级记忆不擅长的 |
| **弱适配** | 原因 |
| **普通 Web 业务 / 单公司** | Claude Code/Cursor/Copilot 已经覆盖 onboarding、代码生成、review、测试；aiflow 的角色/剧本容易显得重 |
| **短任务 / 一次性脚本** | 开角色、写 handoff 的成本高于收益；应该用 Lite 模式或直接用平台 |
| **游戏 / 数据科学 / 纯前端** | 工具链和平台生态强，aiflow 的执行层适配收益低 |

### 0.3 aiflow 真正有价值的三个条件

1. 你**确实跨公司/跨项目**，需要把“我的角色、我的记忆、我的思维画像”带走。
2. 公司**不能/不愿意**把代码和上下文都交给云平台，或者工具链是**硬件/工业/离线**的。
3. 项目**生命周期长、证据要求高、交接频繁**；一次性任务不值得上全套。

如果三个条件都不满足，aiflow 应该退化成 **Lite（只做 brief/doctor/collect/记忆）**，不要硬上角色和剧本。

### 0.4 最大风险与最大机会

- **最大风险：平台吸收。** Claude Code/Cursor/Copilot 正在原生提供 subagents、skills、hooks、memory、MCP、后台 agent、企业管控。aiflow 如果重做这些，会被平台吞掉。
- **最大机会：平台不擅长的“个人连续性 + 合规 + 硬件执行 + 证据”。** 这不是模型能力问题，是产品边界问题。
- **战略结论：aiflow 要做“薄薄的个人层”，不要做“另一个 AI 平台”。**

### 0.5 适用范围（指挥官 2026-11-27 确认）

- **目标公司**：只做嵌入式相关公司——消费电子、嵌入式 Linux、驱动、汽车电子、电子、制造、工业等。
- **不目标**：互联网/Web/纯软件通用；不为这些场景做重型适配。
- **不同公司 = 不同行业 + 不同岗位**：可能今天做 MCU 开发，明天做 Linux 驱动，后天做架构/经理。
- **两个维度**：
  - **行业**：`mcu` / `linux` / `automotive` / `manufacturing` / `consumer` / `industrial`；
  - **岗位**：`developer` / `debugger` / `architect` / `manager` / `reviewer` / `tester`。
- **设计原则**：默认核心 + **行业包** + **角色包** + 工具/协议适配器；文件级插件优先，完整插件 SDK 后置。
- **通用性边界**：只在“嵌入式相关公司”内通用；跨行业靠 pack/插件，不靠核心硬编码。

### 0.6 指挥官画像（2026-11-27 确认）

| 维度 | 确认结果 | 设计含义 |
|---|---|---|
| 公司类型 | 只去嵌入式相关公司；2-3 年换一次 | 不做互联网/Web；便携/快速接管/脱敏离开优先 |
| 行业 | Linux 优先；MCU 次之；汽车/制造/消费后置 | `packs/linux` 先做；`packs/mcu` 第二 |
| Linux 重点 | 内核驱动/BSP、内核核心/调试/性能、用户态/Qt/应用 | 三个子包，不先做 Yocto/Buildroot |
| 岗位路径 | 前期开发 → 中期架构/Tech Lead → 后期经理 | 角色包按阶段开放；架构是 12 个月主线 |
| 12 个月重点 | **架构能力（设计/选型/评审）** | `architect` 帽子/角色提前到 Phase 1-2；新增 `architecture_review` |
| 经理定义 | Tech Lead（仍 review/架构，少量代码） | 先做 `tech_lead`，不是 People Manager |
| 任务 vs 学习 | **任务 + 学习并重** | 每次任务 1-3 个 teach-back；定期架构/管理训练 |
| 时间 | 全职直到下一份工作 | 可以推进完整路线，但必须 incremental + stop rule |
| 硬件 | 调试器/烧写器、示波器/逻辑分析仪/电源、CAN/LIN/RS485/串口；软件为主但硬件必要 | 证据链覆盖串口/寄存器/波形/总线/功耗 |
| 文档 | 读现有 + 生成/补全项目文档；不做公司专属规范；默认公认规范 + 开发角色按公司二次完善 | 文档能力 Phase 2；证据链归开发/测试，不归文档 |
| 成功标准 | 接管快、少返工、架构/管理可量化提升、跨公司资产复用；没有单一终点 | 用指标看趋势，不做“完成即成功” |

**一句话画像**：  
**嵌入式行业 × 职业进阶（开发→架构/Tech Lead→经理）的个人操作系统；Linux 优先，架构是未来 12 个月主线；任务与学习并重。**

---

## 1. 2026 的外部环境：什么在 commodity 化

### 1.1 AI 编码工具已经进入“Agent 平台”阶段

截至 2026 年，主流工具已经不是“补全”，而是“能开子任务、能跑后台、能带记忆、能接工具”的平台：

- **Claude Code**：skills、subagents、hooks、MCP、plugins、scheduled tasks、企业席位、长上下文。社区总结的关键区分是：**skills/subagents 是“请求”，hooks 是“保证”**。
- **Cursor**：background/cloud agents、Projects 持久记忆、Automations（定时/事件触发）、企业安全认证、security agents。
- **GitHub Copilot / Codex / 国内 CodeBuddy、通义/文心系**：企业集成、私有化、审计、权限、离线部署。
- **AGENTS.md**：仓库级“给 agent 的说明书”事实标准，2025 年 2 万+ 仓库，2026 年有“6 万+ 仓库、二十多个工具”的说法（估算）。
- **MCP**：工具/数据接入的开放协议；2026 年有“40% 企业采用”的预测（估算），并从 host-to-tool 向 agent-to-agent 扩展。

**含义**：  
“能开子 agent、能读仓库、能写代码、能 review、能带记忆”正在变成基础设施。aiflow 不能把这些当卖点。

### 1.2 开发者信任仍然是“有条件信任”

Stack Overflow 2026 调查的公开摘要显示：

- 约 **48%** 的开发者只在“能容易验证”时信任 AI 输出；
- 只有约 **16%** 把信任扩展到大多数任务；
- 对“重要决策”的信任只有约 **6.6–7%**。

**含义**：  
AI 写得越来越多，但“**验证、证据、可追溯**”仍然是稀缺品。aiflow 的证据链/case/复审不是装饰，是信任基础设施。

### 1.3 上下文与记忆是瓶颈，不是模型智商

2026 年的工程讨论反复出现：

- “context was the bottleneck, not intelligence”；
- “context rot”：上下文没满，可靠性 already 下降；
- 长期记忆的可靠性、冲突、审计仍是研究问题（arXiv 2609.05510 等）；
- 跨会话记忆会带来“记住错的/记住旧的/无法解释”的风险。

**含义**：  
aiflow 的“结构化记忆 + 锚点 + 来源 + 可复评 + 用户确认”方向是对的；但不能做成一个更差的 RAG，必须做**可审计、可删除、可解释**的记忆。

### 1.4 企业约束：数据驻留、私有化、离线、信创/等保

2026 年企业市场的关键词不是“哪个模型更聪明”，而是：

- 数据驻留（EU/印度/行业监管）；
- 私有化/on-prem/air-gapped（IBM Bob 2026 年 10 月宣传 fully air-gapped 部署）；
- 信创适配、等保三级、审计日志、权限控制；
- 国内厂商（CodeBuddy 企业版等）把“私有化 + 信创 + 等保”作为核心卖点。

**含义**：  
aiflow 的“无痕、pointer-only、脱敏、export/purge、离线包”在强合规公司是差异化；但在这些公司，**AI 工具本身可能被禁止**，aiflow 只能作为“确定性执行层/证据层”，不能假设云端 CC 一定可用。

### 1.5 嵌入式/工业：AI 能帮，但硬件验证仍是人

2026 年嵌入式 AI  coding 的共识：

- AI 擅长 boilerplate、代码审查、文档、测试骨架；
- 弱在寄存器/中断/时序/内存约束/实时性/硬件验证；
- 交叉编译、板端验证、JLink/串口/示波器仍是关键；
- 有研究在做“embedded/IoT 专用 agent”（arXiv 2603.19583），但还没成为通用平台能力。

**含义**：  
这是 aiflow 最像“护城河”的地方：**把 AI 的代码能力和真实硬件证据接起来**。通用平台短期不会为 IAR/Keil/JLink/串口/工控做深。

---

## 2. aiflow 到底是什么（以及不是什么）

### 2.1 它是什么

**aiflow = 个人跨公司/跨项目的“项目操作系统”外壳：**

- **记忆**：项目事实、决策、需求、规范、case、references、thinking-profile；
- **角色/剧本**：把“怎么分析/怎么问/怎么开发/怎么复审/怎么调试”固化成可复用资产；
- **交接**：state/handoff/events，让换会话、换角色、隔天继续能接上；
- **执行层**：build/run/deploy/serial/debug/logs/collect + profile/adapter/policy；
- **证据**：ToolResult、artifact、evidence_id、case；
- **边界**：无痕、pointer-only、脱敏、export/purge。

### 2.2 它不是什么

- 不是模型，不是 IDE，不是通用 agent 框架；
- 不是 workflow DSL/执行器；
- 不是 RAG 系统；
- 不是团队协作平台；
- 不是“自动写代码”的替代品；
- 不是要跟 Claude Code/Cursor 拼“谁更会写代码”。

### 2.3 正确的分工

```text
大脑：Claude Code / Cursor / Codex / 本地模型（会越来越强）
手：  aiflow 执行层（build/flash/serial/debug/collect）
记忆：aiflow vault（结构化、可审计、可带走）
协议：aiflow roles/playbooks/state/handoff（把流程变成可复用资产）
边界：aiflow policy/no-trace/redact/export/purge
```

**一句话**：  
**aiflow 不跟平台比聪明，跟平台比“记得住、带得走、说得清、碰得到硬件、不污染公司”。**

---

## 3. 公司类型 × aiflow 适配矩阵

> 说明：这是“典型画像”，不是绝对分类；同一公司可能同时属于多类。

| 公司/团队类型 | 流程刚性 | 数据敏感 | 工具链 | AI 政策 | 推荐模式 | aiflow 价值 | 主要风险 |
|---|---|---|---|---|---|---|---|
| 互联网产品（非目标，仅对比） | 低-中 | 中 | Git/云/微服务 | 开放 | — | 不在目标范围 | 平台原生工具已够用；不为它优化 |
| 大型企业/银行/电信/政府 | 高 | 高 | 私有云/信创/等保 | 受限 | `compliance` | 无痕、证据、离线、审计、purge | AI 可能被禁；集成/采购门槛 |
| 嵌入式/MCU | 中 | 中-高 | IAR/Keil/JLink/串口/RTOS | 中 | `field` | 硬件执行 + 证据 + case，差异化最大 | 工具链碎片化；维护 adapter 成本 |
| 工业自动化/PLC/机器人 | 高 | 高 | CODESYS/TwinCAT/Windows | 中-低 | `field` / `compliance` | 现场证据、调试记录、离线 | AI 对 IEC 61131 支持弱；安全认证 |
| 汽车/AUTOSAR | 很高 | 高 | Vector/ASPICE/ISO 26262 | 受限 | `compliance` / `architecture` | 需求追溯、证据、评审、文档 | 流程重；工具链封闭；AI 限制 |
| 初创/小团队 | 低 | 低-中 | GitHub/云 | 开放 | `lite` / `standard` | 快速接管、少重复 | 角色/剧本可能过度设计 |
| 外包/咨询/多客户 | 中 | 高 | 客户各异 | 客户决定 | `consulting` | 每客户隔离、快速接管、脱敏离开 | 合规/泄密；上下文切换成本 |
| 传统企业 IT（Java/.NET） | 高 | 中-高 | SVN/Perforce/单体 | 中 | `lite` / `compliance` | onboarding、证据、文档 | 工具链老；AI 政策保守 |
| 游戏/引擎 | 中 | 中 | Perforce/Unity/Unreal | 开放 | `lite` | 有限；平台/引擎工具更强 | 资产大、构建重；适配收益低 |
| 数据/ML | 低-中 | 中 | Notebook/GPU | 开放 | `lite` | 有限；实验管理不是 aiflow 强项 | 与平台/实验工具重叠 |
| 开源/个人 | 低 | 低 | GitHub/云 | 开放 | `personal` | 全量角色/记忆/跨项目复用 | 过度工程；维护成本 |
| 国防/航空航天 | 很高 | 极高 | 自研/离线 | 禁止/极受限 | `compliance` | 离线、证据、审计（若允许） | 安全审查；工具准入；不能云 |

### 3.1 逐类简析

**互联网产品公司**  
aiflow 的最佳用法不是“替代 Cursor/Claude Code”，而是“个人记忆 + 接管 playbook + review 检查表”。如果团队已经有成熟的 agent/CI，aiflow 只做 `standard` 的轻量层；不要上重型编排。

**大型企业/金融/电信/政府**  
价值在“合规 + 证据 + 离线 + 可清理”。但 AI 工具可能被禁止；aiflow 要能退化成“确定性 CLI + 证据包”，不依赖云模型。`compliance` 模式必须默认 pointer-only、脱敏、审计、export/purge。

**嵌入式/MCU**  
aiflow 最该深耕的场景。通用 AI 不懂 IAR/Keil/JLink/串口/RTOS/硬件验证；aiflow 的 build/flash/serial/debug/collect/case 是真实差异。`field` 模式应默认开启证据链、case、硬件确认。

**工业自动化/PLC/机器人**  
与嵌入式类似，但工具链更封闭、安全要求更高。aiflow 先做“现场证据/调试记录/离线”，不要承诺自动生成 IEC 61131；需要 adapter 生态。

**汽车/AUTOSAR**  
流程和追溯是核心；aiflow 的价值在 requirement/evidence/review/文档，而不是代码生成。`compliance` + `architecture` 组合；需要与 Vector/ASPICE 工具链对接（后置）。

**初创/小团队**  
用 `lite` 或 `standard`；不要一开始上 8 个角色。先证明“接管快、少重复问、review 有用”。

**外包/咨询/多客户**  
aiflow 的高价值场景：每个客户一套 vault、快速 onboarding、离开时 export/purge、不交叉污染。`consulting` 模式应强制 per-client 隔离和脱敏。

**传统企业 IT**  
工具链老、流程重、AI 政策保守；aiflow 先做 `lite`（brief/doctor/collect/文档），不要假设 Git/云/CI。

**游戏/数据/ML**  
不是主战场；用 `lite` 或直接用平台。不要为它们做重型 adapter。

**开源/个人**  
`personal` 模式；可以全量角色/剧本/记忆；也是你迭代角色/剧本的最佳试验场。

**国防/航空航天**  
如果允许工具，`compliance` 是唯一选择；离线、审计、无云、无复制。否则 aiflow 只能做本地确定性工具层。

---

## 4. aiflow 的 7 种模式

> 模式不是“产品功能”，是“项目级配置”：同一套 aiflow，按公司/项目切换行为。

### 4.1 模式定义

| 模式 | 用途 | 默认能力 | 默认禁止 |
|---|---|---|---|
| **Lite** | 小任务/强限制/平台原生足够 | brief/doctor/collect/记忆；不强制角色 | 角色编排、重 handoff |
| **Standard** | 日常功能开发 | conductor + 4 roles + 2 playbooks | 自动 deploy/commit |
| **Field** | 嵌入式/硬件/现场调试 | debug_crash、serial/debug/logs/collect、case | 无证据的“猜代码” |
| **Architecture** | 新项目/架构/迁移 | product/architect、scaffold（授权）、文档 | 未授权写项目 |
| **Compliance** | 强合规/离线/审计 | pointer-only、脱敏、export/purge、离线包 | 云同步、复制代码、未授权文档 |
| **Consulting** | 多客户/外包 | per-client vault、快速 onboarding、export/purge | 跨客户记忆混用 |
| **Personal** | 个人/开源 | 全量角色/剧本/记忆；可选 docs copy | 公司数据混入 |

### 4.2 模式选择

建议放在项目 `state.yaml` / `profile`：

```yaml
# Phase 1 必需（ADR-069）
mode: lite | standard | field | architecture | compliance | consulting | personal
industry: linux | mcu | automotive | manufacturing | consumer | industrial
role: project-analyst | requirement | developer | debugger | reviewer | architect | tech_lead | mentor | manager | tester | product | user | git

# Phase 2+ 可选维度（未进 ADR-069，先不做）
# autonomy: manual | assisted | role_driven
# data_policy: pointer_only | derived_memory | local_docs | local_copy_authorized
# network: online | offline | air_gapped
# toolchain: web | enterprise | embedded | industrial | automotive | game | data
```

规则：
- **Phase 1 只要求 `mode/industry/role`**；其余维度 Phase 2+ 再评估。
- 第一次项目对话显式选模式；默认 `standard`，强合规默认 `compliance`，嵌入式默认 `field`。
- 模式变更要记录在 `state.route_overrides` / `decisions.md`。
- 模式只影响“默认角色/剧本/预算/数据策略”，不改变执行层能力。
- **Lite 是逃生舱**：任何模式都可以临时降级到 Lite，避免流程压过任务。

### 4.3 公司类型 → 默认模式

| 公司/项目 | 默认模式 | 可升级 |
|---|---|---|
| 互联网产品 | `standard` | `lite` / `architecture` |
| 大型企业/金融/政府 | `compliance` | `standard`（若允许） |
| 嵌入式/MCU | `field` | `standard` |
| 工业/PLC/机器人 | `field` | `compliance` |
| 汽车/AUTOSAR | `compliance` | `architecture` |
| 初创 | `lite` | `standard` |
| 外包/咨询 | `consulting` | `standard` |
| 传统 IT | `lite` | `compliance` |
| 游戏/数据/ML | `lite` | — |
| 开源/个人 | `personal` | `standard` |
| 国防/航空航天 | `compliance` | — |

### 4.4 行业包 × 角色包（默认 + 插件/模块）

**默认核心**：substrate + roles/playbooks/state/handoff/vault + 基础 profile/adapter/policy。

**行业包**（可插拔；**Linux 优先，MCU 第二**）：
- `packs/linux`（Phase 1 第一优先）：
  - `linux/driver-bsp`：kernel module、device tree、driver model、bring-up、外设驱动；
  - `linux/kernel-debug`：调度/内存/锁、ftrace/perf、crash、稳定性；
  - `linux/userspace-qt`：Qt、IPC、systemd、多进程、GUI；
  - `linux/system-integration`：Yocto/Buildroot/启动链（后置，按项目触发）。
- `packs/mcu`（Phase 2 第二优先；现有 MCU adapter 在 Phase 1 仍可用）：IAR/Keil/GCC、JLink/OpenOCD/ST-Link、串口、RTOS、低功耗、看门狗；
- `packs/automotive`：CAN/LIN、UDS/DoIP、AUTOSAR、ISO 26262/ASPICE 检查表（后置）；
- `packs/manufacturing`：产测夹具、串口协议、校准、老化/压力、报告模板（后置）；
- `packs/consumer`：BLE/RF/低功耗/认证/成本检查表（后置）；
- `packs/industrial`：PLC/Modbus/RS485/安全（后置）。

**角色包**（可插拔；按职业阶段开放）：
- Phase 1 核心 4 roles：`project-analyst` / `requirement` / `developer` / `reviewer`；`debugger` 是 developer 帽子；`architect` 是帽子；
- Phase 1-2：`architect` 帽子；Phase 2：`architect` 正式角色 + `tech_lead`（架构+评审+少量代码）；
- Phase 2：`mentor`（提问/出题/复盘/设计评审模拟）；`tester`（Phase 3 实现）；
- Phase 2-3：`manager`（People Manager；你当前更接近 Tech Lead，先不做重 Manager）。
- 每个角色 = `role.yaml` + `SKILL.md` + `CHANGELOG.md` + `evals/`。

**适配器插件**：
- 构建/烧写/调试/协议/文档五类；新增只加文件，不改核心（见 `docs/extending.md`）。

**插件契约（先文件级，SDK 后置）**：
- `pack.yaml`：name/version/industry/roles/adapters/playbooks/requires；
- 只通过文件被加载；不做动态代码执行；
- 每个 pack 带契约测试；不合规不加载。

**优先级**：Linux（driver/BSP + kernel-debug + userspace/Qt）→ MCU → 汽车/制造/消费（按真实项目触发，不提前堆）。

### 4.5 职业进阶层（Career / Learning）

> 你的定位是“任务 + 学习并重”，12 个月主线是**架构能力**，路径是开发 → 架构/Tech Lead → 经理。

**目标**：aiflow 不只是把活干完，还要把每个项目变成你的能力证据。

**资产布局**：

```text
vault/personal/career/
├── competency-map.md     # 行业 × 能力 × 深度等级（Linux/MCU/架构/管理）
├── learning-plan.md      # 12 个月 / 季度目标与缺口
├── architecture/         # 设计案例、模式、ADRs、权衡记录
├── management/           # 需求/计划/风险/干系人（Phase 2-3）
├── reflections/          # 任务复盘、teach-back、错误库
└── questions/            # 未解决问题、间隔复习
```

**学习闭环**：

1. **每次任务结束**：1-3 个 teach-back 问题 + 1 个“架构视角”（边界/接口/权衡/失败模式）+ 1 个“跨行业对比”（MCU/Linux/汽车/制造差异）。
2. **每周**：一次架构/管理小训练（设计评审、故障复盘、需求拆解、风险清单）。
3. **每季度**：更新 `competency-map.md` / `learning-plan.md`；对比“实际做过什么”和“目标岗位要求什么”。
4. **Mentor 角色（Phase 2）**：苏格拉底式提问、出题、模拟设计评审/面试、指出盲区；不是直接给答案。
5. **Tech Lead 角色（Phase 2）**：架构 + 评审 + 少量代码；比纯 developer 多“决策/权衡/风险/沟通”。
6. **Manager 角色（Phase 2-3）**：需求/计划/风险/干系人/决策记录；你当前更接近 Tech Lead，先不重做 People Manager。

**边界**：
- 学习层是**可选**的；Lite/紧急任务可以只做任务，不做复盘。
- 复盘只记录“可复用的理解/决策/错误”，不存聊天全文。
- 公司机密不进 `career/`；只放派生经验/模式/脱敏案例。

### 4.6 文档 vs 证据链（不要混）

| 类别 | 内容 | 归属 | 工具 |
|---|---|---|---|
| **文档** | PDF/Word/Excel、Confluence/Wiki、原理图/BOM/器件手册、DOORS/需求/测试报告 | 知识/沟通 | `reference`/`RAG`/文档生成 |
| **证据链** | 构建退出码、串口日志、寄存器、波形、CAN 报文、core dump、测试结果 | 开发/测试 | `collect`/`serial`/`debug`/`logs`/`measurement`/`case` |

- 文档：读现有 + **生成/补全项目文档**（需求/设计/接口/测试/决策）。
- 公司规范：不做“公司专属规范包”；用 aiflow 默认公认规范；公司有具体规范时，由 developer 角色**按公司二次完善**。
- 证据链：属于开发/测试，不属于文档；复审/调试引用 evidence/artifact，不靠“文档描述”。

---

## 5. aiflow 真正有用的地方（以及不有用的地方）

### 5.1 有用的地方

1. **跨公司连续性**：角色、剧本、thinking-profile、项目记忆可带走；平台账号记忆通常绑定账号/仓库/组织。
2. **无痕/合规**：pointer-only、derived memory、redaction、export/purge；这在强合规公司是刚需。
3. **硬件/嵌入式执行**：build/flash/serial/debug/core/JLink/Keil/IAR/CAN；通用 agent 短期不会做深。
4. **证据/审计**：ToolResult、artifact、evidence_id、case；AI 输出可验证、可追溯。
5. **角色/交接纪律**：需求→开发→复审→git 的契约化；减少“AI 说完成了但其实没验证”。
6. **离线/air-gapped**：本地模型/wheels/RAG/CLI；不依赖云。
7. **多客户隔离**：外包/咨询的 per-client vault、快速接管、脱敏离开。
8. **个人思维模型**：teach-back + thinking-profile，让输出符合你的理解方式，而不是通用总结。

### 5.2 不有用的地方

- 普通 Web 业务、单公司、平台原生 agent 已经顺手：aiflow 的角色/剧本是额外开销。
- 短任务/一次性脚本：Lite 或直接用平台。
- 纯代码生成/补全：平台更强。
- 纯 RAG/代码搜索：平台/IDE 更强。
- 团队协作/多人共享：aiflow 是个人工具，不要做团队平台。
- 全自动无人值守：你的原则是“关键决定由你确认”，不要走全自动路线。

---

## 6. 是否值得做：成本/收益与停止条件

### 6.1 收益

- 减少重复接管/重复问背景的时间；
- 减少“AI 说完成但没验证”的返工；
- 跨公司/跨项目可复用；
- 强合规场景可解释、可清理；
- 硬件场景能把 AI 和真实证据接起来；
- 长期形成个人角色/记忆资产。

### 6.2 成本

- 维护成本：MCP/CLI/adapter/roles/playbooks/测试；
- 使用成本：角色/交接/证据比“直接聊”慢；
- 合规成本：记忆/导出/purge/脱敏必须做对；
- 平台变化成本：CC/Cursor/MCP 每年都在变；
- 机会成本：这些时间本可以用来做项目/学技术。

### 6.3 值得做的条件

- 你未来 2-3 年确实会跨公司/跨项目；
- 你经常遇到嵌入式/工业/合规/离线场景；
- 你愿意维护一套个人工具，并接受它“前期慢、后期省”；
- 你能坚持“Lite 优先”，不让流程压过任务。

### 6.4 不值得做的条件 / 停止条件

- 你长期在一家公司、一个项目、平台原生 agent 足够；
- 维护时间 > 节省时间（连续 3 个月）；
- 公司禁止任何外部 AI/记忆工具，且没有本地替代；
- 平台已经原生覆盖你 80% 的场景；
- 角色/剧本长期使用率 < 20%（说明过度设计）。

**建议**：每 6 个月做一次“platform watch”，用这 5 条决定“继续/收缩/冻结”。

---

## 7. 面对 AI 快速进步：aiflow 的生存策略

### 7.1 平台会吸收什么

- subagents / skills / hooks / memory / MCP / 后台 agent / code review / test generation / plan mode / repo instructions。
- 这些**不要重做**；用平台原生能力，aiflow 只做“平台没有的”。

### 7.2 aiflow 应该守住什么

1. **个人连续性**：跨公司/跨账号/跨平台的记忆与角色。
2. **合规边界**：pointer-only、脱敏、export/purge、离线。
3. **硬件执行**：真实工具链/板子/串口/调试器。
4. **证据/审计**：确定性结果、artifact、case。
5. **个人思维模型**：teach-back + thinking-profile。
6. **薄协议**：state/handoff/role/playbook 作为文件，不做重运行时。

### 7.3 设计原则（防被平台吞掉）

- **Thin core, fat files**：角色/剧本/模式/配置都是文件；核心只做加载/调度/执行。
- **Agent-agnostic**：MCP + CLI + Markdown；conductor skill 可移植到 CC/Cursor/Codex/本地 agent。
- **Platform-native first**：能用平台 subagent/skill/hook/memory，就不自己造。
- **Pointer-first / evidence-first**：不复制代码；证据可追溯。
- **Modes, not one workflow**：Lite/Standard/Field/Compliance/Consulting/Personal。
- **Measure and prune**：每个功能必须证明使用率；每 6 个月砍一次。
- **Human control**：teach-back、gate、确认；不做全自动。

### 7.4 反模式（会害死 aiflow）

- 做通用 agent 框架/工作流 DSL；
- 做重型 GUI 编辑器（先做只读看板）；
- 做自己的 RAG/向量库/模型路由；
- 追求“全自动写代码/全自动修复”；
- 把公司代码/文档大量复制进个人工具；
- 角色/剧本越加越多，但没有评估和使用数据；
- 深度绑定某一个 IDE/模型/API；
- 为了“看起来完整”而维护用不到的功能。

---

## 8. 路线图（v4.1 → v5）

### 8.1 近期（Phase -1 / Phase 0 / Phase 1）

- **Phase -1**：验证 conductor/subagent/零写入/state/handoff/patch+diff；场地用 Linux/Qt 或 MCU 真实项目。
- **Phase 0**：纸面协议：vault/roles/playbooks/state/handoff/project attach 契约（CLI Phase 1）/modes；`packs/linux` 目录/契约（mcu 只做纸面，Phase 2 实现）；career 资产 schema。
- **Phase 1**：
  - **Linux pack 第一优先**：driver/BSP、kernel-debug、userspace/Qt；
  - **4 roles**：project-analyst / requirement / developer / reviewer；debug 用 developer 帽子；另有 `architect` 帽子；
  - **2 主闭环**：`existing_code_onboarding` + `feature_development`；
  - **`architecture_review`**（Phase 1-2）：读现有系统 → 架构图/边界/接口/权衡/风险/选项；
  - conductor skill + project attach + vault 迁移；
  - **最小 Career 闭环**：teach-back + thinking-profile + 每次任务的“架构视角”；
  - 跑通一个真实项目（优先 Linux）。
- **模式**：Phase 1 先实现 `lite` / `standard`；`field` Phase 1-2；`architecture` Phase 1-2（review）/ Phase 3（new project）；`compliance` / `consulting` Phase 2-3；`personal` Phase 1-2。

### 8.2 中期（Phase 2 / Phase 3）

- **Phase 2**：
  - `architect` 正式角色 + `tech_lead`（架构+评审+少量代码）；
  - **Career 层**：competency-map / learning-plan / reflections / questions；`mentor` 角色（出题/复盘/设计评审模拟）；
  - **文档生成/补全**：需求/设计/接口/测试/决策；不做公司专属规范包；
  - **MCU pack** 第二优先；
  - debug/field 深化、review 质量、memory 检索、看板、第二项目、角色评估、需求/用户评审；
  - `compliance` / `consulting` 模式。
- **Phase 3**：
  - `manager`（People Manager）/ `tester` 完整实现；汽车/制造/消费 pack；
  - `new_project_architecture` / scaffold；
  - git 模板、export/import、offline/air-gapped、多客户隔离、加密/脱敏。
- **模式**：补齐 `compliance` / `consulting` / `architecture`；模式自动推荐（基于项目特征，但需你确认）。

> **架构优先说明**：未来 12 个月主线是架构，所以 `architect` 帽子/角色和 `architecture_review` 提前到 Phase 1-2；`new_project_architecture`（从零建新项目）仍在 Phase 3。

### 8.3 长期（v5）

**目标：personal, portable, agent-agnostic 的“项目操作系统薄层”。**

- 模型/IDE 可换：CC/Cursor/Codex/本地模型都能用；
- 记忆可导出/导入/加密/审计；
- 角色/剧本/模式作为个人资产库；
- 硬件 adapter 生态（IAR/Keil/JLink/OpenOCD/串口/CAN/PLC）；
- 离线/air-gapped 完整可用；
- 只读看板 + 可选轻编辑器；
- 多客户/多公司隔离；
- 评估体系（角色/剧本/模式的使用率/返工率/成本）。

### 8.4 明确不做的长期项

- 通用 agent 框架/工作流 DSL；
- 自己的模型/推理服务；
- 重型 GUI/团队协作平台；
- 全自动无人值守；
- 与平台拼代码生成/补全；
- 大规模复制公司代码/文档。

---

## 9. 评估指标（决定继续/收缩）

| 指标 | 目标 | 说明 |
|---|---|---|
| 首次接管到可用时间 | 逐项目下降 | brief/doctor/project attach |
| 重复背景问题数 | 逐项目下降 | 记忆/thinking-profile 是否有效 |
| 复审返工率 | 下降 | 角色/证据/规范是否有效 |
| 证据覆盖率 | 上升 | 结论有多少引用 evidence/artifact |
| 零写入事故 | 0 | 硬红线 |
| token/时间成本 | 可接受 | 角色/剧本是否过重 |
| 跨项目复用率 | 上升 | roles/playbooks/memory 复用 |
| 维护时间/月 | 可控 | 超过收益就收缩 |
| 模式使用分布 | Lite 为主或合理 | 如果 Standard 很少用，说明角色过重 |
| 能力地图覆盖率 | 逐季度上升 | Linux/架构/管理能力项有多少有证据 |
| 架构决策质量 | 上升 | 设计评审发现的问题数/返工率/决策记录完整度 |
| 跨行业对比笔记 | 逐季度增加 | MCU/Linux/汽车/制造的差异是否被记录 |
| 复盘/teach-back 完成率 | ≥ 70% | 任务后是否真的复盘；低于则学习层过重 |
| pack 使用率 | 合理 | 哪些行业包真的被用；不用就砍 |

---

## 10. 最终判断

**aiflow 值得做，但要做“嵌入式行业 + 职业进阶”的窄而深，不要做“全行业大而全”。**

- **强场景**：Linux/驱动/BSP、MCU/RTOS、嵌入式 Qt、强合规/离线、外包/多客户、跨公司连续性、开发→架构→Tech Lead 的进阶。
- **弱场景 / 非目标**：互联网/Web、纯软件通用、短任务、平台原生已够用。
- **核心差异**：不是“更会写代码”，而是“**记得住、带得走、说得清、碰得到硬件、不污染公司、还能帮你变强**”。
- **最大风险**：平台吸收 + 维护成本 + 合规风险 + 学习层过重。
- **生存策略**：薄核心、文件化、agent-agnostic、平台原生优先、模式化、行业包/角色包、可裁剪、每 6 个月平台观察。
- **路线**：Linux 优先；Phase -1/0/1 先跑通最小闭环 + 架构帽子；Phase 2/3 补 MCU/架构/职业层/合规/咨询；v5 做“可移植的嵌入式个人项目操作系统薄层”。

**一句话**：  
**aiflow 不应该成为“另一个 AI 编程平台”，而应该成为“你个人跨嵌入式公司、跨项目、跨模型、从开发走向架构/Tech Lead 的那一层薄薄的操作系统”。**

---

## 11. 资料来源（2026-11 检索，部分为二手/估算）

- Stack Overflow Developer Survey 2026（AI/trust 数据）：https://survey.stackoverflow.co/2026/ai
- Gartner：2026 首个 Enterprise AI Coding Agents Magic Quadrant / 企业 AI coding agent 相关材料（二手报道）：https://www.gartner.com/en/documents/7888877
- MCP 官方规范：https://modelcontextprotocol.io/specification/draft
- MCP 企业采用预测（估算）：https://crashbytes.com/predictions/model-context-protocol-mcp-40-percent-enterprise-adoption-q3-2026
- AGENTS.md：https://agents.md/
- AGENTS.md 采用/研究（二手）：https://techwithibrahim.medium.com/top-ai-agent-standards-to-know-in-2026-c4a53f4b6bfd
- Claude Code 新特性/企业（官方 What's New，二手总结）：https://code.claude.com/docs/en/whats-new/2026-w27
- Claude Code skills/subagents/hooks 指南（二手）：https://alexop.dev/posts/understanding-claude-code-full-stack/
- Cursor Enterprise（官方）：https://cursor.com/enterprise
- Cursor Projects/背景 agent/记忆（二手）：https://explainx.ai/blog/cursor-projects-persistent-agents-september-2026
- IBM Bob air-gapped（二手报道）：https://www.readsignal.io/article/ibm-bob-self-hosted-air-gapped-enterprise-coding-agent-2026
- 企业数据驻留（二手）：https://safeguard.sh/resources/blog/enterprise-ai-data-residency-requirements
- 嵌入式 AI 约束（二手 + arXiv）：https://azmx.ai/blog/ai-for-embedded-systems-development-guide
- Skilled AI Agents for Embedded/IoT（arXiv 2603.19583）：https://arxiv.org/html/2603.19583v1
- 长期 agent 记忆可靠性（arXiv 2609.05510）：https://arxiv.org/abs/2609.05510
- 国内企业私有化/信创/等保（二手）：https://cloud.baidu.com/article/9871064
- 国内 AI 编程平台盘点（二手）：https://aicoding.csdn.net/6a66a8c310ee7a33f292ae9c.html

> 注：部分 2026 数据来自二手博客/厂商内容，具体百分比（如 MCP 40%、AGENTS.md 6 万仓库、SO 48%/16%）应视为**方向性估算**，不是审计级数据；做正式决策时应回到原始报告/官方文档复核。

---

_最后更新：2026-11-27｜战略分析稿；含指挥官画像、嵌入式范围收窄、行业包×角色包、Career 层；非 L0/L1。_