# OPERATIONS：aiflow 怎么用（按需参考）

> 层级：L2 操作与推理协议｜状态：✅ 当前有效｜最后更新：2026-12-10
> 何时读：使用 onboard/brief/doctor/resume/build/run/deploy/state/conductor，或要新增角色/剧本/adapter 时。
> profile 字段见 `docs/PROFILES.md`；概念/边界/强制矩阵见 `ARCHITECTURE.md`；方向见 `docs/PURPOSE.md`/`docs/NOW.md`。
> 本页不重复“为什么”，只写可执行路径与决策规则。未实现项标 `[Target]`。

---

## 0. 读这一页的顺序

1. 新接手/交接后/冲突后：先看 §5.5 接手自检，答不出就停。
2. 要选路线：§3.1 选路 rubric。
3. 要派角色：§3.2 执行形态 + §3.3 角色目录。
4. 要改 aiflow：§3.6/§3.7 扩展 recipe、`docs/PROFILES.md` §7 adapter recipe。
5. 要写结论：§4.2 证据/unknown 协议。

---

## 1. 接手 / 恢复

```bash
runtime/aiflow onboard <project_dir> [--name <p>] [--vault-root <v>] [--data-root <d>]
runtime/aiflow brief <project_dir>
runtime/aiflow doctor --profile <profile>
runtime/aiflow resume --project <p>
runtime/aiflow resume --project <p> --delta
runtime/aiflow brief --project <p> --delta
```

- 新项目先 `onboard`：profile + attach + seed；不要手工 `aiflow init` 或读 aiflow 源码猜命令。
- 已有项目先 `brief`/`doctor`/`resume`；继续上次用 `--delta`，只读变更/未知/建议，不重扫全仓。
- 状态文件：
  - `vault/projects/<p>/state.yaml`：项目级 phase/task/playbook/roles。
  - `vault/projects/<p>/project.state.json`：文件级 hash/已读/理解/session/next。
  - `vault/projects/<p>/knowledge/`：memory/decisions/code-map。
- 收工：`state update --project <p> --read ... --understood ... --summary ... --task ... --stage ... --next ...`；只处理变更文件。
- 证据/unknown 写法见 §4.2；接手自检见 §5.5。

## 2. build / run / deploy（tool-first）

```bash
runtime/aiflow build --profile <profile> --host
runtime/aiflow build --profile <profile> --target
runtime/aiflow run --profile <profile> --host|--target
runtime/aiflow deploy --profile <profile> [--preflight]
```

- **profile 是执行层唯一来源**；host/target 用 `build.host` / `build.target`。
- 版本差异：v1 profile 只支持扁平 `build`；`--host/--target` 仅 v2，v1 会报错并提示升级。
- 不传 `--host/--target` 时用扁平 `build`：v2 下优先 `build.target`，没有才用 `build.host`。
- target 字段：`adapter: qmake`、`qmake`（target Qt qmake）、`pro_file`、`spec`、`defines`、`qmake_args`、`build_dir`、`toolchain.path`、`sysroot`、`target`。
- `build_dir` 放在 `data/workspaces/...` 下，不写项目根；不建项目根 `build-*.sh`/Makefile。注意：`init` 生成的 profile 会写工具侧 `build_dir`；**手写 profile 若省略 `build_dir`，qmake adapter 会落到 `<root>/build`**，所以必须显式设置。
- `build.target` 缺失时：`aiflow build --target` 会报 `build.target is not defined`；**停下问用户补 profile**，不手跑 qmake/make，不手改生成 Makefile。
- qmake adapter 固定 `qmake + make -jN`；不支持自定义 make 参数。Buildroot 的 `-I` 问题应通过 target qmake/spec/toolchain 解决；不要在 Makefile 后处理。`sysroot` 只用于 doctor/debug，不传给 qmake。
- build/run 证据：exit code、产物路径、`file` 架构；无证据不声称完成。

## 3. 角色 / 剧本

### 3.1 选路 rubric

| 档 | 剧本 | 何时用 | 角色 |
|---|---|---|---|
| L0 | `quick_change` | 显式逃生：1 行/极清楚/用户明确要求；必须记录 `lean_escape` | 0 worker（conductor） |
| L1 | `single_change` | 1–2 文件且**边界清楚/单符号/可本地验证**（通常是 1 文件；2 文件只是同一改动） | developer（hat） |
| L2 | `small_change` | 2–3 文件但**需要需求澄清或跨模块**；不能只按文件数判断 | requirement + developer |
| L3 | `feature_development` | 多文件/接口/数据流/高风险 | requirement + developer + reviewer |
| L4 | `feature_development_reviewed` | 高风险/新功能，需要 product/user 评审 | + product/user |
| 专用 | onboarding / architecture / debug / test | 见 §3.4 | 见 §3.4 |

