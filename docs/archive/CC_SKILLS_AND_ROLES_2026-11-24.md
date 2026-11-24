# CC Skills 与角色路由（归档）

> **ARCHIVED 2026-11-24**：内容已并入 `docs/PRODUCT_MODEL.md` §8；本文保留设计细节，不作为当前规范。
>
> 层级：L1 设计｜状态：🗄️ 归档｜最后更新：2026-11-21
> 上位：`docs/PRODUCT_MODEL.md`、`docs/WHAT_IT_IS.md`、`DECISIONS.md` ADR-001。
> 目标：让 CC 在任何公司项目里，**先知道自己的角色、规则、该看什么、该调什么工具**；角色不是多 Agent。

---

## 1. 为什么放在 CC skill 层

- aiflow 是“感知-执行层”，不替 CC 思考（`WHAT_IT_IS.md` §四）。
- 角色（架构师/开发/经理/QA/产品）是**视角与提问方式**，不是确定性执行；应由 CC 的 skill 承载。
- Claude Code 的 skills 是渐进披露的指令层：启动只加载名称/描述，需要时再读全文；不会把全部知识塞进 context。
- MCP 工具是“手”；skills 是“怎么用手的知识”。两者分离，工具保持通用。
- 多 Agent 是已放弃方向（ADR-001）；单 CC 内切换角色更省 token、更可控。

---

## 2. 目录布局（建议）

```
cc_skills/
├── onboarding/SKILL.md        # 第一对话：安装/注册/API/重启
├── usage/SKILL.md             # 公司项目：tool-first/无痕/证据/stale/知识顺序
├── router/SKILL.md            # 意图 → 角色 → 工具
└── roles/
    ├── architect/SKILL.md
    ├── developer/SKILL.md
    ├── manager/SKILL.md
    ├── qa/SKILL.md
    └── product/SKILL.md
```

- 与现有 `skills/`（aiflow 内部 LLM 节点的 prompt）分开，避免混淆。
- `aiflow setup --install-cc-skills` 可把 `cc_skills/*` 安装到 `~/.claude/skills/`（opt-in）。
- 公司项目不放 `CLAUDE.md`/`.claude`；全局 skill 是无痕方式。

---

## 3. Skill 的职责

| skill | 何时用 | 内容 |
|---|---|---|
| onboarding | 第一次在新机器/新公司 | 检测 OS/Python；安装选项；离线/在线；RAG；MCP 注册；全局 skill；API 默认否；重启提示 |
| usage | 每次在公司项目用 aiflow | 先 brief/knowledge/case；tool-first；不写项目；不可逆先问；stale 重启；证据引用 |
| router | 用户提出需求 | 意图分类；选 1-2 角色；给工具清单；无匹配回退 |
| roles/* | 需要某视角 | 关注点、要问的问题、可调工具、输出模板 |

**注意**：skill 是“建议 + 规则”，不是硬权限。硬边界仍是 policy/gate/无痕测试。

---

## 4. 角色定义（可扩展）

| 角色 | 关注点 | 常用工具 | 输出 |
|---|---|---|---|
| architect | 模块边界、依赖、入口、数据流、可扩展性、风险 | brief、analyze、retrieve、logs | 架构图/风险清单/决策建议 |
| developer | 具体实现、构建、运行、调试、修复 | build/run/deploy/serial/debug/logs/collect | 复现步骤/补丁建议/验证结果 |
| manager | 范围、里程碑、风险、投入、依赖 | brief、collect、ledger | 计划/风险/阻塞/下一步 |
| qa | 可测性、边界、回归、证据 | build/run/logs/serial/collect | 测试计划/失败证据 |
| product | 用户场景、需求边界、术语、文档 | brief、knowledge、references | 需求澄清/术语表/待确认问题 |

- 角色可以组合：例如 architect → developer → qa 顺序；同一 CC 内完成。
- 角色不并发投票、不互相调用 Agent；避免多 Agent 的误差放大与 token 成本。
- 角色输出必须引用证据；没有证据就标 unknown。

---

## 5. 路由规则

```
用户需求
  → 意图分类（debug/build/deploy/analyze/review/requirements/onboarding）
  → 选角色（1-2 个）
  → 选工具（角色建议 + 需求）
  → brief/knowledge/case 先行
  → 执行/证据
  → 输出 + 沉淀
无匹配 → 回退 CC 自由分析；仍可调基础工具
```

- 路由可由 `router/SKILL.md` 的规则 + CC 判断完成，不需要改 aiflow 核心。
- 若未来需要更强约束，可在 workflow YAML 里声明 `roles`/`tools`（确定性分支），但不要扩成通用 DSL。
- 角色名、关键词、工具映射放 skill/YAML，不进 Python 硬编码。

---

## 6. 项目知识读取顺序（写入 usage skill）

1. `aiflow brief`（含 knowledge/references/cases 摘要）
2. `knowledge/architecture.md` / `decisions.md` / `glossary.md`
3. `cases/` 相似症状
4. 代码/符号索引
5. `references/`（datasheet/公司文档）
6. 网络（仅允许且本地不足）

> 这条规则的目的：每个对话先继承上一次的知识，不重复全量分析。

---

## 7. 安装与更新

- `aiflow setup --install-cc-skills`：
  - 复制 `cc_skills/*` 到 `~/.claude/skills/aiflow-*`；
  - 不写公司项目；
  - 可 `aiflow clean`/uninstall 移除。
- 工具更新后：重新安装 skills（或同步版本）；重启 CC。
- 角色迭代：改 `cc_skills/roles/*/SKILL.md`，加评估案例；不需要改核心代码。
- 版本化：skill 目录带 `version`/`updated_at`；`aiflow --version` 可查。

---

## 8. 与 MCP 的关系

- MCP 提供 10 个工具；skills 告诉 CC 何时/如何调用。
- MCP prompts/resources 可作为补充，但客户端支持不稳定；**不要依赖 MCP prompt 作为唯一规则载体**。
- `brief`/`doctor` 返回的 `next_actions` 可作为运行时提示；skill 作为常驻规则。
- G2 stale 检测：工具返回 stale 时，skill 规定 CC 提示重启。

---

## 9. 评估与演进

- 角色输出质量用评估集：给定项目 + 问题，检查是否引用了 brief/knowledge、是否漏关键风险、是否越权。
- 角色 prompt 变更需跑评估；不通过不合并。
- 新领域（kernel/driver/android/automotive/AV/RTOS）优先加 role/skill + profile/adapter，不改核心。
- 角色不是“万能”：无资料时明确 unknown；不编造行业/用户心理。

---

## 10. 验收

- [ ] 第一个对话能按 onboarding skill 给选项并完成安装/注册/重启提示。
- [ ] 公司项目里 CC 能自动找到 profile，先 brief/knowledge，再调工具。
- [ ] 用户说“以架构师视角”时，CC 读 architect skill 并引用证据。
- [ ] 角色切换不产生多 Agent/并发投票。
- [ ] 工具/角色更新后，重启 CC 生效；stale 有提示。