# aiflow 愿景与文档地基差距分析（2026-11-27）

> 状态：🔎 分析稿（非 L0/L1，不进入接手顺序，不作为契约）
> **本文是 2026-11-27 分析时的历史快照；其中的阶段/命令/路径以 `docs/STATUS.md` 与 `docs/BLUEPRINT.md` 为准。**
> 来源：指挥官 2026-11-27 完整口述；当前活跃文档 16 份；代码/CLI/MCP/测试核查。
> 目的：回答三个问题：
> 1. 现在的文档是否忠实承载了“你的蓝图”？
> 2. 文档之间是否自洽？
> 3. 文档与代码现状是否一致？

---

## 0. 核查基线与方法

### 0.1 实测基线

| 项 | 结果 |
|---|---|
| `pytest -q` | **1232 passed, 1 skipped**（2026-11-27，33.45s） |
| `aiflow serve --check` | **10 tools**：brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow；`stale=False` |
| `git status --porcelain` | 空；**分析时** HEAD `c8f7cfe docs: 同步执行层/测试/运营专题到 v4` |
| 代码改动 | **无**（本轮只分析，只新增本分析稿） |

### 0.2 读过什么

- 活跃文档：`BLUEPRINT`、`STATUS`、`ARCHITECTURE`、`CONDUCTOR`、`ROLES`、`PLAYBOOKS`、`VAULT`、`CONVERSATION_RULES`、`CLAUDE`、`README`、`PROFILES`、`EVIDENCE_AND_RAG`、`TESTING`、`PLAYBOOK_NEW_COMPANY`、`DECISIONS`、`FUTURE_BACKLOG`、`IDEAS`、`extending`、`environment`、`PORTABLE_DISTRIBUTION`、`WINDOWS_ACCEPTANCE`。
- 归档索引：`docs/archive/README.md`；愿景长文：`docs/archive/PERSONAL_VISION_AND_GAP_v4.md`（只读结构，不全文抄录）。
- 代码：`cli.py`、`mcp_server.py`、`core/{paths,state,policy,gate,skill,registry,project_knowledge,profile}`、`tools/company.py`、`tools/cc_skills.py`、`cc_skills/manifest.yaml`、测试目录。

### 0.3 一句话结论

**文档地基的方向是对的、主干结构基本忠实于你的蓝图；但当前文档把“目标态设计”和“当前态实现”混在一起写，且 `vault` 存储模型与现有 `data/workspaces` 模型并存。** 下一个 AI 若不先分清这两层，会把“设计中的角色/剧本/vault/CLI”当成“已经能用的东西”，做出错误判断。

---

## 1. 你的愿景（结构化重述）

> 完整长文在 `docs/archive/PERSONAL_VISION_AND_GAP_v4.md`；下面是本次口述的压缩版，作为后续判断“是否跑偏”的锚点。

### 1.1 定位

- 这是**你个人**的工具，不是通用产品；为的是**跨公司、跨项目**都能快速接入。
- 不污染公司项目；工具、角色、记忆能带走；可云/U 盘/离线/一键。
- aiflow = **主 CC 指挥 + 角色子对话 + 项目资产库记忆 + 交接协议 + 执行层工具**。
- 核心不是“AI 帮我总结完”，而是**让我自己形成理解**：按我的习惯、思维方式、证据标准产出。

### 1.2 七个真实痛点

1. 新公司文档多，AI 总结不等于我的理解。
2. 没有文档，只有代码/说明书，也要能接管。
3. 换项目重复说背景、重复理解技术栈。
4. 需求、开发、调试、架构、评审、测试各阶段需要不同视角。
5. 角色之间要能可靠交接，换会话/隔天还能接上。
6. 公司项目不能被写脏；工具要能带走。
7. AI 上下文有限，关键内容必须外置、可追溯、可恢复。

### 1.3 角色观

- 角色是**长期迭代的个人资产**，不是一次性 prompt。
- 角色有稳定视角、检查表、提问方式、工具、停止条件、交接物。
- 角色会随项目/公司/阶段不断优化；不同角色可用不同工具。
- 你明确提到的角色：项目分析、需求、开发、调试、架构、评审（PM/用户/代码复审）、测试、Git。

### 1.4 运行模型

- **一个工作流 = 一个主 CC 对话**；主 CC 是主路线/主流节点。
- 主 CC 读到意图后，**自己开一个角色子对话/子 agent**，把角色放进去。
- 角色先读项目记忆/文档/规范 → 经主 CC 批量问你 → 复述确认 → 写交接/产出 → 退出。
- 主 CC 推进下一节点；失败按分类回退；结束汇总并更新记忆库。
- 角色之间通过 **tmp/handoff** 共享：需求文档、改前/改后代码、复审意见；不共享聊天上下文。

### 1.5 记忆与交接

