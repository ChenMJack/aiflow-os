# 角色 / 工作流设计分析（2026-12-07）

> 层级：分析稿（非基线）｜状态：P0 已实现（2026-12-08）；12 个角色内容 + profile/overlay 已更新；下一步公平模拟/真实日更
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
- **写权限（2026-12-07 用户确认）**：developer **可以直接改**，但必须遵循公司/项目文档与规范；只限授权项目根（write guard/policy 控制）；`commit/push/deploy` 仍由主 CC/用户确认。当前 `forbidden_actions: [write_project_directly, ...]` 需要改为“禁止写未授权项目/公司项目”，而不是禁止一切直接写。
- **公司/项目规则 overlay**：分析角色把公司规则/规范文档提取到 `standards/`/`knowledge/`；developer 的 base `SKILL.md` 提供通用规范/思路，项目/公司规则作为 overlay 读入。不要让用户手写 skill；由分析角色/文档提取，UI 可再补。
- **工具**：profile 里的交叉编译器、gdb、cmake、jlink 等由 developer 使用；build/run/debug 可由主 CC 执行，或在授权 lab 由 developer 执行；具体看 profile/剧本。
- **model**：strong。

### 4.3 reviewer：需求复审 / 代码复审双模式

- **模式由 playbook/UI 决定**，不固定“开发后”：
  - `mode=requirement`（开发前）：读用户原话/requirement/decisions/standards；检查清晰度、完整性、可测性、范围/非目标、风险、缺失问题；输出 `requirement-review.md`（或带 mode 的 review）。
  - `mode=code`（开发后）：读 requirement/authoritative.diff/code-notes；逐条 AC、边界、回归、回滚、证据；输出 `review.md`。
- **读范围**：需求模式不读实现代码；代码模式只读 diff + 相关代码，不重读整文件。
- **verdict**：`approved` / `changes_requested`，findings 带 severity/evidence。
- **model**：代码复审用 fast；需求复审可配置 strong（开放项）。
- **playbook**：增加可选 `requirement_review` stage；不同公司/项目可换顺序/增减。
- **公司现状（2026-12-07 用户补充）**：公司暂时没有复审流程；reviewer 应设计成**可选/可配置**角色，不默认阻塞。默认只在多文件/高风险/用户要求时启用；小改动可跳过。设计参考通用最佳实践（AC 逐条、边界、回归、回滚、证据），但不要假设公司强制复审。

### 4.4 conductor / 主 CC

- 角色流程要保留；每个角色产出 artifact，下一步只读 artifact。
- **选路**：1–2 文件小改动默认 `quick_change`/`small_change`；多文件/风险/审计或用户明确要求才走完整角色流程。
- **派角色**：加载 `role.yaml` + `SKILL.md`，生成紧凑 role brief（purpose、输入路径、输出契约、提问协议、预算、禁止、model、tools）；不贴上一角色聊天。
- 批量中转问题；应用 patch；build/run/deploy；写 handoff/state/events/memory；按 stop rules 停下。
- **UI**：角色/剧本可编辑；改 `vault/` 后热生效，不需要重启 MCP。

### 4.5 project-analyst / profile：工具优先 + 聪明的追问 + 公司/项目事实

> 2026-12-07 用户补充：工具能查的正常用工具；工具查不到的公司脚本/小软件/封装脚本/规范文档，分析角色要主动问，用户可直接给位置。后面的角色都会用到这些信息。

- **先工具后提问**：`brief`/`doctor`/`init`/`analyze`/`retrieve` 先跑；工具查不到的再问。
- **必须主动追问的“公司/项目事实”**（工具通常查不到）：
  - 公司封装好的构建/打包/烧写/发布脚本、wrapper、Makefile/CMake/脚本入口；
  - 交叉编译器、gdb、cmake、jlink、openocd、串口/远程调试工具的真实路径；
  - 需要的软件/驱动/SDK，工具没检测到但编译运行必须有的；
  - 公司规则/规范/编码/提交/推送/评审文档的位置；
  - 板子 IP、串口、部署目录、服务名、远端运行/调试方式；
  - Windows/Linux 两侧各自的工具与路径（双平台项目）。
