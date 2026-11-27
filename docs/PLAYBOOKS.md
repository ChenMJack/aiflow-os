# 剧本（Playbooks）：建议的流程，不是执行器

> 层级：L1 设计｜状态：✅ 当前有效｜最后更新：2026-11-27
> 上位：`BLUEPRINT.md`、`ARCHITECTURE.md`
> 相关：`CONDUCTOR.md`（主 CC 怎么执行）、`ROLES.md`（角色契约）、`VAULT.md`（state/handoff）

---

## 1. 原则

- 剧本是**声明式**的：阶段、推荐角色、产物、转移条件。
- 主 CC 读取并建议；**aiflow 只校验/渲染，不调度节点**。
- 用户可以选、改、加/减阶段、中途换路线。
- 前期默认 5 条；后期再加动态/可视化/模块化。
- 不做通用 workflow DSL/执行器；旧 YAML 引擎只保留为确定性证据链库。

---

## 2. 第一批 5 条

| 剧本 | 用途 | 主要阶段 | 状态 |
|---|---|---|---|
| `project_onboarding_docs` | 只有文档 | 文档清点 → 产品/架构分析 → 术语 → teach-back → 记忆 | Phase 1 |
| `existing_code_onboarding` | 有代码无需求 | brief/doctor → 代码结构/栈/入口 → profile → 记忆 → teach-back | Phase 1 |
| `feature_development` | 日常开发 | 需求 → 开发 → build/run → 复审 → git → 记忆 | Phase 1 |
| `debug_crash` | 排错 | 澄清 → 证据 → 假设 → 修复 → build/flash → 验证 → 复审 → case | Phase 1-2 |
| `new_project_architecture` | 从零新项目 | 产品 → 架构 → 选型 → scaffold → 文档/git | Phase 3 |

后期：`review_only`、`test_campaign`、`user_review`。

---

## 3. 剧本 schema

```yaml
# vault/playbooks/feature_development.yaml
name: feature_development
version: 1
description: 日常功能开发：需求→开发→编译运行→复审→git
stages:
  - id: requirement
    role: requirement
    entry: phase == "requirement"
    outputs: [handoffs/<task>/requirement.md, handoffs/<task>/summary.md]
  - id: development
    role: developer
    entry: requirement.status == "approved"
    outputs: [handoffs/<task>/impact.md, handoffs/<task>/diff.patch, handoffs/<task>/code-notes.md]
  - id: verify
    role: conductor
    entry: development.status == "ready"
    outputs: [handoffs/<task>/verify.md]
  - id: review
    role: reviewer
    entry: verify.build_ok == true
    outputs: [handoffs/<task>/review.md]
  - id: git
    role: git
    entry: review.status == "approved"
    outputs: [handoffs/<task>/summary.md]
budgets:
  max_review_loops: 3
  max_questions_per_role: 8
```

**注意**：`role: conductor` 表示主 CC 执行副作用（patch/build/run），不是子 agent。

---

## 4. 路线协商与中途变更

### 4.1 提议

主 CC 读意图 + state + playbook，提 1-2 条路线：

- 阶段列表；
- 推荐角色；
- 每阶段产物；
- 预计时间/成本；
- 需要你确认的点。

### 4.2 你可改

- 选一条；
- 改阶段（跳过测试、加复审、加架构）；
- 加/减角色；
- 换路线；
- 中途改（暂停 → 重新提 → 保留 handoff → 记录 decisions）。

### 4.3 记录

- `state.playbook` + `state.route_overrides`；
- 变更写 `knowledge/decisions.md`；
- 不隐式改路线。

---

## 5. 失败分类与回退

| 失败类型 | 回到 | 携带 |
|---|---|---|
| 需求缺失/歧义 | requirement | review.md + open questions |
| 设计缺陷 | developer（或 architect） | review.md + impact.md |
| 实现缺陷 | developer | review.md + 权威 diff |
| 规范违反 | developer | review.md + 规范条款 |
| 构建/运行失败 | developer | build/run 日志 + 证据 |
| 测试失败（规格错） | requirement | test-run + review |
| 测试失败（代码错） | developer | test-run |
| 环境/工具问题 | 主 CC/你 | 错误 + 证据 |

**上限**：每个回退环最多 3 轮；超过 → `blocked`，把问题摆给用户。

---

## 6. `feature_development` 细节

1. **requirement**
   - 读记忆/规范/决策；
   - 批量提问（默认值/持久化/边界/异常/兼容/日志）；
   - teach-back；
   - 写 `requirement.md`（原话 + 二次澄清 + 范围/非目标 + 验收 + 开放问题）。
2. **development**
   - 读规范/需求/决策/code-map；
   - **若公司规范缺失/过时**：显式问你是否补充；是 → 分析/规范角色更新 `standards/` → 再开发；否 → 按默认规范；
   - 检索代码；读相关文件；
   - 写 `impact.md`（文件/风险/回滚）；
   - 返回 `diff.patch` + `code-notes.md` + 验证建议。
3. **verify（主 CC）**
   - 过 policy；应用 patch；
   - 生成权威 `git diff`；
   - `build`/`run`/`debug`；
   - 写 `verify.md`；
   - **通过才进复审**；失败回 developer（最多 3 次）。
4. **review**
   - 只读需求 + 权威 diff + 规范 + 决策/记忆 + code-notes；
   - **只针对少量文档 + diff，成本低**；
   - 检查需求符合、边界/异常、并发/资源、回滚、测试覆盖、规范；
   - 写 `review.md`：approved / changes_requested。
