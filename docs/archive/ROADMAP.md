# ROADMAP：长期扩展愿景（已归档）

> **ARCHIVED**：本文件已归档到 `docs/archive/`，是**长期扩展愿景**，不是当前路线；当前路线见 `docs/ROUTE.md`（W0-W6）。不要拿本文的阶段 B-E 当下一轮任务。

> 📋 层级：L3 记录｜状态：✅ 当前有效｜必读：按需（P2 快完成时读）｜修改权限：只追加，不修改历史
> **上位文件**：`docs/WHAT_IT_IS.md`（原想）、`ARCHITECTURE.md` §8（完善路线 P0/P1/P2）。
> **本文定位**：P0/P1/P2 是**完善路线**——修已知缺陷，做完即止，**不改**。本文是**发展路线**——P2 之后往哪走，**可调**，但原想不变。
>
> **2026-11-19 定位变更**：本文是**长期扩展愿景**，不是当前开发路线。当前路线见 `docs/ROUTE.md`（W0-W6：D8013 → D500 IAR → HC32 Keil → 泛化 → 证据/Token）。新对话不要拿阶段 B-E 当下一轮任务；D500 IAR 已进入 W2，不再是"后置项"；OpenOCD/ST-Link 仍在 W6。本文的扩展性四层模型（L1-L4）仍是长期参考。

---

## 0. 两类路线的区分（本文存在的理由）

| 路线 | 内容 | 性质 | 能否调整 |
|---|---|---|---|
| **完善路线** | P0（安全与正确性，12 条）、P1（核心承诺接线，19 条）、P2（一致性与可维护性，20 条） | 修已知缺陷，让工具达到"可用" | **不调**。做完就是做完，不增不减 |
| **发展路线** | 阶段 B / C / D / E（本文） | 让工具"好用、能组合、能进化" | **可调**。方向不变，具体功能增删改 |

**原想不变**（四条，对应 `WHAT_IT_IS.md`）：
1. 给 AI 装"眼睛"和"手"（感知-执行层）
2. 无痕外挂（装拆不改用户项目）
3. 知识外置（代码只做加载/调度/执行）
4. 集中式编排（CC 是唯一大脑，不拆多 Agent）

发展路线的每一个阶段，都必须在四条原想之内。

---

## 1. 当前诊断：三者的利用率

> 这一节是写给自己看的——P2 修完后复盘，看诊断是否还成立。

| 要素 | 现状 | 利用率 | 根因 |
|---|---|---|---|
| **workflow** | `workflow_engine.py` 支持节点注册、YAML 加载、动态选链；4 个 workflow | 中等 | 是"串行节点执行器"，不是"可组合工作流"：不能含子 workflow，不能声明 hook 点，不能按条件跳过节点 |
| **skill** | `skill.py` 支持加载 `skills/<name>/prompt.md`；5 个 skill prompt | 低 | 每个 skill 只被一个**硬编码的调用方**使用；skill 之间不能组合、不能增强、不能冲突解决 |
| **agent** | 无 | 极低 | 集中式编排（ADR-001）是对的，但"受限委派"完全缺失（例如"只看一段代码、只回一个 patch、超时 30s 的受限子任务"） |

**总结**：三者"声明了但没联动"。不是做错了（ADR-001 的集中式编排是对的），而是做到"能用"就停了，没做到"能组合"。

**这也是"感觉拼凑、表面功夫"的深层原因**——不是代码没写完，是**架构里没有"组合"的骨架**。

---

## 2. 发展路线的 4 个阶段

> 阶段不是按时间划分，是按**能力的阶层**划分。前一个阶段不达标，不进下一个。
> 每个阶段有"最小可验证目标"（MVT）——达不到就不算完成。

### 阶段 B：泛化（让"换公司换项目只改 profile"从承诺变成事实）

**目标**：3 个从未见过的真实项目（不同芯片、不同工具链、不同语言），只改 `profile.yaml`，完成完整闭环。

