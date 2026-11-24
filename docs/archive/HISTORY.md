# RESUME 历史归档

> **ARCHIVED**：本文件已归档到 `docs/archive/`，不是当前状态；当前断点见 `RESUME.md`，当前路线见 `docs/ROUTE.md`。
>
> 📋 层级：L3 记录｜状态：✅ 历史归档｜必读：否（只在回溯时查）｜最后更新：2026-11-18
> **用途**：保存 2026-11-18 之前 `RESUME.md` 的历史内容（已完成批次、P0/P1 记录、旧分组表、旧轮次修改文件）。
> **规则**：接手时不读本文件；只在需要回溯"某轮做了什么 / 某 P 编号怎么修的"时按关键词检索。
> **来源**：由 2026-11-18 的 `RESUME.md` 瘦身拆分而来，内容原样保留，仅加本标题。

---

## 已完成

### 批次 0：文档体系重构（全部完成）
- [x] 九轮代码审计（`AUDIT.md` 末尾的《项目终极审查与重构指南》）
- [x] 确认工具定位：aiflow 是"给 AI 在嵌入式世界装眼睛和手的感知-执行层"
- [x] L0 锚点：`docs/WHAT_IT_IS.md`（宪法性定义）
- [x] L0 终局：`docs/VISION.md`（G1-G8 可测化 + 愿景 vs 现状对齐表）
- [x] L1 架构：`ARCHITECTURE.md`（架构红线四大病根 + 设计原则 10 条 + 批次路线图 P0/P1/P2，P0 共 11 条）
- [x] L1 宪法：`CONVERSATION_RULES.md`（R1 6 步接手 + R1.3 对话边界 + R1.4 文档同步协议 + R1.6 主动问分组 + R8.1 提交规则 + R12.2 测试粒度 + R-Meta-4/5/6/7 + 红线速查）
- [x] L2 状态：`RESUME.md`（本文件）、`docs/PROGRESS.md`（批次状态机 + 叙事完成 vs 工程完成对照）
- [x] L3 记录：`AUDIT.md`、`DECISIONS.md`（5 条核心 ADR 初稿）、`TESTING.md`（6 类 30 条测试断言）
- [x] L2 契约：`README.md`（v5.0，含 `start_workflow` 签名、无痕契约、按层级重排的参考索引）
- [x] CC 约束：`CLAUDE.md`（`start_workflow` 签名修正、接手第一步、文档冲突仲裁顺序、无痕硬约束）
- [x] 扩展指南：`docs/extending.md`（合并自 `adding-a-tool.md` / `adding-a-workflow.md` / `adding-an-adapter.md`）
- [x] 环境参考：`docs/environment.md`（合并自 `multi-system.md` / `env-and-testing.md`）
- [x] API 备忘：`docs/DEEPSEEK_API_NOTES.md`（局部更新：实现状态列 + P1-1 偏差说明）
- [x] 删除 `BOOTSTRAP.md`（内容已并入 `CONVERSATION_RULES.md` R1）
- [x] `CONVERSATION_RULES.md` 补 5 个实操补丁（对话边界、文档同步矩阵、提交规则、测试粒度、主动问分组）
- [x] **修正 P0 分组表漏项**：新对话发现 R1.3 / R1.6 的 4 组只覆盖 10 条，漏了 P0-9；已补齐（组 A 变为 5 条：P0-1 / P0-2 / P0-9 / P0-10 / P0-11），并新增"分组完整性自检"防止再犯
- [x] **补充 2 个流程缺口**：R1.2.1（paused 恢复协议）；R12.2.1（TDD 三轮之间不切对话）
- [x] **R1.4 从"5 处清单"重写为"矩阵 + 扫描驱动协议 + 不改清单"三段**：用 `grep -rn "<P 编号>"` 覆盖所有散落标注（README §4.4/§4.5/§5.1/§5.5/§6.1/§6.2/§6.3、docs/VISION §1.2/§5、docs/environment §3/§4/§6、docs/extending §2.3/§3.3/§5、docs/DEEPSEEK_API_NOTES §4/§5 等），不再依赖人工记忆

### 防衰减机制补丁（2026-11-13 第三轮，全部完成）
> **背景**：第一轮验证发现"fresh context 下规则被遵守"，但后续发现"AI 在讨论如何防止规则衰减的同一轮回复里，用了三反引号贴长内容（违反 R15）"。这不是 context 稀释，是注意力盲区——**任何规则文档都防不住，最后防线是"用户看到就退回"**。基于此，补了 7 处防衰减机制：

- [x] **R-Meta-7（新增元规则）**：长 Markdown（>20 行）必须四反引号包裹。从 §四 R15 提到元规则级别，因为它是"每次长输出都触发"的高频规则，权重必须高。
- [x] **R1.4.4（新增）**：文档同步量机械核对。`grep` 输出 N 行 → 处理 M 处 + 保留 K 处，**M+K 必须 = N，K ≤ 3**。提交说明必须逐条列出处理/保留的文档名 + 段落号 + 理由，附格式模板。这是"把记得扫变成提交前的机械卡点"的核心。
- [x] **R1.4.2 步骤 2 补"记为保留"项 + 新增步骤 2.1（合并描述减负）**：同一 P 编号在同一文档多处可合并描述，不需每处单独写。
- [x] **R5 补"组涉及 3+ 文件时按 TDD 三轮拆分"**：红阶段只贴测试文件（1-3 个），绿阶段分批贴业务文件（每批 1-3 个），贴完一批等确认。消除"组 B 涉及 5 个文件怎么贴"的歧义。
- [x] **R8.1 强化**：commit message 模板加"文档同步核对"段；提交前检查加"贴 grep 完整输出 + M+K=N" + "长 Markdown 四反引号"；禁止项加"提交说明没有文档同步核对段"。
- [x] **R12.2 表格补"新增测试文件"行**：契约测试集用 `pytest tests/contract/ -q` 或具体文件路径。消除"tests/contract/ 新文件跑什么"的歧义。
- [x] **§六 历史碑文补 2 条教训**："长 context 下规则被稀释"+"规则写了不等于规则被执行"。

### 发展路线初稿落地
- [x] 新增 `docs/ROADMAP.md`：明确区分**完善路线（P0/P1/P2，做完即止，不改）** 与 **发展路线（阶段 B/C/D/E，可调，原想不变）**；定义扩展性四层模型（L1 配置 / L2 数据 / L3 hook / L4 原语）；给出 4 个发展阶段的最小可验证目标（MVT）
- [x] 核心命题：aiflow 现在只有"加新"（插件，L4），没有"增强原"（middleware / hook，L3）。阶段 C 的核心是补上 hook 机制
- [x] 明确边界：hook 不能新增 state 字段、不能绕过 gate、不能自动仲裁冲突

### 文档树最终形态（15 份，不再增加）

> **分类说明**：前 14 份服务于**完善路线**（修已知缺陷），第 15 份（`ROADMAP.md`）服务于**发展路线**（P2 之后往哪走）。两者职责不同，不重叠。

```
aiflow/
├── README.md                  ← L2 契约
├── ARCHITECTURE.md            ← L1 架构（§8 = 完善路线 P0/P1/P2，§8 末尾指向 ROADMAP）
├── CONVERSATION_RULES.md      ← L1 宪法
├── CLAUDE.md                  ← CC 约束
├── DECISIONS.md               ← L3 ADR
├── TESTING.md                 ← L3 验收
├── AUDIT.md                   ← L3 审计
├── RESUME.md                  ← L2 断点（本文件）
└── docs/
    ├── WHAT_IT_IS.md          ← L0 锚点
    ├── VISION.md              ← L0 终局
    ├── PROGRESS.md            ← L2 状态
    ├── ROADMAP.md             ← L3 发展路线（P2 之后往哪走）【服务发展路线】
    ├── extending.md           ← 扩展指南（合并自 3 份 adding）
    ├── environment.md         ← 环境参考（合并自 2 份）
    └── DEEPSEEK_API_NOTES.md  ← API 备忘
```

