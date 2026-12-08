# 公司项目的规则、记忆与角色 Skill 模型

> 层级：L2 操作｜状态：✅ P0-P4 已实现（2026-12-02）；残项见 `docs/STATUS.md` §5｜上位：`docs/BLUEPRINT.md`、`ARCHITECTURE.md`、`CONVERSATION_RULES.md`、`docs/VAULT.md`
> 目的：回答两件事：
> 1. 为什么开发 aiflow 时，新对话经常不按 CLAUDE.md/对话规则走？
> 2. 去一个新公司用 aiflow 时，公司规则、项目记忆、角色 skill、个人默认偏好该怎么分层和落地？

---

## 0. 一句话

**规则要分层：个人默认 → 公司规则 → 项目规则 → 本轮任务；规则必须能被“读到、看到、校验到”，不能只写在长文档里靠模型自觉。**

---

## 1. 用户表述（整理）

1. 开发 aiflow 时，对话规则写在 `CLAUDE.md` 里，但每开一个新对话都要用户主动提，模型才会照做。
2. 去新公司使用 aiflow：每个项目规则不同；aiflow 不干扰原项目架构，只在 aiflow 自己的目录/公司项目资产目录记录。
3. 公司规则文档可能很多，可能和项目放一起，也可能不一起；如果放一起，第二次使用（第一次是配置 aiflow）就用分析剧本分析项目。
4. 分析角色参与：要做什么、怎么做，类似 skill；角色分析项目时，**有文档就主打文档**，把重要的写进规则（规范/限制/权限），其他写进项目记忆。
5. 没接公司工具时，也要有默认规则与限制，可能是个人偏好。
6. aiflow 是为个人方便/偏好而做的；跨平台、无痕、模块插件、可视、跨公司、灵活、架构等都是需求。

---

## 2. 为什么新对话不按规则走（诊断）

### 2.1 事实

- 新对话自动加载：用户/项目 `CLAUDE.md` + 记忆索引 `MEMORY.md`（一行一条）。
- 不会自动加载：`CONVERSATION_RULES.md` 全文、记忆正文、`docs/` 下的计划/规则细节。
- `CLAUDE.md` 已写明“接手第一步”，但它是**长文档 + 链接**；模型可能只扫标题就进入用户任务。

### 2.2 原因

1. **规则太长、太分散**：硬规则和产品说明混在一起；模型注意力被当前任务占据。
2. **没有会话级强制注入**：没有 SessionStart hook 把“必读 5 条”打进上下文；全靠模型自觉。
3. **规则是概率执行**：写进文档不等于执行；模型可能漏掉“需要用户回复就用面板”这类交互规则。
4. **记忆是项目级、按需召回**：`~/.claude/projects/<project>/memory/` 只对本项目；记忆正文不自动加载。
5. **新规则没有落盘**：只在对话里说过的偏好，下一次对话不存在。
6. **规则之间存在冲突**：例如 `CONVERSATION_RULES.md` R-Meta-2 的全局写入白名单只有 `~/.claude.json`、`~/.claude/skills/`、`~/.aiflow/policy.global.yaml`，不含 `~/.claude/CLAUDE.md`；想加用户级硬规则，必须先改规则/获批。

### 2.3 可行的修复（按可靠性排序）

1. **`CLAUDE.md` 顶部加 5-8 行“硬规则”**：交互面板、双平台、无痕、原子单元、先报告、读 STATUS §1。短、命令式、可检查。
2. **SessionStart hook**：在项目 `.claude/settings.json` 加一个只读 hook，会话开始打印/注入这 5-8 行 + “先读 STATUS §1”。这是一次配置变更，需用户批准。
3. **用户级 `CLAUDE.md`**：把跨项目的交互偏好放这里，但违反当前 R-Meta-2 白名单；要么修改 R-Meta-2（加第 4 类全局写入，需批准/ADR），要么只放在 aiflow 项目。
4. **技能化**：做一个 `aiflow-dev-start` skill，描述里写明“开发 aiflow 前先读 STATUS §1/规则”；模型仍可能不主动调用，但比长文档显眼。
5. **每次收尾用面板**：把“提交/下一步/暂停”也做成 `AskUserQuestion`，用行为强化规则（参见记忆 `give-options-to-choose`）。

