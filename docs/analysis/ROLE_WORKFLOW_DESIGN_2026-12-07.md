# 角色 / 工作流设计分析（2026-12-07）

> 层级：分析稿（非基线）｜状态：设计提案，未实现
> 场景：D8007 模拟 Round 1/2 + `vault/roles/*` 契约复核
> 目的：把用户对角色/workflow 的真实想法、模拟证据、当前差距和实施方案固定下来，供后续 CC 直接接手，避免重复解释。

---

## 0. 一句话

aiflow 的 flow 方向是对的：**用户口语需求 → 主 CC 选剧本 → 角色按契约产出 artifact → 下一角色只读 artifact**。  
当前问题不是“要不要角色”，而是**角色 skill 管线没有真正接上**：`role_start` 的 `skills=[]`、`role.yaml` 没有 `skills` 字段、`model`/`recommended_tools` 没有传给孙 CC、主 CC 只传 `role.yaml` 不传 `SKILL.md`，于是主 CC 只能自己写很长的 prompt；再加上小改动走了过重的 `feature_development`，成本被放大。

---

## 1. 用户口述的目标模型

> 用户原话摘要（2026-12-07）：
> - 用户口语化说需求；主 CC 根据需求判断剧本/角色。
> - 主 CC 把**原话**给 requirement；requirement 读完稍作优化，**关键部分原话保留**，把口语/不清晰的话改成 CC/AI 更容易理解、可执行的需求。
> - 如果需求不清晰，requirement 再问用户；如果清晰，就不再问。
> - developer 不只看单文件：调用、被调用、函数声明、变量声明、关联文件都要按需分析，不是扫全仓库。
> - reviewer 不固定只做“开发后代码复审”：也可能开发前做**需求复审**；顺序由剧本/公司/UI 排布决定。
> - 走角色是好的规范性；每个角色都有产物给下一个角色，这才是 aiflow 的 “flow”。
> - 角色 skill 需要持续优化；用户会通过可视化 UI 改角色/剧本/顺序，让 skill 越来越契合。
> - 后续还有编译/运行/部署角色；最初的 project-analyst 要对项目做针对性分析、写 profile、缺板子 IP 等物理事实时问用户，并记录。
> - 当前主要问题是“我们没做好”，不是方向错。

```text
你（口语需求）
  → 主 CC（conductor skill：读索引、选剧本、批量转述、应用/验证）
    → requirement（原话保留 + 优化成 AI 可执行需求；不清楚才问）
      → developer（依赖邻域分析：调用/被调用/声明/头文件/配置；有界；patch + impact）
        → reviewer（按剧本/公司配置：需求复审 or 代码复审；可前可后）
          → conductor（应用 patch、build/run/deploy、handoff/memory）
```

**每个阶段都必须有 artifact；下一角色只读 artifact，不读上一角色聊天。** 这是 flow 的核心。

---

## 2. 模拟证据（2026-12-07）

### 2.1 A/B 成本

| 项 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| Round 1（winComputerMenu） | 105.5k tokens / 77 calls / 309.6s | 58.7k / 31 / 144.2s |
| Round 2（winPlcToosMenu） | **129.2k / 76 / 584.4s** | **56.2k / 19 / 66.2s** |
| host 固件 | `dec3d1cb…` | `dec3d1cb…`（字节相同） |
| 角色 | Round 2 有 3 个真实孙 CC | 无 |
| memory | Round 2 +5 条，active 63 | 只有 `session1.md`/`session2.md` |
| 交付物 | 8 handoff + review + 2 次 build | 2 份笔记 + 1 次 build |

### 2.2 A Round 2 的时间分布

| 阶段/角色 | 耗时 |
|---|---:|
| requirement 孙 CC | 176s |
| developer 孙 CC | 155s |
| reviewer 孙 CC | 72s |
| **角色合计** | **403s（约 69%）** |
| 主 CC 恢复/编排/build/handoff/memory/报告 | ~181s |
| **A 总计** | **584s** |

### 2.3 关键证据：角色 skill 没接上

- `events.jsonl` 的 Round 2 `role_start`：
  - 三个角色 `skills` 都是 `[]`；
  - `declared_tools` 统一是 `["read", "grep"]`，不是 role.yaml 的 `recommended_tools`。
- `role.yaml` 的 requirement/developer/reviewer **没有 `skills:` 字段**（ROLES.md 示例里有，实际没有）。
- `vault/skills/` 只有 `docs-first`、`rules-extraction`；没有角色 skill。
- `~/.claude/skills` 只有 `aiflow-role-architect/developer/qa`；requirement/reviewer 没有 CC 角色 skill。
- 主 CC 给孙 CC 的 prompt 写的是“角色契约（摘自 `vault/roles/<role>/role.yaml`）”，没有传 `SKILL.md`。
- Agent 调用没有 `model` 参数；`role.yaml` 的 `model: strong/fast` 只记录在 `role_contract`，没有传给孙 CC。
- 主 CC prompt 很长：塞了上一任务背景、参考文件、必读清单；孙 CC 又自己读一遍代码，时间和 token 重复。