## P0 批次记录（12/12 全部完成，保留供回归验证）

### 批次 P0：安全与正确性（12 条，见 `ARCHITECTURE.md` §8）
- [x] P0-1 `gdb_attach` 命令注入（`process_name` 未转义）✅ 2026-11-14
- [x] P0-2 `scp_put` 前缀绕过（`startswith` 非路径层级匹配）✅ 2026-11-14
- [x] P0-3 `apply_patch` 失败补偿（失败路径也返回 backup，`_restore_applied_backup` 改以 `side_effects_started` 为门槛）✅ 2026-11-14
- [x] P0-4 `text_patch` 原子性（改为两阶段：先全算后全写；顺带修删除目标 `/dev/null`→`old_path` 的 path bug）✅ 2026-11-14
- [x] P0-5 `deploy_ssh` 原子部署（改为 scp 同目录临时文件 + ssh mv -f，临时名每次唯一，mv 失败返回 failure）✅ 2026-11-14
- [x] P0-6 无痕修复（`init` 改 `.gitignore` / `doctor` 改 pip 配置 / `--db` 默认在 CWD / `clean --purge` 删"绝不生成"的文件）✅ 2026-11-14
- [x] P0-7 `retry_counts` 隔离（key 改为 `f"{target}:{retry_kind}"`，apply/build/verify 独立计数）✅ 2026-11-14
- [x] P0-8 `mcu_debug_crash.yaml` 的 `collect_physical` 位置（应在 `verify` 之后）✅ 2026-11-14
- [x] P0-9 `policy.check` 缺 `source_path` 校验（`scp_put` 本地源可越界）✅ 2026-11-14
- [x] P0-10 `ssh_run` 对 `policy.action == "ask"` 只加 warning 不阻断 ✅ 2026-11-14
- [x] P0-11 `deploy_ssh` 的 `target_dir` 未 `shlex.quote`，远程命令注入 ✅ 2026-11-14
- [x] P0-12 `default_project_policy_path` 无痕化（工具侧 `data/workspaces/<name>_<hash>/policy.yaml`）✅ 2026-11-14（P0-10 修复的配套：避免 `policy set --scope project` 在项目目录建 `.aiflow/`）

## P1 批次记录（组 A / 组 B 完成，组 C1 进行中）

### 组 A：token + 心跳 + 超时（3 条）
- [x] P1-1 token 预算完全接线（`generate_breakpoint_script` / `collect_physical` 补 `state.update_task(token_used_delta=...)`，连同 `analyze_crash` / `propose_fix` 共 4 个 LLM 节点全部接线）✅ 2026-11-14
- [x] P1-2 `run_workflow_sync` 启动心跳线程（新增 `heartbeat_interval_seconds` 参数，默认 600s；心跳线程 daemon，调 `state.heartbeat` 新开连接；finally 先停心跳再释放锁）✅ 2026-11-14
- [x] P1-3 `fn(merged)` 用线程 + `join(timeout)` 包装（新增 `node_timeout_seconds` 参数，默认 600s；`_run_node_with_timeout` 用 `threading.Thread` + `join(timeout)` + `queue.Queue` 透传；超时抛 `TimeoutError` 由现有 except 捕获标 failed；daemon 线程不阻塞退出）✅ 2026-11-14

### 组 B：契约执行（3 条，2026-11-16 完成）

- [x] P1-8 `submit_gate` 调 `gate.validate_answer`（红 4 failed+1 passed / 绿 5 passed / 全量 788 passed）✅ 2026-11-16
- [x] P1-9 `gate_type` 语义化：`collect_physical` / `user_execute_script` 改用 `gap_answer`（方案 G）。红 2 failed+4 passed / 绿 6 passed / 全量 794 passed ✅ 2026-11-16
- [x] P1-10 `start_workflow` 调 `workflow_requires` 校验 `profile.type` / `profile_fields`（红 2 failed+1 passed / 绿 3 passed / 全量 797 passed）✅ 2026-11-16

**组 B 执行决策（2026-11-16 指挥官确认）**：
- P1-9 = **方案 G（2026-11-16 红阶段前从方案 B 修正）**：两个节点改用 `gap_answer`（不是 `hardware_anomaly`）。理由：① `hardware_anomaly` 语义是"硬件异常 continue/abort"，与"请提供图片/执行脚本"不匹配，且 `skip`→`abort` 会改变行为；② `gap_answer` 语义是"填补信息 gap"，与两个节点匹配；③ `gap_answer` 的 value 是自由非空字符串，`skip` 在它下面合法——**P1-8 引入的 collect_physical `skip` 回归 bug 由本方案自动修复**；④ 不动 `gate.py` 的 6 种类型定义和 `_REQUIRED_EXTRA_KEYS`，不触发 ADR（符合 §3 原则 7"保留类型定义，修节点层使用"）。P1-8 与 P1-9 的耦合：P1-8 校验接线后 `review_diff` 的 allowed values 不含 `skip`，P1-9 改 `gap_answer` 是修复路径。
- 不追加 ADR-011（方案 B 不改 schema，不属于"重大决策"）
- P1-8 测试设计：`validate_answer("hardware_anomaly", ...)` 期望 `value ∈ {"continue","abort"}` 且含 `note`，与现状一致
- 组 B 三条在**同一对话内连着走**（R12.2.1），每条内部红→绿→文档+提交
- 组 B 收尾时一并修文档滞后 2 处：`PROGRESS.md` §1 P1 标题、`RESUME.md` 缺 P1-2/P1-3 记录

### 组 C1：认知层接线（3 条，2026-11-16 进行中）

- [x] P1-5 ✅ `skills/classify_symptom/prompt.md` 增加多标签/unknown 显式规则（2026-11-16，4 条测试 `test_classify_prompt_rules.py`，全量 801 passed）
- [x] P1-4 ✅ `classify_symptom` 增加 schema 校验 + validate-repair-retry（`_extract_valid_tags` 从 prompt.md 正则解析，非法标签过滤 + warnings，JSON 失败重试一次；2026-11-16，7 条测试，全量 808 passed）
- [x] P1-12 ✅ `retrieve_context` 的 RAG fallback 附加 warnings（三种：`rag_unavailable` / `rag_failed` / `rag_empty`；2026-11-16，6 条测试，全量 814 passed）

### 组 C2 / 组 D / P1-18：未开始（见 `ARCHITECTURE.md` §8 P1 表）

## 本轮建议对话分组（对应 `CONVERSATION_RULES.md` R1.3）

**P0 已全部完成。本表仅作历史参考，不再作为下一轮的开工依据。** 下一轮开工前，按 R1.6 从 **P1 批次**（`ARCHITECTURE.md` §8，19 条）里规划新的分组。

| 组 | P 编号 | 条数 | 特点 | 建议顺序 |
|---|---|---|---|---|
| **组 A（安全类）** | P0-1 / P0-2 / P0-9 / P0-10 / P0-11 / P0-12 | 6 | 命令注入 / 路径越界 / policy 路径无痕 | ✅ 已完成 |
| **组 B（无痕类）** | P0-6 | 1（涉及 5 个文件：`init.py` / `doctor/checks.py` / `cli.py` / `mcp_server.py` / `paths.py`） | 涉及多文件，需单独一轮专注 | ✅ 已完成 |
| **组 C（副作用原子性）** | P0-3 / P0-4 / P0-5 / P0-7 | 4 | 失败路径的处理，共享设计思路 | ✅ 已完成 |
| **组 D（配置类）** | P0-8 | 1 | 单条，工作流配置修正 | ✅ 已完成 |

**分组完整性自检**：6 + 1 + 4 + 1 = **12 条**，与 `ARCHITECTURE.md` §8 的 P0 总数一致。（P0-12 是组 A 修复 P0-10 时发现的配套无痕缺口，已纳入组 A。这条自检是 `CONVERSATION_RULES.md` R1.3 的硬约束，新对话读到时请自行核对。）

