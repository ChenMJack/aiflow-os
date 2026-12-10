# aiflow 中立复盘（2026-12-05，HEAD `25d699a`）

> 层级：分析稿（非基线）｜状态：本次复盘结论｜只读分析 + 定向核实
> 目的：回答两个问题——“路线里还剩什么”“文档/代码/功能/测试当前真实成色如何”。
> 结论只用于决策；当前状态与下一步以 `docs/STATUS.md` 为准。

---

## 1. 方法与证据

- 文档通读：`WHAT_IT_IS`、`BLUEPRINT`、`ARCHITECTURE`、`CONVERSATION_RULES`、`EVOLUTION`、`FUTURE_BACKLOG`、`STATUS`、`DECISIONS`、`CONDUCTOR`、`ROLES`、`PLAYBOOKS`、`VAULT`、`UI_WORKBENCH`、`PORTABLE_DISTRIBUTION`、`COMPANY_CONTEXT_MODEL`、`REAL_USE_TEST`。
- 代码：静态阅读 + grep/AST 级取证；未修改仓库。
- 功能：在 `/tmp` 临时项目做只读 CLI 端到端实测；未对真实项目写入。
- 测试：`scripts/test.sh full` 实测 **1881 passed + 2 skipped，41.16s**；另做类型/覆盖/集成度分析。
- 发布物：`gh release view v0.1.0` 核对 11 个资产；下载 Linux 包并检查 `cli.py`，确认 `--all-projects`/`graph`/`--tokens` 存在，sha256 与 STATUS 一致。

---

## 2. 结论摘要

1. **工程底座强于产品验证。** 契约、状态、安全、测试投入明显高于个人项目常见水平；但核心假设“第二次进入同一项目更省力”没有被真实按天使用验证。
2. **项目自己的诊断是对的，执行与诊断相反。** `EVOLUTION` J1–J6 已写“功能面过宽、先验证、文档少而准”；之后仍新增 Codex harness、跨项目索引、任务图谱、RAG 融合、模式预算、发布工程。
3. **文档分层**：宪法/架构/ADR 是资产；状态/路线层是负债（同一事实 6 个记录面，已出现多处矛盾）。
4. **代码分层**：契约与基础设施成熟，结构治理滞后；3 个可触发的安全缺口。
5. **本机环境已漂移**：`runtime/app` 停在 12-03，MCP 指向 `.venv`，`~/.aiflow/defaults.yaml` 指向旧 vault，遗留 UI daemon；发布包本身是新的。

---

## 3. A/B 与价值验证

| 指标 | A：aiflow + CC | B：纯 CC |
|---|---:|---:|
| tokens（第三轮） | 92,988 | 66,515 |
| 工具调用 | 25 | 22 |
| 耗时 | 193.6s | 123.7s |
| 评分 | 7/10 | 9/10 |

- 三轮：4/4、6/3、7/9；两轮均值 A 6.5 vs B 6，**无稳定优势**，A 成本稳定高 40–60%。
- A/B 测的是“第一次进入时分析得好不好”，不是 aiflow 主张的“第二次进入时多省力”。
- Phase A 的“真实项目按天使用 1–2 周”仍未做；现有“Day 3”是 lab 模拟，`REAL_USE_TEST` A–E 是脚本化验收。

---

## 4. 路线剩余清单（去重）

### 4.1 价值验证（P0，项目自己的 gate）

- 真实项目按天使用 1–2 周；四指标：隔天恢复时间、重复解释次数、handoff 复用、真实公司零写入。
- G3 完整闭环（需求→开发→build/run→复审→git）：D8007 实跑的是 onboarding/build/deploy，不是 patch/review/git 闭环。
- G4 多场景端到端：x86/SSH/deploy 有证据；crash/MCU 未见端到端。
- tester 在 Qt/MCU 的真实价值；角色“越用越好”闭环；多项目/季度迁移成本；真实公司规则提取；Windows 真实日更。

### 4.2 分发与多 harness（P2，建议暂缓）

- ✅ Linux/Windows green-pure + 双平台 RAG addon + 模型 + SHA256SUMS（release `v0.1.0`，11 资产）。
- ○ Cursor / Workbuddy / Codebuddy / DeepSeek（Codex MCP MVP 已做）。
- ○ 发布自动化/CI：一键 Windows 重建脚本已 revert，当前靠手工 runbook。
- ○ 安装器剩余：损坏 git 重克隆、core 在线下载、模型选择、解压进度。
- ○ Windows 其它 RAG 实机场景。

### 4.3 UI

○ 原生表单（现 iframe）、VS Code 扩展/深链、pending 草稿列表、资产重命名、一键应用 Session review 建议、规则覆盖 diff 可视化；◇ 4 项未定（runtime.yaml、端口/token 策略、是否合并 dashboard/edit、role_start 自动/手工）。

### 4.4 角色/剧本