**内容**：
- 多工具链：IAR adapter、OpenOCD adapter、PlatformIO adapter（现有：cmake / keil / qmake / ninja / ssh）
- 多语言：Python / Node / Rust 项目的完整闭环（现有：只验证了 Qt-Linux 和 MCU）
- 多项目类型：freertos / zephyr / rtthread 的 profile 模板库
- `_SELECT_RULES` 和 `_STATE_SUMMARIZERS` 外置到 workflow YAML（P2-2 的延伸，不止移除硬编码，还要支持新增）

**MVT**：拿 3 个脱敏的真实项目，只改 profile 里 5-10 个字段，跑通 `collect_evidence → analyze → propose_fix → apply → build → deploy → verify`。

**不做**：不做"完美适配所有工具链"——只做"能跑通的最小集合"。IAR 和 OpenOCD 的用户群比 Keil 小，优先级低于泛化本身。

### 阶段 C：增强（外插而不破坏——你想要的 "mod" 机制）

**目标**：写一个 hook 增强 `analyze_crash`，不加 hook 时行为**完全不变**。

**内容**：四层扩展模型（见 §3），重点实现 L3（hook）。

**MVT**：写一个 `hooks/extra-register-reader/hook.py`，在 `after_node:collect_evidence` 点读 MCU 的寄存器，把结果追加到 `evidence_package`。不加这个 hook 时，`analyze_crash` 收到的证据和现在一模一样。

**不做**：
- 不做"hook 能修改 state 结构"——hook 只能追加/修饰已有数据，不能新增 state 字段（否则 state schema 会失控）
- 不做"hook 能绕过 gate"——hook 可以建议，但决策还是走 gate
- 不做"hook 自动仲裁冲突"——多个 hook 返回矛盾时，进 gate 让人裁决（这是确定性优先）

### 阶段 D：组合（workflow / skill / agent 真正能组合）

**目标**：定义一组"自定义 skill 集合"，能增强 `analyze_crash` 的准确率，且不改变原有逻辑。

**内容**：
- **Skill 组合**：多个 skill prompt 按优先级拼装（`skills/composite/<name>/config.yaml` 声明包含哪些子 skill、优先级、冲突策略）
- **Workflow 组合**：workflow 可以包含子 workflow（像函数调用），带独立 state 边界
- **受限 Agent 委派**：在不破坏集中式编排的前提下，特定节点可以委派给"受限 agent"——只看指定输入、只回指定格式、带超时、必须经过 gate。这是 ADR-001 的延伸，不是推翻
- **Workflow 的条件跳转**：支持 `if: <condition>` 跳过节点（现在只能靠节点内部 return `{}` 跳过，不优雅）

**MVT**：定义一个 `skills/composite/embedded-mcu-debug/config.yaml`，组合 `analyze_crash` + `collect_physical` + 自定义的 `hardware_hint`，跑通 MCU 排错链，准确率比单 skill 高。

**不做**：
- 不做"开放 Agent 自主决策"——委派必须受限、必须 gate、必须超时
- 不做"workflow 无限嵌套"——嵌套深度最多 2 层

### 阶段 E：进化（可选，观望）

**目标**：从成功的闭环中自动抽取新的 bug_patterns / 新的 skill 候选。

**内容**：
- 症状历史库的持续积累（现有 `data/rag_symptom` 的延伸）
- 从多次成功的 "症状→证据→根因→patch" 中自动抽取模式
- 候选 skill 生成 + 人工审核后落盘

**性质**：**观望阶段**。有明确的幻觉风险（自动生成的 skill 可能是错的知识），只有阶段 B/C/D 稳定运行 6 个月以上、有 100+ 真实闭环案例后，才考虑启动。

**明确不做**：不做"模型自我训练"，只做"从已有案例中抽取结构化知识"。

---

## 3. 扩展性架构：四层模型（阶段 C 的核心）

> 扩展性不是"加新功能"（那是插件），是"增强原功能，不加不破坏"（那是 middleware/hook）。
> aiflow 现在只有"加新"（L4），没有"增强原"（L1–L3）。