> 建议：先做 1 + 2（项目内、最小改动），再决定是否改 R-Meta-2 做 3。不要直接改全局 `CLAUDE.md`。

---

## 3. 现有机制盘点（文档里其实已有）

| 需求 | 已有机制 | 文档 |
|---|---|---|
| 无痕、不干扰公司项目 | R-Meta-2；只写 vault/data；代码只存指针；`scaffold` 授权 + manifest + rollback | `CONVERSATION_RULES.md`、`docs/VAULT.md`、`ARCHITECTURE.md` |
| 跨公司/跨项目资产 | `vault/roles/`、`vault/playbooks/` 全局；`vault/projects/<p>/` 项目记忆；`vault/personal/` 跨项目经验；`company purge` | `docs/VAULT.md` §1/§4 |
| 个人偏好 | `vault/personal/thinking-profile.md`、`career/`、`packs/`、`policy.global.yaml` | `docs/VAULT.md` §4.6、`docs/ROLES.md` |
| 公司规范 | `vault/projects/<p>/standards/`；project-analyst 明显时提取 | `docs/VAULT.md` §4.1、`docs/ROLES.md` §10.1 |
| 文档型项目分析 | `project_onboarding_docs`：文档清点 → 产品/架构/术语 → teach-back → 记忆 | `docs/PLAYBOOKS.md` §2/§8 |
| 代码型项目分析 | `existing_code_onboarding`：brief/doctor → 代码结构 → profile → 记忆 → teach-back | `docs/PLAYBOOKS.md` §2 |
| 角色 skill | `role.yaml` + `SKILL.md`；`cc_skills/roles/*`；`read_first` | `docs/ROLES.md`、`cc_skills/` |
| 模块/插件 | packs（行业知识）、adapters、roles/playbooks 外置 | `docs/extending.md`、`ARCHITECTURE.md` R-Meta-4 |
| 可视化 | `edit serve`（编辑角色/剧本）+ `dashboard --serve`（只读） | `docs/UI_WORKBENCH.md`、`docs/archive/phases/PHASE4_P4-2_REPORT.md` |
| 灵活/架构 | 分层、知识外置、单一 conductor、无痕 | `ARCHITECTURE.md`、`docs/DECISIONS.md` |

**结论**：大方向都写过了；缺的是**规则分层、公司级资产、规则提取 stage、默认偏好层、规则可见性**。

---

## 4. 缺口

1. **规则优先级未形式化**：个人默认 / 公司规则 / 项目规则 / 任务指令，谁覆盖谁没有明确表；`state.constraints` 目前只有 `no-trace` 等零散项。
2. **公司级（非项目级）资产缺失**：`vault/projects/<p>/` 是项目级；同一公司的多个项目共享规则没有地方放。`vault/personal/` 是跨公司个人经验，不适合放公司机密。
3. **规则提取 stage 缺失**：`project_onboarding_docs`/`existing_code_onboarding` 分析产品/架构/记忆，但没有一个显式 stage 把文档里的“规范/限制/权限/流程”分类写入 `standards/`，并设 gate。
4. **角色 skill 组合缺失**：角色有 `SKILL.md`，但没有“这个项目/这个 stage 额外加载哪些 skill”的声明；公司/项目特定的“怎么做”无法按需附加。
5. **默认个人规则层缺失**：`thinking-profile.md` 是分析风格；`policy.global.yaml` 是工具策略；“默认交互/确认/平台偏好”没有统一位置。
6. **规则不可见**：UI 看不到“这次会话加载了哪些规则、来自哪里、哪条覆盖了哪条”。
7. **会话启动不可靠**：见 §2。