- **非平凡任务**（>1 文件、需求不清、高风险、不可逆、新项目）必须给 2–3 个候选面板，写清角色数、execution、会问什么、成本；用户选择后记录 `route_choice`（`chosen_by=user`）。
- 2 文件怎么判：若两个文件属于**同一处改动**、边界清楚、可本地验证 → 面板仍推荐 L1 `single_change`；若需要需求澄清或跨模块 → L2 `small_change`。**文件数只是触发面板的阈值，不直接决定 L 档。**
- `packet.md` 含下一 stage 的 role brief 素材（SKILL 路径、bounded inputs、前置产物、预算、禁止项、证据规则）；主 CC 仍需组装 compact role brief，不要把 packet 直接当 prompt。
- 1 行/极清楚可自动，但要记录 `--chosen-by auto --route-reason`。
- **显式路由（ADR-125）**：`onboard` 和显式 `--quick` 可用 intent 默认；`change`/`bug`/`architecture` 等非 onboard 任务**必须显式 `--playbook`**，否则 `conductor start` 返回失败与候选提示，不自动选。`_PLAYBOOK_BY_INTENT` 不再是通用语义路由。
- 相似任务不要复制剧本；先看 family/variant（§3.4）。

### 3.2 执行形态（hat / agent）

- `hat`：主 CC 戴角色检查表，算“有角色”；**当前只有 developer 可 hat**。
- `agent`：隔离子 CC，用于需要独立视角的角色。
- **硬规则**：reviewer 永远 agent，不能用 hat 审自己；requirement / architect / tester / debugger 必须 agent；conductor stage 由主 CC 执行，不 `role start`。
- **所有 worker stage 在 finish 时要求 role start/end**；conductor stage 豁免。worker stage 的 `execution` 只表达 `hat`/`agent`（缺省 agent）；conductor stage 用 `conductor`（schema enum 允许）。developer 戴 hat 要显式声明。`lean_escape --lean-reason` 是唯一跳过方式（L0/L1 或 `--allow-skip-role`）。
- `chain`：不支持；已从 `EXECUTIONS` 删除（ADR-121），剧本不要声明。
- 跳角色/跳 stage 必须记录 `lean_escape` + 理由；不能静默变 0 角色。
- 预算：`vault/personal/budgets.yaml` 的 `enabled: false` 关闭硬限制；当前个人 vault 已关闭（数字尚未用真实使用校准）。`aiflow budget show` 查看；手填 token 仍标 `unknown`。

### 3.3 角色目录

> 13 个 seed 角色。developer 可写；其余 seed 角色默认 `read_only: true`（以 `role.yaml` 为准）。`library-only` = 有角色资产但当前没有剧本使用。

| 角色 | 用途 | stages | 执行形态 | 被哪些剧本使用 |
|---|---|---|---|---|
| `project-analyst` | 项目初分析：结构/技术栈/规则/开放问题 | onboarding, architecture | agent | `existing_code_onboarding`、`project_onboarding_docs`、`new_project_architecture` |
| `requirement` | 需求澄清、二次询问、验收标准 | requirement | agent | `small_change`、`feature_development*`、`debug_crash` |
| `developer` | 最小改动、build/run、代码笔记 | development, debug | hat/agent | `single_change`、`small_change`、`feature_development*`、`debug_crash` |
| `debugger` | 证据驱动诊断：竞争假设 + 判别验证；不改代码 | hypothesis | agent | `debug_crash` hypothesis |
| `reviewer` | 独立复审：需求/代码/风险；不改代码 | review | agent | `feature_development*`、`architecture_review`、`debug_crash` |
| `architect` | 架构边界/依赖/接口/权衡 | architecture | agent | `architecture_review` |
| `product` | 产品视角：需求真伪/场景/用户价值 | requirement_review | agent | `feature_development_reviewed`、`new_project_architecture` |
| `user` | 用户视角：易用性/引导/场景 | user_review | agent | `feature_development_reviewed` |
| `tester` | 测试计划/交互/压力/黑盒白盒 | test | agent | `test_run` plan |
| `git` | 提交/冲突/分支策略 | deliver | agent | `[Target]`：当前 git stage 由 conductor 执行 |
| `manager` | 项目/需求评审视角 | — | agent | library-only |
| `tech_lead` | 技术选型/团队协作视角 | — | agent | library-only |
| `mentor` | 学习/复盘视角 | — | agent | library-only |