- 项目记忆随使用增长：事实、决策、需求、规范、案例、资料、代码笔记。
- 关键内容外置到文档/数据库；下次对话不依赖上一次聊天全文。
- 主 CC 汇总记忆候选，你确认后写入；不存聊天全文。

### 1.6 测试与可视化

- 测试角色按项目/需求二次开发：UI（远程桌面/pyautogui）、数据模拟、通信模拟（CAN/TCP/RS485/USART）、压力/黑盒/白盒/灰盒/单元/集成/系统/回归。
- 角色/流程要模块化、可插拔、可可视化：角色库、流/节点、模板、增删改角色；先看板，后编辑器。

### 1.7 边界与刹车

- 无痕：未授权不写公司项目；scaffold 显式授权 + dry-run + manifest + rollback。
- 危险动作确认；不自动 force push；不猜。
- 看门狗：防死循环/工具失控；预算/回退轮数/停止规则。
- 证据优先：结论引用证据；不足说 unknown。

---

## 2. 文档已经抓住的（做得好的部分）

这些不是客套，是后续不要推翻的骨架：

1. **一句话定义与 7 个结果**：`BLUEPRINT` §1、`WHAT_IT_IS` §一/§二，和你的口述高度一致。
2. **主 CC + 角色子对话的运行模型**：`BLUEPRINT` §2、`CONDUCTOR` §2/§7，准确抓住了“一个工作流一个主 CC、主 CC 开子对话放角色”。
3. **角色是契约不是 prompt**：`ROLES` §1 的 `role.yaml` + `SKILL.md` 双文件，比旧版薄视角前进一大步。
4. **提问协议**：批量、编号、最多 3 轮、阻塞优先、禁止问记忆里已有的背景；`ROLES` §3、`CONDUCTOR` §7.3。
5. **交接从 /tmp 提升为 handoffs/**：`VAULT` §3 明确写了“你之前说的 tmp 共享，落地为持久、可追溯、可校验的 handoffs”，这是对的。
6. **开发默认 patch-based、复审看权威 diff、build/run 通过才复审**：`ARCHITECTURE` 红线 3、`DECISIONS` ADR-049、`PLAYBOOKS` §6，准确对应你的“改前/改后给复审看”。
7. **记忆以决策为中心 + 锚点 + 用户确认**：`VAULT` §4、ADR-051，符合你“记忆库随使用增长、不存聊天全文”的要求。
8. **失败分类与回退上限**：`CONDUCTOR` §9、`PLAYBOOKS` §5，覆盖了需求/设计/实现/规范/构建/测试/环境七类。
9. **5 条默认剧本**：`PLAYBOOKS` §2 与你的文档分析/代码接管/日常开发/调试/新项目架构五类场景对应。
10. **无痕、可移植、离线、看门狗**：`WHAT_IT_IS` §三、`CONDUCTOR` §10、`PORTABLE_DISTRIBUTION`，主干都在。
11. **teach-back**：`ROLES` §5、`VAULT` §4.5，直接服务“让我自己形成理解”这个核心目的。
12. **Phase -1 先验证再开发**：`BLUEPRINT` §4、`DECISIONS` ADR-057；这是防止“文档很漂亮但机制跑不通”的正确刹车。

---

## 3. 与你的愿景的差距（设计层）

> 这些不是“文档写错了”，而是“文档还没把你的某个核心诉求落成可执行设计”。

### G1（最重要）个人思维模型没有外置成可复用资产

- **你的原话**：你要按“我的习惯、我的思维方式、我接触产品的逻辑、我的特点/能力”去理解项目；不是 AI 的通用总结。
- **文档现状**：`ROLES` §5 有 teach-back，`VAULT` §4.5 有 `my-understanding.md`；但它是**每个项目一份**的理解记录，不是**跨项目复用的“我的思维/学习偏好”模型**。
- **差距**：角色每次仍要重新揣摩“你喜欢什么样的输出结构、先问什么、证据标准是什么”。`vault/personal/` 只写了“跨项目经验”，没有“个人思维画像”。
- **建议**：新增 `vault/personal/thinking-profile.md`（或 `how-i-learn.md`），记录：
  - 你偏好的分析顺序（先产品/用户，还是先架构/入口）；
  - 你接受的输出结构（结论/证据/选项/问题/下一步）；
  - 你的提问偏好（一次几个、是否要选项、是否要默认值）；
  - 你的证据标准（什么算 verified，什么必须标 unknown）；
  - 你讨厌的 AI 行为（空泛总结、替你做决定、长篇废话）。
  - 在 `role.yaml` 的 `read_first` 里加入它；`ROLES` §5 的 teach-back 差异也回写它（需你确认）。

### G2 需求/PM 评审与用户评审不在默认流

- **你的原话**：提出需求后，可能有“项目经理/产品经理”角色评审：伪需求、设计合理性、场景覆盖、思路、验收；开发新功能时还可能有“用户角色”从用户角度判断 UI/引导/友好性。
- **文档现状**：
  - `ROLES` §6.2 把 `product / user` 合成一个角色，且放在 Phase 3。
  - `PLAYBOOKS` §11.2 有 `user_review`，但它是“后期剧本”，不在 `feature_development` 默认流。
  - `feature_development` 是 requirement → developer，没有 PM/需求评审 gate。
- **差距**：你描述的是“需求确认后先评审，再开发”，文档默认是“需求确认后直接开发”。这会让伪需求/场景遗漏直接进入开发。
- **建议**：明确两种模式：
  - `feature_development` 默认加一个可选的 `requirement_review` 节点（PM/产品视角，只读需求，输出 approve/changes）；
  - `user_review` 作为新功能/UI 变更的可选节点；
  - 在 `ROLES` 里把 `product`（需求真伪/场景/验收）与 `user`（UX/引导/误操作）拆开，或至少写清一个角色两种帽子。

### G3 调试角色被并入 developer

- **你的原话**：开发阶段不一定是开发，也可能是解决 bug；进入的是**调试角色**，有独立的调试定位思路、证据获取、硬件/仪器/远程调试。
- **文档现状**：`ROLES` §6.1 只有 4 个第一批角色，`developer` 的 stages 是 `development / debug`；`debug_crash` 剧本用的是 developer。
- **差距**：调试和开发是两种不同心智模型；合成一个角色会弱化“先证据、后假设、再修复”的调试纪律。
- **建议**：至少保留 `debugger` 作为**可选角色/帽子**（Phase 1-2），与 developer 共享代码能力但独立检查表；或者在 `developer` 的 `SKILL.md` 里明确“debug 模式”的独立停止规则与证据清单。是否拆成独立角色，需要你拍板。

### G4 项目工作区模型与你的原话不同

- **你的原话**：在 aiflow 里创建一个项目文件夹，里面预留代码文件夹、文档文件夹等；把文档放进去，用 CC+aiflow 分析。
- **文档现状**：`VAULT` §1 的 `vault/projects/<project>/` 只存记忆/规范/handoff/case/reference；`PROFILES` §6、`environment.md` §1 明确“不复制公司项目，profile 指向原路径”。
- **差距**：这是一个**有意的设计转变**（为了无痕），但没有在文档里写成“决策”，也没有回答：
  - 公司文档放哪？只登记 `references/index.json` 路径，还是允许 `--copy`？
  - 你想要“项目文件夹里有代码/文档”的心智模型，是否用“vault 项目页 + 原路径指针”替代？
- **建议**：在 `VAULT`/`DECISIONS` 增加一条 ADR：“项目工作区 = 记忆工作区，不复制代码/文档；原路径只读引用；需要离线副本时显式 `--copy`”。这样既保留无痕，又解释了你原话的落地方式。

### G5 角色工具扩展、角色库、流程可视化只有一句话

- **你的原话**：角色可用工具不同；写角色时要留好“怎么增加工具”；后期要能可视化流/节点、从角色库添加/移动角色、模板默认。
- **文档现状**：
  - `ROLES` §8 有 `recommended_tools`/`forbidden_actions`，但只是“建议”，没有工具注册/发现/权限契约。
  - `extending.md` 标题写了“加角色/剧本”，正文只有工具/adapter/legacy workflow，**没有角色/剧本扩展章节**。
  - `FUTURE_BACKLOG` 有“UI 编辑器/剧本可视化编辑”，但没有角色库/流节点的数据模型。
- **差距**：这是你“模块化、插件式、模板默认”的核心，当前只有方向，没有 schema。
- **建议**：
  - 定义 `role.yaml` 的 `tools` 引用方式（工具名 → 能力描述 → 入口），以及“新增工具只加文件”的路径；
  - 定义 `playbooks/*.yaml` 的节点/边/角色引用 schema（哪怕先不实现 UI）；
  - 在 `extending.md` 补“加角色 / 加剧本 / 给角色加工具”三节。

### G6 子 agent 不写公司项目的强制机制缺失

- **文档现状**：
  - `ROLES` §8 说“默认是建议，不是硬限制；硬边界由 aiflow policy 保证”。
  - `CONDUCTOR` §7.4 说“子 agent 不得写公司项目；公司项目文件只能由主 CC 过 policy 后应用 patch”。
  - `ARCHITECTURE` 红线 1 要求零写入。
- **代码现状**：`aiflow/core/policy.py` 只包住 aiflow 自己的工具入口（build/deploy/ssh…）；**CC 原生的 `Write`/`Edit` 不经过 aiflow policy**。一个角色子 agent 如果拿到写工具，可以直接改项目文件，policy 拦不住。
- **差距**：无痕红线在“角色层”目前靠 prompt 自觉，不是靠机制。`FUTURE_BACKLOG` 把“Claude Code hooks 硬限制”后置了，但 `ROLES` §8 的表述让人误以为已经有硬边界。
- **建议**：
  - Phase -1 明确验证：角色子 agent 是否只给只读工具 + 报告返回；开发角色是否只返回 patch；
  - 若子 agent 需要写，只允许写 `vault/`/`handoffs/`，并用 CC 的 permissions/hooks 或工具白名单限制项目路径；
  - 修改 `ROLES` §8 的措辞：当前是“建议 + 主 CC 代执行”，不是“policy 硬保证”。

### G7 角色迭代只有评估，没有版本/changelog 契约

- **你的原话**：角色是不断设计、迭代、优化的；不同阶段会重新理解。
- **文档现状**：`ROLES` §1 有 `version`，§9 有 5 场景评估；但没有规定“改角色时写什么、旧版本怎么留、如何回滚、如何比较”。
- **建议**：在 `ROLES` 增加“角色变更记录”约定：`vault/roles/<name>/CHANGELOG.md`（版本/改了什么/为什么/评估分数/回滚条件）。这与 `DECISIONS` 的决定归属一致。

### G8 测试角色缺少骨架

- **文档现状**：`PLAYBOOKS` §11.3、ADR-054 把测试后置到 Phase 3，方向正确；但只写了“生成 test-plan/test-script.py/test-run.json”，没有模板/契约/目录/安全边界。
- **差距**：你说测试角色“每个项目每个需求都不一样，需要二次开发”；文档没有给出“二次开发的起点”。
- **建议**：Phase 3 前先定义最小骨架：
  - `vault/roles/tester/role.yaml` + `SKILL.md`；
  - `test-plan.md` / `test-run.json` 的 frontmatter schema；
  - UI/数据/通信三种模板的占位；
  - 脚本只写 `vault/`，执行需确认；失败回 developer。

### G9 公司规范缺失时的“规范角色”未定义

- **你的原话**：如果公司规范缺失/过时，显式问你是否补充；是 → 分析文档/更新规范 → 再开发；否 → 按默认规范。
- **文档现状**：`PLAYBOOKS` §6.2 写了这个流程，但“分析/规范角色”没有名字：是 project-analyst、architect，还是一个新的 `standards` 角色？
- **建议**：明确由 `project-analyst`（或 `architect`）兼任“规范提取”，产出 `standards/*.md`；在 `ROLES` 的 `project-analyst` 输出里加上 `standards/`。

---

## 4. 文档间矛盾（需要修正）

> 这些是“同一个事实，不同文档说法不同”。按严重度排序。

| # | 矛盾 | 证据 | 建议 |
|---|---|---|---|
| D1 | **存储模型两套并存**：一套说 `vault/projects` 是项目记忆，`data/` 是缓存；另一套说 `data/workspaces` 就是项目记忆。 | `VAULT` §1/§4、`README` §4、`PLAYBOOK_NEW_COMPANY` §0 说 vault；`PROFILES` §6、`EVIDENCE_AND_RAG` §5/§11、`environment.md` §1 说 `data/workspaces`；`STATUS` §6 说“后续迁 vault/projects”。 | 在 `STATUS`/`VAULT` 顶部加 **Current / Target** 两栏；或统一改成一个模型。Phase 0 前必须拍板。 |
| D2 | **`vault/` 说 git-ignored，但 `.gitignore` 没有 `vault/`**。若在仓库根建 vault，公司记忆会进 git。 | `VAULT` §1.2、`README` §4、ADR-050；`.gitignore` 只有 `data/` 和 `.aiflow/`。 | 决定 vault 路径：仓库根 `vault/`、包内 `aiflow/vault/`、还是仓库外 `~/.aiflow-vault/`；并解决“禁止改 .gitignore”的适用范围（公司项目 vs 本仓库）。 |
| D3 | **“唯一全局写入是 `~/.claude.json`”不成立**。 | `WHAT_IT_IS` §三.3、`PORTABLE` §7、`README` §6；但 `aiflow setup --install-cc-skills` 会写 `~/.claude/skills/` + `.aiflow-cc-skills.json`；`aiflow policy set --scope global` 会写 `~/.aiflow/policy.global.yaml`。 | 改成“全局写入只有三类，均 opt-in/可卸载：`~/.claude.json`、`~/.claude/skills/`、`~/.aiflow/policy.global.yaml`”；或在文档中明确“唯一默认写入”。 |
| D4 | **Phase 1 范围不一致**：`4 roles + 2 playbooks` vs 表格里 3-4 条 Phase 1。 | `BLUEPRINT` §6、`ARCHITECTURE` §8 说 2 playbooks；`PLAYBOOKS` §2 表把 `project_onboarding_docs`、`existing_code_onboarding`、`feature_development` 标 Phase 1，`debug_crash` 标 Phase 1-2。 | 明确“Phase 1 到底做哪 2 条”，其余标 Phase 1-2/2。 |
| D5 | **Git 角色的阶段矛盾**：一处说 Phase 3/可由主 CC 兼任，另一处默认流里已经用 `role: git`。 | `ROLES` §6.1/§6.2 把 git 放 Phase 3/可选；`PLAYBOOKS` §3 `feature_development` 有 `role: git`；`CONDUCTOR` §5 `done` → git/主 CC。 | Phase 1 明确：Git 是“主 CC 兼任”还是“独立角色”；playbook 里用 `role: conductor` 还是 `role: git`。 |
| D6 | **G3 “除 gate 外无人工介入”与全篇的人工确认冲突**。 | `WHAT_IT_IS` §七 G3；但路线确认、需求问答、teach-back、记忆确认、git 确认都需要人。 | 改为“除需求问答、路线确认、teach-back、关键 gate 外，无额外人工介入”；或明确 G3 只指 build→review→git 段。 |
| D7 | **主 CC 边界矛盾**：一处说主 CC 不读全仓库/不做具体分析/不改代码；另一处说子角色失败时主 CC 自己做该角色、同会话换帽子。 | `BLUEPRINT` §2.3、`ARCHITECTURE` §2；`CONDUCTOR` §9、`ROLES` §2。 | 把“主 CC 本体”和“主 CC 换帽子/兜底”分开写：本体不越界；兜底是显式降级模式，需记录。 |
| D8 | **状态词汇不一致**：`ready_for_review` vs `ready`。 | `VAULT` §3.2 frontmatter；`PLAYBOOKS` §3 `development.status == "ready"`。 | 统一状态机词汇（建议 `draft/ready/approved/changes_requested/blocked`）。 |
| D9 | **`PROFILES` 的 project.type 映射交叉引用是坏的**。 | `PROFILES` §1 说“见 `docs/PLAYBOOKS.md` 与 `docs/ROLES.md`”；但这两篇没有 project.type → adapter/workflow 映射。实际在 `tests/contract/test_project_type_mapping.py` + `aiflow/tools/init.py`。 | 改为指向 `extending.md` 或新增一节“project.type 映射契约”；或直接把映射表放进 `PROFILES`。 |
| D10 | **`extending.md` 标题承诺“加角色/剧本”，正文没有**。 | 标题与 §0 声明“角色/剧本是第一等扩展点”；正文只有工具、legacy workflow、adapter。 | 补“加角色 / 加剧本 / 给角色加工具”三节；否则改标题，避免误导。 |
| D11 | **Conductor skill 不存在，但文档说可安装**。 | `CONDUCTOR` §1/§4 给 `aiflow-conductor` SKILL.md；`PLAYBOOK_NEW_COMPANY` §1.3 说 `setup --install-cc-skills` 安装 onboarding/usage/conductor/roles；实际 `cc_skills/manifest.yaml` 只有 onboarding/usage/router/architect/developer/qa。 | Phase 1 先写 `cc_skills/conductor/SKILL.md` 并加入 manifest；或把文档标记为“Phase 1 目标”。 |
| D12 | **CLAUDE.md 说“四条红线”，ARCHITECTURE 有 5 条**。 | `CLAUDE.md` §A 列 4 条；`ARCHITECTURE` §3 有红线 1-5（第 5 条“单一 Conductor”）。 | 在 CLAUDE.md 补第 5 条，或改成“详见 ARCHITECTURE §3（5 条）”。 |
| D13 | **STATUS 说“文档改动未提交”，实际工作区干净、文档已提交**。 | `STATUS` §3 最后一行；**分析时** `git status --porcelain` 为空；HEAD `c8f7cfe`。 | 更新 STATUS §3。 |
| D14 | **测试数/平台状态在活跃文档重复**，违反 R-Meta-10“只写 STATUS”。 | `PORTABLE_DISTRIBUTION` §9、`WINDOWS_ACCEPTANCE` 头部/§10 仍有 1261/1211 passed 等。 | 改成“见 STATUS”；保留日期/HEAD/验收结论即可。 |
| D15 | **`clean --purge --global-cache` 会删 `data/`，但当前 `data/workspaces` 里是知识/案例/引用（资产）**。 | `aiflow/cli.py` `_cmd_clean` 删 `DATA_DIR`；`TESTING` T-1.3 也断言删 `data/`；而 `VAULT` 说 data 是缓存、vault 是资产。 | 迁移完成前，不要在文档里把 `clean --purge --global-cache` 当“安全清缓存”；或先实现 export/migrate。 |
| D16 | **`company purge` 只删 `<data_root>/workspaces`，覆盖不到未来的 `vault/projects`**。 | `aiflow/tools/company.py` 明确只删 workspaces；`VAULT` §4.7 说 `company purge` 可清公司数据。 | vault 落地时，purge 需要同时覆盖 vault 项目记忆；或在文档写清“purge 只清 data，vault 需 export/手动删”。 |
| D17 | **“本体包 = 代码 + vault”与“vault git-ignored”冲突**。 | `README` §4/`PLAYBOOK_NEW_COMPANY` §0 说本体包含 vault；`VAULT` §1.2 说 vault 单独私有仓库/U 盘。 | 明确“本体包（git）+ 资产包（vault，单独携带）”；或把 vault 纳入本体但加密/脱敏。 |
| D18 | **`vault/` 路径写法不统一**：`aiflow/vault/` vs 仓库根 `vault/`。 | `ADR-050` 写 `aiflow/vault/{...}`；`VAULT` §1 树是仓库根 `aiflow/ ├── vault/`；`README` §4 是 `aiflow/vault/`。 | 统一为一个绝对/相对路径，并写进 `.gitignore` 决策。 |
| D19 | **`clean --global-cache` 的 help 说 `~/.aiflow`，代码删的是工具根 `data/`**。 | `aiflow/cli.py` 参数 help；`_cmd_clean` 用 `DATA_DIR`。 | 修文档/help 与实现；并确认 `~/.aiflow/policy.global.yaml` 是否要清。 |
| D20 | **根文档链接坏了**：`CLAUDE.md`/`README.md` 把 `PROFILES.md`、`EVIDENCE_AND_RAG.md` 当根文件，实际在 `docs/`。 | `CLAUDE.md` 文档地图、`README` §8；`ls` 根目录无这两个文件。 | 改成 `docs/PROFILES.md`、`docs/EVIDENCE_AND_RAG.md`。 |
| D21 | **`autonomous` 术语歧义**：既指旧确定性工作流模式，又明确“不做自治 agent”。 | `CLAUDE.md` §B 意图路由 `workflow(mode="autonomous")`；`ARCHITECTURE` §6/§7 保留 autonomous/daemon；`BLUEPRINT` §1.3 不做自治蜂群。 | 统一术语：旧模式叫“evidence-chain / 自动取证模式”，不要用 autonomous 指代多 agent。 |

---

## 5. 文档 vs 代码现状（事实清单）

> 这不是“代码错了”，而是“文档有时把目标态写成当前态”。下一轮 Phase -1/Phase 0 必须以这张表为准。

| 项 | 文档说法 | 代码/仓库现状 | 结论 |
|---|---|---|---|
| `vault/` | 角色/剧本/项目记忆/导出都在 `vault/` | **不存在**；`.gitignore` 也没有 `vault/` | 目标态，未实现 |
| `state.yaml` | 每个项目状态源 | **不存在**；状态在 `data/workspaces/*/aiflow.db`/`ledger.jsonl` | 目标态，未实现 |
| `handoffs/<task>/` | 角色交接目录 | **不存在**；无 CLI | 目标态，未实现 |
| `role.yaml` / `playbook.yaml` | 角色/剧本契约 | **不存在**；`cc_skills/roles/*` 是旧薄视角 | 目标态，未实现 |
| `events.jsonl` | 主 CC 写、看板读 | **不存在**；只有 `ledger.jsonl` | 目标态，未实现 |
| conductor skill | `aiflow-conductor` | **不存在**；manifest 无 conductor | 目标态，未实现 |
| `docs/archive/acceptance/FEASIBILITY.md` | Phase -1 产出 | **不存在** | 预期（Phase -1 未开始） |
| CLI `state/handoff/role/playbook` | `README` §5 说走 CLI | **CLI 无这些子命令** | 文档超前 |
| CLI `export` / `scaffold` | `VAULT` §4.8/§6、`PLAYBOOKS` §10、`PLAYBOOK_NEW_COMPANY` §4 | **CLI 无 export/scaffold** | 目标态，未实现 |
| `aiflow setup --install-cc-skills` | 安装 conductor/roles | 只安装 legacy manifest：onboarding/usage/router/architect/developer/qa | 部分实现，v4 角色缺失 |
| `company purge` | 清公司数据 | 实现存在，但只删 `<data_root>/workspaces` | 部分实现；vault 未覆盖 |
| `clean --purge --global-cache` | 清缓存/无痕卸载 | 实现存在；会删工具根 `data/`；help 说 `~/.aiflow` | 语义需澄清 |
| MCP 10 工具 | 10 个 | **实测 10 个** | 一致 |
| `pytest` 基线 | 1232 + 1 skip | **实测 1232 + 1 skip** | 一致 |
| 旧 workflow/gate/skill loader | 保留为证据链/Phase 1 清理 | `gate.create_gate/submit_gate` 存根与 `core/skill.py` 已于 2026-11-30 清理；workflow engine 仍被 runner 使用 | 与 STATUS 一致 |
| `data/workspaces` | `STATUS` 说“后续迁 vault/projects” | 实际已有 profile/knowledge/cases/references/ledger | 当前态；迁移未做 |

**关键判断**：`STATUS` 是唯一诚实地写了“代码未改、Phase -1 待启动”的文档；`README`、`PLAYBOOK_NEW_COMPANY`、`VAULT`、`CONDUCTOR` 在若干处把 v4 目标写成了“现在就能用”。这不是小事：下一个 AI 很可能会去执行 `aiflow export`/`state`/`vault` 命令，然后发现不存在。

---

## 6. 建议修正顺序

> 原则：先修“会误导下一个 AI”的，再修“设计缺口”，最后修文字/链接。

### P0：进入 Phase -1 之前必须解决

1. **给文档分层**：在 `STATUS`/`VAULT`/`README`/`PLAYBOOK_NEW_COMPANY` 顶部统一加“Current（已实现）/ Target（Phase 1-3）”标记；所有 `vault/state/handoff/role/playbook/export/scaffold` 都标 Target。
2. **拍板 vault 路径与 gitignore**：仓库根 / 包内 / 仓库外三选一；解决“禁止改 .gitignore”的适用范围；确保公司记忆不会误入 git。
3. **拍板资产/缓存模型**：`vault` 迁移前，`clean --purge --global-cache` 不能当“安全清缓存”；先设计 export/migrate，或明确“data 当前含资产，purge 会删”。
4. **修正“唯一全局写入”**：列出 `~/.claude.json`、`~/.claude/skills/`、`~/.aiflow/policy.global.yaml` 三类；标 opt-in/可卸载。
5. **读 README/PLAYBOOK_NEW_COMPANY 的“当前可用命令”清单**：把未实现的 `state/handoff/role/playbook/export/scaffold` 标成 Phase 1/3；不要让下一个 AI 直接执行。
6. **把 conductor skill 加入 manifest，或明确标 Phase 1 目标**；否则 `setup --install-cc-skills` 与文档不一致。
7. **明确 Phase 1 范围**：4 roles 是哪些；2 playbooks 是哪两条；git 是主 CC 兼任还是独立角色。

### P1：设计补强（Phase 0-1）

8. **个人思维画像**：新增 `vault/personal/thinking-profile.md`，加入角色 `read_first`；teach-back 差异回写。
9. **需求/PM 评审与用户评审**：在 `feature_development` 加可选 `requirement_review` 节点；拆分 `product`/`user` 或写清双帽子。
10. **调试角色**：决定 `debugger` 是否独立；至少给 developer 的 debug 模式独立检查表/停止规则。
11. **子 agent 不写项目的机制**：Phase -1 验证工具白名单/权限；把 ROLES §8 的“policy 硬保证”改成“建议 + 主 CC 代执行 + 待 hooks 硬化”。
12. **扩展指南补齐**：`extending.md` 增加“加角色 / 加剧本 / 给角色加工具”；定义 `role.yaml` 工具引用与 `playbook.yaml` 节点/边 schema。
13. **角色版本/changelog**：`vault/roles/<name>/CHANGELOG.md` + 评估分数 + 回滚条件。
14. **测试角色骨架**：Phase 3 前给 `tester` 的 role/SKILL/test-plan/test-run 模板。

### P2：文字与交叉引用

15. 修 `CLAUDE.md` 的“四条红线”→ 5 条。
16. 修 `STATUS` §3 的“文档未提交”过时句。
17. 修根文档链接：`CLAUDE.md`/`README.md` 的 `PROFILES.md`、`EVIDENCE_AND_RAG.md` → `docs/...`。
18. 修 `PROFILES` 的 project.type 映射交叉引用。
19. 统一状态词汇（`ready` / `ready_for_review`）。
20. 把 `PORTABLE_DISTRIBUTION`/`WINDOWS_ACCEPTANCE` 的测试数改成“见 STATUS”。
21. 统一 `autonomous` 术语（旧模式叫 evidence-chain/自动取证）。
22. 补文档地图：`extending.md`、`environment.md`、`PORTABLE_DISTRIBUTION.md`、`docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md` 在 `BLUEPRINT`/`README`/archive README 的活跃列表里补齐或明确“按任务”。

---

## 7. 一句话结论

**你的蓝图没有被改坏；主干（主 CC + 角色 + handoff + 记忆 + 无痕）抓得很准。** 当前最大的风险不是“设计方向错”，而是“文档把目标态写成了当前态”，以及“vault 资产模型与现有 data 模型没有完成切换”。先把这两件事说清楚，再进 Phase -1；否则下一个 AI 会在不存在的 `vault/`、`state.yaml`、`aiflow export` 上浪费时间，甚至误删现有 `data/workspaces` 里的项目记忆。

---

## 8. 本轮文档完善记录（2026-11-27）

> 本节记录“分析稿指出的问题”哪些已在文档中落实；代码仍未改。

### 8.1 已落实到文档

| 原问题 | 落实位置 |
|---|---|
| Current/Target 混写 | `STATUS.md` §0；BLUEPRINT/ARCHITECTURE/VAULT/ROLES/PLAYBOOKS/CONDUCTOR/README/PLAYBOOK_NEW_COMPANY 顶部 Target 标记 |
| vault/data 两套存储模型 | `STATUS.md` §0 + `VAULT.md` §1.2/§5 + `PROFILES.md` §6 + `EVIDENCE_AND_RAG.md` §5/§11 + `environment.md`；ADR-059/060/065。**ADR-060 已按指挥官澄清改为：代码只存指针不复制；文档读原路径或用户放 `docs/`，aiflow 不自动复制；第一次项目对话建 `PROJECT.md`/`index.yaml`/`state.yaml`。** |
| vault 路径/gitignore 不一致 | ADR-059：仓库根 `vault/`；Phase 0 加 `.gitignore`（需批准）；公司项目 `.gitignore` 永不改 |
| 唯一全局写入不成立 | `WHAT_IT_IS.md` §三.3、`README.md` §6、`ARCHITECTURE.md` 红线 1、`CONVERSATION_RULES.md` R-Meta-2、`PORTABLE_DISTRIBUTION.md` §7、`cc_skills/onboarding/SKILL.md` |
| Phase 1 范围不清 | ADR-062 + `BLUEPRINT.md` §6 + `ARCHITECTURE.md` §8 + `PLAYBOOKS.md` §2：4 roles + 2 主闭环；Git 主 CC 帽子；debug developer 帽子 |
| Git 角色阶段矛盾 | `PLAYBOOKS.md` §3/§6.7/§6.5、`CONDUCTOR.md` §5、`ROLES.md` §6.1：Phase 1 主 CC 帽子，独立角色 Phase 3 |
| 状态词 `ready` vs `ready_for_review` | `PLAYBOOKS.md` §3、`extending.md` §0.5 统一 `ready_for_review` |
| 需求/PM/用户评审缺失 | ADR-063 + `PLAYBOOKS.md` §3/§6/§11.2 + `ROLES.md` §6.2：可选节点，Phase 2 默认开启 |
| 调试角色被并入 developer | ADR-062 + `ROLES.md` §6.1/§6.2 + `PLAYBOOKS.md` §7：Phase 1 developer 帽子，Phase 2 评估独立 debugger |
| 个人思维画像缺失 | ADR-064 + `VAULT.md` §4.6 + `ROLES.md` §5/§10 + `STATUS.md` 缺口表 |
| 角色工具/角色库/流程图缺设计 | `ROLES.md` §8（tools 白名单）+ `extending.md` §0.5 + `FUTURE_BACKLOG.md` |
| 角色层零写入无强制 | ADR-061 + `CONDUCTOR.md` §2/§7.4 + `ROLES.md` §8：当前只读+报告，hooks Phase 2 |
| 角色迭代无 changelog | `ROLES.md` §9/§11 + `VAULT.md` §1 |
| 测试角色无骨架 | `PLAYBOOKS.md` §11.3 + `TESTING.md` §10 |
| 规范角色未命名 | `ROLES.md` §10.1 + `PLAYBOOKS.md` §6.2：project-analyst/architect 提取 standards |
| 根文档链接坏 | `CLAUDE.md`/`README.md` → `docs/PROFILES.md`/`docs/EVIDENCE_AND_RAG.md`；BLUEPRINT/STATUS 根文件用 `../` |
| 四条红线 vs 五条 | `CLAUDE.md` 改为五条 |
| 测试数重复 | `PORTABLE_DISTRIBUTION.md`/`docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md` 改为“见 STATUS” |
| `autonomous` 术语歧义 | `CLAUDE.md` 意图路由加注：旧确定性工作流，不是多 Agent 自治 |
| 主 CC 边界/兜底矛盾 | `CONDUCTOR.md` §9：显式换帽子 + route_overrides，不改变本体边界 |
| G3 无人工介入过强 | `WHAT_IT_IS.md` §七 G3 改为“除需求问答/路线确认/teach-back/记忆确认/关键 gate 外” |

### 8.2 仍待代码/Phase 0-1 完成（本轮未改代码）

- 实现 `vault/`、`state.yaml`、`handoffs/`、`role.yaml`、`playbook.yaml`、`events.jsonl`。
- 实现 CLI `project attach`（`PROJECT.md`/`index.yaml`/`state.yaml`，代码只指针）、`state`/`handoff`/`role`/`playbook`/`export`/`scaffold`。
- 写 `cc_skills/conductor/SKILL.md` 并加入 manifest；迁移 4 个 v4 角色。
- Phase 1 迁移 `data/workspaces` 记忆到 `vault/projects`（ADR-065）。
- `company purge` 覆盖 vault；`clean` 只删 data；`export` 脱敏。
- 子 agent 只读/工具白名单/零写入验证（Phase -1）。
- `aiflow/cli.py` `clean --global-cache` help 与实现不一致（help 说 `~/.aiflow`，实现删 `DATA_DIR`）。
- 补 `TESTING.md` §10 的 V-1~V-10 契约测试。

---

_最后更新：2026-11-27｜分析稿；第 8 节记录本轮文档完善；代码未改。_