- **提问方式**：一次批量、给位置/选项；用户可直接给路径或说“公司脚本在哪”；不要重复问工具已能查到的。
- **记录**：`profile.yaml`（toolchain/build/run/debug/deploy/scripts/env）、`state.yaml`、`PROJECT.md`、`knowledge/`、`standards/`；用 `doctor` 验证。
- **后续角色依赖这些信息**：developer 用 profile 里的工具编译/运行/调试；reviewer 用 standards；不要让每个角色重新问。
- **不硬编码**公司/芯片关键词；新项目/新公司靠 profile + standards + knowledge 适配。
- **model**：strong；工具/问题多时允许分批，但必须给出当前已知/未知。

### 4.5.1 公司/项目适配：base skill + overlay

- **base**：`vault/roles/<role>/SKILL.md` 只放跨公司/跨项目通用的规范与思路。
- **overlay**：公司/项目特定规则放在 `vault/projects/<p>/standards/`、`knowledge/company-rules.md`、`vault/companies/<c>/rules/` 或 `profile` 指向的文档；不写进 base skill。
- **提取**：project-analyst 读公司/项目文档，把规则/流程/工具/脚本入口提取到 standards/knowledge；不需要用户手写 skill。
- **派发**：conductor 把 base SKILL.md + overlay 路径/摘要一起传给角色；角色的 `read_first` 包含 overlay。
- **UI**：overlay 可在 UI 里补充/修改；改 vault 热生效，不需要重启 MCP。
- **原则**：base 保持通用；公司/项目差异是数据（overlay），不是改 Python/核心。

### 4.6 build / run / deploy

> 2026-12-07 用户确认：分析角色把交叉编译器、gdb、cmake、jlink 等写进 profile；build/run/debug 由 developer 使用工具完成；不需要单独开 builder/deployer 角色。

- **决策（当前）**：不新增 builder/deployer 角色；保持 conductor + 工具 + developer 使用工具。
- **profile**：toolchain/build/run/debug/deploy/scripts 路径由 project-analyst 准备并 `doctor` 验证。
- **角色工具**：每个角色可以有 0..N 个 `tools`/`recommended_tools`；developer 使用 build/run/debug 工具，reviewer 只读，conductor 执行 commit/deploy 等副作用。
- **可选**：如果未来真实任务反复需要“构建/部署证据角色”，再加只读 verifier；现在不加。

### 4.7 其它角色

- ✅ tester（2026-12-08）：Qt/UI 优先；test-plan/脚本由主 CC 执行；test-run.json；小改动可跳过。
- ✅ architect（2026-12-08）：`architecture_review` + `feature_design`；2–3 方案/代价/回滚；只在架构/高风险/多模块/用户要求时派。
- ✅ product（2026-12-08）：需求守门员；真问题/场景/验收/范围/代价；高风险/新功能才用。
- ✅ user（2026-12-08）：首次使用/误操作/反馈/恢复；GUI/高风险时用。
- ✅ git（2026-12-08）：commit/branch/push/PR 计划；主 CC 执行，用户确认；不 force/不改写历史。
- ✅ tech_lead（2026-12-08）：决策把关；问题/2–3 选项/代价/风险/回滚；架构/高风险/争议时派。
- ✅ mentor（2026-12-08）：teach-back/出题/证据化反馈/1–4 周计划；不在每个任务派。
- ✅ manager（2026-12-08）：轻量项目协调（目标/里程碑/依赖/风险/干系人）；不做绩效/人事。
- 12 个角色已全部更新；下一步公平模拟/真实日更。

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
| 9 | developer 写权限契约与用户预期冲突 | role.yaml `forbidden_actions: write_project_directly`；用户确认“开发就该能直接改” | 角色被当成只读，主 CC 多一次往返 | P1 |
| 10 | 公司/项目工具链、脚本、wrapper 未纳入 profile | 用户补充：工具查不到公司脚本/SDK/封装 | 后续 build/run/debug 可能用错工具或不完整 | P2 |
| 11 | 公司/项目规范未提取到 standards/knowledge | 用户补充：公司规则/编码/提交/推送文档 | developer/reviewer 没有公司上下文 | P2 |
| 12 | developer 没有 base skill + 项目/公司 overlay | 用户补充：不同公司/项目规则不同 | 用户要手写 skill 或角色不贴合 | P2 |
| 13 | reviewer 公司无复审流程 | 用户补充 | 角色可能默认阻塞/不适配 | P2 |
| 14 | build/run/deploy 角色决策未文档化 | 用户确认：分析角色写 profile，developer 用工具，不必单开角色 | 流程理解不一致 | P2 |
| 15 | 模拟对照不公平 | B 有笔记；A 被要求角色；A 多 target build | 结论不能泛化 | P1（测试设计） |