**P1 分组建议（下一轮由指挥官确认后使用）**：

| 组 | P 编号 | 条数 | 特点 | 建议 |
|---|---|---|---|---|
| **P1 组 A（token + 心跳 + 超时）** | P1-1 / P1-2 / P1-3 | 3 | 数据接线与可靠性基础 | 先做，G5/G7 的核心承诺 |
| **P1 组 B（契约执行）** | P1-8 / P1-9 / P1-10 | 3 | gate 校验、gate_type 语义、requires 前置校验 | ✅ 已完成（2026-11-16） |
| **P1 组 C（认知层）** | P1-4 / P1-5 / P1-12 / P1-13 / P1-17 / P1-18 | 6 | classify_symptom / RAG fallback / JLink returncode / vision enforcement / 评估集 | 数量多，可再拆 |
| **P1 组 D（工具健壮性）** | P1-6 / P1-7 / P1-11 / P1-14 / P1-15 / P1-16 / P1-19 | 7 | RAG 分块 / embedder 缓存 / daemon 吞异常 / 失败建议 / CMake shell / Keil 成功判定 / user_execute warnings | 数量多，可再拆 |

**分组完整性自检**：3 + 3 + 6 + 7 = **19 条**，与 `ARCHITECTURE.md` §8 的 P1 总数一致。

---

## 未决问题历史（含已解决项）

## 未决问题
0. **`gdb_attach` 的 `always_ask` 批准语义**（P0-10 只修了 `ask_once_then_allow` 的阻断，`always_ask` 的“批准后放行”未设计）。`attach_gdb` 默认 `always_ask`，改后永远无法批准——因为 `policy approve` 对 `always_ask` 无效。需要先设计“`always_ask` 是否可批准 / 批准一次还是永久”的语义，建议 P1 阶段统一处理。
0.1 **`default_project_policy_path` 无痕化后的旧路径迁移**：P0-12 把路径从 `project_root/.aiflow/policy.yaml` 改到 `data/workspaces/<name>_<hash>/policy.yaml`。如果用户已有旧路径的 policy，需要迁移或提示。**当前未做迁移**，旧路径 policy 会被忽略（退回默认档）。记录，不在组 A 范围。
0.2 **`default_workspace_dir` 的 hash 规则复用**：P0-12 在 `paths.py` 新增 `default_workspace_dir(cwd)`，`default_db_path` 和 `policy.default_project_policy_path` 都调它。规则单点定义，避免再次分叉。但 `init.py` 的 workspace 目录规则是否也调它，本轮未统一（`init.py` 仍自己算 hash）。P2 级一致性问题。
1. ~~**默认 DB 路径的具体规则**~~：**已解决（P0-6，2026-11-14）**。`init.py` 的 `<hash>` 规则 = md5(项目绝对路径)[:8]，`paths.default_db_path()` 采用同一规则；`resolve_profile_path` 不依赖 hash，靠遍历匹配 `project.root`，不受影响。
2. ~~**`doctor` 删除 `pip config set` 后，RAG 安装引导怎么给**~~：**已解决（P0-6，2026-11-14）**。采用方案：只输出建议命令 `pip install -e ".[rag]"`，不提供独立命令（最小改动，符合"doctor 只诊断不治疗"）。
3. ~~**R1.4.4 的 K ≤ 3 阈值是否合理**~~：**已解决（P0-6，2026-11-14）**。P0-6 的 grep 输出 N=46，处理 M=20，保留 K=26（全是规则文档示例 + 历史记录 + ADR，无一【待修复】标注）。确认为**结构性豁免**，接受 K>3，但要求保留的每一处必须是结构性豁免，不能是漏改的【待修复】标注。此原则写入提交说明的"文档同步核对"段。

4. ~~**TESTING.md §7 数字不自洽（21 vs 30）**~~：**已解决（2026-11-14）**。§7 总计改为「34 条断言：18 已实现、16 待新增」，与 §1~§6 逐条核对一致（5+5+3+9+8+4=34，18+16=34）。§1 的「待新增」前缀已删（状态已 ✅），§7 无痕行缺口 5→0，契约行补 `test_mcu_workflow_order.py`（T-5.8）。

> **已解决**：上一版的未决问题"`ARCHITECTURE.md` §8 末尾可加一行指向 `ROADMAP.md`"已在 2026-11-13 修复——`ARCHITECTURE.md` §8 末尾新增"P2 之后：发展路线见 `docs/ROADMAP.md`"一节。**不要重新提出这个问题。**

---

## 本轮修改的文件（历史）

## 本轮修改的文件

### 本批（2026-11-18 第二十六轮：组 D1 第 3 条，P1-14 完成，组 D1 收尾）
- **P1-14 完成（2026-11-18）**：`aiflow/core/result.py` 的 `make_failure` 加 `next_actions` 参数（透传给 `ToolResult`，字段已存在）；`aiflow/core/workflow_engine.py` 新增 `list_workflows()`（复用 `_WORKFLOWS_DIR`）；`aiflow/core/runner.py` 的 `start_workflow` 加 workflow 存在性前置检查（调 `_resolve_workflow`，返回 None 或抛异常 → `make_failure(type=workflow)` + `next_actions` 列可用 workflow；不再异步失败后创建 task）；`aiflow/tools/build.py` 6 处失败点加 `next_actions`；`aiflow/tools/build_keil.py` 9 处失败点加 `next_actions`。新增 `tests/unit/test_failure_recoverable_hints.py`（9 条：签名契约 + build 4 + keil 2 + start_workflow 2 + 1 保护性）；全量 842 passed（833 + 9）
- **同批文档修正**：README.md 错误类型枚举补 `workflow` 类型（P1-14 已补）；DEEPSEEK_API_NOTES.md 修正 `evidence_quality` enforcement 的错误引用（原写「见 P1-14 相关」，实为 P1-17 已完成，2026-11-16）；TESTING.md 新增 T-5.10（P1-14 原本无对应断言槽位，R1.4.2 ④b 补）

### 本批（2026-11-17 第二十五轮：组 D1 第 2 条，P1-16 完成）
- **P1-16 完成（2026-11-17）**：`aiflow/tools/build_keil.py` 的 `build()` 在调 `_invoke_uv4` 之前删除旧日志（`log_path.exists()` → `unlink()`，OSError 返回 build 失败）；UV4 未写新日志时 `log_text=""` → `has_zero_errors=False`，不再被旧日志残留的 `0 Error(s)` 误导。新增 `tests/unit/test_keil_success_detection.py`（4 条：2 旧日志误判 + 2 保护性，直接测真实 `_invoke_uv4` 路径 + mock `subprocess.run`）；全量 833 passed（829 + 4）