### 2.4 模拟方法本身的问题

- B 不是“无记忆”：Round 1 让它写了 `session1.md`（含构建命令/影响面），Round 2 让它先读笔记。B 的 66s 是“纯 CC + 自写笔记”。
- A 被明确要求“按角色流程”；B 没有；A 还做了 target build，B 只 host build。  
  → 这次不是同流程对照，不能直接得出“aiflow 比纯 CC 慢 8.8×”的一般结论；只能说“这次完整角色流程比直接改慢 8.8×”。
- 真正公平的对照应至少分两组：
  1. **最小路径**：A 用 `quick_change`（1 stage，无角色） vs B 无笔记、从零；
  2. **同交付物**：A 完整角色流程 vs B 也写 requirement/review/code-notes/handoff。
- 记录：`memory-first` 的 launcher 陷阱在 Round 1 导致 A 的 memory 0 条；Round 2 修 launcher 后 memory 正常（+5）。这不是角色问题，但会污染记忆对比。

---

## 3. 当前角色契约（requirement / developer / reviewer）

### 3.1 requirement

| 项 | 当前值 |
|---|---|
| purpose | 用户原话 → 可开发、可验收的需求，显式列未决项 |
| inputs | state / decisions / glossary / standards / 用户原话 |
| outputs | `requirement.md`、`summary.md` |
| read_first | state / decisions / glossary / standards / thinking-profile |
| forbidden | 写项目、实现代码、deploy、commit、push |
| recommended_tools | knowledge / reference / retrieve |
| stop | 15 calls / 20 分钟 |
| model | strong |

### 3.2 developer

| 项 | 当前值 |
|---|---|
| purpose | 在证据与需求上做最小改动，返回可复审 patch + 代码笔记 |
| inputs | requirement / code-map / decisions / 有界源码清单 / thinking-profile |
| outputs | `impact.md`、`diff.patch`、`code-notes.md`、`debug-notes.md` |
| read_first | standards / requirement / decisions / thinking-profile / 相关源码 |
| forbidden | 直接写项目、commit、push、deploy、flash、跳过 build/run |
| recommended_tools | retrieve / brief / analyze |
| stop | 30 calls / 40 分钟 |
| model | strong |

### 3.3 reviewer

| 项 | 当前值 |
|---|---|
| purpose | 只读复审权威 diff，独立判断是否符合需求、边界与规范 |
| inputs | requirement / authoritative.diff / code-notes / standards / decisions |
| outputs | `review.md` |
| read_first | requirement / authoritative.diff / standards / decisions / code-notes |
| tools | read / grep；`read_only: true` |
| forbidden | 改代码、应用 patch、写项目、deploy、commit、push |
| stop | 15 calls / 20 分钟 |
| model | fast |

### 3.4 conductor（主 CC）

- 读 `role.yaml`，派只读子 agent；
- 只传 role.yaml、bounded 输入、输出契约、提问协议、预算、禁止项；
- 应用 patch、跑 build、写 handoff/state/events；
- `feature_development` 4 stage + git；另有 `small_change` / `quick_change`。

---

## 4. 用户确认的角色设计

### 4.1 requirement：需求澄清 + 规范化

- **输入**：用户原话（verbatim）+ 相关 docs/handoff；默认**不读实现代码**，除非用户显式要求可行性分析。
- **处理**：
  1. 原话保留关键句（quote）；
  2. 把口语/模糊表达优化成清晰、可测、AI 可执行的描述；关键约束不丢；
  3. 列假设/默认值；标 `inferred`；
  4. 只在**阻塞**时问用户（批量、给选项+默认）；需求清晰则不提问；
  5. 输出：Goal / Verbatim / Normalized requirement / Scope(in/out) / AC / Assumptions / Open questions / 给 developer 的 3–5 行 handoff。
- **读范围**：用户原话 + 相关文档/handoff；不扫全仓库；不设计代码。
- **model**：strong。

### 4.2 developer：依赖邻域 + 最小 patch

- **不只看单文件**：按需分析调用方/被调用方、函数/变量声明、头文件、配置/构建文件、相关测试。
- **有界**：列出“读了哪些文件、为什么”；不扫全仓库；超出预算就停下要范围。
- **输出**：`impact.md`（文件/函数/调用方/被调用方/风险/回滚）、`diff.patch`（最小 unified diff，保留 CRLF）、`code-notes.md`（假设/构建命令/未验证）。
- **默认 patch-based**：主 CC 应用 patch 并 build；角色不直接写公司项目。
- **model**：strong。