---

## 6. 实施计划

### P0：把角色 skill 管线接上（2026-12-08 已实现）

1. conductor 派角色时加载 `role.yaml` + `SKILL.md`，生成紧凑 role brief；把 `SKILL.md` 路径/内容传给孙 CC。
2. `role.yaml model` → `role_contract.model/model_hint`（strong/default/fast）；实际模型映射由项目 model policy 决定，harness 不支持时继承并记录。
3. 传 `recommended_tools`/`tools`；`role_start` 返回 `role_contract.tools/recommended_tools`；`conductor role start --tool` 用真实白名单。
4. `conductor role start` 自动把 `vault/roles/<role>/SKILL.md` 作为 `role/<role>` 加入 `skills`/`skill_paths`；即使 `role.yaml.skills` 为空也有角色 skill。
5. `agent_type`：只读/`tools<=read,grep` → `Explore`；可写 → `general-purpose`。
6. 测试：`role_start` 的 skills/skill_paths/role_skill/model/agent_type 正确；seed SKILL.md 含规范化/依赖邻域关键内容。

### P1：角色内容 + 选路

6. ✅ requirement：原话保留 + 规范化 + blocking-only 提问 + 短输出（`vault_seed/roles/requirement/SKILL.md` 已更新，2026-12-08）。
7. ✅ developer：依赖邻域检查表（调用/被调用/声明/头文件/配置）+ 有界读清单 + patch/impact + **允许授权项目直接写** + **公司/项目规则 overlay**（`vault_seed/roles/developer/SKILL.md` 已更新，2026-12-08）。
8. ✅ reviewer：需求复审/代码复审双模式；`mode=requirement|code`；`model_by_mode`（requirement=strong/code=fast）；**可选/可配置**，公司无复审时不默认阻塞（reviewer SKILL.md/role.yaml/playbooks 已更新，2026-12-08）。
9. conductor：选路规则（quick/small/full）、role brief 模板、问题批量、artifact 交接、model/tools/skills 传递（改 `cc_skills/conductor/SKILL.md`）。
10. 小改动默认 quick/small；完整角色只在多文件/风险/审计或用户明确要求时使用。

### P2：剧本 / UI / profile / 公司适配

11. playbook：`feature_development` 增加可选 `requirement_review`；新增/确认 `deploy`/`run` stage；公司/项目变体。
12. UI：`edit serve` 可编辑 role.yaml + SKILL.md + overlay；显示 role skills/model/tools；改 vault 热生效。
13. ✅ project-analyst：`SKILL.md`/`role.yaml` 已加入 `profile-notes.md`、公司封装脚本/工具链/SDK/规范文档追问、`company_docs`/`scripts`/`environment`；`docs/PROFILES.md` 增加可选字段（2026-12-08）。
14. ✅ 公司/项目规范提取：`COMPANY_CONTEXT_MODEL.md` §5.4.1 定义 base+overlay；分析角色提取到 `standards/`/`knowledge/`，主 CC 用户确认后写入；不要求用户手写 skill（2026-12-08）。
15. build/run/deploy：**不新增角色**；conductor + 工具 + developer 使用工具（profile 提供路径）；reviewer 只读。
16. developer 写权限：授权项目根允许直接改（遵循公司规范），`commit/push/deploy` 仍由主 CC/用户确认；write guard 只拦未授权路径。