---

## 5. 提议模型

### 5.1 规则优先级（高 → 低）

1. **安全红线**：无痕、不可逆确认、密钥/凭据不读——永不可被覆盖。
2. **本轮任务指令**：用户当前消息。
3. **项目规则**：`vault/projects/<p>/standards/` + `state.constraints` + 已确认 decisions。
4. **公司规则**：`vault/companies/<company>/rules/`（新）+ 公司级 policy。
5. **个人默认**：`vault/personal/defaults.yaml`（新）+ `thinking-profile.md` + `~/.aiflow/policy.global.yaml`。
6. **行业包**：`packs/<industry>/`。
7. **内置默认**：aiflow 的通用行为。

冲突时高优先级覆盖低优先级，但必须写 `events.jsonl`/`state.constraints` 说明；安全红线不允许被覆盖。

### 5.2 存储布局（新增部分）

```text
vault/
├── companies/                      # 新：公司级资产（git-ignored）
│   └── <company>/
│       ├── RULES.md                # 公司规则索引（指向 rules/）
│       ├── rules/
│       │   ├── standards.md        # 命名/错误码/评审/文档
│       │   ├── limits.md           # 禁止 API/性能/内存/依赖限制
│       │   ├── permissions.md      # 能改什么/不能改什么/部署权限
│       │   └── workflow.md         # 构建/测试/发布/评审流程
│       ├── knowledge/              # 公司级事实/术语/组织
│       └── projects.yaml           # 公司项目清单（可选）
├── projects/<p>/standards/         # 项目级规则（已有）
├── personal/
│   ├── defaults.yaml               # 新：个人默认（交互/平台/确认阈值）
│   └── thinking-profile.md         # 已有：分析风格
└── ...
```

**边界**：公司原文不复制；只存派生规则 + 路径引用；`confidentiality`/`company` 字段；`company purge` 覆盖公司级目录。

### 5.3 第二次使用（公司项目）流程

第一次：安装/配置 aiflow（`setup`/`doctor`/MCP）。
第二次开始：

1. `aiflow setup --default-workspace`（可选）→ `project attach`（代码只存指针）。
2. 选择分析剧本：
   - 只有文档 → `project_onboarding_docs`
   - 有代码 → `existing_code_onboarding`
3. 在分析剧本中新增/明确 **`rules` stage**（建议放在“代码结构/文档分析”之后、`profile`/`teach_back` 之前）：
   - **role**：`project-analyst`（或新增 `rules-analyst`，先复用）。
   - **skill**：docs-first；读 README/CONTRIBUTING/规范/CI/权限/部署文档；没有文档再读代码/配置。
   - **分类**：
     - 规范 → `standards/`
     - 限制 → `standards/limits.md`
     - 权限 → `standards/permissions.md`
     - 流程 → `standards/workflow.md`
     - 其他事实/决策 → `knowledge/` 或记忆候选
   - **gate**：要么产出至少一份 `standards/*.md`，要么显式记录“未发现文档，使用个人默认 + 行业包”，由用户确认。
   - **零写入**：只写 vault；不写公司项目。
4. `teach_back`：用户用自己的话确认规则（尤其 permissions/limits）。
5. `memory`：事实/决策入 `knowledge/`；候选经用户确认。

### 5.4 角色 Skill

- 角色已有 `role.yaml` + `SKILL.md`；新增可选：
  - `role.yaml.skills: [rules-extraction, docs-first]`（声明该角色可用的 skill 包）
  - `vault/skills/<name>/SKILL.md`（跨角色 skill 包）
  - playbook stage 可声明 `skills: [...]`（本 stage 额外加载）
- 主 CC 派角色时传：role.yaml + 本 stage 的 skill + 项目/公司规则摘要 + bounded 文件。
- 知识外置：skill 是“怎么做”的检查表，不写进 Python。