- 角色 = `role.yaml` 契约 + `SKILL.md` 检查表 + 工具白名单 + 交付产物；角色是工人，不自治、不投票。
- 角色产物：`requirement.md`、`impact.md`、`diff.patch`、`code-notes.md`、`review.md`、`debug-notes.md` 等；下一角色只读 handoff artifact，不读聊天。

### 3.4 剧本目录

| 剧本 | family / variant | ladder | 角色（worker） | 何时用 |
|---|---|---|---|---|
| `quick_change` | change / direct | L0 | 0 | 显式逃生，不作为默认 |
| `single_change` | change / single | L1 | developer | 1–2 文件、边界清楚 |
| `small_change` | change / small | L2 | requirement + developer | 2–3 文件、需求清楚 |
| `feature_development` | change / feature | L3 | requirement + developer + reviewer | 多文件/高风险 |
| `feature_development_reviewed` | change / reviewed | L4 | + product + user | 高风险/新功能 |
| `existing_code_onboarding` | onboard / code | onboarding | project-analyst | 已有代码、先有界分析 |
| `project_onboarding_docs` | onboard / docs | onboarding | project-analyst | 只有文档、无代码 |
| `architecture_review` | architecture / review | L3 | architect + reviewer | 现有系统评审 |
| `new_project_architecture` | architecture / new | L2 | project-analyst（+product） | 新项目从零设计 |
| `debug_crash` | debug / crash | L3 | requirement + developer + reviewer | 崩溃/挂起/偶发故障 |
| `test_run` | test / run | L2 | tester（plan）+ conductor（execute/report） | 需要执行一次真实测试并记录证据 |

- **当前 seed 共 11 个；常用 8 个；family 6 类**（onboard/change/debug/architecture/test/deliver）。`PURPOSE` 里的“9 剧本”是用户签字的反目标表述，不是库存规格；以 `vault_seed/playbooks/` 为准。
- `test_run` 的 execute stage 用 `aiflow test run --script <test-script.py> --task-id <task> --out <handoff>/test-run.json` 执行并归一化 `test-run.json`；脚本必须在 vault/data//tmp/aiflow-* 下，拒绝公司项目路径。
- `test_run` 各 stage finish 建议加 `--usage-latest --usage-cc-project-root <CC启动目录>`，把真实 token 归到当前 stage/role；跨轮用 `--usage-force` 重导补齐。
- `family: test` 已有最小 `test_run`；`family: deliver` **尚未实现**；触发见 `docs/BACKLOG.md` §2。不要把 git 写成已接线。
- 专用剧本可以重走环节；复审环 ≤3 轮（`max_review_loops`）。

### 3.5 user_gates

- `required`：不可逆操作、缺环境/物理事实；必须问，不问不放行。
- `optional`：需求二次询问、记忆确认；用户明确说不用问时可跳过。
- `skip_if_clear`：用户已明确需求清楚；不再问，但要记录理由。
- 两种声明：playbook 顶层 `user_gates`（`id/when/blocking`）与 stage 级 `gate`（`required/optional/skip_if_clear`）。映射：`blocking: true` ≈ `required`；`blocking: false` ≈ `optional`；用户明确说清楚时按 `skip_if_clear` 处理。**顶层 gate 是权威**，stage `gate` 只做流程提示。
- **运行时**：`blocking: true` 的 gate 在对应 stage start 时阻断，直到 `aiflow conductor gate approve --project <p> --gate <id> --reason '...'`；`conductor gate status` 查看 pending/approved。`blocking: false`（包括 seed 里的 memory_confirmation）仍由主 CC 主动询问，不自动阻断。
- `memory_confirmation`：未批准时 finish 仍成功，但**不自动写 memory**，只生成 pending candidates；`conductor gate approve --gate memory_confirmation` 后下一次 finish 才写。非 blocking gate 由主 CC 主动询问。

### 3.6 新增/修改角色

1. **三处注册，缺一不可**：
   - `aiflow/core/vault_schema.py` 的 `ROLES`；
   - `docs/schema/state.schema.yaml` 的 `role.enum`；
   - `vault_seed/roles/<name>/{role.yaml,SKILL.md,evals/}`。