5. **git**
   - 模板驱动；commit（可选 push/PR）；
   - 你确认；不 force、不推保护分支。
6. **memory**
   - 主 CC 生成候选；你确认；写 requirements/decisions/code-map/session。
   - 不存聊天全文。

### 6.7 Git 角色与模板

> Git 角色是**动态的**：不同公司/项目规则不同，不能写死。

- 模板：`standards/git.md` 或 `git_profile.yaml`，声明：
  - 平台（GitHub/GitLab/Gitee/自建）；
  - 分支命名；
  - commit message 格式；
  - 保护分支；
  - push 策略；
  - PR/MR 流程；
  - merge 策略；
  - hooks/检查。
- 选项：
  1. 只生成 commit message + 文件清单，不执行；
  2. commit（你确认）；
  3. commit + push（你确认，过 policy）；
  4. 分支 + PR/MR（有 `gh`/`glab` 等 CLI 时）。
- 冲突：只给策略（ours/theirs/manual），不自动合并；你确认后主 CC 执行。
- 安全：不 force、不推保护分支；推送前展示 diff/文件清单/目标分支。
- 公司禁止 push 时，只 commit/生成 patch。

---

## 7. `debug_crash` 细节

1. **澄清**：频率、环境、最近改动、复现条件、串口全文。
2. **证据**：`collect`/`serial`/`debug`/`logs`；读相关代码；形成 2-3 个假设（带证据）。
   - 常见假设清单：泄漏/死锁/硬件/多进程/多线程/并发/野指针/空指针/偶发多条件；按证据筛选，不硬套。
3. **物理证据**：需要时请你拍照/测量；存 reference；分析。
4. **修复**：developer 返回 patch；主 CC 应用；build/flash；串口/日志验证；循环。
5. **复审**：检查是否解决症状 + 是否回归。
6. **case**：症状/证据/根因/修复/验证/回归；更新记忆。
7. **证据不足**：返回 `unknown`，明确要什么证据，不猜。

---

## 8. `project_onboarding_docs` 细节

1. 文档清点 + 索引（大 PDF 用 RAG）。
2. project-analyst 分析产品/架构/术语/入口/开放问题。
3. 批量提问。
4. teach-back：你用自己的话回答 5 个问题；写 `my-understanding.md`。
5. 差异进 `open_questions.md`。
6. 记忆归档。
7. 项目目录零写入。

---

## 9. `existing_code_onboarding` 细节

1. `brief`/`doctor`/`init`/`analyze`/`retrieve`。
2. 目录/技术栈/入口/关键模块。
3. 生成 profile 草稿；标未知。
4. 一次性问你物理事实（IP/串口/探针/目标目录/规范）。
5. `doctor` 到 Ready。
6. teach-back；写 `my-understanding.md`。
7. 记忆归档；项目目录零写入。

---

## 10. `new_project_architecture` 细节

1. intake：读草稿/资料。
2. product 角色：用户/场景/边界。
3. architect 角色：模块/数据流/接口/技术选型（2-3 方案 + 代价）。
4. 你决定关键取舍。
5. 产出（vault working docs）：product-brief / architecture / tech-selection / directory-plan / doc-plan。
   - 团队项目可选：人员分工/协作说明/文档限制。
6. **scaffold gate**：dry-run → 你确认 → `aiflow scaffold` 写项目 → manifest + rollback → git init。
7. vault 保留 working copy；项目里写最终文档/目录。
8. 之后进入 `feature_development`。

---

## 11. 后期剧本

### 11.1 `review_only`

- 输入：需求 + 权威 diff + 规范 + code-notes；
- reviewer 只读；输出 review.md；
- 不改代码、不提交。

### 11.2 `user_review`

- product/user 角色读场景文档/截图；
- 输出 UX/引导/文案/误操作问题；
- PM/需求评审清单：伪需求、设计合理性、场景覆盖、思路、验收标准、风险；
- 需求变更：回 requirement（可加 product/PM 视角）→ 更新 `requirements/`/`decisions` → 再开发；
- 不改代码。

### 11.3 `test_campaign`（Phase 3）

- tester 读需求/使用文档/产品场景，按用户行为设计测试；
- 生成 test-plan + test-script.py + test-run.json；
- 测试类型：黑盒/白盒/灰盒/单元/集成/系统/回归/压力（按项目选）；
- 模式：
  - **UI**：远程桌面 + pyautogui 模拟点击/输入/滑动/乱操作；
  - **数据模拟**：构造输入/第三方数据/报文；
  - **通信模拟**：CAN/TCP/RS485/USART；
- **测试角色通常按项目/需求二次开发，不是通用脚本**；
- 压力测试记录每 N 次操作/异常（如 100/200 次），便于定位闪退/卡死；
- 执行需确认；脚本放 vault；
- 失败回 developer。

---

## 12. 旧 workflow 的关系

- `aiflow/workflows/*.yaml`（collect→retrieve→analyze→locate→summarize、git_merge）保留为**确定性证据链库**，不再作为角色编排主路径。
- 新剧本是声明式；主 CC 执行。
- 旧节点包装（build_x86/build_cross/deploy/review_diff/verify）归档；底层 build/deploy 工具保留。
- 不要再扩 YAML 节点；新流程写 playbook。

---

_最后更新：2026-11-27｜v4 文档地基重构。_