### P3：评估 / 公平模拟

17. 角色 eval 增加新行为场景：requirement 规范化、developer 依赖邻域/公司 overlay、reviewer 双模式/可选、conductor quick/full 选路。
18. 公平模拟：
    - A `quick_change` vs B 无笔记（最小路径）；
    - A 完整角色 vs B 同交付物（requirement/review/handoff）；
    - 记录隔天恢复/重复解释/handoff 复用/零写入。

---

## 7. 开放问题

1. reviewer 需求复审用 strong、代码复审用 fast，还是统一 fast？双模式用“一个角色 + `mode`”还是拆两个角色？（公司暂无复审；建议先按可选、一个角色 + mode）
2. `model: strong/default/fast` 到实际模型 ID 的映射表放在 `defaults.yaml`、`vault/personal/model-policy.yaml` 还是 role.yaml？
3. 角色 skill 的单一来源：`vault/roles/<role>/SKILL.md`（推荐，已有）还是 `vault/skills/<role>/skill.yaml`？两者如何避免重复？
4. 公司/项目 overlay 的优先级与合并：company rules > project standards > base skill？冲突时谁赢？由谁写入/确认？
5. developer 直接写的边界：授权项目根内全部可写，还是某些高风险文件（构建脚本/工程文件）仍需确认？`commit/push/deploy` 仍由主 CC/用户确认是否足够？
6. UI 编辑范围：只改 SKILL.md/role.yaml/overlay，还是也能改 playbook stage 顺序/输出？
7. project-analyst 的提问上限/批次：一次最多问多少？如何区分 blocking/非 blocking，避免一次问太多？
8. build/run/debug 工具由 developer 执行还是主 CC 执行？在授权 lab 里 developer 可直接跑；公司项目是否只允许主 CC 执行？
9. 下一批先细化哪些角色：tester、architect、product/user、git、tech_lead/mentor/manager？

---

## 8. 下一步（建议）

1. 先实施 P0 管线（角色 skill/model/tools 真正接上）；这是所有角色内容生效的前提。
2. 按批次改 SKILL.md：
   - requirement（规范化/原话保留/blocking 提问）；
   - developer（依赖邻域/直接写/公司 overlay）；
   - reviewer（可选/双模式）；
   - conductor（选路/role brief/model/tools）；
   - project-analyst（profile/公司脚本/规范提取）；
   - 其它角色（tester/architect/product/git/...）。
3. 公司/项目适配：先做 profile + standards/knowledge 的提取，再做 base skill + overlay；不要让用户手写 skill。
4. P1 完成后再做公平模拟；不要在角色管线没接上时继续用 Round 2 的数据下结论。

---

## 9. 文档指针

- `docs/ROLES.md` §1（契约/Skill 组合）、§7（模型）、§8（工具）、§10（角色示例）。
- `docs/PLAYBOOKS.md`（stage/角色/顺序）。
- `docs/CONDUCTOR.md`（主 CC 派发/停止规则）。
- `docs/REAL_USE_TEST.md`（当前 vs 这次的模拟方法；公平对照需按本文 §6 P3 修正）。
- `docs/STATUS.md` §1.0/§5（当前状态；本文件是设计分析，不是基线）。

---

## 附录 A：2026-12-07 用户原话摘录（角色/流程）

> 目的：保留用户真实表述，避免下次 CC 对话重新问/重新解释。