2. `role.yaml`：`purpose`、`stages`、`inputs/outputs`、`read_first/do_not_read`、`recommended_tools`、`forbidden_actions`、`question_protocol`、`stop_rules`、`handoff`；`eval` 推荐但 schema 非必填。
3. 不变量：非 developer 默认 `read_only: true`；只有 developer 可 hat；reviewer 必须 agent；工具白名单缺省不限制、声明后限制（`[Partial]`：只在显式入口检查，原生 Write/Edit 仍靠 hook）；`role end --artifact` 必须指向存在的文件。
4. 若进入剧本：更新 stage 的 `role` 和 `min_roles/max_roles`（按唯一 worker 角色计数）。
5. 测试：`test_state_schema`、`test_role_contracts`、`test_role_playbook_cli`、`test_role_eval`；有 stage 时跑 conductor role start 定向测试。
6. 没有真实 stage/触发，不要加空角色；未接线角色标 `library-only`。
7. 同步 live vault：`aiflow setup --seed-status` 看 missing/outdated/modified；`aiflow setup --seed-upgrade --yes` 只补 missing/未改动的 outdated；用户改过的文件需 `--force` 才覆盖。

### 3.7 新增/修改剧本

1. 放 `vault_seed/playbooks/<name>.yaml`（种子快照）；运行时资产在 `vault/playbooks/`。文件名 = `name`。
2. schema 必填：`name/version/description/stages/budgets`；**校验/推荐**：`family/variant/ladder`、`when_to_use/not_for`、`min_roles/max_roles`、`cost_profile`、`user_gates`（schema 是 authoritative；缺推荐字段不阻止 validate，但会让选路/成本信息缺失）。
3. 不变量：stage id 唯一；stage role 存在或为 `conductor`；同一剧本内 output 文件名不重复；`execution` 合法（hat 仅 developer；reviewer agent；conductor stage 由主 CC）；`next.routes` 的 playbook/phase 必须存在。
4. 相似剧本先做 family/variant，不复制 10 份。
5. 测试：`test_playbook_schema`、`test_playbook_policy`、`test_conductor_start`、`test_stage_advance`；`aiflow playbook validate`。

### 3.8 失败分类与回退

- 需求缺失/歧义 → requirement；设计缺陷 → architect/developer；实现/构建失败 → developer；测试规格错 → requirement；证据不足 → collect/debug，不先猜。
- 每个回退环 ≤3 轮；超限 → `blocked`，摆证据，问用户。
- 子角色超时/崩溃：重试 1–2 次；仍失败 → 主 CC 显式换 hat（记录 `route_overrides`）或 blocked。
- **锁**：stage start 获取，finish 释放；**finish 失败/异常也会释放本 stage 锁**（只按 stage id 匹配，不误删其他 stage；dry-run 不碰锁）。恢复用 `aiflow conductor lock status|release --project <p>`；45 分钟过期是兜底。不要静默删锁文件。

## 4. 数据 / 记忆

### 4.1 状态与记忆

- `state.yaml`：项目生命周期；`project.state.json`：文件级连续性；`memory.jsonl`/handoff：结构化记忆与交接。
- `aiflow usage import` 默认把 `<session>/subagents/*.jsonl` 一并计入；需要主会话单独口径时加 `--no-subagents`。
- `stage finish --usage-latest/--usage-transcript` 只统计当前 CC 会话 transcript 在 stage 时间窗内的行；跨会话 stage 需分别导入或显式传 `--transcript`。
- `--force` 会替换同一 transcript/task/stage/role 的旧 usage event，不会重复累加；stage finish 当轮用量可能尚未落盘，任务结束后可用同一 stage/role 加 `--force` 重导补齐。
- `resume --delta` 只给变更/未知/建议（≤5 文件）；`state update` 只处理 git 变更。
- 决策/规范/开放问题进 `knowledge/`；不把聊天全文塞进记忆。
- `docs/schema/*.yaml` 是机器契约；改字段前先读对应 schema。

### 4.2 证据 / unknown / 置信度

每条结论按 `claim → evidence → confidence → next` 写：

- `verified`：有 file:line、命令 + exit code、日志片段、artifact/evidence_id。
- `inferred`：由证据推理但未直接验证；写清推理链。
- `unknown`：没有证据；写“缺什么、怎么获得”，不能猜。
- 禁止：手填 tokens/指标、用“功能存在”证明价值、把单次 A/B 当结论。
- 落点：任务级结论进 `handoffs/<task>/`；项目级决策进 `knowledge/`；当前状态只进 `docs/NOW.md`（不写新分析稿）。

## 5. 测试 / Windows / 便携