### 5.4.1 角色 base + overlay（2026-12-08）

- **base**：`vault/roles/<role>/SKILL.md` 只放跨公司/跨项目通用的规范与思路。
- **overlay**：公司/项目特定规则放在 `vault/companies/<company>/rules/`、`vault/projects/<p>/standards/`、`knowledge/company-rules.md` 或 `profile.company_docs` 指向的文档；不写进 base skill。
- **提取**：project-analyst 读公司/项目文档，把规则/流程/工具/脚本入口提取到 `rules.md` → 用户确认后主 CC 写 `standards/`/`knowledge/`；不需要用户手写 skill。
- **派发**：conductor 把 base SKILL.md + overlay 路径/摘要一起传给角色；角色的 `read_first` 包含 overlay。
- **优先级**：沿用 §5.1（任务 > 项目 > 公司 > 个人）；冲突写入 `events.jsonl`/`state.constraints`；安全红线不允许被覆盖。
- **developer/reviewer**：developer 在授权项目根内直接写时遵循 overlay；reviewer 用 overlay 审需求/代码。

### 5.5 默认个人规则（没接公司工具时）

`vault/personal/defaults.yaml` 建议字段：

```yaml
language: zh-CN
platforms: [linux, windows]
interaction:
  replies: panel          # 需要回复时用面板 + Other
  recommend: true
confirmation:
  deploy: true
  restart: true
  source_write: true
  commit: true
defaults:
  build: tool-first
  no_trace: true
  cross_platform: true
```

- 与 `~/.aiflow/policy.global.yaml` 分工：`defaults.yaml` 是“工作偏好/默认确认级别”；`policy.global.yaml` 是“工具动作策略”。
- 公司/项目规则可以覆盖个人默认，但安全红线不行。

### 5.6 UI 展示

- 会话页显示“已加载规则”：
  - 来源（personal/company/project/task）
  - 摘要
  - 是否覆盖了低优先级规则
- 规则检查器：某项限制来自哪份文档/哪条 decision。
- 公司/项目资产浏览器：`companies/<company>/rules`、`projects/<p>/standards`、`knowledge`。
- 与 `docs/UI_WORKBENCH.md` 的会话时间线合并；不展示原始推理。

---

## 6. 分阶段计划

### P0：让新对话先按规则走（解决当前痛点）✅ 2026-12-02

- `CLAUDE.md` 顶部 6 条硬规则 + 1 页路由；`READING_MAP` 唯一文档地图；STATUS 瘦身。
- 未做：项目 `.claude/settings.json` 的 SessionStart hook（需批准）。
- 验收：Phase 5 新对话演练通过（0 次重问背景）。

### P1：个人默认 + 规则优先级 ✅ 2026-12-02（部分）

- `aiflow rules show --project <p> [--json]`：只读解析优先级
  `安全 > 任务 > 项目 > 公司 > 个人 > 行业包`，列出项目/公司/个人/行业包来源。
- `vault/personal/defaults.yaml` 加载器：内置默认 + 文件深合并；缺失时用 built-in。
- `conductor start` packet 增加“规则来源”段（项目 standards/constraints、公司 rules、个人默认、行业包）。
- 测试：`tests/contract/test_rules.py` 5 条 + packet 断言。
- 未做：`state.constraints` 自动记录生效规则（目前只展示）；语义合并自然语言规则（设计上不做）。

### P2：公司级规则 + rules stage ✅ 2026-12-02