- ○ 独立 `debugger` 角色（枚举有、`vault/roles/debugger` 不存在）。
- ◐ 独立 `git` 角色（文件存在，playbook 的 git/deliver 用 conductor）。
- ◐ `manager` 轻量存在，未被 playbook 引用。
- ○ `review_only` / `test_campaign` / `career_learning` 独立剧本；角色包按阶段；tech_lead/mentor 真实任务评估。
- 事实：7 条 playbook 实际引用 project-analyst(9)/reviewer(4)/developer(4)/requirement(3)/architect(2)/user(1)/product(1)；git/tester/tech_lead/mentor/manager 未接线。存在“角色剧场”风险（`EVOLUTION` J2 已承认）。

### 4.5 记忆/状态/规则

○ workspace 命名收敛；○ MCP 自动读新 defaults；◐ 任务级看门狗（token 已做，时间/循环未硬接）；○ `state.constraints` 自动记录；○ `company attach`；○ 规则加密/导出；○ SessionStart hook；○ 数据保留期；○ 跨项目 personal 自动提升；○ `--all-projects` RAG 融合；○ 中文语义检索。

### 4.6 执行层/适配器（按需）

○ PDF/Word/Excel/Wiki/原理图/BOM/DOORS adapter；○ 纯 Makefile build adapter；◐ 图表生成（任务图谱 mermaid 已做）；○ 模型路由；○ Python 3.14 tarfile；○ `deploy --backup` 默认；○ test runner 真沙箱；○ fanout 预算/取消；○ write guard 真沙箱；○ 导出审计轮转。

### 4.7 文档/测试治理

✅ 链接检查脚本（`scripts/check_docs_links.py`，2026-12-05）；○ doc-lint；○ ADR active/superseded 索引；✅ STATUS §7 拆分（7.1/7.2）；✅ `.venv` runbook 清理；✅ MCP stdio 传输测试（2026-12-05）；○ CI + 干净 clone 可复现基线；○ ruff/mypy；○ 真工具链 smoke；○ daemon 多进程生命周期测试。

---

## 5. 文档面

**资产**：`WHAT_IT_IS` 的四必须/四不做/三牺牲；`ARCHITECTURE` 五条红线；ADR 有理由与撤回条件；`HARNESS_CODEX` 对能力边界诚实。

**负债（状态/路线层）**：

| 问题 | 证据 |
|---|---|
| STATUS §0 Target 列仍写已实现项 | §0 第 22 行 vs §5 第 98–103 行 |
| STATUS §7 名不副实 | 43 条几乎全是 ✅；仍保留已作废的 Windows `1794+54` |
| Windows 状态三处不一致 | STATUS #43；EVOLUTION §4.2 同节先说 ✅、又说待重建；PORTABLE §12 标题仍写 12-04 |
| ADR 过期未标 superseded | ADR-047“CLI 尚未实现”、ADR-065“purge/export Target” |
| `.venv` 过期指令 | REAL_USE_TEST §2、CONDUCTOR_START §2 |
| `conductor suggest` 文档与代码不一致 | PLAYBOOKS §2.1/ROLES §1.2 说不推荐；`conductor.py` 返回 recommended.playbook/role |
| 重复定义 | 职责表、失败分类、状态机、5 套“不做清单” |

规模：活跃 docs 27 份约 7,210 行；archive 3,886；analysis 1,793。

---

## 6. 代码面

- `aiflow/` 39,954 行；`tools/` 25,415 行，但执行原语只占约 18%。
- 热点：`cli.py` 3,587（`_build_parser` 约 1,180 行、181 个 add_parser/55 个顶层命令；之后新增 `resume`，现 56）、`conductor.py` 2,318、`edit_server.py` 1,832、`dashboard.py` 1,047、`career.py` 1,007。
- 分层穿透：`core/rag_env.py:56` → tools；`cognition/analyze.py:23` → tools 私有；`doctor/checks.py:303` → tools 私有；`tools/conductor.py:20` → cognition/doctor。
- 重复：`_failure` 28 处、`_vault_root` 20 处、`_atomic_write_text` 13 处；4 套 HTTP 服务各自实现 loopback/token/转义；`installer_server.py:312` 重复 `_esc`。
- 死代码：旧 autonomous 节点仍注册；`deploy_ssh` 的 rollback_cmd 配置未兑现。
- 安全缺口（确认）：
  1. `hooks.py:71` 硬编码 `python3`，Windows 绿色 runtime 只有 `python.exe` → write guard 大概率静默失效；
  2. `qt_debug_nodes.py:279` 对 `profile.build.native.command` 用 `shell=True`，与 `build.py` 已修的 argv 方案冲突；
  3. `telemetry`/`collect` 的日志回传未过 `redact()`。
  4. `installer_server.py` 的 GET 页面带 token 且无认证；自定义 RAG URL 不校验 SHA。
- 优点：统一 `ToolResult`、SQLite WAL + `BEGIN IMMEDIATE`、严格解码回退、原子写、loopback + `compare_digest`、AES-GCM、无 eval/exec/pickle、依赖足迹小。
- 打包：`dependencies = []`，但 34 个模块顶层 import yaml；无 ruff/mypy。