- 测试：`scripts/test.sh fast`（日常）/ `full`（合并/发布前）；基线见 `docs/NOW.md`，必须带 fast/full 与日期。
- 便携：绿色 runtime；`vault/` 是资产，`data/` 可重建；不写系统 Python/注册表/全局 pip。
- 旧 Windows/便携/测试细节在 `docs/HISTORY/`（`WINDOWS_2026-12-09.md`、`PORTABLE_DISTRIBUTION_2026-12-09.md`、`TESTING_2026-11-30.md`），默认不读。

### 5.1 Windows 真机验收

- 脚本：`scripts/accept_windows.ps1`；隔离 `USERPROFILE`/`HOME`，覆盖 green-pure runtime → `serve --check`（10 tools）→ 可选 RAG → setup/uninstall。
- 一条命令：`git pull --ff-only` 后运行脚本；看 `RESULT: PASS`。
- 给 Windows CC 的直接提示词：运行验收脚本，按输出判定；**不要改脚本**；RAG 可选，失败不阻塞主机验收。
- 合同测试：`tests/contract/test_windows_acceptance.py`（静态检查脚本/文档关键内容）。

### 5.5 接手自检（teach-back）

新接手/交接后/冲突后，用 6 问证明理解；答不出就回读或问用户：

1. 当前阶段、唯一目标、停止条件是什么？（`docs/NOW.md`）
2. 这个问题的唯一权威在哪？（`ARCHITECTURE.md` §8 问题→事实源）
3. 相关概念和边界是什么？（`ARCHITECTURE.md` §1）
4. 这是 Current 还是 Target？代码/测试/文档各证明什么？（`ARCHITECTURE.md` §4 矩阵）
5. 该走哪条路线、hat 还是 agent、哪些 gate 要问用户？（本文 §3）
6. 改动属于哪一级、谁签字、什么证据算通过、什么会推翻？（`CLAUDE.md` 变更分级 + `DECISIONS.md`）

**通过标准**：每题有结论 + file:line 证据；Current/Target 判断正确；Unknown 必须说明缺什么证据。不是“写了理解文档”就算通过。

### 5.6 任务归属与验证边界

开工前先分清任务类型，答不出就停：

| 类型 | 判定 | 交付物 | 约束 |
|---|---|---|---|
| **A. 开发 aiflow** | 改 aiflow 代码/文档/测试 | aiflow 的可验证变化 | 必须说明改哪个文件/能力、服务 PURPOSE 哪条、怎么验证 |
| **B. 用户项目工作** | 分析/修改用户真实项目 | 项目结论、证据、patch | 零写入/公司项目 patch-only；不冒充 aiflow 改进 |
| **C. 验证实验** | 验证某个 aiflow 能力/假设 | 一条可复现证据 | 必须事先说明验证哪个能力；**不拿真实项目当合成测试** |

- **不把“验证角色流程/多跑一轮”当成做用户项目分析的理由**；验证应在既有真实流程里完成。
- A/B/C 都说不清，或对 aiflow 没有可验证影响 → 停，问用户。
- B 类任务不得顺手改 aiflow；发现工具缺口时，另开 A 类任务并写 BACKLOG/触发。

## 6. 命令索引

```bash
runtime/aiflow onboard <project_dir>
runtime/aiflow brief <project_dir>
runtime/aiflow doctor --profile <profile>
runtime/aiflow resume --project <p> [--delta]
runtime/aiflow build --profile <profile> --host|--target
runtime/aiflow run --profile <profile> --host|--target
runtime/aiflow deploy --profile <profile> [--preflight]
runtime/aiflow state update --project <p> ...
runtime/aiflow state set --project <p> [--phase ... --role ... --playbook ...]
runtime/aiflow project remember --project <p> ...
runtime/aiflow conductor start --intent change|onboard|architecture|bug [--playbook <name>]
runtime/aiflow conductor context --project <p>
runtime/aiflow conductor status --project <p>
runtime/aiflow conductor lock status|release --project <p>
runtime/aiflow conductor gate status --project <p>
runtime/aiflow conductor gate approve --project <p> --gate <id> --reason '...'
runtime/aiflow fanout plan --project <p> --input <path> --max-agents 3 --max-files 8
runtime/aiflow test run --script <test-script.py> --task-id <task> [--vault-root <v>]
runtime/aiflow dashboard
runtime/aiflow role list / role show <name> / role validate
runtime/aiflow playbook list / playbook show <name> / playbook validate
runtime/aiflow edit create role|playbook
runtime/aiflow handoff add / list / check
runtime/aiflow hooks install|status|uninstall
runtime/aiflow setup --seed-status --vault-root <v>
runtime/aiflow setup --seed-upgrade --yes --vault-root <v>
runtime/aiflow usage import --source transcript
scripts/test.sh fast|full
```