### L1 配置扩展（零代码，声明式）

**内容**：profile.yaml / skills / workflows 的**声明式字段**。

**示例**：
```yaml
# profile.yaml
extra_evidence:
  - source: "register_reader"
    when: ["mcu_dead"]
    priority: 10

custom_gates:
  - gate_id: "g-hardware-check"
    after_node: "collect_evidence"
    question: "板子电压是否正常？"
```

**性质**：不写任何 Python 代码，只声明配置。

**优点**：零风险，不进代码。

**缺点**：只能扩展"系统预留的扩展点"，不能扩展"任意行为"。

### L2 数据扩展（加文件不改代码）

**内容**：加 skill prompt、加词表、加模板、加脱敏规则。

**示例**：
- `skills/hardware_hint/prompt.md`（新 prompt）
- `skills/symptom_keywords/mcu_hardware.yaml`（新词表）
- `templates/freertos/`（新项目模板）

**性质**：加文件即可，不改任何 Python。

**现有支持**：skill.py 已经支持任意 `skills/<name>/prompt.md` 加载；symptom_keywords 已支持任意 yaml。

**缺口**：现在没有一个"注册表"告诉 aiflow "有哪些 skill 可用"、"某 skill 需要什么前置条件"、"某 skill 提供什么能力"。需要在阶段 C 补一个 `skills/<name>/skill.yaml` 元数据。

### L3 增强扩展（hook / middleware）——**阶段 C 的核心**

**内容**：hook 点 + hook 注册 + hook 执行。

**hook 点（第一版只做 5 个）**：
- `before_node:<node_name>`——节点执行前
- `after_node:<node_name>`——节点执行后
- `on_gate`——gate 创建时（可以追加问题/选项）
- `on_llm_call`——LLM 调用前后（可以注入上下文/后处理结果）
- `on_evidence_collect`——证据采集后（可以追加证据）

**hook 文件结构**：
```
hooks/<hook_name>/
├── hook.yaml    # 声明：point / match / priority / timeout / conflict_policy
└── hook.py      # 实现：def handle(state_delta, ctx) -> dict | None
```

**hook.yaml 示例**：
```yaml
name: extra-register-reader
point: after_node
match:
  node: collect_evidence
priority: 50
timeout: 10
conflict_policy: gate    # gate / override / fail_soft
enabled: true
```

**hook.py 示例**：
```python
def handle(state_delta: dict, ctx: dict) -> dict | None:
    # 读 MCU 寄存器，追加到 evidence_package
    return {
        "evidence_package": {
            "sources": state_delta["evidence_package"]["sources"] + [{
                "source": "register_reader",
                "ok": True,
                "raw": read_registers(ctx["profile"])
            }]
        }
    }
```

**关键约束（防过度设计）**：
1. **hook 不能新增 state 顶层字段**——只能修改已存在的字段，防止 state schema 失控
2. **hook 返回的 delta 必须经过 schema 校验**——违约则 fail-soft（记 warnings，不阻断）
3. **hook 必须有超时**（默认 10s）——一个坏 hook 不能拖垮整个 workflow
4. **hook 失败默认 fail-soft**——不影响主流程，记 warnings；声明 `fail_fast: true` 才阻断
5. **多 hook 冲突时进 gate**——不自动仲裁（违反确定性优先）
6. **不加 hook 时行为完全不变**——这是 L3 的**唯一验收标准**

### L4 原语扩展（现有的，不变）

**内容**：加 tool、加 node、加 adapter、加 workflow。

**现有机制**：`@registry.register_adapter` / `@register_node` / `mcp_server.py` 登记 / `workflows/*.yaml`。

**性质**：加文件，注册到 registry，不改核心。

**这是 aiflow 已有的最强扩展能力**（`build_ninja.py` 证明了"纯新增文件不改核心"），不需要改。

---

## 4. 扩展性设计的三原则