- `aiflow company init <name>` 创建 `vault/companies/<name>/{RULES.md,rules/,knowledge/}`（不覆盖已有文件；`--dry-run`）。
- `existing_code_onboarding` / `project_onboarding_docs` 增加 `rules` stage（role=`project-analyst`，输出 `rules.md`）；project-analyst 的 role.yaml/SKILL.md 增加规则提取检查表（docs-first，分类 standards/limits/permissions/workflow，无文档显式用个人默认+行业包）。
- `aiflow rules show` 已能读公司级 `rules/`。
- 测试：company init（dry-run/写入/幂等/非法名）、playbook rules stage、role 契约、rules stage handoff。
- 未做：真实公司项目的完整 rules 提取演练；`company attach` 独立命令（`project attach --company` 已可用）。

### P3：角色 skill 组合 ✅ 2026-12-02

- `vault/skills/<name>/SKILL.md` + 可选 `skill.yaml`（`applies_to.roles/companies/industries`）；role.yaml `skills` + playbook stage `skills` 组合去重。
- `aiflow skills list` / `aiflow skills resolve --role ... [--stage --playbook --project]`；`conductor role start` 把 skill 名单/路径写进 `role_start` 事件与返回数据。
- 种子：`docs-first` + `rules-extraction`；`project-analyst` 默认两者，`architect` 默认 docs-first。
- 测试：list/resolve、applies_to 过滤、缺失 skill warning、CLI JSON、role_start 事件 skills；全量通过。
- 验收：同一角色不同 company 通过 `applies_to` 过滤；handoff 记录 skills。

### P4：UI 规则检查器 ✅ 2026-12-02

- `aiflow dashboard`（文本/JSON/HTML/`--serve`）增加 Rules 段：优先级、项目 standards/constraints、公司 rules 数量/路径、个人默认来源、行业包；读 `resolve_rules`，只读。
- 验收：`tests/contract/test_dashboard.py` 覆盖 text/html；真实 D8007 dashboard 可看到 Rules 段。
- 未做：编辑/覆盖关系可视化（P4 的“覆盖”目前是优先级链，不是逐条 diff）。

---

## 7. 冲突 / 待决策

1. **全局 `CLAUDE.md` 是否纳入 R-Meta-2 白名单**：目前不允许；若要做跨项目硬规则，需用户批准并更新 `CONVERSATION_RULES.md`（可能加 ADR）。
2. **SessionStart hook**：项目级还是用户级？会改 `.claude/settings.json`，需批准。
3. **公司级目录命名**：`vault/companies/<company>/` 还是 `vault/projects/<company>/`？建议前者，避免和项目混淆。
4. **规则优先级**：公司规则 vs 项目规则谁高？建议项目 > 公司 > 个人默认；安全红线最高。
5. **rules stage 放哪**：两个 onboarding 剧本都加，还是新建 `company_onboarding` 剧本？
6. **默认个人规则载体**：`vault/personal/defaults.yaml` vs `~/.aiflow/policy.global.yaml` vs 项目 `CLAUDE.md`。
7. **角色 skill 粒度**：role 级、stage 级、还是公司/项目级组合？
8. **公司规则保密**：`vault/companies/` 是否单独加密/导出脱敏？与 `export --encrypt` 关系。

---

## 8. 与现有文档的关系

- `docs/BLUEPRINT.md` §1.2（8 个结果）已覆盖“快速接管/不重复说背景/无痕/跨公司/可追溯”。
- `CONVERSATION_RULES.md` R-Meta-2/4/9 是无痕、知识外置、原子单元的依据。
- `docs/VAULT.md` §1/§4 是资产/记忆布局的依据；本文新增 `companies/` 与 `personal/defaults.yaml` 建议。
- `docs/PLAYBOOKS.md` 的 `existing_code_onboarding` / `project_onboarding_docs` 是分析入口；本文建议加 `rules` stage。
- `docs/ROLES.md` §10.1 已说 project-analyst“公司规范明显时提取到 standards/”；本文把它变成显式 stage + gate。
- `docs/UI_WORKBENCH.md` 是可视化的上位计划；本文的“规则检查器”应并入其会话页。

---

_最后更新：2026-12-02｜P0-P4 已实现；后续按真实公司项目演练复评。_