- **requirement**：“需求角色读完我的需求后，会稍作优化，关键的部分原话保留，有些会优化成 cc 或者说 ai 能更好理解的话语……如果需求不清晰，需求会再次询问我……如果需求很清晰了，就不用再问了。”
- **developer**：“有时不一定只要考虑单文件，有关联的，都要去思考的，比如调用，被调用，函数声明，变量声明都是要注意分析的……不是让你扫描全部，按需而已，开发角色的 skill 应该是很关键的。”
- **reviewer**：“顺序不一定三开发后，也可能是开发前，对需求复审，也可能是开发后，对代码复审，不一定的，看我 ui 剧本那里是怎么排布的……不同公司，要求不同……需要我灵活改角色，剧本，顺序。”
- **主 CC / flow**：“走角色是很好的，是一个很好的规范性……每个角色都会有产物给下一个角色的，这样才有 aiflow 中 flow 的说法……很多角色，都是需要优化且完善的……我可能觉得，这个角色差点什么，我就会可视化 ui 那里，进行更改。”
- **project-analyst**：“还要问一些，这个项目需要，但是没有的东西……公司有提供脚本，提供工具之类的，分析角色又不知道……只要我提供好位置，或你来问我……这也是很重要的，毕竟后面的角色，可能都会用到这些分析角色的信息的。”
- **build/run/deploy**：“aiflow 里面的工具……放到 profile 之类的，就比如交叉编译器，gdb，cmake，jlink 等等……这里可能不用开角色，可能是工具而已，开发角色来用这些工具，来编译，运行，调试，远程运行，远程调试……每个角色可能都有几个或没有工具。”
- **developer 写权限 / 公司适配**：“既然是开发了，肯定是能直接改的，只是要遵循公司的文档……分析到有公司的规则文档，规范文档，编写文档，推送文档，等等，都要写入记忆库之类的……开发角色来说，skill 可能有二次补充的地方，专门来填写项目或公司的特定规则，不是我来手动写的……aiflow 的灵活的地方，也是这里了。”
- **reviewer 公司现状**：“我们公司暂时没有复审，所以也很需要你的……根据你经验，来进行这种帮我优化角色的分析……最重要的，记得写文档，我们现在补充的根据你面板的，我不想别的对话又问，又忘之类的。”

## 附录 B：2026-12-08 追加角色选择

> 这些是用户在后续面板里逐项确认的“角色想法”；细节在 `docs/ROLES.md` §10.5-§10.12。

- **tester**：Qt/UI 优先（当前 D8007）；test-plan + 脚本，主 CC 在 lab/工具侧执行并回填 `test-run.json`；小改动可跳过。
- **architect**：现有系统评审 + `feature_design`（2–3 方案/代价/可逆/回滚）；架构/高风险/多模块/用户要求时派，1–2 行小改动不派。
- **product**：需求守门员（真问题/场景/验收/范围/代价）；高风险/新功能才用；公司无产品评审时可跳过，不默认阻塞。
- **user**：首次使用/误操作/反馈/恢复；GUI/高风险时用；可访问性次要；没有运行证据标 `unknown`。
- **git**：commit/branch/push/PR 计划（commit-plan/branch-plan/message/push-plan/pr-body）；主 CC 执行，用户确认；不 force、不改写历史、不 `git add .`。
- **tech_lead**：决策把关（问题/2–3 选项含“不做”/代价/风险/回滚）；架构/高风险/争议时派，不直接写代码。
- **mentor**：teach-back/出题/证据化反馈/1–4 周计划；不在每个任务派，不灌鸡汤。
- **manager**：轻量项目协调（目标/里程碑/依赖/风险/干系人/沟通）；不做绩效/人事，不制造官僚流程。
- **project-analyst**：工具优先 + 主动追问公司脚本/工具链/SDK/规范文档/板子事实；输出 profile-notes；公司规则作为 overlay。
- **build/run/deploy**：不单开角色；conductor + 工具 + developer 使用工具，profile 提供路径。

---

_最后更新：2026-12-08｜P0（role SKILL.md/model/tools/agent_type/role_contract）已实现；12 个角色 SKILL 已按用户口述更新；profile 增加 scripts/environment/company_docs；base+overlay 已文档化；reviewer 支持 requirement/code 双模式与 model_by_mode；tester Qt/UI 优先；architect 评审+方案；product 需求守门员；user 首次使用/误操作；git 含 push/PR 计划；tech_lead 决策把关；mentor teach-back；manager 轻量协调。基于 D8007 Round 1/2 模拟、role_start 事件、role.yaml/SKILL.md 复核，以及用户对 requirement/developer/reviewer/conductor/project-analyst/build-deploy/公司适配的口述设计；附录 A 保留用户原话，附录 B 记录追加角色选择。_