1. **零侵入**：加扩展不改原有代码；不加扩展行为完全不变。（这和无痕同理，只是作用在工具自己身上）
2. **声明式优先**：能用 yaml 声明就不用 python；能用 L1 解决就别用 L4。
3. **渐进复杂**：L1 → L2 → L3 → L4，能用简单的就别用复杂的。写 hook 之前先问"能不能用 profile 配置解决"。

---

## 5. Hook 机制的设计边界（防过度设计）

**Hook 不是万能的**。以下三件事，hook 明确不做：

1. **hook 不能新增 state 顶层字段**——只能修改已有字段。想加新字段，走 L4（加 node），不走 hook。
2. **hook 不能绕过 gate**——hook 可以建议、可以修改 delta，但不能替代人工决策。
3. **hook 不能自动仲裁冲突**——多个 hook 返回矛盾时，进 gate 让人裁决。

这三条边界不写清楚，hook 系统会变成新的"埋坑"——每一次 hook 冲突都变成排查噩梦。

---

## 6. 每个阶段的最小可验证目标（MVT）

| 阶段 | MVT | 验收方式 |
|---|---|---|
| B 泛化 | 3 个从未见过的真实项目，只改 profile 完成闭环 | 3 份脱敏的项目闭环记录 |
| C 增强 | 写 1 个 hook 增强 analyze_crash，不加 hook 时行为完全不变 | 一份 hook 增强前后的对比测试（断言"不加 hook 时 state 完全一致"） |
| D 组合 | 定义一个组合 skill，准确率高于单 skill | 一份组合 skill 的评估集结果 |
| E 进化 | （观望，等 B/C/D 稳定 6 个月后启动） | — |

---

## 7. 明确不做（防过度设计）

- **不做"完美适配所有工具链"**——阶段 B 只做"能跑通的最小集合"（IAR / OpenOCD 排在 Keil / CMake 之后）
- **不做"开放 Agent 自主决策"**——委派必须受限、必须 gate、必须超时（这是 ADR-001 的延伸，不是推翻）
- **不做"hook 能修改 state 结构"**——只允许修改已有字段
- **不做"hook 自动仲裁"**——冲突进 gate
- **不做"模型自我训练"**——阶段 E 只做"从已有案例抽取结构化知识"
- **不做"多 Agent 协作"**——这是 `WHAT_IT_IS.md` §5 已选择的牺牲，发展路线不重开

---

## 8. 复评条件（什么时候调整本路线图）

- **阶段 B 完成**后，评估"泛化"是否真的解决了"换公司换项目只改 profile"——如果不成立，重新评估泛化的具体路径
- **阶段 C 完成**后，评估 hook 机制是否被真实用户使用——如果 6 个月内没有任何 hook 被写，说明 L3 是过度设计，退回 L2
- **阶段 D 完成**后，评估组合 skill / 受限 agent 是否真的提升准确率——如果没有，重新评估组合的价值

---

_最后更新：2026-11-13｜状态：✅ 当前有效（指挥官认可的定稿）。本版说明：这是 2026-11-13 由指挥官明确认可的发展路线初稿，不是"规划中的草稿"。后续按 §8 的复评条件调整；调整时只追加新的历史条目，不修改原有阶段定义（这是本文档"只追加，不修改历史"的修改权限要求）。核心理念：aiflow 现在只有"加新"（L4 插件），没有"增强原"（L1-L3 middleware），阶段 C 的核心是补上 hook 机制，让"外插增强原功能，不加不破坏"成为可能。完善路线（P0/P1/P2）与发展路线（B/C/D/E）是两码事：前者修已知缺陷做完即止，后者是 P2 之后往哪走，可调但原想不变。_

> **2026-11-19**：本文定位改为**长期扩展愿景**；当前开发路线见 `docs/ROUTE.md`（W0-W6）。D500 IAR 已进入 W2；OpenOCD/ST-Link 仍在 W6。

_2026-11-14 修正：§0 表格中 P0 条数由 11 改为 12（P0-12 是 P0-10 修复时发现的配套无痕缺口，后追加进 P0）。本条为事实修正，不改变路线定义。_