### 本批（2026-11-17 第二十四轮：组 D1 第 1 条，P1-15 完成）
- **P1-15 完成（2026-11-17）**：`aiflow/tools/build.py` 的 `CMakeAdapter` command 分支去掉 `shell=True`，改为 `shlex.split` + argv 列表；新增 `_SHELL_META_TOKENS` + `_find_shell_meta`，含 `;` / `&` / `|` / `` ` `` / `$(` / `>` / `<` 的 command 直接拒绝并提示改用 `profile.build.steps`；`shlex.split` ValueError（引号不配对）清晰失败。新增 `tests/unit/test_build_command_injection.py`（7 条：4 元字符拒绝 + argv 列表 + 引号失败 + steps 保护）；修 `tests/unit/test_build.py` 的 `test_build_command_mode_success` 断言（`shell is True` → `shell is False` + argv 列表，R27 改断言不删测试）；全量 829 passed（822 + 7）

### 本批（2026-11-16 第二十三轮：组 C2 第 2 条，P1-17 完成，组 C2 收尾）
- **P1-17 完成（2026-11-16）**：`aiflow/tools/vision.py` 的 `analyze_image` 增加 `evidence_quality` 后置校验（`image_kind == "oscilloscope"` 且 `quality == "conclusive"` → 降级为 `"suggestive"`）；按 image_kind 判，不识别 question 关键词（避免 R-Meta-2 知识外置违约）；新增 `tests/unit/test_vision_quality_enforcement.py`（4 条：2 红 + 2 保护性）；全量 822 passed（818 + 4）

### 本批（2026-11-16 第二十二轮：组 C2 第 1 条，P1-13 完成）
- **P1-13 完成（2026-11-16）**：`aiflow/tools/debug_jlink.py` 的 `run_jlink_script` 增加 `p.returncode != 0` 分支 → `make_failure(status=Status.FAILED, exit_code=p.returncode, errors=[{"type":"exec_failed",...}])`；`get_default_script` 删除 `.uvprojx` 的 `<Device>` 静默回退段（`_read_device_from_uvprojx` 函数保留不删，纯函数独立可测）；`from aiflow.core.result import ... Status` 补 import；新增 `tests/unit/test_jlink_returncode.py`（4 条：2 红 + 2 保护性）；修 `tests/unit/test_debug_jlink.py` 的 `test_default_script_ignores_uvprojx` 名实不符（改名 `test_default_script_does_not_read_uvprojx` + 翻断言 `in`→`not in`）；全量 818 passed（814 + 4）
- **同批规则补丁**：`CONVERSATION_RULES.md` 补 pytest 输出完整性规则（R12.2 禁止 `2>&1 | tail/head/grep` 截断；R8.1 提交前检查加一条；§六 历史碑文加教训；头部+尾部日期），独立 commit

### 本批（2026-11-16 第二十一轮：组 C1 第 3 条，P1-12 完成，组 C1 收尾）
- **P1-12 完成（2026-11-16）**：`aiflow/cognition/retrieve.py` 的 RAG fallback 段重写（三种失败路径分级收集 warnings：import 失败 → `rag_unavailable` / search_code 异常或 ok=False → `rag_failed` / 结果空 → `rag_empty`），`make_success` 的 data 加 `warnings` 字段；`ErrorItem` 兼容 dict 与对象两种形态（`isinstance(e, dict)` 分支）；新增 `tests/unit/test_retrieve_rag_fallback_warning.py`（6 条：4 红 + 2 保护性）；全量 814 passed（808 + 6）

### 上批（2026-11-16 第二十轮：组 C1 第 2 条，P1-4 完成）
- **P1-4 完成（2026-11-16）**：`aiflow/core/llm.py` 新增 `_extract_valid_tags`（从 prompt.md 正则解析合法标签集，红线 4 知识外置）/ `_strip_markdown_fence` / `_call_llm_once` 辅助函数，重写 `classify_symptom`（非法标签过滤到合法子集 + `warnings` 记录；JSON 解析失败附错误重试一次）；新增 `tests/unit/test_classify_symptom_schema.py`（7 条：4 红 + 3 保护性）；全量 808 passed（801 + 7）

### 上批（2026-11-16 第十九轮：组 C1 开工，P1-5 完成）
- 接手 6 步完成（R1 / sanity check / R1.6 确认组 C1 = P1-5 → P1-4 → P1-12）
- **P1-5 完成（2026-11-16）**：`skills/classify_symptom/prompt.md` 增加"多症状全部列出"+"不确定时返回 unknown"+"physical 与 unknown 边界"三段显式规则（从 1013 chars / 30 行）；新增 `tests/unit/test_classify_prompt_rules.py`（4 条：7 标签完整性 + 多标签规则存在 + unknown 规则存在 + JSON 契约保护）；全量 801 passed（797 + 4）

### 上批（2026-11-16 第十八轮：组 B 开工，P1-8/9/10 进行中）
- 接手 6 步完成（L0 / RESUME / ARCHITECTURE §2+§3 / sanity / 报告不一致 / RESUME 草稿）
- 第 4 步 sanity check 发现（组 B 收尾时一并修）：`PROGRESS.md` §1 P1 标题滞后；`RESUME.md` "本轮修改的文件"缺 P1-2/P1-3 记录（这也是测试数 775 vs 783 的原因）
- **P1-8 完成（2026-11-16）**：`aiflow/core/runner.py` 加 `validate_answer` import + 6 行校验段（在 `merged["gates"][gate_id] = answer` 之前，失败返回 `make_failure(errors=[{"type":"invalid_arguments",...}])`，不修改 merged）；新增 `tests/unit/test_submit_gate_validation.py`（5 条：4 非法拒 + 1 合法放行）；修 `tests/unit/test_runner.py` push_approval fixture 补 `target_branch: "master"`（R27 改 fixture 不删测试）；全量 788 passed（783 + 5）
- **P1-9 完成（2026-11-16）**：`aiflow/nodes/physical_nodes.py` + `aiflow/nodes/mcu_nodes.py` 两个节点的 `gate_type` 从 `review_diff` 改为 `gap_answer`（方案 G）；gate question 的"回填格式"补 `gap_id` 字段说明（collect_physical 的 accept/skip 两处、user_execute_script 的 accept 一处）；节点 answer 处理逻辑不改（读 `value`/`image_path`/`output`，多余 `gap_id` 字段忽略）；新增 `tests/unit/test_gate_type_semantic.py`（6 条：2 断言 gate_type + 4 个 gap_answer schema 保护性）；全量 794 passed（788 + 6）。**P1-8 引入的 collect_physical `skip` 回归 bug 由本方案修复**（`review_diff` allowed 不含 `skip`，`gap_answer` 下 `skip` 合法）
- **P1-10 完成（2026-11-16）**：`aiflow/core/runner.py` 的 `start_workflow` 在 auto 分支之后、`is_daemon_running` 之前加 requires 校验段（读 `workflow_requires(workflow_name)`，校验 `prof.type ∈ project_type`、`profile_fields` 每个点路径值非 None 非 ""）；`WorkflowError` 时跳过校验（YAML 不存在由后续 `_resolve_workflow` 报错，不扩 P1-10 边界）；无 `params.profile` 时跳过（兼容 daemon/mcp 无 profile 场景）；新增 `tests/unit/test_workflow_requires.py`（3 条：project_type 不匹配拒 / profile_fields 缺失拒 / 无 profile 放行）；修 `tests/unit/test_auto_select.py` 两个 fixture（`profile_mcu` 的 `build.uv4_path` → `build.keil.uv4_path` 三层，对齐代码真实读取；`profile_linux` 加 `telemetry: []`，空列表合法）；全量 797 passed（794 + 3）
- **组 B（P1-8 / P1-9 / P1-10）整体完成**

### 补记（2026-11-16 组 B 收尾：补 P1-2 / P1-3 记录——第十七轮漏记）
- **P1-2 完成（2026-11-14）**：`aiflow/core/runner.py` 的 `run_workflow_sync` 启动心跳线程（新增 `heartbeat_interval_seconds` 参数，默认 600s = lease/3；心跳线程 daemon，调 `state.heartbeat` 新开连接（满足 SQLite 不能跨线程），`finally` 先停心跳再释放锁）
- **P1-3 完成（2026-11-14）**：`aiflow/core/runner.py` 的 `fn(merged)` 用线程 + `join(timeout)` 包装（新增 `node_timeout_seconds` 参数，默认 600s；新增 `_run_node_with_timeout` 用 `threading.Thread` + `join(timeout)` + `queue.Queue` 透传；超时抛 `TimeoutError` 由现有 except 捕获标 failed；daemon 线程不阻塞退出）
- 两轮合计新增测试 8 条（775 → 783），这就是本轮接手时"783 vs RESUME 记录 775"差的 8 条来源

### 本批（2026-11-14 第十七轮：P1-1 完成）
- 代码：`aiflow/nodes/mcu_nodes.py`（`node_generate_breakpoint_script` 在 `llm.generate_jlink_script` 后加 `state.update_task(token_used_delta=...)`）；`aiflow/nodes/physical_nodes.py`（`node_collect_physical` 在 `analyze_image` 后加同样累加）
- 测试：新增 `tests/unit/test_token_budget_wiring.py`（3 条：T-3.1 节点级累加 × 2 + 两节点合计）+ `tests/unit/test_token_budget_zero.py`（1 条：跳过路径不污染，T-3.3 简化版）
- 文档同步：ARCHITECTURE / PROGRESS / TESTING / VISION / DEEPSEEK_API_NOTES / RESUME 共 6 份处理；RESUME 分组建议表 / DECISIONS ADR-001/002 历史引用保留（结构性豁免）
- 全量回归：775 passed（新增 4 条；771 → 775）
- 组 A 进度：P1-1 ✅ / P1-2 ✅ / P1-3 ✅（组 A 完成）

### 上批（2026-11-14 第十六轮：P 编号总数变化检查 + 状态快照标注）
- **起因**：第十五轮（文档一致性修复）完成后，进一步审计发现还有两个盲区：(1) R1.4.2 是"修完某条 P 编号后的扫描"，但 P 编号**新增时**（如 P0-12 是组 A 修 P0-10 时发现的配套条目）不会触发"修完一条 P 编号"的扫描，导致新增的 P 编号在 `TESTING.md` / `RESUME.md` / `PROGRESS.md` 里可能没有对应条目；(2) `VISION.md` §1.2/§5、`PROGRESS.md` §2/§3 是"状态快照"，但文档本身不提示"修 P 编号时要扫我"，只能靠 AI 主动记得清单里有这几处
- **`CONVERSATION_RULES.md`（6 处）**：
  - R-Meta-5 历史教训末句加 R1.4.5 指针
  - R1.4.1 矩阵加"新增/删除/合并 P 编号 → 见 R1.4.5"一行
  - 新增 R1.4.5 整节（P 编号总数变化时的全量检查：5 步清单 + 与 R1.4.2 的关系说明 + 本对话证据）
  - R8.1 提交前检查加"P 编号总数是否变化 → R1.4.5 是否执行"
  - §六历史碑文加"P 编号后追加时未触发检查"
  - 最后更新行
- **`VISION.md`（2 处）**：§1.2 和 §5 标题下加"⚠️ 本节是状态快照"提示，指向 `CONVERSATION_RULES.md` R1.4.2 步骤 2.5（语义扫描）——本表字面不含 P 编号，grep 扫不到，只能靠主动检查
- **`PROGRESS.md`（2 处）**：§2 和 §3 标题下加"⚠️ 本节是状态快照"提示，同上
- **`README.md`（2 处）**：§7 参考索引 `CONVERSATION_RULES.md` 行补 `R1.4.5`（P 编号总数变化时的全量检查）；尾部摘要
- **`RESUME.md`（本轮自身）**：本轮修改的文件加第十六轮（本节）；下一轮操作的 R1.4 扫描驱动提醒补 R1.4.5 的触发说明；尾部摘要

### 上批（2026-11-14 第十五轮：文档一致性修复）
- **起因**：组 D（P0-8）修复后发现 `TESTING.md` 漏登记（P0-8 原本无对应断言），进一步审计发现 15 份文档中仍有多处"语义过时但 grep 扫不到"的位置（VISION 状态/对齐表、PROGRESS 叙事表/测试数、DECISIONS 待追加清单、README 头部日期等），以及规则文档本身的盲区（R1.4.1 预设"已有断言"、grep 扫不到语义相关位置、ADR 追加时机无规则）
- **`CONVERSATION_RULES.md`（6 处规则补丁）**：
  - R-Meta-5 末尾补"修 P 编号时若 `TESTING.md` 无对应断言，必须先补断言再修代码"
  - R1.4.1 矩阵第 ④ 项改为"有则改、无则增"（grep 有 → 改 ⬜→✅；无 → 新增一条再标 ✅）
  - R1.4.2 步骤 1 第 ④ 项拆成 ④a/④b/④c
  - R1.4.2 新增"步骤 2.5 语义扫描"（grep 扫不到但语义相关的位置：VISION §1.2 / §5、PROGRESS §3 / §2 数字、README §5/§6、DECISIONS 待追加清单、所有文档"最后更新"日期）
  - R1.4.4 增 2 条硬检查（TESTING.md 断言数 ≥ 1 / 语义扫描命中项已更新）
  - R8.1 commit message 模板加"语义扫描"段；提交前检查加 3 条（TESTING 断言数 / 语义扫描 / 重大决策加 ADR）
- **`PROGRESS.md`（7 处）**：头部日期 2026-11-13→14；§1 P0 标题"🚧 11/12"→"✅ 12/12"；P0-6/P0-12 行补 ✅ 前缀；§2 测试数 769→771；§3 结论文本"11 条 P0 + 19 条 P1"→"P0 已清零，剩 19 条 P1 + 20 条 P2"；尾部日期与摘要
- **`VISION.md`（5 处）**：头部日期；§1.2 G3/G6/G8 状态描述；§3.1/§3.2 "⚠️ 当前实现状态"补 P1 编号、§3.2 由"历史违背点"改"P0-6 已修复"；§5 对齐表"部署"/"无痕"/"安全"三行状态 🔴/🟡→✅、删 P0 遗留项
- **`DECISIONS.md`（3 处）**：追加 ADR-008（副作用节点声明类型 + 失败路径携带补偿信息，对应 P0-3）；ADR-006 待追加清单标 P0-3 ✅；尾部日期与摘要
- **`ARCHITECTURE.md`（3 处）**：头部日期；§8 P0 表标题"重启前必须完成"→"✅ 已完成 12/12"；§8 P0-12 行补 ✅ 前缀；§5 token 经济学"重启前必须完成"→"P0 批次完成后，P1 阶段必须完成"
- **`README.md`（2 处）**：头部日期；§7 参考索引 `CONVERSATION_RULES.md` 行补"语义扫描"、`R-Meta-1 ~ R-Meta-6` → `R-Meta-1 ~ R-Meta-8`；尾部摘要
- **`RESUME.md`（本轮自身）**：任务状态行 🚧→✅；"未完成"节标题改为"P0 批次记录（12/12 全部完成）"；"本轮建议对话分组"表保留但加"历史参考"说明 + 新增 P1 分组建议（4 组共 19 条）；本轮修改的文件加本节

### 上批（2026-11-14 第十四轮：组 D P0-8 完成 + ROADMAP 修正）
- 代码：`aiflow/workflows/mcu_debug_crash.yaml`（`collect_physical` 从 `analyze_crash` 之后移到 `verify` 之后、`summarize` 之前，与 qt 链一致；`gates` 段不动）
- 测试：新增 `tests/unit/test_mcu_workflow_order.py`（2 条：MCU 链 collect_physical 索引 > verify 索引；Qt 链对照组断言正确顺序）
- 文档同步：`docs/ROADMAP.md`（§0 P0 条数 11→12，文末追加修正记录）+ `RESUME.md` / `docs/PROGRESS.md` / `ARCHITECTURE.md` 共 10 处处理；`TESTING.md` 新增 T-5.8（R1.4.1 矩阵的「TESTING.md 对应断言」项，见 commit a0bfbaf）；`AUDIT.md` / `CONVERSATION_RULES.md` 共 4 处保留（结构性豁免：审计历史 1 + 规则文档组 D 定义 3）
- 文档统计口径修正（be06978 + f985537）：`TESTING.md` §1 删「待新增」前缀 5 处 + §7 无痕行缺口 5→0 + §7 契约行补 T-5.8 + §7 总计「30→34 条：18 已实现、16 待新增」+ 最后更新行；`docs/PROGRESS.md` §2 无痕契约覆盖 0→5 条；`README.md` §7 参考索引 30→34 条；`RESUME.md` 未决问题第 4 条标已解决。共 4 个 commit（e99876f / a0bfbaf / cf3c535 / be06978 / f985537 中后两个属本轮统计修正收尾）
- 全量回归：771 passed（新增 2 条；769 → 771）
- 组 D 完成，批次 P0 全部完成（12/12）

### 上批（2026-11-14 第十三轮：组 C P0-7 完成，组 C 整体完成）
- 代码：`aiflow/core/runner.py`（`_apply_retry` 的 key 从 `target` 改为 `f"{target}:{kind}"`，`kind = delta.get("_retry_kind", "default")`）；`aiflow/nodes/qt_debug_nodes.py`（`_fail` 加 `_retry_kind="apply"`；`build_cross` 失败加 `_retry_kind="build"`）；`aiflow/nodes/debug_crash_nodes.py`（`node_verify` 读取 `"propose_fix:verify"`；返回加 `_retry_kind="verify"`）
- 测试：新增 `tests/unit/test_retry_isolation.py`（4 条：不同 kind 不同 key / build 用尽 verify 仍可重试 / apply kind / 同 kind 超限仍抛 RuntimeError（保护性））；修正 2 个旧测试文件 5 处旧 key（`test_retry_from.py` 2 处 `"fix"` → `"fix:default"`；`test_verify_node.py` 3 处预填 `"propose_fix"` → `"propose_fix:verify"`）
- 文档同步：`ARCHITECTURE.md` §8 / `PROGRESS.md` §0+§1+§2 / `TESTING.md` T-2.4+§7+最后更新行 / `RESUME.md` 共 12 处处理（含追加 ADR-007）；`CONVERSATION_RULES.md` 组 C 定义 ×2 共 2 处保留（结构性豁免，指挥官已确认 K=2）
- 全量回归：769 passed（新增 4 条；765 → 769）
- **组 C（副作用原子性）整体完成**：P0-3 ✅ / P0-4 ✅ / P0-5 ✅ / P0-7 ✅

### 上批（2026-11-14 第十二轮：组 C P0-5 完成）
- 代码：`aiflow/tools/deploy_ssh.py`（scp 目标从"最终路径"改为"同目录临时文件"`.<name>.aiflow-<uuid8>.tmp`；scp 成功后 `ssh mv -f -- <tmp> <final>` 原子替换；mv 失败返回 `failure`，错误信息提示临时文件残留位置；临时名每次唯一防并发冲突；restart_cmd 从第 4 步变为第 5 步）
- 测试：新增 `tests/unit/test_deploy_ssh_atomic.py`（5 条：scp 到临时文件 + mv / scp 失败不 mv（保护性）/ mv 失败返回 failure / mv 在 restart 前 / 临时名每次唯一）；修正 3 个旧测试文件 6 处旧假设（`test_deploy_ssh.py` 3 处：`calls == ["ssh", "scp"]` → `["ssh", "scp", "ssh"]`、`seq` 2→3、`seq` 3→4；`test_deploy_ssh_target_dir_injection.py` 2 处：scp 目标从"精确等值"改为"前缀 + .tmp 后缀"、正常 target_dir 加 `.tmp` 且无引号；`test_ssh_run_ask_blocked.py` 1 处：`len(calls) == 2` → `== 3`，加 `mv` 断言和"restart 未执行"断言）
- 文档同步：`ARCHITECTURE.md` §8 / `PROGRESS.md` §0+§1+§2 / `TESTING.md` T-2.3+§7+最后更新行 / `RESUME.md` 共 12 处处理；`CONVERSATION_RULES.md` 组 C 定义 ×2 / `RESUME.md` 分组表+下一轮操作 / `PROGRESS.md` 案例 2 回归用途 共 5 处保留（结构性豁免，指挥官已确认 K=5）
- 全量回归：765 passed（新增 5 条；760 → 765）
- 教训：改公共行为（`deploy_ssh.py`）前漏扫全仓测试，导致全量回归才发现 2 个隐藏的旧假设文件（`test_deploy_ssh_target_dir_injection.py` / `test_ssh_run_ask_blocked.py`）。**下次改公共行为前必须 `grep -rln "<函数名/类名>" tests/` 扫全仓。**

### 上批（2026-11-14 第十一轮：组 C P0-4 完成）
- 代码：`aiflow/core/text_patch.py`（`apply_unified_diff` 重写为两阶段：阶段 1 全部计算不碰磁盘、阶段 2 全部落盘，任一文件失败时所有文件保持原状；顺带修 path bug——删除文件的 target 从 `new_path`（`/dev/null`）改为 `old_path`，不再对系统 `/dev/null` 做 unlink）
- 测试：新增 `tests/unit/test_text_patch_atomic.py`（5 条：多文件部分失败/新建文件后失败/多文件成功/单新建成功/删除场景）
- 文档同步：`ARCHITECTURE.md` §8 / `PROGRESS.md` §0+§1+§2 / `TESTING.md` T-2.2+§7+最后更新行 / `RESUME.md` 共 12 处处理；`CONVERSATION_RULES.md` 组 C 定义 ×2 / `RESUME.md` 分组表+下一轮操作 / `PROGRESS.md` 案例 2 回归用途 共 5 处保留（结构性豁免，指挥官已确认 K=5）
- 全量回归：760 passed（新增 5 条；755 → 760）

### 上批（2026-11-14 第十轮：组 C P0-3 完成）
- 代码：`aiflow/nodes/qt_debug_nodes.py`（`node_apply_patch` 所有 `applied_patch` 返回点加 `side_effects_started`；备份完成后统一 `_fail()` 携带 `backup_dir`/`backup_manifest`；git apply 真失败 / python fallback 失败 / no-op 标 `started=True`，git apply --check 失败标 `started=False`）；`aiflow/core/runner.py`（`_restore_applied_backup` 门槛改 `side_effects_started`，旧 state 无字段时退化到 `ok`；`_apply_retry` 恢复条件改为 `started and "apply_patch" not in completed`，覆盖失败场景）
- 测试：新增 `tests/unit/test_apply_patch_rollback.py`（7 条：T-P0-3-1~7，含 1 条保护性）
- 文档同步：`ARCHITECTURE.md` §8 / `PROGRESS.md` §0+§1+§2 / `TESTING.md` T-2.1+§7+最后更新行 / `RESUME.md` 共 11 处处理；`DECISIONS.md` ADR-006 待追加 / `CONVERSATION_RULES.md` 组 C 定义 ×2 / `PROGRESS.md` 案例 2 回归用途 / `RESUME.md` 分组表+下一轮操作 共 6 处保留（结构性豁免，指挥官已确认 K=6）
- 全量回归：755 passed（新增 7 条；723+ → 755，差额含组 A / 组 B 修复时新增但未同步的测试）

### 上批（2026-11-14 第九轮：CONVERSATION_RULES.md 8 条流程补丁）
- 起因：组 A 对话踩了 9 个坑（heredoc 吞行、锚点凭记忆、多改动一起回滚、文档数字没对照 git status、改公共行为没扫调用方、P0-12 扩组顺序反了、改路径后测试红到全量才发现、红阶段 ValueError 非断言失败、grep 前缀重叠计数含糊）
- 补丁：R36 重写为写文件三步法；R11 补锚点从输出复制；新增 R11.1 多改动拆独立脚本；R10 补发现新缺口先报告再扩组；R30 补改公共行为前 grep 扫影响面；新增 R12.2.2 红阶段测试有效性；新增 R12.2.3 绿阶段扫旧假设；R1.4.4 补连续编号 grep 前缀重叠计数；§六 历史碑文补"写文件工具选错 + 回显不可信"
- 文档同步：`CONVERSATION_RULES.md`（8 条补丁）+ `RESUME.md`（本记录）。无代码改动，无测试改动。

### 上批（2026-11-14 第八轮：组 A P0-1/2/9/10/11/12 完成）
- 代码：`debug_gdb.py`（P0-1：`shlex.quote` + `$1` + 透传 `r.errors`）；`ssh.py`（P0-2：`is_relative_to` + `_posix_within`；P0-9：`scp_put` 构造 `ActionContext`；P0-10：`ask→denied` + `project_root`）；`deploy_ssh.py`（P0-10：restart_cmd `ask→failure`；P0-11：`target_dir` `shlex.quote`）；`policy.py`（P0-9：`ActionContext.source_root` + `check_workspace_read` + `check()` 的 `source_path` 校验；P0-12：`default_project_policy_path` 无痕化）；`paths.py`（P0-12：`default_workspace_dir` 单点定义 hash 规则）
- 测试：新增 6 个测试文件（`test_gdb_attach_injection.py` / `test_scp_put_prefix_bypass.py` / `test_ssh_run_ask_blocked.py` / `test_scp_put_source_path.py` / `test_deploy_ssh_target_dir_injection.py` / `test_policy_project_path_no_trace.py`）；修正 4 个既有测试文件（`test_ssh.py` / `test_deploy_ssh.py` / `test_debug_gdb.py` / `test_policy_store.py`）；`test_scp_put_prefix_bypass.py` 为新建文件，fixture 在建时即按 P0-9 要求配置
- 文档同步：`ARCHITECTURE.md` §8 / `PROGRESS.md` §1+§2 / `README.md` §6.1+§6.2 / `TESTING.md` T-4.1~4.9+§7 / `CONVERSATION_RULES.md` R1.3+R1.6 / `RESUME.md` 共 30 处处理；`DECISIONS.md` / `AUDIT.md` / `CONVERSATION_RULES.md` 历史碑文 / `TESTING.md` 最后更新行 / `RESUME.md` 历史记录共 8 处保留（结构性豁免）
- 全量回归：734 passed
- 新增 P0-12（P0-10 修复的配套：`policy set --scope project` 无痕化）

### 上批（2026-11-14 第七轮：P0-6 组 B 完成）
- 代码：`paths.py` 新增 `default_db_path()`；`init.py` 删 `.gitignore` 追加；`doctor/checks.py` 删 `pip config set`；`mcp_server.py` 9 处 db 默认值；`cli.py` 13 处 `--db` 默认值 + `_cmd_clean` 加 `proj_root` 参数 + `--purge` help
- 测试：新增 4 个测试文件（`test_no_trace_init.py` / `test_no_trace_doctor.py` / `test_clean_purge.py` / `test_default_db_path.py`），8 个测试全绿
- 文档同步：README / ARCHITECTURE / PROGRESS / TESTING / environment / RESUME 共 20 处处理，DECISIONS / AUDIT / CONVERSATION_RULES 共 24 处保留（结构性豁免），另 2 处 RESUME 历史记录保留

### 本批（2026-11-13 第六轮：修正 R8.1 分支名）
- `CONVERSATION_RULES.md` R8.1：`git push origin main` → `origin/master`，`origin/main` → `origin/master`（实际默认分支是 master，文档与代码不一致，顺手修正）

### 本批（2026-11-13 第五轮：工作区清理 + P0-6 开工前置）
- `RESUME.md`：记录工作区清理（批次 0 文档提交、llm.py 小 fix 提交、debug_jlink.py 部分改动提交）
- 代码改动说明（不在 P0/P1 批次状态内，仅记录事实）：
  - `aiflow/core/llm.py`：classify_symptom 剥离 markdown fence（P1-4 前置，非完整实现）
  - `aiflow/tools/debug_jlink.py`：get_default_script 删 project.chip 兜底，保留 uvprojx 兜底（P1-13 未完整实现，returncode 检查仍待补）

### 本批（2026-11-13 第四轮：RESUME 正式开工版）
- `RESUME.md`：4 处改动——当前任务改为"正式开工 P0 阶段"；任务状态改为"P0 组 B（P0-6）待开工"；阻塞点改为"无"（删除第二轮测试相关 2 条）；下一轮操作整段重写为"正式开工模板"（接手 → sanity check → R1.6 确认分组 → TDD 三轮 + 文档同步 + 提交 + 约束段）。历史记录里的"第一轮验证发现"保留（史实，解释为什么补了防衰减机制）。

### 上五批（2026-11-12 ~ 2026-11-13 第三轮）
- **2026-11-13 第三轮（防衰减机制补丁）**：`CONVERSATION_RULES.md` 7 处改动（R-Meta-7 / R1.4.4 / R1.4.2 步骤 2.1 / R5 / R8.1 / R12.2 / §六）；`RESUME.md` 更新
- **2026-11-13 第二轮（文档最终闭环）**：`CONVERSATION_RULES.md` 的 R1.4 重写为三段式；`README.md` §7 补 ROADMAP 行；`ARCHITECTURE.md` 头部 + §8 补指针；`RESUME.md` 更新；`docs/PROGRESS.md` 状态句更新
- **2026-11-13 第一轮（流程补丁 + 发展路线落地）**：`CONVERSATION_RULES.md` 补 R1.2.1 / R12.2.1；`RESUME.md` 更新；`docs/ROADMAP.md` 新增
- **2026-11-12 第二轮（P0-9 分组漏项修正）**：`CONVERSATION_RULES.md` 组 A 补 P0-9 + 分组完整性自检；`RESUME.md` 分组表补 P0-9
- **2026-11-12 第一轮（P0 条数 8→11 修正）**：`CONVERSATION_RULES.md` 补 5 个实操补丁；`RESUME.md` 修正 P0 条数；`README.md` §5.1 的 db 默认值改真实值

---

_归档自 2026-11-18 的 `RESUME.md`。新 `RESUME.md` 只保留当前态与下一轮操作。_

---

## 2026-11-19 文档体系重构（新路线）

- 新增 `docs/OPERATING_MODEL.md`（项目接管 7 步 / tool-first / 问用户 vs 自己查 / profile 闭环 / 证据 / Token / RAG）。
- 新增 `docs/ROUTE.md`（当前 W0-W6，唯一路线）。
- 新增 `docs/PROFILES.md`（Profile v2 + D8013/D500/HC32 真实例子）。
- 新增 `docs/WORKFLOWS.md`（三条真实闭环 + 验收 + 失败处理）。
- 新增 `docs/EVIDENCE_AND_RAG.md`（证据模型 / case / 数据 / RAG / Token）。
- 重构 `ARCHITECTURE.md` §1.1/§4/§7/§8/§9；增补 `CONVERSATION_RULES.md` §八 R37-R43；更新 `CLAUDE.md`/`README.md`/`RESUME.md`/`PROGRESS.md`/`TESTING.md`/`DECISIONS.md` ADR-011~017/`environment.md` §0/`extending.md` §7/`VISION.md` G9-G10/`WHAT_IT_IS.md` §八-§九。
- 真实环境验证：D8013 Qt/Linux（kit/service/gdbserver/core）、RK3568、D500 IAR 7.3 headless（0 errors）、HC32 Keil UV4（0 errors）+ JLink（Verify OK）。
- 旧 P0/P1/P2 降为质量债；`ROADMAP.md` 改为长期愿景；`AUDIT.md` 标注历史审计。


---

## 归档：ARCHITECTURE §8 P0/P1/P2 批次表（2026-11-24）

### 批次 P0：安全与正确性（✅ 已完成 12/12）

**共同特征：不修会导致设备损坏、代码污染、或安全漏洞。批次内部无依赖，可并行。**

| # | 动作 | 对应审计结论 |
|---|---|---|
| P0-1 ✅ | `gdb_attach` 的 `process_name` 用 `shlex.quote`，或改为 `bash -c '...' -- process_name` 传参 | AD |
| P0-2 ✅ | `scp_put` 的两处 `startswith` 改为 `Path.is_relative_to()` | AE |
| P0-3 ✅ | `apply_patch` 失败路径也返回 `backup_dir` / `backup_manifest` / `side_effects_started`；`_restore_applied_backup` 改为检查 `side_effects_started` | AJ |
| P0-4 ✅ | `text_patch.apply_unified_diff` 改为"全部 hunk 成功后原子替换" | L |
| P0-5 ✅ | `deploy_ssh` 改为 scp 到同目录临时文件 + `ssh remote mv -f` | X |
| P0-6 ✅ | `init` 删除 `.gitignore` 追加逻辑；`doctor` 删除 `pip config set` 调用 | AS / AT |
| P0-7 ✅ | `retry_counts` 的 key 改为 `(target, retry_kind)` | AK |
| P0-8 ✅ | `mcu_debug_crash.yaml` 的 `collect_physical` 移到 `verify` 之后 | AU |
| P0-9 ✅ | `policy.check` 增加 `source_path` 校验（`scp_put` 的本地源文件必须在 `profile.root` 内，`scp_put` 工具入口同步补校验） | O |
| P0-10 ✅ | `ssh_run` 在 `policy.action == "ask"` 时返回 `policy_denied`，不执行命令；`always_ask` 档必须真的阻止 | AG |
| P0-11 ✅ | `deploy_ssh` 的 `target_dir` 用 `shlex.quote`，或改用 SFTP 的 `mkdir` / `put`（不经过远程 shell） | AA |
| P0-12 ✅ | `default_project_policy_path` 无痕化（返回工具侧 `data/workspaces/<name>_<hash>/policy.yaml`，不在项目目录建 `.aiflow/`） | R4-2 补充 |

### 批次 P1：核心承诺接线（第一轮迭代）

**共同特征：它们不是"bug"，而是"文档承诺了但代码没执行"的功能。不修不会崩溃，但产品价值打折扣。**

| # | 动作 | 对应审计结论 |
|---|---|---|
| P1-1 ✅ | token 预算完全接线（所有 LLM 节点返回 `token_used_delta`） | G |
| P1-2 ✅ | `run_workflow_sync` 启动心跳线程（注意 SQLite 连接不能跨线程） | H |
| P1-3 ✅ | `fn(merged)` 用线程 + `join(timeout)` 包装 | I |
| P1-4 ✅ | `classify_symptom` 增加 schema 校验 + validate-repair-retry | W |
| P1-5 ✅ | `skills/classify_symptom/prompt.md` 增加多标签/unknown 显式规则 | AR |
| P1-6 ✅ | `indexer._chunk_code_file` 升级为函数边界启发式，或接入 tree-sitter | T |
| P1-7 ✅ | `embedder.get_model()` 改为模块级单例缓存 | R |
| P1-8 ✅ | `submit_gate` 调用 `gate.validate_answer` | R4-4 |
| P1-9 ✅ | `gate_type` 语义化（`collect_physical` / `user_execute_script` 从 `review_diff` 改为 `gap_answer`，方案 G） | AP |
| P1-10 ✅ | `start_workflow` 创建任务前调 `workflow_requires` 校验 | AX |
| P1-11 ✅ | `daemon_loop` 的吞异常改为记录 + 连续失败上限（max_failures，默认 5） | A / R3-4 |
| P1-12 ✅ | `retrieve.py` 的 RAG fallback 附加 `warnings` | S |
| P1-13 ✅ | `debug_jlink` 检查 `returncode`；`get_default_script` 不静默回退到 `.uvprojx` 的 `<Device>` | AF / R7-4 |
| P1-14 ✅ | 所有工具失败信息携带"可恢复建议"（`make_failure` 加 `next_actions`；`build` 6 处 / `build_keil` 9 处 / `start_workflow` 不存在时列可用 workflow；其余工具调用点留作延续） | K / R3-5 |
| P1-15 ✅ | `CMakeAdapter.command` 分支去掉 `shell=True`，改 `shlex.split` + argv 列表；含 `;` / `&&` / `|` / `$(` / `` ` `` 等元字符直接拒绝（多命令改用 steps） | Y |
| P1-16 ✅ | `KeilAdapter` 成功判定：构建前删除旧日志，`axf_updated` 为空时不无条件信任 `returncode==0` | Z |
| P1-17 ✅ | `vision.analyze_image` 对 `evidence_quality` 做后置校验（`oscilloscope` + 计数/毛刺问题强制降级为 `suggestive`） | R7-7 |
| P1-18 ✅ | `classify_symptom` 增加评估集（≥100 条口语变体 + 负面样本），标签准确率 ≥ 阈值 | R1-6 |
| P1-19 ✅ | `user_execute_script` 降级到人工前，把自动执行失败的 `errors` 记录到 `state_dict["warnings"]` | AM |

### 批次 P2：一致性与可维护性（常规迭代）

| # | 动作 | 对应审计结论 |
|---|---|---|
| P2-1 ✅ | 删除 `locks.py` 死存根；删除 `graphs/git_merge.py` 死代码 | N / AV |
| P2-2 ✅ | `_SELECT_RULES` / `_STATE_SUMMARIZERS` 移到 workflow YAML（selection 已由 W4-2 外置；summary 渲染器由 YAML `summary` 声明） | J |
| P2-3 ✅ | `init` 的硬编码启发式保留为默认，允许 `profile.scan_hints` 覆盖（write_dirs/readonly_dirs/skip_dirs/project_type） | AW |
| P2-4 ✅ | `DeployAdapter.artifact` 语义统一 | AB |
| P2-5 ✅ | MCP 工具按 namespace 分组（W5-1 已消解：工具面 10 个，达到分组目标，不再拆子 server） | C |
| P2-6 ✅ | `_get_api_key` 只读 `DEEPSEEK_API_KEY` | U |
| P2-7 ✅ | `install.sh` 默认 `EXTRAS="core,dev"`（rag 需 `--with-rag`） | AZ |
| P2-8 ✅ | `DoctorReport` 增加 `info` 状态（`env_*` 用 `info`，不计入 `ok`） | AY |
| P2-9 ✅ | LanceDB 改为 `merge_insert` 增量更新 | V |
| P2-10 ✅ | `generate_breakpoint_script` 的 `snippets` 从 `retrieved["results"]` 拼接；`analyze_crash_logs` 增加独立 `evidence` 参数 | AL / AN |
| P2-11 ✅ | `collect_evidence` 的自动救场信息写入 `collect.serial_fallback` 结构化字段，不拼进 `logs_text` | AO |
| P2-12 ✅ | `redact()` 在 alias 替换后对原始文本单独扫描内置规则 | Q |
| P2-13 ✅ | `git_merge` 的 `ai_suggest` 要么实现，要么移除（选择移除：空壳等同 manual） | AQ |
| P2-14 ✅ | 补 `workflows/git_merge.yaml` 或从 `_SELECT_RULES` 移除 `git_merge`（W4-2 已补 YAML + selection；选链/runner 可跑通） | AV |
| P2-15 ✅ | `mcu-generic` 要么在 `_detect_project_type` 增加识别，要么从 `requires` 移除（选择移除：init 从不产出该类型） | BA |
| P2-16 ✅ | `install.sh` 不再 export `PIP_INDEX_URL`；镜像/用户源经 `pip install -i` 仅作用于本次安装并打印提示 | R9-7 |
| P2-17 ✅ | `resolve_profile_path` 增加 O(1) 索引（`WORKSPACES_DIR/index.json`），避免每次 MCP 工具调用触发线性扫描 | M |
| P2-18 ✅ | `build_qmake` 多个 `.pro` 时返回 `make_failure`，要求用户显式配置 | AC |
| P2-19 ✅ | `serial_read` 用 reader thread + `queue.Queue` 替代主线程轮询，让 `timeout_sec` 语义精确 | AH |
| P2-20 ✅ | `debug_jlink.run_jlink_script` 增加 `start_new_session=True` + 超时 `os.killpg` 清理子进程组 | AI |

**批次内顺序**：P0 全部完成后进入 P1；P1 全部完成后进入 P2。**不要跳批次**——P2 的问题虽然不紧急，但在 P0/P1 未完成时动它们，会掩盖真正的优先级。