### 4.3 reviewer：需求复审 / 代码复审双模式

- **模式由 playbook/UI 决定**，不固定“开发后”：
  - `mode=requirement`（开发前）：读用户原话/requirement/decisions/standards；检查清晰度、完整性、可测性、范围/非目标、风险、缺失问题；输出 `requirement-review.md`（或带 mode 的 review）。
  - `mode=code`（开发后）：读 requirement/authoritative.diff/code-notes；逐条 AC、边界、回归、回滚、证据；输出 `review.md`。
- **读范围**：需求模式不读实现代码；代码模式只读 diff + 相关代码，不重读整文件。
- **verdict**：`approved` / `changes_requested`，findings 带 severity/evidence。
- **model**：代码复审用 fast；需求复审可配置 strong（开放项）。
- **playbook**：增加可选 `requirement_review` stage；不同公司/项目可换顺序/增减。

### 4.4 conductor / 主 CC

- 角色流程要保留；每个角色产出 artifact，下一步只读 artifact。
- **选路**：1–2 文件小改动默认 `quick_change`/`small_change`；多文件/风险/审计或用户明确要求才走完整角色流程。
- **派角色**：加载 `role.yaml` + `SKILL.md`，生成紧凑 role brief（purpose、输入路径、输出契约、提问协议、预算、禁止、model、tools）；不贴上一角色聊天。
- 批量中转问题；应用 patch；build/run/deploy；写 handoff/state/events/memory；按 stop rules 停下。
- **UI**：角色/剧本可编辑；改 `vault/` 后热生效，不需要重启 MCP。

### 4.5 project-analyst / profile

- 初始分析角色：用 `brief`/`doctor`/`init` 分析项目类型、入口、构建、板卡、部署。
- 只问**工具查不到的物理事实**：板子 IP、串口、部署目录、服务名、工具链路径；一次批量问。
- 写到 `profile.yaml`/`state.yaml`/`PROJECT.md`/handoff；用 `doctor` 验证。
- 不硬编码公司/芯片关键词。

### 4.6 build / run / deploy

- 现状：`build`/`deploy` 是工具，stage 角色通常写 `conductor`；没有独立 builder/deployer 角色。
- 待定：
  - 方案 A：保持 conductor 执行副作用 + 工具证据（当前设计，简单、安全）。
  - 方案 B：新增只读 `builder`/`verifier` 角色，负责计划/证据/验收，不执行写操作；conductor 执行。
- 需要下一轮和用户确认；不要在证据不足时加角色。

### 4.7 其它角色

`product` / `user` / `architect` / `tester` / `git` / `tech_lead` / `mentor` / `manager` 也需要按同一方法逐批确认“角色想法”，再改 SKILL.md。不要一次全改。

---

## 5. 根因 / 差距

| # | 差距 | 证据 | 影响 | 优先级 |
|---|---|---|---|---|
| 1 | role.yaml 没有 `skills` 字段 | requirement/developer/reviewer 实际 yaml | `skills resolve` 返回 [] | P0 |
| 2 | 主 CC 只传 role.yaml，不传 SKILL.md | conductor skill §62-63；实际 prompt | 主 CC 手写长 prompt；角色视角不完整 | P0 |
| 3 | `model: strong/fast` 没传给 Agent | Agent 调用无 model；实际默认模型 | reviewer 没用 fast；成本高 | P0 |
| 4 | `recommended_tools` 没生效 | role_start declared_tools=read/grep | 角色能力被降级 | P0 |
| 5 | 只有 3 个 CC 角色 skill 安装 | `~/.claude/skills` | requirement/reviewer 无 skill | P1 |
| 6 | 主 CC prompt 过长、重复背景 | Round 2 实际 prompt | 孙 CC 重读代码；token 浪费 | P1 |
| 7 | 小改动走了 4-stage playbook | Round 2 `feature_development` | 2 行改动 584s | P1 |
| 8 | reviewer 只有代码复审 | role.yaml stages=[review] | 没有需求复审模式 | P1 |
| 9 | developer patch + 主 CC 应用/build | role contract | 多一次往返 | P1 |
| 10 | project-analyst/profile 物理事实流程不完整 | 用户反馈 | 接管/部署仍要人工补 | P2 |
| 11 | build/run/deploy 角色未定 | 用户反馈 | 流程不完整 | P2 |
| 12 | 模拟对照不公平 | B 有笔记；A 被要求角色；A 多 target build | 结论不能泛化 | P1（测试设计） |

---

## 6. 实施计划

### P0：把角色 skill 管线接上（必须先做）