---

## 7. 功能面（实测）

- 可用：`init → project attach → brief/doctor → rules/dashboard/conductor status → project index/recall`；`playbook/role/skills validate` 零错误；`pack list` 5 个。
- 粗糙：`conductor suggest --project` 不解析 state 的 profile；`doctor` `fully_ready=true` 但 exit 1；list 命令 `--json` 不一致；validate 不支持名字参数；`pack list` 不支持 `--vault-root`。
- 不可用/文档不符：`workflow` 不是 CLI 命令；`installer --print-plan` 不存在；本机 `runtime/aiflow` 是 12-03 旧副本（缺 `--all-projects`/`graph`），`.venv/bin/aiflow` 才新。
- 环境漂移：`.venv` 仍存在且是 MCP 入口；`~/.aiflow/defaults.yaml` 指向 `/home/embedsky/aiflow-real-8007/vault`；遗留 UI daemon（pid 1023282，11h，127.0.0.1:8766，`/tmp/aiflow-ui-demo/vault`）。

---

## 8. 测试面

- 224 文件/32,787 行/约 1,763 个 test；125 unit + 96 contract；基线 1881+2 可精确对上。
- 强项：真实 loopback HTTP、真实 CLI subprocess/git/卸载脚本/UI daemon spawn；并发 Barrier；write guard 684 行安全覆盖；conftest 沙盒隔离。
- 缺口：MCP stdio 传输零自动化；工具链全 mock（22 文件 mock subprocess）；daemon 生命周期进程内 + monkeypatch；Windows 验收只做静态字符串检查；9 个 vault 契约在干净 clone 上静默 skip；`tests/evaluation` 已删；无 CI。
- 判断：支撑“当前开发机核心逻辑绿”，不支撑“全平台/全链路已完成”。

---

## 9. 六个矛盾

1. 价值验证 vs 功能扩张（A/B 无稳定优势、成本 +40–60%；Phase A gate 未过，四块体验层已全部推进）。
2. 个人工具 vs 产品化（宪法说个人优先；实际投入大量 release/安装器/多 harness 工程）。
3. 薄编排 vs 硬状态（文档说不推荐路线，代码返回 recommended；`_PLAYBOOK_BY_INTENT` 硬编码进 Python）。
4. 单一事实源 vs 多记录面。
5. 规模 vs 单人维护（40k 代码 + 33k 测试 + 13k 文档，无 CI/静态检查）。
6. 安全能力不均（基础设施达标，但 Windows guard/日志脱敏/shell 路径有缺口）。

---

## 10. 建议顺序

1. **P0**：修 3 个安全缺口 + 对齐本机环境；否则真实日更测到的是环境噪音。
2. **P0**：真实项目日更 1–2 周，记录四指标；这是继续加功能的唯一 gate。
3. **P1**：收敛状态文档（STATUS §7 拆分、修矛盾、ADR 索引、链接检查/doc-lint）。
4. **P2**：补 MCP 传输测试、CI、干净 clone 基线、真 qmake smoke；再做结构治理。
5. **暂缓**：其它 harness、更多角色/剧本/backlog；先证明价值，再扩大面。

一句话：**aiflow 不是“没做完”，而是“做得很完整、但还没被证明值得”。现在最缺的不是第 13 个角色或第 6 个 harness，而是一次诚实、连续、按天的真实使用。**

---

## 11. 执行记录

- 2026-12-05：已修 3 个安全缺口（hooks 平台入口、qt native argv、telemetry 脱敏），新增 8 条测试；Linux 1889+2。
- 2026-12-05：MCP 已改指 `runtime/aiflow` + `AIFLOW_DEV_REPO`；停掉遗留 UI demo daemon；`defaults.yaml` 保留真实项目 vault。需 Reload Window 重启 MCP。
- 2026-12-05：文档收敛第一批（STATUS §0/§7、PORTABLE §12、ADR-047/065/094、`.venv` runbook、45+→55）；补 `scripts/check_docs_links.py` + 3 条契约测试。
- 2026-12-05：MCP stdio 真实客户端 3 条；`conductor suggest --project` 从 state 解析 profile；`doctor.ready.blocked_by`；空 vault dry-run 读 seed；list `--json` 兼容；安装器 Host/Origin；PyYAML 硬依赖。Linux 1917+1（含 RAG addon；无 addon 1902+2）。
- 2026-12-05：绿色 runtime 安装本地 RAG addon（`dist/` 包），并把模型/`rag_db` 以符号链接接入 active data root；真实检索 `camera init` 命中 2 条（10.6s）；`setup --status` issues=0。
- 未做（不阻塞真实测试）：Windows 复跑、自定义 RAG URL 强制 SHA、`.venv` 删除、doc-lint/ADR 索引、结构治理（conductor/cli 拆分、重复 helper）、CI。

_最后更新：2026-12-05｜只读复盘；状态与下一步见 `docs/STATUS.md` §7.1。_