1. conductor 派角色时加载 `role.yaml` + `SKILL.md`，生成紧凑 role brief；把 `SKILL.md` 路径/内容传给孙 CC。
2. `role.yaml model` → Agent `model` 映射（strong/default/fast；映射可配置，例如 strong→sonnet/opus，fast→haiku）。
3. 传 `recommended_tools`/`tools`；`conductor role start --tool` 用真实白名单；`role_start` 记录非空 `skills`。
4. 给 requirement/reviewer 等角色补 `skills`（或直接由 conductor 读 `vault/roles/<role>/SKILL.md`）；让 `skills resolve` 能解析。
5. 测试：派发 prompt 含 SKILL.md；`role_start` 的 skills/model/tools 正确；无 skill 时降级不报错。

### P1：角色内容 + 选路

6. requirement：原话保留 + 规范化 + blocking-only 提问 + 短输出（改 `vault/roles/requirement/SKILL.md`）。
7. developer：依赖邻域检查表（调用/被调用/声明/头文件/配置）+ 有界读清单 + patch/impact（改 developer SKILL.md）。
8. reviewer：需求复审/代码复审双模式；playbook 可选 `requirement_review` stage（改 reviewer SKILL.md + role.yaml + playbooks）。
9. conductor：选路规则（quick/small/full）、role brief 模板、问题批量、artifact 交接（改 `cc_skills/conductor/SKILL.md`）。
10. 小改动默认 quick/small；完整角色只在多文件/风险/审计或用户明确要求时使用。

### P2：剧本 / UI / profile / build-deploy

11. playbook：`feature_development` 增加可选 `requirement_review`；新增/确认 `deploy`/`run` stage；公司/项目变体。
12. UI：`edit serve` 可编辑 role.yaml + SKILL.md；显示 role skills/model/tools；改 vault 热生效。
13. project-analyst：profile 物理事实清单（板子 IP、串口、部署目录、服务、工具链）；只问缺失项；写 profile/state/handoff；doctor 验证。
14. build/run/deploy：在“conductor + 工具”与“builder/verifier 角色”之间拍板。

### P3：评估 / 公平模拟

15. 角色 eval 增加新行为场景：requirement 规范化、developer 依赖邻域、reviewer 双模式、conductor quick/full 选路。
16. 公平模拟：
    - A `quick_change` vs B 无笔记（最小路径）；
    - A 完整角色 vs B 同交付物（requirement/review/handoff）；
    - 记录隔天恢复/重复解释/handoff 复用/零写入。

---

## 7. 开放问题

1. developer 是严格 patch-based，还是允许在 lab 直接写 + build？（安全 vs 往返成本）
2. reviewer 需求复审用 strong、代码复审用 fast，还是统一 fast？
3. reviewer 双模式用一个角色 + `mode` 参数，还是拆成 `requirement_reviewer`/`code_reviewer` 两个角色？
4. build/run/deploy 用 conductor + 工具，还是新增 builder/verifier 角色？
5. `model: strong/default/fast` 到实际模型 ID 的映射表放在 `defaults.yaml`、`vault/personal/model-policy.yaml` 还是 role.yaml？
6. 角色 skill 的单一来源：`vault/roles/<role>/SKILL.md`（推荐，已有）还是 `vault/skills/<role>/skill.yaml`？两者如何避免重复？
7. UI 编辑范围：只改 SKILL.md/role.yaml，还是也能改 playbook stage 顺序/输出？
8. 下一批先细化哪些角色：project-analyst/profile、build/deploy、tester、architect/product？

---

## 8. 下一步（建议）

1. 先确认第 7 节开放问题中的 1–4 项（尤其是 developer 写权限、reviewer 双模式、build/deploy 角色）。
2. 实施 P0 管线（角色 skill/model/tools 真正接上）。
3. 按批次改 SKILL.md：requirement → developer → reviewer → conductor → project-analyst → build/deploy → 其它。
4. P1 完成后再做公平模拟；不要在角色管线没接上时继续用 Round 2 的数据下结论。

---

## 9. 文档指针

- `docs/ROLES.md` §1（契约/Skill 组合）、§7（模型）、§8（工具）、§10（角色示例）。
- `docs/PLAYBOOKS.md`（stage/角色/顺序）。
- `docs/CONDUCTOR.md`（主 CC 派发/停止规则）。
- `docs/REAL_USE_TEST.md`（当前 vs 这次的模拟方法；公平对照需按本文 §6 P3 修正）。
- `docs/STATUS.md` §1.0/§5（当前状态；本文件是设计分析，不是基线）。

---

_最后更新：2026-12-07｜基于 D8007 Round 1/2 模拟、role_start 事件、role.yaml/SKILL.md 复核，以及用户对 requirement/developer/reviewer/conductor 的口述设计。_